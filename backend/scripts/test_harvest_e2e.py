"""
Uji E2E alur PANEN LangkahTani (CASE 1-9) dengan user uji terpisah.

Alur diuji persis seperti frontend:
  1. Sign-up user uji (email/password) -> token
  2. POST /api/v1/harvests  (panen tanaman uji)
  3. Validasi: record tersimpan, status tanaman -> harvested
  4. GET /api/v1/harvests (riwayat tampil)
  5. Tanam Lagi: insert crop sama -> old tetap harvested, unique index lolos
  6. CASE 8: user lain TIDAK bisa melihat harvest user uji
  7. GET /api/v1/achievements/me -> achievement terbuka dari data REAL

Data uji DIHAPUS bersih di akhir (hapus auth user = cascade semua).
Tanaman master yang dipakai: AMBIL dari master_plants existing (tidak
dibuat/diubah). user_crops uji dibuat via service-role (identik dengan
pola insert frontend), lalu dihapus.

Pakai:  python backend/scripts/test_harvest_e2e.py
"""
import os
import sys
import re
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
from dotenv import load_dotenv
from supabase import create_client

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "backend" / ".env")

SUPABASE_URL = os.environ["SUPABASE_URL"]
ANON_KEY = os.environ["SUPABASE_KEY"]
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ANON_KEY
BACKEND = os.environ.get("BACKEND_URL", "http://localhost:8000")

PASS = "UjiPanen!2026x"
EMAIL = f"harvest-test-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


admin = create_client(SUPABASE_URL, SERVICE_KEY)

# ============================================================
# 0. Data uji: tanaman existing (jangan ubah master data)
# ============================================================
plants = (
    admin.table("master_plants")
    .select("id, name, growth_duration_days")
    .eq("is_active", True)
    .limit(2)
    .execute()
    .data
)
if len(plants) < 2:
    print("Butuh 2 master_plants aktif — uji dibatalkan")
    sys.exit(1)
# 2 tanaman BERBEDA (unique index: 1 user hanya 1 tanaman aktif per jenis)
plant = plants[0]
plant2 = plants[1]
print(f"Tanaman uji (existing, tak diubah): {plant['name']} + {plant2['name']}")

