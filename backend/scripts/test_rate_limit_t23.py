"""
T23 §14 — SECURITY TEST: Rate Limiting & Abuse Protection
==========================================================
Skenario A–L sesuai spesifikasi Tahap 23:

  A  Normal request                      -> 200
  B  Request melebihi limit              -> 429 + Retry-After + envelope
  C  User A spam                         -> User A dibatasi (bucket per user)
  D  User B request normal               -> tetap 200 (kuota tidak berbagi)
  E  Anonymous spam                      -> tetap dibatasi (bucket IP)
  F  Chat AI spam                        -> dibatasi, TANPA memanggil provider
  G  Image analysis spam                 -> dibatasi sebelum provider dipanggil
  H  Upload/payload spam                 -> 413 ukuran, validasi tak dihitung
                                            sebagai pemakaian kuota AI
  I  OTP/auth brute force                -> dibatasi (komposit IP + email)
  J  Retry provider error               -> tidak infinite (dibuktikan lewat
                                            skrip test_circuit_breaker +
                                            test_ai_gateway; di sini dibuktikan
                                            429 TIDAK menghasilkan panggilan
                                            provider / stream)
  K  Frontend double submit              -> lihat scripts/test_double_submit_t23.py
  L  Manipulasi user_id / header         -> identitas dari TOKEN, bukan body

Catatan: memakai TestClient (proses lokal, middleware ASGI penuh) supaya
state limiter bisa direset antar skenario dan TIDAK mengotori server dev
yang berjalan di 127.0.0.1:8000. Nol panggilan provider AI, nol email OTP
dikirim (semua email sengaja tidak terdaftar).
"""
import base64
import os
import sys
import time
import json
import urllib.request
import urllib.error
import uuid
import contextlib
import io

# Bisa dijalankan langsung: python scripts/test_rate_limit_t23.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from fastapi.testclient import TestClient

from app.main import app
from app.config import get_settings
from app.services import rate_limit as rl
from app.routers import chat as chat_mod

BASE = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY")
ANON_KEY = os.environ.get("SUPABASE_KEY")

SUFFIX = uuid.uuid4().hex[:8]
EMAIL_A = f"t23-a-{SUFFIX}@example.com"
EMAIL_B = f"t23-b-{SUFFIX}@example.com"
PW = "T23Pass#secure1"

client = TestClient(app)
results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("PASS" if cond else "FAIL"), "-", name, ("| " + note if note else ""))


