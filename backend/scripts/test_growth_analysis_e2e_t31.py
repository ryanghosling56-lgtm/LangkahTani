"""
LangkahTani Backend - E2E security & fallback test Analisis Tanaman (T31).

Menguji endpoint yang TIDAK memanggil provider AI (cepat, aman dijalankan
berulang) dan fallback saat migrasi 053 belum diterapkan:

  E1. GET /plants/{id}/analyses tanpa token                    -> 401
  E2. GET analyses crop milik user lain                        -> 404
  E3. POST image_url host asing                                -> 400
  E4. POST URL dengan penanda bucket disisipkan di query        -> 400
  E5. POST foto di folder user lain                            -> 403
  E6. POST file non-gambar (disamarkan .png) oleh pemilik      -> 400
  E7. GET riwayat: 200 (migrasi 053 ada) / 503 (belum ada)

Tidak ada panggilan Gemini pada skrip ini. Data uji dihapus di akhir.

Pakai:
    cd backend
    python -X utf8 scripts/test_growth_analysis_e2e_t31.py
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
load_env = ROOT / "backend" / ".env"
if load_env.exists():
    try:
        from dotenv import load_dotenv

        load_dotenv(load_env)
    except ImportError:
        pass

import httpx  # noqa: E402
from supabase import create_client  # noqa: E402

PASS = 0
FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  PASS  {name}" + (f"  [{detail}]" if detail else ""))
    else:
        FAIL += 1
        print(f"  FAIL  {name}" + (f"  [{detail}]" if detail else ""))


SUPABASE_URL = os.environ.get("SUPABASE_URL")
ANON_KEY = os.environ.get("SUPABASE_KEY")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ANON_KEY
BACKEND = os.environ.get("BACKEND_URL", "http://localhost:8000")
API = f"{BACKEND}/api/v1"
PASSWORD = "Analisis!T31Pass2026"
EMAIL_A = f"analysis-a-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
EMAIL_B = f"analysis-b-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

admin = None
uploaded_path = None


def cleanup() -> None:
    if admin is not None and uploaded_path:
        try:
            admin.storage.from_("plant-scans").remove([uploaded_path])
        except Exception:
            pass
    if admin is not None:
        for email in (EMAIL_A, EMAIL_B):
            try:
                page = admin.auth.admin.list_users()
                for u in (page if isinstance(page, list) else getattr(page, "users", [])):
                    if getattr(u, "email", None) == email or (
                        isinstance(u, dict) and u.get("email") == email
                    ):
                        uid = u.get("id") if isinstance(u, dict) else u.id
                        admin.auth.admin.delete_user(uid)
            except Exception as e:  # noqa: BLE001
                print(f"  (cleanup {email}: {e})")


if not SUPABASE_URL or not ANON_KEY:
    print("SKIP: SUPABASE_URL/KEY tidak tersedia")
    sys.exit(0)

admin = create_client(SUPABASE_URL, SERVICE_KEY)
anon = create_client(SUPABASE_URL, ANON_KEY)
try:
    try:
        httpx.get(f"{API}/health", timeout=5)
    except Exception:
        print("SKIP: backend :8000 tidak hidup")
        sys.exit(0)

    # --- Setup 2 user + crop + roadmap ---
    su = anon.auth.sign_up({"email": EMAIL_A, "password": PASSWORD})
    user_a = su.user.id
    admin.auth.admin.update_user_by_id(user_a, {"email_confirm": True})
    tok_a = anon.auth.sign_in_with_password(
        {"email": EMAIL_A, "password": PASSWORD}
    ).session.access_token

    su_b = anon.auth.sign_up({"email": EMAIL_B, "password": PASSWORD})
    user_b = su_b.user.id
    admin.auth.admin.update_user_by_id(user_b, {"email_confirm": True})
    tok_b = anon.auth.sign_in_with_password(
        {"email": EMAIL_B, "password": PASSWORD}
    ).session.access_token

    plant = (
        admin.table("master_plants")
        .select("id, name")
        .eq("is_active", True)
        .limit(1)
        .execute()
        .data
    )
    if not plant:
        raise RuntimeError("tidak ada master_plants aktif")
    plant_id = plant[0]["id"]

    def make_crop(uid: str) -> str:
        return (
            admin.table("user_crops")
            .insert(
                {
                    "user_id": uid,
                    "plant_id": plant_id,
                    "media_tanam": "Polybag",
                    "luas_lahan": 1,
                    "budget": 10000,
                    "status": "growing",
                    "planted_at": (
                        datetime.now(timezone.utc) - timedelta(days=7)
                    ).date().isoformat(),
                    "location_name": "Halaman",
                    "notes": "uji T31",
                }
            )
            .execute()
            .data[0]["id"]
        )

    crop_a = make_crop(user_a)
    crop_b = make_crop(user_b)
    phases = [
        {"phase": i + 1, "name": name, "start_day": i * 10 + 1,
         "end_day": (i + 1) * 10, "duration_days": 10, "tasks": [], "tips": []}
        for i, name in enumerate(["Semai", "Vegetatif", "Berbunga", "Panen"])
    ]
    for uid, cid in ((user_a, crop_a), (user_b, crop_b)):
        admin.table("crop_roadmaps").insert(
            {
                "user_id": uid,
                "crop_id": cid,
                "status": "active",
                "roadmap_data": {
                    "title": "Roadmap uji T31",
                    "phases": phases,
                    "total_duration_days": 40,
                },
            }
        ).execute()

    H_A = {"Authorization": f"Bearer {tok_a}", "Content-Type": "application/json"}
    H_B = {"Authorization": f"Bearer {tok_b}", "Content-Type": "application/json"}
    H_NONE = {"Content-Type": "application/json"}
    base_public = f"{SUPABASE_URL.rstrip('/')}/storage/v1/object/public/plant-scans"

    # E1 — autentikasi
    r = httpx.get(f"{API}/plants/{crop_a}/analyses", headers=H_NONE, timeout=30)
    check("E1 GET riwayat tanpa token -> 401", r.status_code == 401, f"status={r.status_code}")

    # E2 — ownership
    r = httpx.get(f"{API}/plants/{crop_a}/analyses", headers=H_B, timeout=30)
    check("E2 user B baca crop A -> 404", r.status_code == 404, f"status={r.status_code}")

    # E3 — host asing
    r = httpx.post(
        f"{API}/plants/{crop_a}/analyses",
        headers=H_A,
        json={"image_url": "https://evil.example/plant.jpg"},
        timeout=30,
    )
    check("E3 URL host asing -> 400", r.status_code == 400, f"status={r.status_code}")

    # E4 — penanda bucket disisipkan di query (bypass lama)
    bypass = f"https://evil.example/p.png?u={base_public}/{user_a}/a.jpg"
    r = httpx.post(
        f"{API}/plants/{crop_a}/analyses",
        headers=H_A,
        json={"image_url": bypass},
        timeout=30,
    )
    check("E4 penanda di query -> 400", r.status_code == 400, f"status={r.status_code}")

    # E5 — folder user lain
    r = httpx.post(
        f"{API}/plants/{crop_a}/analyses",
        headers=H_A,
        json={"image_url": f"{base_public}/{user_b}/a.jpg"},
        timeout=30,
    )
    check("E5 folder user lain -> 403", r.status_code == 403, f"status={r.status_code}")

    # E6 — file non-gambar yang disamarkan sebagai .png
    uploaded_path = f"{user_a}/{uuid.uuid4().hex}.png"
    admin.storage.from_("plant-scans").upload(
        uploaded_path, b"<html>not an image</html>", {"content-type": "image/png"}
    )
    r = httpx.post(
        f"{API}/plants/{crop_a}/analyses",
        headers=H_A,
        json={"image_url": f"{base_public}/{uploaded_path}"},
        timeout=30,
    )
    check("E6 file non-gambar -> 400", r.status_code == 400, f"status={r.status_code}")
    check(
        "E6 pesan jelas (bukan gambar valid)",
        "gambar" in str(r.json().get("detail", "")).lower(),
        detail=str(r.json().get("detail", ""))[:80],
    )

    # E7 — fallback migrasi / riwayat kosong
    r = httpx.get(f"{API}/plants/{crop_a}/analyses", headers=H_A, timeout=30)
    if r.status_code == 200:
        body = r.json()
        check("E7 riwayat kosong -> 200 data=[]", body.get("data") == [], f"status=200")
    elif r.status_code == 503:
        check(
            "E7 migrasi 053 belum ada -> 503 informatif",
            "053" in str(r.json().get("detail", "")),
            f"status=503",
        )
    else:
        check("E7 GET riwayat -> 200/503", False, f"status={r.status_code}")
finally:
    cleanup()

print()
print(f"RINGKASAN: {PASS} PASS, {FAIL} FAIL")
sys.exit(1 if FAIL else 0)