user_id = None
other_user_id = None
try:
    # ============================================================
    # 1. Sign-up user uji via anon client (alur persis frontend)
    # ============================================================
    print("\n[1] Setup user uji")
    anon = create_client(SUPABASE_URL, ANON_KEY)
    signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
    assert signup.user and signup.user.id, "signup gagal"
    user_id = signup.user.id
    # Project mewajibkan konfirmasi email -> konfirmasi via admin untuk uji
    admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
    # Login untuk access token session
    sess = anon.auth.sign_in_with_password({"email": EMAIL, "password": PASS})
    token = sess.session.access_token
    check("signup + login user uji", True, EMAIL)

    # Profil dibuat oleh trigger handle_new_user_profile (migrasi 009)
    prof = admin.table("user_profiles").select("user_id").eq("user_id", user_id).execute()
    check("profil user uji dibuat trigger", bool(prof.data))

    # user_crops uji: 1 aktif (CASE 1: belum panen) + 1 untuk dipanen
    now = "2026-01-01T08:00:00Z"
    crop_active = (
        admin.table("user_crops")
        .insert(
            {
                "user_id": user_id,
                "plant_id": plant["id"],
                "media_tanam": "pot_polybag",
                "luas_lahan": 1,
                "budget": 100,
                "status": "growing",
                "planted_at": now,
            }
        )
        .execute()
        .data[0]
    )
    crop_harvest = (
        admin.table("user_crops")
        .insert(
            {
                "user_id": user_id,
                "plant_id": plant2["id"],
                "media_tanam": "tanah_direct",
                "luas_lahan": 2,
                "budget": 150,
                "status": "growing",
                "planted_at": now,
            }
        )
        .execute()
        .data[0]
    )
    check("2 tanaman uji dibuat (identik pola insert frontend)", True)

    headers = {"Authorization": f"Bearer {token}", "apikey": ANON_KEY}

    # ============================================================
    # CASE 1: Tanaman belum panen -> backend menolak harvest untuk
    #         crop yang TIDAK ada / bukan miliknya (validasi status)
    # ============================================================
    print("\n[CASE 1] Validasi tanaman tidak ditemukan/bukan miliknya")
    fake_id = str(uuid.uuid4())
    r = httpx.post(
        f"{BACKEND}/api/v1/harvests",
        headers=headers,
        json={
            "user_crop_id": fake_id,
            "harvest_date": "2026-09-19",
            "quantity": 1,
            "unit": "kg",
            "quality": "baik",
        },
        timeout=15,
    )
    check("harvest crop fiktif ditolak 400", r.status_code == 400, f"HTTP {r.status_code}")

    # ============================================================
    # CASE 3+4: Catat panen -> record tersimpan + status jadi harvested
    # ============================================================
    print("\n[CASE 3+4] Catat panen (Panen Sekarang)")
    r = httpx.post(
        f"{BACKEND}/api/v1/harvests",
        headers=headers,
        json={
            "user_crop_id": crop_harvest["id"],
            "harvest_date": "2026-09-19",
            "quantity": 3.5,
            "unit": "kg",
            "quality": "baik",
            "notes": "Panen pertama (uji E2E)",
        },
        timeout=15,
    )
    ok = r.status_code == 201 and r.json().get("data", {}).get("quantity") == 3.5
    check("POST /harvests -> 201 + data benar", ok, f"HTTP {r.status_code} {r.text[:120]}")
    unlocked = r.json().get("unlocked_achievements", [])
    harvest_id = r.json()["data"]["id"]

    crop_after = admin.table("user_crops").select("status").eq("id", crop_harvest["id"]).single().execute()
    check("status tanaman -> harvested", crop_after.data["status"] == "harvested", crop_after.data["status"])

    # ============================================================
    # CASE 7: Achievement Panen Pertama terbuka
    # ============================================================
    print("\n[CASE 7] Achievement")
    codes = {a["code"] for a in unlocked}
    check("unlocked di response: first_harvest", "first_harvest" in codes, str(codes))
    check("unlocked di response: first_plant", "first_plant" in codes)
    check("unlocked di response: first_lifecycle", "first_lifecycle" in codes)

    # Achievement idempotent: evaluasi ulang tidak menduplikasi
    r2 = httpx.post(f"{BACKEND}/api/v1/achievements/evaluate", headers=headers, timeout=15)
    check("evaluasi ulang -> 0 baru (idempotent)", len(r2.json().get("unlocked_achievements", [])) == 0)

    owned = admin.table("user_achievements").select("id").eq("user_id", user_id).execute()
    check("user_achievements tersimpan di DB", len(owned.data) >= 3, f"{len(owned.data)} rows")

    # ============================================================
    # CASE 5: Riwayat panen tampil
    # ============================================================
    print("\n[CASE 5] Riwayat Panen")
    r = httpx.get(f"{BACKEND}/api/v1/harvests", headers=headers, timeout=15)
    rows = r.json().get("data", [])
    check(
        "GET /harvests -> record tampil + plant_name",
        r.status_code == 200 and len(rows) == 1 and rows[0]["plant_name"] == plant2["name"],
        f"{len(rows)} rows",
    )
    check("total=1, limit/offset ada", r.json()["total"] == 1)

    # ============================================================
    # CASE 6: Tanam Lagi -> crop baru dibuat, lama tetap harvested
    # ============================================================
    print("\n[CASE 6] Tanam Lagi (tanam LAGI tanaman yang sudah dipanen)")
    crop_new = (
        admin.table("user_crops")
        .insert(
            {
                "user_id": user_id,
                "plant_id": plant2["id"],
                "media_tanam": "pot_polybag",
                "luas_lahan": 1,
                "budget": 100,
                "status": "growing",
                "planted_at": "2026-09-19T08:00:00Z",
            }
        )
        .execute()
    )
    check("insert tanaman sama lagi LOLOS (unique index: harvested tak dihitung)", bool(crop_new.data))
    old = admin.table("user_crops").select("status").eq("id", crop_harvest["id"]).single().execute()
    check("tanaman lama TETAP harvested (riwayat)", old.data["status"] == "harvested")

    # ============================================================
    # CASE 8: User lain tidak bisa lihat/ubah harvest user uji
    # ============================================================
    print("\n[CASE 8] Isolasi antar user")
    other_email = f"harvest-other-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
    other = create_client(SUPABASE_URL, ANON_KEY)
    su = other.auth.sign_up({"email": other_email, "password": PASS})
    other_user_id = su.user.id
    admin.auth.admin.update_user_by_id(other_user_id, {"email_confirm": True})
    osess = other.auth.sign_in_with_password({"email": other_email, "password": PASS})
    other_token = osess.session.access_token

    r = httpx.get(
        f"{BACKEND}/api/v1/harvests/{harvest_id}",
        headers={"Authorization": f"Bearer {other_token}", "apikey": ANON_KEY},
        timeout=15,
    )
    check("GET harvest user lain -> 404 (anti bocor)", r.status_code == 404, f"HTTP {r.status_code}")

    r = httpx.put(
        f"{BACKEND}/api/v1/harvests/{harvest_id}",
        headers={"Authorization": f"Bearer {other_token}", "apikey": ANON_KEY},
        json={"quantity": 99},
        timeout=15,
    )
    check("PUT harvest user lain -> 404", r.status_code == 404, f"HTTP {r.status_code}")

    r = httpx.get(
        f"{BACKEND}/api/v1/harvests",
        headers={"Authorization": f"Bearer {other_token}", "apikey": ANON_KEY},
        timeout=15,
    )
    check("GET /harvests user lain -> kosong", r.status_code == 200 and r.json()["total"] == 0)

    # Tanpa token -> 401
    r = httpx.get(f"{BACKEND}/api/v1/harvests", timeout=15)
    check("tanpa token -> 401", r.status_code == 401, f"HTTP {r.status_code}")

    # ============================================================
    # CASE 9: Data persisten (baca ulang setelah 'refresh')
    # ============================================================
    print("\n[CASE 9] Persistensi")
    r = httpx.get(
        f"{BACKEND}/api/v1/achievements/me",
        headers=headers,
        timeout=15,
    )
    data = r.json().get("data", [])
    unlocked_me = [a for a in data if a["unlocked"]]
    check("GET /achievements/me -> terbuka persisten", r.status_code == 200 and len(unlocked_me) >= 3, f"{len(unlocked_me)} unlocked")
    names = {a["name"] for a in unlocked_me}
    check("nama achievement sesuai master", {"Panen Pertama", "Langkah Pertama", "Petani Pemula"} <= names, str(names))

    # Validasi input: unit invalid ditolak
    r = httpx.post(
        f"{BACKEND}/api/v1/harvests",
        headers=headers,
        json={
            "user_crop_id": crop_new.data[0]["id"],
            "harvest_date": "2026-09-19",
            "quantity": 1,
            "unit": "ton",
            "quality": "baik",
        },
        timeout=15,
    )
    check("unit invalid -> 422 validasi", r.status_code == 422, f"HTTP {r.status_code}")

finally:
    # ============================================================
    # CLEANUP: hapus user uji (cascade semua data) — DB bersih kembali
    # ============================================================
    print("\n[Cleanup] Hapus user uji")
    if user_id:
        admin.auth.admin.delete_user(user_id)
        print(f"  user uji {EMAIL} dihapus (cascade)")
    if other_user_id:
        admin.auth.admin.delete_user(other_user_id)
        print(f"  user pembanding {other_email} dihapus")

    # Verifikasi bersih
    left = admin.table("harvest_records").select("id").eq("user_id", user_id or "").execute()
    print(f"  sisa harvest user uji: {len(left.data)} (harus 0 — cascade)")

print("\n" + "=" * 60)
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print(f"HASIL: {passed} PASS / {failed} FAIL dari {len(results)} uji")
sys.exit(0 if failed == 0 else 1)
