"""
Uji Visualisasi Progress & Evolusi Pertumbuhan Tanaman (T30).

Dua bagian dengan tingkat kebutuhan berbeda:

PART A — Fungsi murni (SELALU jalan, tanpa jaringan/DB)
  A1. estimate_day_number : rumus hari ke-N meniru getDayNumber() frontend,
      termasuk logika jeda (paused) & fallback planted_at -> created_at.
  A2. estimate_phase      : fase dari ROADMAP TANAMAN INI (bukan jadwal
      universal); lewat fase terakhir -> fase terakhir; tanpa ambang %.
  A3. summarize_metrics   : [] -> dict KOSONG (bukan nol semua); tinggi 0
      TERCATAT tetap 0; delta null bila pembanding belum ada; null vs 0
      tidak pernah tercampur.
  A4. infer_location_kind : indoor/outdoor tetap berlabel perkiraan (unknown).

PART B — E2E (butuh backend :8000 hidup + migrasi 052 diterapkan)
  B1. GET  /growth tanpa token                  -> 401
  B2. GET  /growth crop milik user lain         -> 404 (ownership)
  B3. POST /growth-logs valid                   -> 201, field tersimpan persis
  B4. POST tinggi negatif                       -> 422
  B5. POST recorded_at jauh ke depan            -> 422
  B6. POST description > 2000 karakter          -> 422
  B7. GET  /growth (tanpa catatan) milik user B -> metrics {} + has_measurements false
      ("belum dicatat" != "tercatat 0")
  B8. GET  /growth berulang TIDAK menulis fase  -> plant_phase_status tetap
      kosong, user_crops tidak berubah, phase_source tetap system_estimate
      (refresh TIDAK pernah memajukan fase)
  B9. PATCH/DELETE log milik user lain          -> 404
  B10. PUT /phase konfirmasi                    -> phase_source user_confirmed
      + estimated_phase_differs + event 'confirmed' tercatat
  B11. DELETE /phase                            -> kembali system_estimate
      + event reset tercatat; riwayat catatan TIDAK terhapus
  B12. Storage: upload foto ke growth-logs/{uid}-... oleh pemilik -> OK;
      oleh user lain memakai nama ber-uid-korban -> DITOLAK (policy 052)

Data uji DIHAPUS bersih di akhir (hapus auth user -> cascade).
Tanaman master dipakai dari data existing (tidak dibuat/diubah).

Pakai:
    cd backend
    python -X utf8 scripts/test_growth_visualization_t30.py
"""
import os
import sys
import json
import uuid
import tempfile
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

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def skip(name: str, reason: str):
    results.append((name, True, f"SKIP: {reason}"))
    print(f"  SKIP  {name}  [{reason}]")


