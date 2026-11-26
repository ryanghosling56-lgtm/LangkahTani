"""Uji RLS TAHAP 18 — Database & RLS Optimization (§15 TEST 1-6).

Kenapa skrip ini ada
--------------------
Tahap 18 menganalisis seluruh policy RLS TANPA mengubahnya; pengujian ini
membuktikan model keamanan bekerja sebagaimana diaudit (dilakukan langsung
ke Supabase REST API dengan token per user — jelas siapa yang sedang "berbicara"):

  TEST 1: User A membaca data User A          -> BERHASIL (1 baris)
  TEST 2: User B membaca data User A          -> DITOLAK (0 baris karena RLS)
  TEST 3: User B update data User A           -> DITOLAK (0 baris terpengaruh)
  TEST 4: User B delete data User A           -> DITOLAK (0 baris terhapus)
  TEST 5: Tanpa authentication (anon)         -> DITOLAK (error/kosong)
  TEST 6: User biasa -> endpoint admin        -> DITOLAK (403/401)

Tabel uji: user_crops (private, policy auth.uid() = user_id — mewakili
seluruh tabel private: profiles, daily_tasks, harvest, ai_messages, dll).
Data uji DIHAPUS (cascade) di akhir; data real tidak disentuh.

Cara jalan (prasyarat: backend :8000 hidup, env Supabase tersedia):
    cd backend
    python -X utf8 scripts/test_rls_security_t18.py
"""
import os
import sys
import uuid