# ---------------- GoTrue admin helpers (pola skrip T21/forgot) ----------------
def gt(method: str, path: str, payload=None):
    headers = {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        BASE + path, method=method, headers=headers,
        data=json.dumps(payload).encode() if payload is not None else None,
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            body = json.loads(body)
        except Exception:
            pass
        return e.code, body


def login(email: str, pw: str):
    req = urllib.request.Request(
        BASE + "/auth/v1/token?grant_type=password",
        data=json.dumps({"email": email, "password": pw}).encode(),
        headers={"apikey": ANON_KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]


def find_user(email: str):
    st, data = gt("GET", "/auth/v1/admin/users?per_page=200")
    for u in (data.get("users") or []) if isinstance(data, dict) else []:
        if (u.get("email") or "").lower() == email:
            return u["id"]
    return None


def delete_user(email: str) -> None:
    uid = find_user(email)
    if not uid:
        return
    try:
        req = urllib.request.Request(
            f"{BASE}/rest/v1/user_profiles?user_id=eq.{uid}",
            method="DELETE",
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
        )
        urllib.request.urlopen(req, timeout=15)
    except Exception:
        pass
    gt("DELETE", f"/auth/v1/admin/users/{uid}")


def create_user(email: str) -> str:
    st, created = gt(
        "POST", "/auth/v1/admin/users",
        {"email": email, "password": PW, "email_confirm": True},
    )
    uid = None
    if isinstance(created, dict):
        uid = created.get("id")
        if not uid and isinstance(created.get("user"), dict):
            uid = created["user"].get("id")
    uid = uid or find_user(email)
    if not uid:
        raise SystemExit(f"Gagal membuat user uji {email}: status={st} {created}")
    if isinstance(created, dict) and not (created.get("identities") or []):
        gt("PUT", f"/auth/v1/admin/users/{uid}", {"password": PW})
    return uid


def token_for(email: str) -> str:
    st, data = login(email, PW)
    if st != 200:
        raise SystemExit(f"Gagal login {email}: {st} {data}")
    return data["access_token"]


# ---------------- Reset limiter (white-box, pola test_forgot_password_e2e) ----------------
def reset_rl() -> None:
    """Kosongkan SEMUA bucket limiter + limiter dinamis chat agar skenario
    independen dan tidak meninggalkan sisa untuk suite lain di proses ini."""
    for name, obj in list(vars(rl).items()):
        if name.endswith("limiter") and hasattr(obj, "clear") and not isinstance(obj, type):
            obj.clear()
    chat_mod._rpm_limiter = None
    chat_mod._rpm_limit_value = None


def h(headers: dict | None = None, token: str | None = None) -> dict:
    h_ = dict(headers or {})
    if token:
        h_["Authorization"] = f"Bearer {token}"
    return h_


def retry_after(resp) -> int:
    try:
        return int(resp.headers.get("retry-after") or 0)
    except (TypeError, ValueError):
        return 0


# =========================================================================
print("=" * 70)
print("T23 — Rate Limiting & Abuse Protection (security test)")
print("=" * 70)

# ---------------- 0. Setup user A & B ----------------
for em in (EMAIL_A, EMAIL_B):
    delete_user(em)
uid_a = create_user(EMAIL_A)
uid_b = create_user(EMAIL_B)
tok_a = token_for(EMAIL_A)
tok_b = token_for(EMAIL_B)
check("Setup user A & B (login OK)", bool(tok_a and tok_b), f"a={uid_a[:8]} b={uid_b[:8]}")

AUTH_B = h(token=tok_b)
AUTH_A = h(token=tok_a)

try:
    # ---------------- A. Normal request -> 200 ----------------
    reset_rl()
    st = client.get("/api/v1/harvests", headers=AUTH_B).status_code
    st2 = client.get("/api/v1/achievements/me", headers=AUTH_B).status_code
    check("A. Normal request tetap 200", st == 200 and st2 == 200, f"harvests={st} achievements={st2}")

    # ---------------- B. Melebihi limit -> 429 + Retry-After ----------------
    reset_rl()
    statuses = []
    last = None
    for i in range(12):
        last = client.post(
            "/api/v1/auth/exists",
            json={"email": f"ghost-{i}-{SUFFIX}@example.com"},
            headers=h({"X-User-Id": uid_a}),  # header bohong: tidak mengubah bucket
        )
        statuses.append(last.status_code)
    first_429 = next((i + 1 for i, s in enumerate(statuses) if s == 429), None)
    detail = (last.json() or {}).get("detail", "") if last is not None else ""
    check(
        "B. Spam anonim -> 429 pada request ke-11",
        first_429 == 11,
        f"statuses[9:12]={statuses[9:12]}",
    )
    check(
        "B. 429 membawa Retry-After + envelope + tanpa data sensitif",
        last.status_code == 429
        and retry_after(last) >= 1
        and last.json().get("success") is False
        and bool(detail)
        and "eyJ" not in detail
        and "token" not in detail.lower(),
        f"retry_after={last.headers.get('retry-after')} detail={detail[:60]!r}",
    )
    check(
        "B. Header bohong (X-User-Id) tidak memberi kuota tambahan",
        first_429 == 11,
        "bucket tetap per IP",
    )

    # ---------------- Middleware umum (T23 §2) — diuji dengan limit sementara ----------------
    orig_general_ip = rl.general_ip_limiter
    orig_general_tok = rl.general_token_limiter
    try:
        rl.general_ip_limiter = rl.SlidingWindowLimiter(3, 60, scope="general_ip")
        rl.general_token_limiter = rl.SlidingWindowLimiter(3, 60, scope="general_token")
        reset_rl()
        # anonim: 3 lolos (401), ke-4 kena middleware
        mw = [client.get("/api/v1/harvests").status_code for _ in range(4)]
        last_mw = client.get("/api/v1/harvests", headers=h({"Origin": "http://localhost:3000"}))
        check(
            "B2. Middleware umum: batas per IP -> 429 ke-4",
            mw == [401, 401, 401, 429] and last_mw.status_code == 429,
            f"statuses={mw}",
        )
        check(
            "B2. 429 middleware: envelope + Retry-After + header CORS utuh",
            last_mw.json().get("success") is False
            and retry_after(last_mw) >= 1
            and "access-control-allow-origin" in last_mw.headers,
            f"cors={last_mw.headers.get('access-control-allow-origin')}",
        )

        # token: bucket per Bearer token (hash) — milik A tak memengaruhi B
        reset_rl()
        key_b = f"tok:{rl._sha256_token(tok_b)}"
        for _ in range(rl.general_token_limiter.max_requests):
            rl.general_token_limiter._hit(key_b)
        st_b = client.get("/api/v1/harvests", headers=AUTH_B).status_code
        st_a = client.get("/api/v1/harvests", headers=AUTH_A).status_code
        check(
            "D2. Limit per-token: A (token lain) tetap 200 saat B dibatasi",
            st_b == 429 and st_a == 200,
            f"b={st_b} a={st_a}",
        )

        # master switch
        st_before = get_settings().RATE_LIMIT_ENABLED
        try:
            get_settings().RATE_LIMIT_ENABLED = False
            off = [client.get("/api/v1/harvests").status_code for _ in range(4)]
        finally:
            get_settings().RATE_LIMIT_ENABLED = st_before
        check("B3. RATE_LIMIT_ENABLED=false melepas limit", off == [401] * 4, f"statuses={off}")
    finally:
        rl.general_ip_limiter = orig_general_ip
        rl.general_token_limiter = orig_general_tok

    # ---------------- C & F. Chat AI spam -> 429, tanpa panggil provider ----------------
    reset_rl()
    rpm = chat_mod._get_rpm_limiter()
    for _ in range(rpm.max_requests):
        rpm._hit(f"ai:{uid_a}")          # isi bucket A (white-box, 0 biaya AI)
    t0 = time.monotonic()
    r_chat = client.post(
        "/api/v1/ai/chat",
        json={"message": "halo", "conversation_id": None, "user_id": uid_b},
        headers=AUTH_A,
    )
    dt_ms = (time.monotonic() - t0) * 1000
    check(
        "C/F. Chat AI spam -> 429 per user (identitas dari TOKEN)",
        r_chat.status_code == 429 and retry_after(r_chat) >= 1,
        f"status={r_chat.status_code} retry_after={r_chat.headers.get('retry-after')}",
    )
    check(
        "F. 429 chat TIDAK memanggil provider AI (respons < 3 detik)",
        dt_ms < 3000,
        f"elapsed={dt_ms:.0f}ms",
    )
    check(
        "L. user_id di body diabaikan (limit tetap mengikuti token A)",
        r_chat.status_code == 429,
        "body user_id=B tidak membuat lewat",
    )
    # D. user B normal saat A dibatasi
    st_b2 = client.get("/api/v1/harvests", headers=AUTH_B).status_code
    check("D. User B request normal tetap 200 saat A dibatasi", st_b2 == 200, f"status={st_b2}")

    # ---------------- G. Image analysis spam -> dibatasi sebelum provider ----------------
    reset_rl()
    scan_statuses = []
    for i in range(7):
        scan_statuses.append(
            client.post(
                "/api/v1/health/scan",
                json={
                    "user_id": uid_a,          # body menipu: identitas tetap token B
                    "image_url": "https://example.com/not-storage.jpg",
                },
                headers=AUTH_B,
            ).status_code
        )
    check(
        "G. Analisis foto: 6x validasi (400), ke-7 -> 429 (sebelum provider)",
        scan_statuses[:6] == [400] * 6 and scan_statuses[6] == 429,
        f"statuses={scan_statuses}",
    )
    user_keys = list(rl.scan_user_limiter._hits.keys())
    check(
        "L. Bucket scan memakai TOKEN B, bukan user_id di body (A)",
        any(uid_b in k for k in user_keys) and not any(uid_a in k for k in user_keys),
        f"keys={[k[:24] for k in user_keys]}",
    )

    # ---------------- H. Payload raksasa -> 413, validasi tak menghitung kuota ----------------
    reset_rl()
    big_b64 = base64.b64encode(os.urandom(9 * 1024 * 1024)).decode()
    r_big = client.post(
        "/api/v1/ai/chat",
        json={"message": "cek ukuran", "image_base64": big_b64, "image_mime": "image/jpeg"},
        headers=AUTH_B,
    )
    key_b_chat = f"ai:{uid_b}"
    bucket_hits = len(chat_mod._get_rpm_limiter()._hits.get(key_b_chat, ()))
    check(
        "H. Payload gambar 9MB -> 413 (batas ukuran handler)",
        r_big.status_code == 413 and "8MB" in (r_big.json().get("detail") or ""),
        f"status={r_big.status_code}",
    )
    check(
        "H. Gagal validasi TIDAK menghabiskan kuota chat (bucket tetap 0)",
        bucket_hits == 0,
        f"bucket_hits={bucket_hits}",
    )

    # ---------------- I. OTP/auth brute force -> komposit IP + email ----------------
    reset_rl()
    otp_statuses = []
    ghost = f"ghost-otp-{SUFFIX}@example.com"
    for _ in range(4):
        otp_statuses.append(
            client.post("/api/v1/auth/forgot-password", json={"email": ghost}).status_code
        )
    r_otp = client.post("/api/v1/auth/forgot-password", json={"email": ghost})
    check(
        "I. OTP brute force: 3x 404 bisnis -> 429 komposit (IP+email)",
        otp_statuses[:3] == [404, 404, 404] and otp_statuses[3] == 429
        and retry_after(r_otp) >= 1,
        f"statuses={otp_statuses}",
    )
    # lapis email: ganti IP bohong tetap tertahan (bucket email)
    spoof = [client.post("/api/v1/auth/forgot-password", json={"email": ghost},
                         headers=h({"X-Forwarded-For": f"203.0.113.{i}"})).status_code
             for i in range(1, 4)]
    check(
        "I. Ganti IP bohong (XFF) tidak melewati limit EMAIL",
        all(s == 429 for s in spoof),
        f"statuses={spoof}",
    )

    # ---------------- Logging aman (§12) ----------------
    reset_rl()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        for _ in range(12):
            client.post("/api/v1/auth/exists", json={"email": f"log-{SUFFIX}@example.com"})
    logtxt = buf.getvalue()
    line = next((l for l in logtxt.splitlines() if l.startswith("[RateLimit] 429")), "")
    check(
        "§12. Event 429 dicatat aman (scope/path/ip teranonimkan, tanpa token)",
        line.startswith("[RateLimit] 429")
        and "scope=" in line and "retry_after=" in line and "ip=" in line
        and "eyJ" not in line and "Bearer" not in line and "apikey" not in line.lower(),
        f"line={line[:110]!r}",
    )

    # ---------------- Throughput/latency (§15) ----------------
    # Request TANPA token -> 401 seketika (tanpa DB/jaringan), jadi yang
    # diukur murni overhead middleware rate limit + handler.
    def median_ms(n: int = 80) -> float:
        samples = []
        for _ in range(n):
            t = time.monotonic()
            client.get("/api/v1/harvests")
            samples.append((time.monotonic() - t) * 1000)
        samples.sort()
        return samples[len(samples) // 2]

    reset_rl()
    on_ms = median_ms()
    st_prev = get_settings().RATE_LIMIT_ENABLED
    try:
        get_settings().RATE_LIMIT_ENABLED = False
        off_ms = median_ms()
    finally:
        get_settings().RATE_LIMIT_ENABLED = st_prev
    reset_rl()
    check(
        "§15. Overhead rate limit < 5ms per request",
        on_ms - off_ms < 5 and on_ms < 60,
        f"dengan_limit={on_ms:.2f}ms tanpa={off_ms:.2f}ms delta={on_ms - off_ms:.2f}ms",
    )
finally:
    # ---------------- Cleanup ----------------
    delete_user(EMAIL_A)
    delete_user(EMAIL_B)
    reset_rl()

failed = [n for n, ok, _ in results if not ok]
print("=" * 70)
print(f"HASIL: {len(results) - len(failed)}/{len(results)} PASS")
for n in failed:
    print("  GAGAL:", n)
print("=" * 70)
sys.exit(1 if failed else 0)