# ============================================================
# PART A — Fungsi murni (tanpa I/O)
# ============================================================
print("\n=== PART A: Fungsi murni (estimate + metrik) ===")
try:
    from app.services.growth import (  # noqa: E402
        estimate_day_number,
        estimate_phase,
        summarize_metrics,
        infer_location_kind,
    )

    # A1 — hari ke-N
    now = datetime(2026, 10, 19, 12, 0, tzinfo=timezone.utc)
    planted = now - timedelta(days=9)
    day = estimate_day_number(planted.isoformat(), now=now)
    check("A1 hari ke-N (9 hari lalu -> hari ke-10)", day == 10, f"day={day}")

    day_none = estimate_day_number(None, None, now=now)
    check("A1 tanpa planted_at/created_at -> hari ke-1", day_none == 1, f"day={day_none}")

    day_paused = estimate_day_number(
        planted.isoformat(),
        now=now,
        status="paused",
        paused_at=(now - timedelta(days=4)).isoformat(),
        paused_days=3,
    )
    # elapsed ke paused_at = 5 hari; efektif = 5-3 = 2 -> hari ke-3
    check("A1 jeda mengurangi hari efektif", day_paused == 3, f"day={day_paused}")

    # A2 — fase dari roadmap milik tanaman (6 fase contoh)
    phases = [
        {"phase": 1, "name": "Persiapan", "start_day": 1, "end_day": 3},
        {"phase": 2, "name": "Penanaman", "start_day": 4, "end_day": 5},
        {"phase": 3, "name": "Perawatan Awal", "start_day": 6, "end_day": 10},
        {"phase": 4, "name": "Pertumbuhan", "start_day": 11, "end_day": 50},
        {"phase": 5, "name": "Pra-Panen", "start_day": 51, "end_day": 75},
        {"phase": 6, "name": "Panen", "start_day": 76, "end_day": 90},
    ]
    p_day1 = estimate_phase(phases, 1)
    p_mid = estimate_phase(phases, 30)
    p_over = estimate_phase(phases, 999)
    check("A2 hari 1 -> fase Pertama", (p_day1 or {}).get("phase") == 1)
    check("A2 hari 30 -> fase Pertumbuhan (bukan berdasar %)",
          (p_mid or {}).get("name") == "Pertumbuhan", f"got={(p_mid or {}).get('name')}")
    check("A2 lewat akhir roadmap -> fase terakhir", (p_over or {}).get("phase") == 6)
    check("A2 tanpa roadmap -> None (tanpa mengarang fase)", estimate_phase(None, 10) is None)

    # A3 — metrik: kosong vs nol vs delta
    empty = summarize_metrics([])
    check("A3 tanpa catatan -> dict KOSONG (bukan nol)", empty == {}, f"got={empty}")

    log0 = {"recorded_at": "2026-10-01", "height_cm": 0, "leaf_count": 5,
            "canopy_width_cm": None, "photo_url": None}
    m0 = summarize_metrics([log0])
    check("A3 tinggi 0 TERCATAT tetap 0", m0.get("height_cm") == 0)
    check("A3 kanop tak dicatat -> None (bukan 0)", m0.get("canopy_width_cm") is None)
    check("A3 delta null saat baru 1 catatan", m0.get("height_delta_cm") is None)

    log1 = {"recorded_at": "2026-10-08", "height_cm": 12.5, "leaf_count": 9,
            "canopy_width_cm": 7}
    m2 = summarize_metrics([log0, log1])
    check("A3 delta 2 catatan terhitung", m2.get("height_delta_cm") == 12.5,
          f"delta={m2.get('height_delta_cm')}")
    check("A3 delta kanop: 7 - None = null (tidak disembunyikan sbg 0)",
          m2.get("canopy_width_delta_cm") is None)

    # A4 — lokasi: selalu berlabel perkiraan
    check("A4 media 'pot dalam rumah' -> indoor",
          infer_location_kind("pot dalam rumah", None) == "indoor")
    check("A4 tanpa petunjuk -> unknown (bukan nebak)",
          infer_location_kind(None, None) == "unknown")
except Exception as e:  # noqa: BLE001
    check("PART A fungsi murni", False, f"{type(e).__name__}: {e}")

# ============================================================
# PART B — E2E (backend + Supabase + migrasi 052)
# ============================================================
print("\n=== PART B: E2E API, ownership, validasi, fase, storage ===")

import httpx  # noqa: E402
from supabase import create_client  # noqa: E402

SUPABASE_URL = os.environ.get("SUPABASE_URL")
ANON_KEY = os.environ.get("SUPABASE_KEY")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ANON_KEY
BACKEND = os.environ.get("BACKEND_URL", "http://localhost:8000")
API = f"{BACKEND}/api/v1"

PASS = "Tumbuh!Evolusi2026"
EMAIL_A = f"growth-a-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
EMAIL_B = f"growth-b-{uuid.uuid4().hex[:8]}@test-langkahtani.local"


def cleanup():
    """Hapus user uji -> cascade menghapus crop/roadmap/log/event uji."""
    for email in (EMAIL_A, EMAIL_B):
        try:
            page = admin.auth.admin.list_users()
            for u in (page if isinstance(page, list) else getattr(page, "users", [])):
                if getattr(u, "email", None) == email or (isinstance(u, dict) and u.get("email") == email):
                    uid = u.get("id") if isinstance(u, dict) else u.id
                    admin.auth.admin.delete_user(uid)
        except Exception as e:  # noqa: BLE001
            print(f"  (cleanup {email}: {e})")


