"""
T24 §23 — SECURITY/OBSERVABILITY TEST: Logging & Monitoring
============================================================
Skenario A–M sesuai spesifikasi Tahap 24:

  A  Normal API request            -> log INFO (request_end status 200)
  B  Validation error              -> kategori VALIDATION_ERROR
  C  Unauthorized / Forbidden      -> AUTH_ERROR / AUTHORIZATION_ERROR +
                                      event auth_failure (tanpa isi token)
  D  Database failure              -> DATABASE_ERROR, response tanpa
                                      stack trace / SQL / path file
  E  AI provider timeout           -> AI_TIMEOUT
  F  AI provider 429               -> AI_RATE_LIMIT
  G  AI fallback                   -> tercatat (primary != provider akhir)
  H  Upload invalid                -> UPLOAD_ERROR (upload_rejected)
  I  Rate limit                    -> 429 tercatat + metrik naik + anti-spam
  J  SSE selesai                   -> stream_end status=completed
  K  SSE disconnect (dibatalkan)   -> stream_end status=cancelled + partial
  L  Slow request                  -> WARNING + flag slow
  M  API key/token/password        -> TIDAK muncul di log mana pun

Teknis: memakai TestClient (proses lokal, middleware penuh) + handler
penangkap log in-memory. Skenario E–G/J/K memakai AI Gateway PALSU yang
di-inject (zero panggilan provider berbayar). Cleanup user uji di akhir.
"""
import asyncio
import base64
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.services import observability as obs  # noqa: E402
from app.services import rate_limit as rl  # noqa: E402
from app.routers import chat as chat_mod  # noqa: E402
from app.routers import harvest as harvest_mod  # noqa: E402

BASE = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_KEY")
ANON_KEY = os.environ.get("SUPABASE_KEY")

SUFFIX = uuid.uuid4().hex[:8]
EMAIL_USER = f"t24-user-{SUFFIX}@example.com"
EMAIL_ADMIN = f"t24-admin-{SUFFIX}@example.com"
PW = "T24Pass#secure1"

client = TestClient(app, raise_server_exceptions=False)
results: list[tuple[str, bool, str]] = []
_json = obs.JsonFormatter()


def check(name: str, cond: bool, note: str = "") -> None:
    results.append((name, bool(cond), note))
    print(("PASS" if cond else "FAIL"), "-", name, ("| " + note if note else ""))


class CaptureHandler(logging.Handler):
    """Penangkap record log di-memory (level DEBUG) untuk asersi skenario."""

    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []
        self.all_records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)
        self.all_records.append(record)

    def clear(self) -> None:
        """Bersihkan jendela asersi (all_records tetap — untuk skenario M)."""
        self.records.clear()

    # ---- helper asersi ----
    def events(self, event: str) -> list[logging.LogRecord]:
        return [r for r in self.records if getattr(r, "event", None) == event]

    def fields(self, rec: logging.LogRecord) -> dict:
        return dict(getattr(rec, "fields", {}) or {})

    def lines(self) -> list[str]:
        return [_json.format(r) for r in self.records]


cap = CaptureHandler()
# Pasang di logger INDUK (langkahtani) — bukan langkahtani.app — supaya SEMUA
# logger anak (auth, ai, stream, upload, app) ikut ter-capture.
_root_logger = logging.getLogger("langkahtani")
_root_logger.addHandler(cap)
_root_logger.setLevel(logging.DEBUG)


# ---------------- GoTrue helpers ----------------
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
    for path in (f"/rest/v1/user_profiles?user_id=eq.{uid}",):
        try:
            urllib.request.urlopen(
                urllib.request.Request(
                    BASE + path, method="DELETE",
                    headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
                ), timeout=15,
            )
        except Exception:
            pass
    gt("DELETE", f"/auth/v1/admin/users/{uid}")


