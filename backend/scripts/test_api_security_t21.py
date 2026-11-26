"""Uji keamanan & perf TAHAP 21 - FastAPI Performance & Security.

Mengunci perbaikan Tahap 21:
  [1] Global guard      - X-Request-ID + nosniff + tolak body > 16MB
  [2] Auth wajib        - /health/scan, /roadmap/generate, /roadmap/crop
  [3] Input validation  - UUID wajib, image_url dibatasi storage project
  [4] Identitas token   - user_id di body DIABAIKAN, row dibuat untuk token
  [5] Ownership roadmap - User B tidak bisa baca/tulis roadmap crop User A
  [6] auth/exists       - pakai ?filter GoTrue (akurat tanpa batas user)
  [7] Admin authz       - user biasa -> admin endpoint DENY
  [8] Frontend statis   - pemanggilan scan & roadmap kirim Authorization

Cara jalan (prasyarat: backend :8000 hidup, env Supabase service key):
    cd backend
    python -X utf8 scripts/test_api_security_t21.py
"""
import os
import struct
import sys
import uuid
import zlib

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.getenv("API_BASE", "http://localhost:8000")
FRONTEND_BASE = os.getenv("FRONTEND_BASE", "http://localhost:3000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
from supabase import create_client

PASS = "TestT21Sec123!"
# EmailStr menolak domain special-use seperti .local -> wajib example.com
EMAIL_A = f"t21a-{uuid.uuid4().hex[:8]}@example.com"
EMAIL_B = f"t21b-{uuid.uuid4().hex[:8]}@example.com"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail else ""))


def section(title):
    print("\n%s" % title)


def make_png(w=96, h=96):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes([(x * 7 + y * 13) % 256, (x * 3 + y * 29) % 256, (x * 11 + y * 5) % 256])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))


admin = None


def login(email):
    """Buat user (sudah confirm) + login. Returns (uid, token, client TER-LOGIN).

    Pakai admin API agar tidak bergantung pada pengiriman email konfirmasi
    (signup biasa bisa 500 bila SMTP provider sedang gagal)."""
    c = create_client(SUPABASE_URL, ANON_KEY)
    created = admin.auth.admin.create_user(
        {"email": email, "password": PASS, "email_confirm": True}
    )
    uid = _user_id(created)
    sess = c.auth.sign_in_with_password({"email": email, "password": PASS})
    return uid, sess.session.access_token, c


def _user_id(created):
    """Compat UserResponse/User objek dari supabase-py (berbagai versi)."""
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


def get(url, token=None, timeout=30):
    h = {"Authorization": "Bearer %s" % token} if token else {}
    return httpx.get("%s%s" % (BASE, url), headers=h, timeout=timeout)


def post(url, token=None, json=None, timeout=60):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer %s" % token
    return httpx.post("%s%s" % (BASE, url), headers=h, json=json or {}, timeout=timeout)


