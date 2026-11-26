"""
Uji End-to-End alur Lupa Password setelah fix verifikasi OTP.
- User uji dibuat SEMENTARA di GoTrue lalu DIHAPUS di akhir (tanpa residu).
- OTP di-seed langsung ke in-memory store (TIDAK mengirim email sungguhan).
- reset-password menggunakan TestClient (HTTP layer nyata, proses lokal).
"""
import os
import sys
import json
import urllib.request
import urllib.error

# Bisa dijalankan langsung: python scripts/test_forgot_password_e2e.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from fastapi.testclient import TestClient
from app.main import app
from app.services.email import store_otp
from app.services import rate_limit as rl

BASE = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ["SUPABASE_KEY"]
ANON_KEY = os.environ["SUPABASE_KEY"]

TEST_EMAIL = "lt-e2e-audit@example.com"
INITIAL_PW = "InitialPass#1"
NEW_PW = "NewSecure#42"

results: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, note: str = "") -> None:
    results.append((name, cond, note))
    print(("PASS" if cond else "FAIL"), "-", name, ("| " + note if note else ""))


def gt(method: str, path: str, payload=None):
    headers = {
        "apikey": SERVICE_KEY,
        "Authorization": f"Bearer {SERVICE_KEY}",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        BASE + path,
        method=method,
        headers=headers,
        data=json.dumps(payload).encode() if payload is not None else None,
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            body = json.loads(body)
        except Exception:
            pass
        return e.code, body


def rest_delete_profile(email: str) -> None:
    req = urllib.request.Request(
        f"{BASE}/rest/v1/user_profiles?email=eq.{email}",
        method="DELETE",
        headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
    )
    try:
        urllib.request.urlopen(req, timeout=15)
    except Exception:
        pass


def login(email: str, pw: str):
    req = urllib.request.Request(
        BASE + "/auth/v1/token?grant_type=password",
        data=json.dumps({"email": email, "password": pw}).encode(),
        headers={"apikey": ANON_KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:120]


def find_test_user():
    st, data = gt("GET", "/auth/v1/admin/users?per_page=100")
    for u in (data.get("users") or []):
        if (u.get("email") or "").lower() == TEST_EMAIL:
            return u["id"]
    return None


# ============ 0. Bersihkan sisa uji sebelumnya (kalau ada) ============
old_id = find_test_user()
if old_id:
    rest_delete_profile(TEST_EMAIL)
    gt("DELETE", f"/auth/v1/admin/users/{old_id}")

# ============ 1. Buat user uji di GoTrue ============
st, created = gt(
    "POST",
    "/auth/v1/admin/users",
    {"email": TEST_EMAIL, "password": INITIAL_PW, "email_confirm": True},
)
check("Buat user uji di GoTrue", st in (200, 201), f"status={st}")
uid = (created.get("id") if isinstance(created, dict) else None) or find_test_user()
assert uid, "User uji gagal dibuat - hentikan (perlu cleanup manual)"

# Quirk GoTrue: identity email kadang kosong utk user buatan Admin API
if isinstance(created, dict) and not (created.get("identities") or []):
    gt("PUT", f"/auth/v1/admin/users/{uid}", {"password": INITIAL_PW})

st, _ = login(TEST_EMAIL, INITIAL_PW)
check("Login dengan password awal", st == 200, f"status={st}")

client = TestClient(app)


def reset_rl() -> None:
    """Kosongkan rate limiter antar-skenario (white-box: skrip uji memang
    endpoint berulang-ulang dari IP yang sama, melebihi batas produksi).
    CompositeRateLimiter & SlidingWindowLimiter sama-sama punya .clear()."""
    for lim in (
        rl.forgot_limiter,
        rl.otp_verify_limiter,
        rl.otp_resend_limiter,
        rl.otp_create_limiter,
        rl.admin_verify_limiter,
        rl.exists_limiter,
    ):
        lim.clear()

# ============ 2. forgot-password: email tak terdaftar -> 404 BISNIS (bukan 'endpoint tidak ditemukan') ============
r = client.post("/api/v1/auth/forgot-password", json={"email": "ghost-nowhere@example.com"})
check(
    "forgot-password email tak terdaftar -> 404 + detail bisnis utuh",
    r.status_code == 404 and r.json().get("detail") == "Email tidak terdaftar di LangkahTani",
    f"status={r.status_code} detail={r.json().get('detail', '')[:60]}",
)

# ============ 3. verify-otp: salah / benar (pre-check repeatable) ============
reset_rl()
store_otp(TEST_EMAIL, "246813")
r = client.post("/api/v1/auth/verify-otp", json={"email": TEST_EMAIL, "code": "000000"})
check("verify-otp kode salah -> 400", r.status_code == 400, f"status={r.status_code}")
r = client.post("/api/v1/auth/verify-otp", json={"email": TEST_EMAIL, "code": "246813"})
check("verify-otp kode benar -> 200 (pre-check)", r.status_code == 200, f"status={r.status_code}")
r = client.post("/api/v1/auth/verify-otp", json={"email": TEST_EMAIL, "code": "246813"})
check("pre-check repeatable (belum dikonsumsi)", r.status_code == 200, f"status={r.status_code}")

# ============ 4. Brute-force guard OTP: 5x salah -> hangus ============
reset_rl()
store_otp(TEST_EMAIL, "111222")
for _ in range(5):
    client.post("/api/v1/auth/verify-otp", json={"email": TEST_EMAIL, "code": "999999"})
r = client.post("/api/v1/auth/verify-otp", json={"email": TEST_EMAIL, "code": "111222"})
check("5x salah -> kode benar pun ditolak (hangus)", r.status_code == 400, f"status={r.status_code}")

# ============ 5. reset-password dengan kode SALAH -> 400, password TIDAK berubah ============
reset_rl()
store_otp(TEST_EMAIL, "333444")
r = client.post(
    "/api/v1/auth/reset-password",
    json={"email": TEST_EMAIL, "code": "000000", "new_password": NEW_PW},
)
check("reset-password kode salah -> 400", r.status_code == 400, f"status={r.status_code}")
st, _ = login(TEST_EMAIL, INITIAL_PW)
check("Password lama masih berlaku (tidak bisa reset tanpa OTP)", st == 200, f"status={st}")

# ============ 6. reset-password HAPPY PATH dengan kode BENAR ============
reset_rl()
r = client.post(
    "/api/v1/auth/reset-password",
    json={"email": TEST_EMAIL, "code": "333444", "new_password": NEW_PW},
)
check("reset-password kode benar -> 200", r.status_code == 200, f"msg={r.json().get('message', '')[:50]}")

st, _ = login(TEST_EMAIL, NEW_PW)
check("Login dengan password BARU", st == 200, f"status={st}")
st, _ = login(TEST_EMAIL, INITIAL_PW)
check("Password LAMA mati setelah reset", st == 400, f"status={st}")

# ============ 7. OTP sekali pakai: kode sama tak bisa dipakai reset lagi ============
reset_rl()
r = client.post(
    "/api/v1/auth/reset-password",
    json={"email": TEST_EMAIL, "code": "333444", "new_password": "Another#99"},
)
check("Kode OTP sama tak bisa dipakai ulang (single-use)", r.status_code == 400, f"status={r.status_code}")

# ============ 8. Cleanup: hapus user uji ============
rest_delete_profile(TEST_EMAIL)
st, _ = gt("DELETE", f"/auth/v1/admin/users/{uid}")
check("Cleanup user uji dari GoTrue", st in (200, 204), f"status={st}")

# ============ Ringkasan ============
failed = [n for n, ok, _ in results if not ok]
print()
print(f"TOTAL: {len(results)} | PASS: {len(results) - len(failed)} | FAIL: {len(failed)} | (rate limiter aktif: reset antar-skenario)")
if failed:
    print("GAGAL:", failed)
    raise SystemExit(1)
print("SEMUA TES LOLOS")
