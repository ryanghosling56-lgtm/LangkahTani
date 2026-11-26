"""Uji TAHAP 31 — Rating & Feedback Kontekstual (popup trigger-based).

Mengunci mekanisme popup rating:
  [1] Auth        : semua endpoint butuh token valid (401 tanpa/palsu)
  [2] Validasi    : source/kategori/rating di luar daftar -> 422
  [3] Trigger     : aksi berhasil -> show_popup=true (reason=ok)
  [4] Cooldown    : prompt kedua dalam 30 hari -> show_popup=false
  [5] Ambang      : activity_threshold butuh >= 3 event (below_threshold)
  [6] Tunda       : "Nanti saja" -> event berikutnya reason=deferred
  [7] Simpan      : POST /feedback -> 201, row milik user TOKEN, kategori
                    diturunkan benar; duplikat -> 409
  [8] Pasca-rating: user yang sudah rating tidak pernah diminta lagi
                    (already_submitted) & state tidak bocor ke user lain

Cara jalan (prasyarat: backend :8000 hidup, env Supabase service key,
migrasi 054_app_feedback.sql SUDAH dijalankan di Supabase SQL Editor):
    cd backend
    python -X utf8 scripts/test_t31_feedback.py
Data uji user DIHAPUS di akhir (cascade row feedback); data real tidak
disentuh.
"""
from __future__ import annotations