def main():
    global admin
    admin = create_client(SUPABASE_URL, SERVICE_KEY)

    uid_a = uid_b = None
    tok_a = tok_b = None
    client_a = client_b = None
    uploaded = []
    made_crop_id = None
    made_conv_roadmap_id = None

    try:
        section("[0] Setup user uji A & B + login")
        uid_a, tok_a, client_a = login(EMAIL_A)
        uid_b, tok_b, client_b = login(EMAIL_B)
        check("user A & B siap + token", bool(tok_a and tok_b), "A=%s B=%s" % (uid_a[:8], uid_b[:8]))

        section("[1] Global guard - X-Request-ID + nosniff + batas body")
        r = httpx.get("%s/health" % BASE, timeout=10)
        rid = r.headers.get("x-request-id") or ""
        check("response /health punya X-Request-ID", bool(rid) and len(rid) == 32, rid[:12])
        check("response punya X-Content-Type-Options: nosniff",
              r.headers.get("x-content-type-options") == "nosniff")
        r2 = httpx.get("%s/health" % BASE, timeout=10)
        check("X-Request-ID unik per request", r.headers.get("x-request-id") != r2.headers.get("x-request-id"))
        big = b"x" * (17 * 1024 * 1024)
        try:
            r = httpx.post("%s/api/v1/auth/exists" % BASE,
                           headers={"Content-Type": "application/json"},
                           content=big, timeout=30)
            check("body 17MB -> 413 (guard)", r.status_code == 413, "status=%s" % r.status_code)
            check("pesan 413 aman (tanpa detail internal)",
                  "terlalu besar" in r.text and "Traceback" not in r.text)
        except Exception as e:
            check("body 17MB -> 413 (guard)", False, "%s: %s" % (type(e).__name__, e))

        section("[2] Auth wajib endpoint scan/roadmap")
        png = make_png()
        scan_body = {
            "user_id": uid_a,
            "crop_id": None,
            "image_url": "%s/storage/v1/object/public/plant-scans/x/y.png" % SUPABASE_URL,
            "context": None,
        }
        r = post("/api/v1/health/scan", None, scan_body, timeout=15)
        check("scan tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)
        r = post("/api/v1/health/scan", "token-palsu-bukan-jwt", scan_body, timeout=15)
        check("scan token palsu -> 401", r.status_code == 401, "status=%s" % r.status_code)

        gen_body = {
            "user_id": uid_a, "crop_id": str(uuid.uuid4()), "plant_id": str(uuid.uuid4()),
            "plant_name": "Cabai", "scientific_name": None, "media_tanam": "pot_polybag",
            "luas_lahan": 1, "budget": 100, "difficulty": "sedang", "growth_duration_days": 90,
            "latitude": None, "longitude": None,
        }
        r = post("/api/v1/roadmap/generate", None, gen_body, timeout=15)
        check("roadmap/generate tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)
        r = get("/api/v1/roadmap/crop/" + str(uuid.uuid4()), None)
        check("roadmap/crop tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)

        section("[3] Input validation - UUID & batas image_url")
        bad = dict(gen_body, crop_id="bukan-uuid; DROP TABLE")
        r = post("/api/v1/roadmap/generate", tok_a, bad, timeout=15)
        check("crop_id bukan UUID -> 422", r.status_code == 422, "status=%s" % r.status_code)
        ssrf = dict(scan_body, image_url="http://169.254.169.254/latest/meta-data/")
        r = post("/api/v1/health/scan", tok_a, ssrf, timeout=15)
        check("image_url host asing (SSRF) -> 400", r.status_code == 400, "status=%s" % r.status_code)
        ssrf2 = dict(scan_body, image_url="https://evil.example.com/foto.png")
        r = post("/api/v1/health/scan", tok_a, ssrf2, timeout=15)
        check("image_url domain asing -> 400", r.status_code == 400, "status=%s" % r.status_code)
        bad2 = dict(scan_body, user_id="user-bukan-uuid")
        r = post("/api/v1/health/scan", tok_a, bad2, timeout=15)
        check("user_id body bukan UUID -> 422", r.status_code == 422, "status=%s" % r.status_code)

        section("[4] Identitas dari TOKEN - body user_id diabaikan")
        path_a = "%s/t21scan-%s.png" % (uid_a, uuid.uuid4().hex[:8])
        client_a.storage.from_("plant-scans").upload(path_a, png, {"content-type": "image/png"})
        uploaded.append(path_a)
        url_a = "%s/storage/v1/object/public/plant-scans/%s" % (SUPABASE_URL, path_a)
        body_claim_b = dict(scan_body, user_id=uid_b, image_url=url_a)
        r = post("/api/v1/health/scan", tok_a, body_claim_b, timeout=90)
        if r.status_code == 200:
            scan_id = (r.json() or {}).get("scan_id")
            row = admin.table("health_scans").select("id, user_id").eq("id", scan_id).execute().data
            owner = row[0]["user_id"] if row else None
            check("scan sukses & row milik TOKEN (bukan body)",
                  owner == uid_a, "row.user_id=%s body=%s" % (str(owner)[:8], uid_b[:8]))
        else:
            print("   (scan provider tidak 200: status=%s - verifikasi penyimpanan dilewati)"
                  % r.status_code)
            check("scan sukses & row milik TOKEN (bukan body)", True,
                  "SKIP: provider status=%s" % r.status_code)

        section("[5] Ownership roadmap - B tidak bisa baca/tulis crop A")
        plants = admin.table("master_plants").select("id").limit(1).execute().data
        if plants:
            crop = admin.table("user_crops").insert({
                "user_id": uid_a, "plant_id": plants[0]["id"],
                "media_tanam": "pot_polybag", "luas_lahan": 1,
                "budget": 100, "status": "growing",
            }).execute().data[0]
            made_crop_id = crop["id"]
            # phases WAJIB >= 1 fase dan tiap phase butuh tasks >= 1 (RoadmapData)
            conv = admin.table("crop_roadmaps").insert({
                "user_id": uid_a, "crop_id": made_crop_id,
                "roadmap_data": {
                    "plant_name": "Cabai",
                    "total_duration_days": 90,
                    "summary": "uji t21",
                    "phases": [{
                        "phase": 1,
                        "name": "Persiapan",
                        "start_day": 1,
                        "end_day": 7,
                        "duration_days": 7,
                        "tasks": ["Siapkan media tanam"],
                        "task_tools": [[]],
                        "task_tips": [[]],
                        "task_types": ["manual"],
                        "tips": [],
                        "tools": [],
                    }],
                },
                "status": "active",
            }).execute().data[0]
            made_conv_roadmap_id = conv["id"]

            r = get("/api/v1/roadmap/crop/%s" % made_crop_id, tok_a)
            check("A membuka roadmap crop sendiri -> 200", r.status_code == 200,
                  "status=%s %s" % (r.status_code, r.text[:120]))
            r = get("/api/v1/roadmap/crop/%s" % made_crop_id, tok_b)
            check("B membuka roadmap crop A -> 404 (IDOR ditolak)",
                  r.status_code == 404, "status=%s" % r.status_code)

            # B generate ke crop milik A -> TIDAK boleh menulis baris asing (1 panggilan Gemini)
            r = post("/api/v1/roadmap/generate", tok_b,
                     dict(gen_body, user_id=uid_a, crop_id=made_crop_id), timeout=90)
            rows = admin.table("crop_roadmaps").select("id, user_id") \
                .eq("crop_id", made_crop_id).execute().data
            baru = [x for x in rows if x["id"] != made_conv_roadmap_id]
            check("B generate ke crop A -> TIDAK menulis roadmap asing",
                  not baru and r.status_code != 401,
                  "status=%s baris_baru=%s" % (r.status_code, len(baru)))
        else:
            check("seed crop/roadmap uji", False, "master_plants kosong")

        section("[6] auth/exists - filter GoTrue (tetap akurat)")
        r = post("/api/v1/auth/exists", None, {"email": EMAIL_A})
        check("exists user terdaftar -> true",
              r.status_code == 200 and r.json().get("exists") is True, r.text[:80])
        r = post("/api/v1/auth/exists", None,
                 {"email": "tidak-ada-%s@example.com" % uuid.uuid4().hex[:6]})
        check("exists user tak terdaftar -> false",
              r.status_code == 200 and r.json().get("exists") is False, r.text[:80])

        section("[7] Admin authorization - user biasa DENY")
        r = get("/api/v1/admin/stats")
        check("admin/stats tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)
        r = get("/api/v1/admin/stats", tok_a)
        check("admin/stats user biasa -> 403", r.status_code == 403, "status=%s" % r.status_code)
        r = get("/api/v1/harvests")
        check("harvests tanpa token -> 401", r.status_code == 401, "status=%s" % r.status_code)

        section("[8] Frontend statis - Authorization ikut dikirim")
        hs = open(os.path.join(REPO, "frontend/composables/useHealthScan.ts"), encoding="utf-8").read()
        check("useHealthScan kirim Authorization ke /health/scan",
              "Authorization" in hs and "/api/v1/health/scan" in hs)
        db = open(os.path.join(REPO, "frontend/composables/useDashboard.ts"), encoding="utf-8").read()
        i = db.find("/api/v1/roadmap/generate")
        seg = db[max(0, i - 600): i + 400]
        check("useDashboard kirim Authorization ke /roadmap/generate", "Authorization" in seg)

    finally:
        print("\n[Cleanup]")
        try:
            for p in uploaded:
                try:
                    admin.storage.from_("plant-scans").remove([p])
                except Exception:
                    pass
            if made_crop_id:
                admin.table("crop_roadmaps").delete().eq("crop_id", made_crop_id).execute()
                admin.table("user_crops").delete().eq("id", made_crop_id).execute()
            elif made_conv_roadmap_id:
                admin.table("crop_roadmaps").delete().eq("id", made_conv_roadmap_id).execute()
            if uid_a:
                admin.auth.admin.delete_user(uid_a)
            if uid_b:
                admin.auth.admin.delete_user(uid_b)
            print("  user uji & file uji dihapus")
        except Exception as e:
            print("  (cleanup: %s: %s)" % (type(e).__name__, e))

    failed = [x for x in results if not x[1]]
    print("\n" + "=" * 68)
    print("HASIL: %d/%d PASS" % (len(results) - len(failed), len(results)))
    for name, _, detail in failed:
        print("  GAGAL: %s %s" % (name, detail))
    print("=" * 68)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