def create_user(email: str, role: str | None = None) -> str:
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
        raise SystemExit(f"Gagal membuat user uji {email}: {st} {created}")
    if role:
        # Trigger 009 membuat user_profiles otomatis saat user dibuat -> tinggal
        # update role-nya (pola yang sama dengan test_admin_ai_credentials).
        try:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{BASE}/rest/v1/user_profiles?user_id=eq.{uid}",
                    method="PATCH",
                    headers={
                        "apikey": SERVICE_KEY,
                        "Authorization": f"Bearer {SERVICE_KEY}",
                        "Content-Type": "application/json",
                        "Prefer": "return=minimal",
                    },
                    data=json.dumps({"role": role}).encode(),
                ), timeout=20,
            )
        except Exception as e:  # noqa: BLE001
            print(f"  (profil role tidak terpasang: {type(e).__name__})")
    return uid


def token_for(email: str) -> str:
    st, data = login(email, PW)
    if st != 200:
        raise SystemExit(f"Gagal login {email}: {st} {data}")
    return data["access_token"]


def reset_rl() -> None:
    for name, obj in list(vars(rl).items()):
        if name.endswith("limiter") and hasattr(obj, "clear") and not isinstance(obj, type):
            obj.clear()
    chat_mod._rpm_limiter = None
    chat_mod._rpm_limit_value = None


class FakePlan:
    def __init__(self, provider="openrouter"):
        self.provider = provider
        self.reason = "smart-router"
        self.fallback_chain = []


class FakeStream:
    def __init__(self, chunks, used="gemini", tripped=(), slow=False):
        self._chunks = list(chunks)
        self.used_provider = used
        self.tripped = set(tripped)
        self._slow = slow

    def last_usage(self):
        return {"input": 10, "output": 20, "finish_reason": "stop"}

    def __aiter__(self):
        async def _gen():
            for c in self._chunks:
                await asyncio.sleep(0.15 if self._slow else 0.01)
                yield c
        return _gen()


class FakeGateway:
    def __init__(self, stream):
        self._stream = stream

    def plan(self, **kwargs):
        return FakePlan()

    def stream(self, plan, messages, image_bytes=None, mime_type=None):
        return self._stream

    def model_for(self, provider):
        return "fake-model"


print("=" * 70)
print("T24 — Logging & Monitoring (observability test)")
print("=" * 70)

for em in (EMAIL_USER, EMAIL_ADMIN):
    delete_user(em)
uid_user = create_user(EMAIL_USER)
uid_admin = create_user(EMAIL_ADMIN, role="admin")
tok_user = token_for(EMAIL_USER)
tok_admin = token_for(EMAIL_ADMIN)
U = {"Authorization": f"Bearer {tok_user}"}
A = {"Authorization": f"Bearer {tok_admin}"}
check("setup user biasa + admin OK", bool(tok_user and tok_admin), f"user={uid_user[:8]}")

class CancelStream:
    """Stream yang DIBATALKAN setelah satu chunk — meniru koneksi yang
    diputus / user menutup halaman (asyncio.CancelledError naik dari
    pemanggilan provider)."""

    used_provider = "gemini"
    tripped = set()

    def last_usage(self):
        return {"input": 5, "output": 0, "finish_reason": None}

    def __aiter__(self):
        async def _gen():
            yield "potong "
            raise asyncio.CancelledError()
        return _gen()


real_get_gateway = chat_mod.get_gateway
real_get_harvests = harvest_mod.harvest_service.get_harvests