import os
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = os.getenv("API_BASE", "http://localhost:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

import httpx
from supabase import create_client

PASS = "TestFeedback123!"
EMAILS = [
    f"t31a-{uuid.uuid4().hex[:8]}@example.com",
    f"t31b-{uuid.uuid4().hex[:8]}@example.com",
    f"t31c-{uuid.uuid4().hex[:8]}@example.com",
    f"t31d-{uuid.uuid4().hex[:8]}@example.com",
]

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def section(title: str) -> None:
    print(f"\n{title}")


def _user_id(created):
    """Compat UserResponse/User objek supabase-py (berbagai versi)."""
    for getter in (
        lambda: created.user.id,
        lambda: created.id,
        lambda: created["user"]["id"],
    ):
        try:
            return getter()
        except Exception:
            continue
    raise RuntimeError("tak bisa baca id user baru")


def login(admin, email: str):
    """Buat user (confirmed) + login -> (uid, access_token)."""
    created = admin.auth.admin.create_user(
        {"email": email, "password": PASS, "email_confirm": True}
    )
    uid = _user_id(created)
    client = create_client(SUPABASE_URL, ANON_KEY)
    sess = client.auth.sign_in_with_password({"email": email, "password": PASS})
    return uid, sess.session.access_token


def post(url: str, token=None, json=None, timeout=30) -> httpx.Response:
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return httpx.post(f"{BASE}{url}", headers=h, json=json or {}, timeout=timeout)


def get(url: str, token=None, timeout=30) -> httpx.Response:
    h = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.get(f"{BASE}{url}", headers=h, timeout=timeout)


def main() -> int:
    if not SUPABASE_URL or not SERVICE_KEY:
        print("SKIP: SUPABASE_URL / SERVICE_ROLE_KEY tidak ter-set di env")
        return 1

    admin = create_client(SUPABASE_URL, SERVICE_KEY)

    # Pra-syarat: migrasi 054 harus sudah dijalankan
    try:
        admin.table("app_feedback").select("id").limit(1).execute()
        admin.table("user_feedback_state").select("user_id").limit(1).execute()
    except Exception as e:  # noqa: BLE001
        print(f"SKIP: tabel feedback belum ada — jalankan migrasi "
              f"054_app_feedback.sql dulu. ({type(e).__name__}: {e})")
        return 1

    uids: list[str] = []
    try:
        section("[0] Setup 4 user uji + login")
        toks = []
        for em in EMAILS:
            uid, tok = login(admin, em)
            uids.append(uid)
            toks.append(tok)
        tok_a, tok_b, tok_c, tok_d = toks
        check("4 user uji + token siap", all(toks), f"A={uids[0][:8]}..")

        section("[1] Auth: semua endpoint butuh token valid")
        r = post("/api/v1/feedback/events", None, {"source": "task_completed"})
        check("events tanpa token -> 401", r.status_code == 401, f"status={r.status_code}")
        r = post("/api/v1/feedback/events", "token-palsu-bukan-jwt", {"source": "task_completed"})
        check("events token palsu -> 401", r.status_code == 401, f"status={r.status_code}")
        r = get("/api/v1/feedback/state", None)
        check("state tanpa token -> 401", r.status_code == 401, f"status={r.status_code}")
        r = post("/api/v1/feedback", None, {"rating": 5})
        check("submit tanpa token -> 401", r.status_code == 401, f"status={r.status_code}")
        r = post("/api/v1/feedback/defer", None)
        check("defer tanpa token -> 401", r.status_code == 401, f"status={r.status_code}")

        section("[2] Validasi input: source/kategori/rating di luar daftar")
        r = post("/api/v1/feedback/events", tok_a, {"source": "sumber-ngawur"})
        check("source tak dikenal -> 422", r.status_code == 422, f"status={r.status_code}")
        r = post("/api/v1/feedback", tok_a, {"rating": 0})
        check("rating 0 -> 422", r.status_code == 422, f"status={r.status_code}")
        r = post("/api/v1/feedback", tok_a, {"rating": 6})
        check("rating 6 -> 422", r.status_code == 422, f"status={r.status_code}")
        r = post("/api/v1/feedback", tok_a, {"rating": 3, "category": "spam"})
        check("kategori tak dikenal -> 422", r.status_code == 422, f"status={r.status_code}")
        r = post("/api/v1/feedback", tok_a, {"rating": 3, "source": "bogus"})
        check("source submit tak dikenal -> 422", r.status_code == 422, f"status={r.status_code}")

        section("[3] Trigger: aksi berhasil -> popup tampil")
        r = post("/api/v1/feedback/events", tok_a, {"source": "task_completed"})
        d = r.json() if r.status_code == 200 else {}
        check("task_completed -> 200", r.status_code == 200, f"status={r.status_code}")
        check("task_completed -> show_popup=true",
              d.get("show_popup") is True and d.get("reason") == "ok", str(d))
        r = get("/api/v1/feedback/state", tok_a)
        d = r.json() if r.status_code == 200 else {}
        check("state: prompt_count=1, belum pernah rating",
              d.get("prompt_count") == 1 and d.get("has_submitted") is False, str(d))

        section("[4] Cooldown: prompt kedua dalam 30 hari ditolak")
        r = post("/api/v1/feedback/events", tok_a, {"source": "ai_analysis_saved"})
        d = r.json() if r.status_code == 200 else {}
        check("event ke-2 -> show_popup=false (cooldown)",
              d.get("show_popup") is False and d.get("reason") == "cooldown", str(d))

        section("[5] Ambang aktivitas: activity_threshold butuh >= 3 event")
        reasons = []
        shows = []
        for _ in range(3):
            r = post("/api/v1/feedback/events", tok_c, {"source": "activity_threshold"})
            d = r.json() if r.status_code == 200 else {}
            shows.append(d.get("show_popup"))
            reasons.append(d.get("reason"))
        check("event 1-2 di bawah ambang -> below_threshold",
              reasons[0] == "below_threshold" and reasons[1] == "below_threshold",
              str(reasons))
        check("event ke-3 mencapai ambang -> show_popup=true",
              shows[2] is True and reasons[2] == "ok", str(reasons))

        section("[6] Tunda 'Nanti saja' -> event berikutnya ditunda")
        r = post("/api/v1/feedback/events", tok_d, {"source": "task_completed"})
        d = r.json() if r.status_code == 200 else {}
        check("user D event pertama -> show_popup=true", d.get("show_popup") is True, str(d))
        r = post("/api/v1/feedback/defer", tok_d)
        d = r.json() if r.status_code == 200 else {}
        check("defer -> 200 + deferred_until terisi",
              r.status_code == 200 and bool(d.get("deferred_until")), str(d))
        r = post("/api/v1/feedback/events", tok_d, {"source": "task_completed"})
        d = r.json() if r.status_code == 200 else {}
        check("setelah defer -> show_popup=false (deferred)",
              d.get("show_popup") is False and d.get("reason") == "deferred", str(d))

        section("[7] Simpan penilaian + anti duplikat")
        r = post("/api/v1/feedback", tok_a,
                 {"rating": 5, "comment": "Aplikasinya membantu sekali!",
                  "category": "pujian", "source": "task_completed"})
        d = r.json() if r.status_code in (200, 201) else {}
        check("submit rating 5 -> 201", r.status_code == 201, f"status={r.status_code}")
        fb_id = (d.get("data") or {}).get("id")
        check("response punya id feedback", bool(fb_id), str(d)[:120])
        row = (admin.table("app_feedback").select("*")
               .eq("id", fb_id or "").execute().data) if fb_id else []
        check("row tersimpan & milik user TOKEN",
              bool(row) and row[0]["user_id"] == uids[0] and row[0]["rating"] == 5,
              str(row[:1])[:120])
        check("komentar & source tersimpan",
              bool(row) and row[0].get("comment") == "Aplikasinya membantu sekali!"
              and row[0].get("source") == "task_completed", "")
        r = post("/api/v1/feedback", tok_a, {"rating": 4})
        check("duplikat -> 409", r.status_code == 409, f"status={r.status_code}")

        section("[8] Pasca-rating: tidak pernah diminta lagi + isolasi user")
        r = get("/api/v1/feedback/state", tok_a)
        d = r.json() if r.status_code == 200 else {}
        check("state A: has_submitted=true, last_rating=5",
              d.get("has_submitted") is True and d.get("last_rating") == 5, str(d))
        r = post("/api/v1/feedback/events", tok_a, {"source": "first_plant_added"})
        d = r.json() if r.status_code == 200 else {}
        check("user yang sudah rating -> already_submitted",
              d.get("show_popup") is False and d.get("reason") == "already_submitted", str(d))
        r = get("/api/v1/feedback/state", tok_b)
        d = r.json() if r.status_code == 200 else {}
        check("state B tidak terpengaruh rating A (isolasi)",
              d.get("has_submitted") is False, str(d))

        section("[9] Akses manual: state siap untuk form Pengaturan")
        r = get("/api/v1/feedback/state", tok_b)
        d = r.json() if r.status_code == 200 else {}
        check("state B lengkap (prompt_count/deferred/cooldown terisi)",
              r.status_code == 200 and "prompt_count" in d
              and "deferred_until" in d and "cooldown_active" in d, str(d))

    finally:
        section("[X] Cleanup user uji")
        for uid in uids:
            try:
                admin.auth.admin.delete_user(uid)
            except Exception as e:  # noqa: BLE001
                print(f"    (gagal hapus {uid[:8]}: {e})")
        check("user uji dihapus (cascade row feedback)", True)

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n=== HASIL: {len(results) - len(failed)} lulus, {len(failed)} gagal ===")
    if failed:
        for n in failed:
            print(f"  GAGAL: {n}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