import httpx
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.getenv("API_BASE", "http://localhost:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

from supabase import create_client

PASS = "TestRls123!"
EMAIL_A = f"rls-a-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
EMAIL_B = f"rls-b-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
REST = f"{SUPABASE_URL}/rest/v1"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def rest(method: str, path: str, token: str | None = None, **kw) -> httpx.Response:
    """Call Supabase REST langsung — token = identitas yang dites (None = anon)."""
    headers = {
        "apikey": ANON_KEY,
        "Content-Type": "application/json",
        # POST default 'return=minimal' (body kosong) -> minta representation
        # agar jumlah baris terpengaruh bisa dihitung dari response.
        "Prefer": "return=representation",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.request(method, f"{REST}/{path}", headers=headers, timeout=30, **kw)


admin = create_client(SUPABASE_URL, SERVICE_KEY)
user_a = user_b = None
crop_a: str | None = None
try:
    # ============================================================
    # [0] Setup: user A + user B + 1 crop milik A
    # ============================================================
    print("\n[0] Setup user A, user B, crop milik A")
    anon = create_client(SUPABASE_URL, ANON_KEY)

    su = anon.auth.sign_up({"email": EMAIL_A, "password": PASS})
    user_a = su.user.id
    admin.auth.admin.update_user_by_id(user_a, {"email_confirm": True})
    sa = anon.auth.sign_in_with_password({"email": EMAIL_A, "password": PASS})
    token_a = sa.session.access_token

    su2 = anon.auth.sign_up({"email": EMAIL_B, "password": PASS})
    user_b = su2.user.id
    admin.auth.admin.update_user_by_id(user_b, {"email_confirm": True})
    sb = anon.auth.sign_in_with_password({"email": EMAIL_B, "password": PASS})
    token_b = sb.session.access_token

    plant = admin.table("master_plants").select("id").limit(1).execute().data[0]
    r = rest(
        "POST",
        "user_crops",
        token=token_a,
        json={
            "user_id": user_a,
            "plant_id": plant["id"],
            "media_tanam": "pot",
            "luas_lahan": 1,
            "budget": 100,
            "status": "growing",
        },
    )
    check("setup: crop A dibuat via token A (RLS insert own)", r.status_code < 300, str(r.status_code))
    crop_a = (r.json() or [{}])[0].get("id")
    check("crop_id tersedia", bool(crop_a), str(crop_a)[:8])

    # ============================================================
    # TEST 1: A baca data A -> BERHASIL
    # ============================================================
    print("\n[TEST 1] User A membaca data User A -> harus BERHASIL")
    r1 = rest("GET", f"user_crops?select=id&id=eq.{crop_a}", token=token_a)
    check("A membaca crop A -> 200", r1.status_code == 200, str(r1.status_code))
    check("A dapat 1 baris", len(r1.json() or []) == 1, f"{len(r1.json() or [])} baris")

    # ============================================================
    # TEST 2: B baca data A -> DITOLAK (0 baris)
    # ============================================================
    print("\n[TEST 2] User B membaca data User A -> harus DITOLAK")
    r2 = rest("GET", f"user_crops?select=id&id=eq.{crop_a}", token=token_b)
    check("B query crop A -> 200 (RLS menyaring, bukan error)", r2.status_code == 200, str(r2.status_code))
    check("B dapat 0 baris", len(r2.json() or []) == 0, f"{len(r2.json() or [])} baris")
    r2b = rest("GET", "user_crops?select=id", token=token_b)
    ids_b = [row["id"] for row in (r2b.json() or [])]
    check("daftar B TIDAK berisi crop A", crop_a not in ids_b, f"{len(ids_b)} baris milik B")

    # ============================================================
    # TEST 3: B update data A -> DITOLAK (0 baris terpengaruh)
    # ============================================================
    print("\n[TEST 3] User B update data User A -> harus DITOLAK")
    r3 = rest(
        "PATCH",
        f"user_crops?select=id&id=eq.{crop_a}",
        token=token_b,
        json={"location_name": "HACKED-OLEH-B"},
    )
    rows_affected = len(r3.json() or []) if r3.status_code in (200, 204) else -1
    check("B update crop A -> 0 baris terpengaruh", rows_affected == 0, f"rows={rows_affected}")
    r3b = rest("GET", f"user_crops?select=location_name&id=eq.{crop_a}", token=token_a)
    val = (r3b.json() or [{}])[0].get("location_name")
    check("data A tidak berubah", val != "HACKED-OLEH-B", f"location_name={val}")

    # ============================================================
    # TEST 4: B delete data A -> DITOLAK (0 baris terhapus)
    # ============================================================
    print("\n[TEST 4] User B delete data User A -> harus DITOLAK")
    r4 = rest("DELETE", f"user_crops?select=id&id=eq.{crop_a}", token=token_b)
    rows_del = len(r4.json() or []) if r4.status_code in (200, 204) else -1
    check("B delete crop A -> 0 baris terhapus", rows_del == 0, f"rows={rows_del}")
    r4b = rest("GET", f"user_crops?select=id&id=eq.{crop_a}", token=token_a)
    check("crop A masih ada untuk A", len(r4b.json() or []) == 1, str(r4b.status_code))

    # ============================================================
    # TEST 5: anon tanpa token -> DITOLAK
    # ============================================================
    print("\n[TEST 5] Tanpa authentication (anon) -> harus DITOLAK")
    r5 = rest("GET", f"user_crops?select=id&id=eq.{crop_a}")  # tanpa token
    leaked = [row for row in (r5.json() or []) if row.get("id") == crop_a] if r5.status_code == 200 else []
    check(
        "anon tidak melihat data private",
        r5.status_code >= 400 or len(leaked) == 0,
        f"status={r5.status_code} leaked={len(leaked)}",
    )

    # ============================================================
    # TEST 6: user biasa -> endpoint admin -> DITOLAK
    # ============================================================
    print("\n[TEST 6] User biasa mencoba endpoint admin -> harus DITOLAK")
    r6 = httpx.get(
        f"{BASE}/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {token_a}"},
        timeout=30,
    )
    check("user biasa GET /admin/stats -> 403", r6.status_code == 403, str(r6.status_code))
    r6b = httpx.get(f"{BASE}/api/v1/admin/stats", timeout=30)
    check("tanpa token -> 401", r6b.status_code == 401, str(r6b.status_code))
    r6c = httpx.get(
        f"{BASE}/api/v1/admin/ai/overview",
        headers={"Authorization": f"Bearer {token_b}"},
        timeout=30,
    )
    check("user biasa GET /admin/ai/overview -> 403", r6c.status_code == 403, str(r6c.status_code))

except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
    check("skrip berjalan tanpa exception", False, repr(e)[:200])
finally:
    # ============================================================
    # [Cleanup] hapus user A & B -> crop ikut CASCADE
    # ============================================================
    print("\n[Cleanup]")
    for uid, label in ((user_a, "user A"), (user_b, "user B")):
        if uid:
            try:
                admin.auth.admin.delete_user(uid)
                print(f"  {label} dihapus (cascade crop)")
            except Exception as e:  # noqa: BLE001
                print(f"  cleanup {label} gagal: {e}")

# ============================================================
# Ringkasan
# ============================================================
passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print(f"\n===== HASIL: {passed}/{total} PASS =====")
sys.exit(0 if passed == total else 1)