try:
    # ---------------- A. Normal request -> INFO ----------------
    cap.clear()
    st = client.get("/api/v1/harvests", headers=U).status_code
    recs = cap.events("request_end")
    f = cap.fields(recs[-1]) if recs else {}
    check(
        "A. Normal request -> log INFO request_end + request_id + user_id",
        st == 200 and bool(recs)
        and recs[-1].levelno == logging.INFO
        and f.get("status") == 200
        and f.get("request_id", "-") != "-"
        and f.get("user_id") == uid_user
        and isinstance(f.get("duration_ms"), int),
        f"status={st} fields={ {k: f.get(k) for k in ('status','duration_ms','user_id')} }",
    )

    # ---------------- B. Validation error ----------------
    cap.clear()
    st = client.post("/api/v1/auth/exists", json={"bodong": 1}).status_code
    rec = next((r for r in cap.events("request_end") if cap.fields(r).get("status") == st), None)
    f = cap.fields(rec) if rec else {}
    check(
        "B. Validation error -> VALIDATION_ERROR",
        st == 422 and rec is not None and f.get("category") == "VALIDATION_ERROR",
        f"status={st} category={f.get('category')}",
    )

    # ---------------- C. Unauthorized / Forbidden / auth_failure ----------------
    cap.clear()
    st_unauth = client.get("/api/v1/harvests").status_code
    st_badtok = client.get("/api/v1/harvests", headers={"Authorization": "Bearer bukan-token"}).status_code
    st_forbid = client.get("/api/v1/admin/stats", headers=U).status_code
    f_unauth = next((cap.fields(r) for r in cap.events("request_end")
                     if cap.fields(r).get("status") == 401), {})
    f_forbid = next((cap.fields(r) for r in cap.events("request_end")
                     if cap.fields(r).get("status") == 403), {})
    auth_fail = cap.events("auth_failure")
    check(
        "C. 401 -> AUTH_ERROR & 403 -> AUTHORIZATION_ERROR",
        st_unauth == 401 and f_unauth.get("category") == "AUTH_ERROR"
        and st_forbid == 403 and f_forbid.get("category") == "AUTHORIZATION_ERROR",
        f"401={f_unauth.get('category')} 403={f_forbid.get('category')}",
    )
    check(
        "C. token ditolak -> event auth_failure (tanpa isi token)",
        st_badtok == 401 and len(auth_fail) >= 1
        and "buken-token" not in " ".join(cap.lines()),
        f"events={len(auth_fail)}",
    )

    # ---------------- D. Database failure ----------------
    cap.clear()

    def _boom(*args, **kwargs):
        raise RuntimeError("connection to postgres host 10.0.0.5 refused (supabase)")

    harvest_mod.harvest_service.get_harvests = _boom
    try:
        resp = client.get("/api/v1/harvests", headers=U)
        body = resp.text
        st_db = resp.status_code
    finally:
        harvest_mod.harvest_service.get_harvests = real_get_harvests
    rec = next((r for r in cap.events("unhandled_error")
                if cap.fields(r).get("category") == "DATABASE_ERROR"), None)
    f = cap.fields(rec) if rec else {}
    check(
        "D. DB gagal -> DATABASE_ERROR (tercatat) + request_id",
        st_db == 500 and rec is not None and f.get("request_id", "-") != "-",
        f"status={st_db} type={f.get('error_type')}",
    )
    check(
        "D. response TANPA stack trace / SQL / path file / secret",
        "Traceback" not in body and "postgres" not in body.lower()
        and "10.0.0.5" not in body and "File \"" not in body
        and "Terjadi kesalahan server" in body,
        f"body={body[:80]!r}",
    )

    # ---------------- E/F. Kategori error AI ----------------
    check(
        "E. timeout provider -> AI_TIMEOUT",
        obs.category_for_ai_error("timeout") == "AI_TIMEOUT",
        obs.category_for_ai_error("timeout"),
    )
    check(
        "F. 429 provider -> AI_RATE_LIMIT",
        obs.category_for_ai_error("rate_limit") == "AI_RATE_LIMIT"
        and obs.category_for_ai_error("quota") == "AI_RATE_LIMIT",
        obs.category_for_ai_error("rate_limit"),
    )

    # ---------------- G + J: AI fallback & SSE selesai (gateway palsu) ----------------
    reset_rl()
    cap.clear()
    chat_mod.get_gateway = lambda: FakeGateway(
        FakeStream(["Halo ", "dari fake."], used="gemini")
    )
    try:
        r = client.post(
            "/api/v1/ai/chat",
            json={"message": "halo T24", "conversation_id": None},
            headers=U,
        )
        sse = r.text
    finally:
        chat_mod.get_gateway = real_get_gateway
    ai_recs = cap.events("ai_request")
    ai = cap.fields(ai_recs[-1]) if ai_recs else {}
    stream_ends = cap.events("stream_end")
    se = cap.fields(stream_ends[-1]) if stream_ends else {}
    check(
        "G. AI fallback tercatat (primary != provider akhir) + token/durasi",
        r.status_code == 200 and bool(ai_recs)
        and ai.get("primary_provider") == "openrouter"
        and ai.get("provider") == "gemini"
        and ai.get("fallback") is True
        and ai.get("status") == "success"
        and ai.get("input_tokens") == 10 and ai.get("output_tokens") == 20
        and ai.get("request_id", "-") != "-",
        f"ai={ {k: ai.get(k) for k in ('primary_provider','provider','fallback','status')} }",
    )
    check(
        "J. SSE selesai -> stream_end status=completed + durasi",
        "data:" in sse and bool(stream_ends)
        and se.get("status") == "completed"
        and isinstance(se.get("duration_ms"), int),
        f"status={se.get('status')} duration={se.get('duration_ms')}",
    )
    check(
        "J. start + end stream tercatat (tanpa log per token)",
        len(cap.events("stream_start")) == 1
        and len(cap.events("stream_end")) == 1
        and len(sse.splitlines()) < 40,
        f"start={len(cap.events('stream_start'))} end={len(cap.events('stream_end'))}",
    )

    # ---------------- K. SSE dibatalkan (disconnect) -> cancelled ----------------
    # CATATAN: TestClient (transport in-memory) tidak mereplikasi putusnya
    # socket sungguhan, jadi pembatalan disimulasikan dengan CancelledError
    # yang naik dari pemanggilan provider — persis kondisi yang dilihat
    # handler ketika user menutup halaman / koneksi terputus di produksi.
    reset_rl()
    cap.clear()
    chat_mod.get_gateway = lambda: FakeGateway(CancelStream())
    try:
        resp_k = client.post(
            "/api/v1/ai/chat",
            json={"message": "panjang T24", "conversation_id": None},
            headers=U,
        )
        st_k_http = resp_k.status_code
    finally:
        chat_mod.get_gateway = real_get_gateway
    se2 = [cap.fields(r) for r in cap.events("stream_end")]
    st_k = se2[-1].get("status") if se2 else None
    check(
        "K. SSE dibatalkan -> stream_end status=cancelled (bukan completed)",
        st_k == "cancelled" and bool(se2) and se2[-1].get("partial") is True,
        f"http={st_k_http} status={st_k} partial={se2[-1].get('partial') if se2 else None}",
    )

    # ---------------- H. Upload invalid ----------------
    cap.clear()
    st = client.post(
        "/api/v1/ai/chat",
        json={"message": "cek", "image_base64": base64.b64encode(b"AAAA").decode(),
              "image_mime": "image/jpeg"},
        headers=U,
    ).status_code
    up = cap.events("upload_rejected")
    f = cap.fields(up[-1]) if up else {}
    check(
        "H. Upload/gambar invalid -> UPLOAD_ERROR (upload_rejected)",
        st == 400 and bool(up) and f.get("category") == "UPLOAD_ERROR"
        and f.get("reason") in ("invalid_base64", "file_too_small", "signature_mismatch"),
        f"status={st} reason={f.get('reason')}",
    )

    # ---------------- I. Rate limit 429 + anti-spam + metrik ----------------
    reset_rl()
    import contextlib, io as _io

    buf = _io.StringIO()
    before_rl = obs.metrics.snapshot()["counters"].get("security.rate_limited", 0)
    with contextlib.redirect_stdout(buf):
        for i in range(16):
            client.post("/api/v1/auth/exists", json={"email": f"rl-{i}-{SUFFIX}@example.com"})
    rl_lines = [l for l in buf.getvalue().splitlines() if l.startswith("[RateLimit] 429")]
    after_rl = obs.metrics.snapshot()["counters"].get("security.rate_limited", 0)
    check(
        "I. Rate limit -> 429 tercatat (endpoint, status, kategori, timestamp)",
        len(rl_lines) >= 1
        and "status=429" in rl_lines[0] and "category=" in rl_lines[0]
        and "ts=" in rl_lines[0] and "path=" in rl_lines[0],
        f"lines={len(rl_lines)} sample={rl_lines[0][:90] if rl_lines else ''!r}",
    )
    check(
        "I. Anti-spam: metrik menghitung semua hit, log hanya ~1 baris",
        (after_rl - before_rl) >= 5 and len(rl_lines) <= 2,
        f"metrics_delta={after_rl - before_rl} log_lines={len(rl_lines)}",
    )

    # ---------------- L. Slow request -> WARNING ----------------
    reset_rl()
    cap.clear()
    settings = get_settings()
    old_slow = settings.LOG_SLOW_MS
    settings.LOG_SLOW_MS = 20

    def _slow(*args, **kwargs):
        time.sleep(0.12)
        return [], 0

    harvest_mod.harvest_service.get_harvests = _slow
    try:
        st = client.get("/api/v1/harvests", headers=U).status_code
    finally:
        harvest_mod.harvest_service.get_harvests = real_get_harvests
        settings.LOG_SLOW_MS = old_slow
    slow_recs = [r for r in cap.events("request_end") if cap.fields(r).get("slow")]
    f = cap.fields(slow_recs[-1]) if slow_recs else {}
    check(
        "L. Slow request -> WARNING + flag slow + durasi + threshold",
        st == 200 and bool(slow_recs)
        and slow_recs[-1].levelno >= logging.WARNING
        and f.get("slow") in (True, "critical")
        and f.get("duration_ms", 0) >= 20,
        f"level={slow_recs[-1].levelname if slow_recs else '-'} durasi={f.get('duration_ms')}",
    )

    # ---------------- §16 Health check ----------------
    resp = client.get("/health")
    body = resp.json() if resp.status_code == 200 else {}
    check(
        "§16. /health 200 tanpa secret & tanpa memanggil provider",
        resp.status_code == 200 and set(body.keys()) <= {"status", "version"}
        and body.get("status") == "healthy"
        and not any(k in json.dumps(body).lower() for k in ("key", "token", "secret")),
        f"body={body}",
    )

    # ---------------- §19 Metrics endpoint (data nyata) ----------------
    st_m = client.get("/api/v1/admin/metrics", headers=A).status_code
    snap = (client.get("/api/v1/admin/metrics", headers=A).json() or {}).get("metrics", {})
    c = snap.get("counters", {})
    check(
        "§19. /admin/metrics: data nyata (api/ai/upload/rate-limit terisi)",
        st_m == 200 and c.get("api.requests", 0) > 0
        and c.get("ai.requests", 0) >= 1
        and c.get("storage.rejected", 0) >= 1
        and c.get("security.rate_limited", 0) >= 1
        and "latency_ms" in snap,
        f"api={c.get('api.requests')} ai={c.get('ai.requests')} "
        f"rejected={c.get('storage.rejected')} rl={c.get('security.rate_limited')}",
    )
    st_m2 = client.get("/api/v1/admin/metrics", headers=U).status_code
    check("§19. /admin/metrics butuh role admin (403 untuk user biasa)", st_m2 == 403,
          f"status={st_m2}")

    # ---------------- M. Tidak ada secret di SEMUA log ----------------
    joined = chr(10).join(_json.format(r) for r in cap.all_records)
    leaks = [pat for pat in (tok_user, tok_admin, "service_role", "eyJhbGciOi",
                             "Bearer " + tok_user[:20], "password=", "apikey=")
             if pat and pat in joined]
    check(
        "M. API key/token/password TIDAK muncul di log (semua skenario)",
        not leaks,
        f"leaks={leaks}",
    )
    # Redaksi unit: pola JWT/Bearer/base64 panjang disensor
    sample = "Bearer " + tok_user + " blob=" + ("A" * 300)
    red = obs.redact(sample)
    check(
        "M. Redaction filter menyensor JWT/Bearer/blob",
        tok_user not in red and "A" * 100 not in red and "[REDACTED" in red,
        f"redacted={red[:70]!r}",
    )

finally:
    chat_mod.get_gateway = real_get_gateway
    harvest_mod.harvest_service.get_harvests = real_get_harvests
    delete_user(EMAIL_USER)
    delete_user(EMAIL_ADMIN)
    reset_rl()

failed = [n for n, ok, _ in results if not ok]
print("=" * 70)
print(f"HASIL: {len(results) - len(failed)}/{len(results)} PASS")
for n in failed:
    print("  GAGAL:", n)
print("=" * 70)
sys.exit(1 if failed else 0)