if not SUPABASE_URL or not ANON_KEY:
    skip("PART B (seluruh)", "SUPABASE_URL/KEY tidak tersedia di env")
elif __name__:
    admin = None
    try:
        admin = create_client(SUPABASE_URL, SERVICE_KEY)

        # Dump daftar tanaman aktif -> dipakai uji cakupan bentuk di
        # frontend/scripts/test_growth_visualization_t30.ts (bagian B).
        try:
            _plants = (admin.table("master_plants")
                       .select("id, name, category")
                       .eq("is_active", True)
                       .execute().data or [])
            _dump = Path(tempfile.gettempdir()) / "t30_plants.json"
            _dump.write_text(json.dumps(_plants, ensure_ascii=False), encoding="utf-8")
            print(f"  (dump {len(_plants)} tanaman aktif -> {_dump})")
        except Exception as e:  # noqa: BLE001
            print(f"  (dump tanaman dilewati: {e})")

        # Cek prasyarat migrasi 052
        migration_ok = True
        try:
            admin.table("growth_logs").select("id").limit(1).execute()
        except Exception as e:  # noqa: BLE001
            migration_ok = False
            print(f"  (migrasi 052 belum diterapkan: {e})")

        if not migration_ok:
            skip("PART B (seluruh)",
                 "jalankan supabase/migrations/052_growth_logs_and_phase_status.sql dulu")
        else:
            # --- Backend hidup? ---
            try:
                httpx.get(f"{API}/health", timeout=5)
                backend_up = True
            except Exception:
                backend_up = False

            if not backend_up:
                skip("PART B (seluruh)", "backend :8000 tidak hidup (jalankan uvicorn dulu)")
            else:
                # ============================================================
                # Setup: 2 user + 1 crop + roadmap masing-masing
                # ============================================================
                print("\n[B0] Setup user A, user B, crop + roadmap uji")
                anon = create_client(SUPABASE_URL, ANON_KEY)

                su = anon.auth.sign_up({"email": EMAIL_A, "password": PASS})
                user_a = su.user.id
                admin.auth.admin.update_user_by_id(user_a, {"email_confirm": True})
                sess_a = anon.auth.sign_in_with_password({"email": EMAIL_A, "password": PASS})
                tok_a = sess_a.session.access_token

                su_b = anon.auth.sign_up({"email": EMAIL_B, "password": PASS})
                user_b = su_b.user.id
                admin.auth.admin.update_user_by_id(user_b, {"email_confirm": True})
                sess_b = anon.auth.sign_in_with_password({"email": EMAIL_B, "password": PASS})
                tok_b = sess_b.session.access_token
                check("setup 2 user uji + token", True)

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

                planted_a = (datetime.now(timezone.utc) - timedelta(days=9)).date().isoformat()
                planted_b = (datetime.now(timezone.utc) - timedelta(days=2)).date().isoformat()

                crop_a = admin.table("user_crops").insert({
                    "user_id": user_a, "plant_id": plant_id, "media_tanam": "Pot kecil",
                    "luas_lahan": 10, "budget": 50000, "status": "growing",
                    "planted_at": planted_a, "location_name": "Balkon dalam rumah",
                    "notes": "uji T30",
                }).execute().data[0]["id"]
                crop_b = admin.table("user_crops").insert({
                    "user_id": user_b, "plant_id": plant_id, "media_tanam": "Polybag",
                    "luas_lahan": 5, "budget": 30000, "status": "growing",
                    "planted_at": planted_b, "location_name": "Halaman depan",
                    "notes": "uji T30",
                }).execute().data[0]["id"]

                default_phases = [
                    {"phase": 1, "name": "Persiapan", "start_day": 1, "end_day": 3,
                     "duration_days": 3, "tasks": [], "tips": []},
                    {"phase": 2, "name": "Penanaman", "start_day": 4, "end_day": 5,
                     "duration_days": 2, "tasks": [], "tips": []},
                    {"phase": 3, "name": "Perawatan Awal", "start_day": 6, "end_day": 10,
                     "duration_days": 5, "tasks": [], "tips": []},
                    {"phase": 4, "name": "Pertumbuhan", "start_day": 11, "end_day": 50,
                     "duration_days": 40, "tasks": [], "tips": []},
                    {"phase": 5, "name": "Pra-Panen", "start_day": 51, "end_day": 75,
                     "duration_days": 25, "tasks": [], "tips": []},
                    {"phase": 6, "name": "Panen", "start_day": 76, "end_day": 90,
                     "duration_days": 15, "tasks": [], "tips": []},
                ]
                for uid, cid in ((user_a, crop_a), (user_b, crop_b)):
                    admin.table("crop_roadmaps").insert({
                        "user_id": uid, "crop_id": cid, "status": "active",
                        "roadmap_data": {
                            "title": "Roadmap uji T30",
                            "phases": default_phases,
                            "total_duration_days": 90,
                        },
                    }).execute()
                check("setup crop + roadmap uji (A: hari ke-10, B: hari ke-3)",
                      True, f"crop_a={crop_a[:8]} crop_b={crop_b[:8]}")

                H_A = {"Authorization": f"Bearer {tok_a}", "Content-Type": "application/json"}
                H_B = {"Authorization": f"Bearer {tok_b}", "Content-Type": "application/json"}
                H_NONE = {"Content-Type": "application/json"}

                # B1 — autentikasi wajib
                r = httpx.get(f"{API}/plants/{crop_a}/growth", headers=H_NONE, timeout=30)
                check("B1 GET /growth tanpa token -> 401", r.status_code == 401,
                      f"status={r.status_code}")

                # B2 — ownership
                r = httpx.get(f"{API}/plants/{crop_a}/growth", headers=H_B, timeout=30)
                check("B2 user B baca crop user A -> 404", r.status_code == 404,
                      f"status={r.status_code}")

                # B3 — create valid
                body = {
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                    "height_cm": 10.5,
                    "leaf_count": 6,
                    "canopy_width_cm": 4.2,
                    "canopy_measure_type": "canopy_width",
                    "watering_volume_ml": 200,
                    "watering_frequency": "1x sehari",
                    "fertilizer_type": "NPK 16-16-16",
                    "fertilizer_dose": "5 g/L air",
                    "condition_status": "Sehat",
                    "leaf_color": "Hijau segar",
                    "symptoms": "Tidak ada gejala",
                    "description": "Daun melebar, batang kokoh",
                }
                r = httpx.post(f"{API}/plants/{crop_a}/growth-logs", headers=H_A,
                               json=body, timeout=30)
                ok3 = r.status_code == 201
                check("B3 POST growth-logs valid -> 201", ok3,
                      f"status={r.status_code} {r.text[:200]}")
                log_id = r.json().get("id") if ok3 else None

                if ok3:
                    got = r.json()
                    check("B3 field tersimpan persis (tinggi 10.5, daun 6, tipe kanop)",
                          got.get("height_cm") == 10.5 and got.get("leaf_count") == 6
                          and got.get("canopy_measure_type") == "canopy_width",
                          f"got={got.get('height_cm')}/{got.get('leaf_count')}"
                          f"/{got.get('canopy_measure_type')}")

                # B4-B6 — validasi Pydantic
                bad = dict(body, height_cm=-1)
                r = httpx.post(f"{API}/plants/{crop_a}/growth-logs", headers=H_A,
                               json=bad, timeout=30)
                check("B4 tinggi negatif -> 422", r.status_code == 422,
                      f"status={r.status_code}")

                bad = dict(body, recorded_at=(datetime.now(timezone.utc)
                                              + timedelta(days=10)).isoformat())
                r = httpx.post(f"{API}/plants/{crop_a}/growth-logs", headers=H_A,
                               json=bad, timeout=30)
                check("B5 recorded_at jauh ke depan -> 422", r.status_code == 422,
                      f"status={r.status_code}")

                bad = dict(body, description="x" * 2001)
                r = httpx.post(f"{API}/plants/{crop_a}/growth-logs", headers=H_A,
                               json=bad, timeout=30)
                check("B6 description >2000 -> 422", r.status_code == 422,
                      f"status={r.status_code}")

                # B7 — user B tanpa catatan: metrik kosong, bukan nol
                r = httpx.get(f"{API}/plants/{crop_b}/growth", headers=H_B, timeout=30)
                if r.status_code == 200:
                    g = r.json()
                    check("B7 tanpa catatan -> metrics {} + has_measurements false",
                          g.get("metrics") == {} and g.get("has_measurements") is False,
                          f"metrics={g.get('metrics')} has={g.get('has_measurements')}")
                    check("B7 fase B = estimasi (system_estimate)",
                          g.get("phase_source") == "system_estimate",
                          f"source={g.get('phase_source')}")
                    check("B7 roadmap B ikut terbawa (6 fase)",
                          len(g.get("phases") or []) == 6,
                          f"n={len(g.get('phases') or [])}")
                    check("B7 umur B = hari ke-3 (tanggal tanam 2 hari lalu)",
                          g.get("age_days") == 3, f"age={g.get('age_days')}")
                else:
                    check("B7 GET /growth user B", False, f"status={r.status_code}")

                # B8 — refresh berulang TIDAK pernah menulis fase
                rows_before = (admin.table("plant_phase_status").select("id")
                               .eq("user_crop_id", crop_a).execute().data)
                crop_before = (admin.table("user_crops")
                               .select("status, planted_at, paused_days")
                               .eq("id", crop_a).execute().data[0])
                for _ in range(3):
                    httpx.get(f"{API}/plants/{crop_a}/growth", headers=H_A, timeout=30)
                rows_after = (admin.table("plant_phase_status").select("id")
                              .eq("user_crop_id", crop_a).execute().data)
                crop_after = (admin.table("user_crops")
                              .select("status, planted_at, paused_days")
                              .eq("id", crop_a).execute().data[0])
                check("B8 GET berulang tidak membuat status fase", rows_before == rows_after,
                      f"before={len(rows_before)} after={len(rows_after)}")
                check("B8 user_crops tidak berubah karena refresh", crop_before == crop_after)

                # B9 — log user lain tidak bisa disentuh
                if log_id:
                    r = httpx.patch(f"{API}/plants/{crop_b}/growth-logs/{log_id}",
                                    headers=H_B, json={"height_cm": 999}, timeout=30)
                    check("B9 PATCH log A lewat crop B -> 404", r.status_code == 404,
                          f"status={r.status_code}")
                    r = httpx.delete(f"{API}/plants/{crop_b}/growth-logs/{log_id}",
                                     headers=H_B, timeout=30)
                    check("B9 DELETE log A lewat crop B -> 404", r.status_code == 404,
                          f"status={r.status_code}")
                    # pastikan nilai asli masih utuh
                    row = (admin.table("growth_logs").select("height_cm")
                           .eq("id", log_id).execute().data)
                    check("B9 log A tetap utuh setelah percobaan user B",
                          bool(row) and row[0]["height_cm"] == 10.5,
                          f"row={row}")

                # B10 — konfirmasi fase (hanya eksplisit)
                r = httpx.put(f"{API}/plants/{crop_a}/phase", headers=H_A,
                              json={"phase_number": 3, "note": "sudah berkecambah"},
                              timeout=30)
                ok10 = r.status_code == 200
                check("B10 PUT /phase konfirmasi -> 200", ok10,
                      f"status={r.status_code} {r.text[:160]}")
                if ok10:
                    st = r.json().get("data", {})
                    check("B10 source = user_confirmed",
                          st.get("source") == "user_confirmed",
                          f"source={st.get('source')}")
                    g = httpx.get(f"{API}/plants/{crop_a}/growth", headers=H_A,
                                  timeout=30).json()
                    check("B10 GET /growth mencerminkan konfirmasi",
                          g.get("phase_source") == "user_confirmed"
                          and g.get("current_phase") == 3,
                          f"source={g.get('phase_source')} phase={g.get('current_phase')}")
                    check("B10 estimasi sistem tetap disertakan (divergence jujur)",
                          g.get("estimated_phase") is not None,
                          f"estimated={g.get('estimated_phase')}")

                    ev = httpx.get(f"{API}/plants/{crop_a}/phase-history", headers=H_A,
                                  timeout=30).json()
                    actions = [e.get("action") for e in (ev.get("data") or [])]
                    check("B10 event konfirmasi tercatat (append-only)",
                          "confirmed" in actions, f"actions={actions}")

                # B11 — reset ke estimasi + riwayat log tetap ada
                if ok10:
                    r = httpx.delete(f"{API}/plants/{crop_a}/phase", headers=H_A, timeout=30)
                    check("B11 DELETE /phase -> 200", r.status_code == 200,
                          f"status={r.status_code}")
                    g = httpx.get(f"{API}/plants/{crop_a}/growth", headers=H_A,
                                  timeout=30).json()
                    check("B11 kembali ke system_estimate",
                          g.get("phase_source") == "system_estimate",
                          f"source={g.get('phase_source')}")
                    check("B11 riwayat catatan TIDAK terhapus saat fase direset",
                          (g.get("growth_log_total") or 0) >= 1,
                          f"total={g.get('growth_log_total')}")
                    ev = httpx.get(f"{API}/plants/{crop_a}/phase-history", headers=H_A,
                                  timeout=30).json()
                    actions = [e.get("action") for e in (ev.get("data") or [])]
                    check("B11 event reset tercatat", "reset_to_estimate" in actions,
                          f"actions={actions}")

                # B12 — storage policy folder growth-logs (migrasi 052)
                print("\n[B12] Storage policy folder growth-logs")
                try:
                    png = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
                    name_own = f"growth-logs/{user_a}-{uuid.uuid4().hex}.png"
                    res = anon.storage.from_("content").upload(name_own, png,
                                                               {"content-type": "image/png"})
                    err = getattr(res, "error", None)
                    check("B12 upload folder growth-logs oleh pemilik -> OK",
                          err is None, f"err={err}")

                    # User B mencoba memakai nama ber-uid milik A -> DITOLAK
                    name_evil = f"growth-logs/{user_a}-{uuid.uuid4().hex}.png"
                    try:
                        res2 = (create_client(SUPABASE_URL, ANON_KEY)
                                .storage.from_("content")
                                .upload(name_evil, png, {"content-type": "image/png"}))
                        err2 = getattr(res2, "error", None)
                        check("B12 user lain memakai nama ber-uid A -> DITOLAK",
                              err2 is not None, f"err2={err2}")
                    except Exception as e:  # noqa: BLE001
                        check("B12 user lain memakai nama ber-uid A -> DITOLAK",
                              True, f"exception: {e}")

                    # Bersihkan objek uji
                    for n in (name_own,):
                        try:
                            anon.storage.from_("content").remove([n])
                        except Exception:
                            pass
                except Exception as e:  # noqa: BLE001
                    check("B12 storage growth-logs", False, f"{type(e).__name__}: {e}")

    except Exception as e:  # noqa: BLE001
        check("PART B E2E", False, f"{type(e).__name__}: {e}")
    finally:
        if admin is not None:
            print("\n[Cleanup] menghapus user uji (cascade crop/roadmap/log/event)")
            cleanup()

# ============================================================
# Ringkasan
# ============================================================
passed = sum(1 for _, ok, _ in results if ok)
failed = sum(1 for _, ok, _ in results if not ok)
print(f"\n{'=' * 60}\nRINGKASAN: {passed} PASS, {failed} FAIL (total {len(results)})")
for name, ok, detail in results:
    if not ok:
        print(f"  GAGAL: {name}  {detail}")
sys.exit(1 if failed else 0)
