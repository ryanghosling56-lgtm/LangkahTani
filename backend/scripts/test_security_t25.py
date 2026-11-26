"""Uji keamanan TAHAP 25 - Security, Code Quality & Vulnerability Audit.

Mengunci hasil audit T25:
  [A] Security header backend   - nosniff + referrer-policy + x-request-id
  [B] Status auth               - 401 tanpa/token rusak, 422 body invalid
  [C] Authz admin               - user biasa -> endpoint admin DENY (403)
  [D] Kepemilikan lintas-user   - User B tidak bisa baca/hapus data User A
                                  (harvest + conversation), data tetap utuh
  [E] SQL injection             - payload SQL di search/filter/path tidak
                                  mengubah query & tidak bocorkan detail DB
  [F] Validasi input            - panjang/tipe/negative pagination ditolak
                                  atau di-clip dengan konsisten
  [G] XSS renderer frontend    - renderContent meng-escape HTML (node test)
  [H] Kebocoran secret          - nilai secret .env tidak muncul di response
  [I] CORS                      - origin asing tidak mendapat ACAO

Cara jalan (prasyarat: backend :8000 hidup, env Supabase service key):
    cd backend
    API_BASE=http://127.0.0.1:8000 python -X utf8 scripts/test_security_t25.py
"""
import json
import os
import subprocess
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

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
from supabase import create_client

PASS = "T25AuditPass123!"
EMAIL_A = f"t25a-{uuid.uuid4().hex[:8]}@example.com"
EMAIL_B = f"t25b-{uuid.uuid4().hex[:8]}@example.com"
EMAIL_C = f"t25c-{uuid.uuid4().hex[:8]}@example.com"

# String yang TIDAK BOLEH muncul di respons (jejak DB/internal)
LEAK_MARKERS = (
    "syntax error",
    "pg_",
    "postgresql",
    "traceback",
    "supabase.co/rest",
    "sqlstate",
    "stack trace",
)

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail else ""))


def section(title):
    print("\n%s" % title)


def _user_id(created):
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


def login(admin_client, email):
    """Buat user (confirmed) + login -> (uid, token)."""
    created = admin_client.auth.admin.create_user(
        {"email": email, "password": PASS, "email_confirm": True}
    )
    uid = _user_id(created)
    c = create_client(SUPABASE_URL, ANON_KEY)
    sess = c.auth.sign_in_with_password({"email": email, "password": PASS})
    return uid, sess.session.access_token


def get(url, token=None, params=None, headers=None, origin=None):
    h = {}
    if token:
        h["Authorization"] = "Bearer %s" % token
    if origin:
        h["Origin"] = origin
    if headers:
        h.update(headers)
    return httpx.get("%s%s" % (BASE, url), headers=h, params=params, timeout=30)


def post(url, token=None, json=None, content=None, headers=None):
    h = {}
    if token:
        h["Authorization"] = "Bearer %s" % token
    if headers:
        h.update(headers)
    return httpx.post(
        "%s%s" % (BASE, url), headers=h, json=json, content=content, timeout=60
    )


def put(url, token=None, json=None):
    h = {"Authorization": "Bearer %s" % token} if token else {}
    return httpx.put("%s%s" % (BASE, url), headers=h, json=json or {}, timeout=30)


def delete(url, token=None):
    h = {"Authorization": "Bearer %s" % token} if token else {}
    return httpx.delete("%s%s" % (BASE, url), headers=h, timeout=30)


def no_db_leak(resp):
    """True bila body respons tidak membocorkan detail DB/internal."""
    body = (resp.text or "").lower()
    return not any(m in body for m in LEAK_MARKERS)


def main():
    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    uid_a = uid_b = uid_c = tok_a = tok_b = None
    crop_a = harv_a = conv_a = None

    try:
        uid_a, tok_a = login(admin, EMAIL_A)
        uid_b, tok_b = login(admin, EMAIL_B)

        # ================= A. SECURITY HEADER =================
        section("A. Security header backend")
        r = get("/health")
        check("A1 /health 200", r.status_code == 200, "status=%s" % r.status_code)
        check(
            "A2 x-content-type-options: nosniff",
            r.headers.get("x-content-type-options", "").lower() == "nosniff",
        )
        check(
            "A3 referrer-policy terpasang",
            r.headers.get("referrer-policy", "") == "strict-origin-when-cross-origin",
            r.headers.get("referrer-policy", "-"),
        )
        check("A4 x-request-id ada", bool(r.headers.get("x-request-id")))

        # ================= B. STATUS AUTH =================
        section("B. Status auth (401/422)")
        r = get("/api/v1/harvests")
        check("B1 harvests tanpa token -> 401", r.status_code == 401, str(r.status_code))
        r = get("/api/v1/harvests", token="sampah.bukan.token")
        check("B2 token rusak -> 401", r.status_code == 401, str(r.status_code))
        r = post("/api/v1/ai/chat", json={"message": "halo"})
        check("B3 chat valid TANPA token -> 401", r.status_code == 401, str(r.status_code))
        r = post("/api/v1/ai/chat", token=tok_b, json={"message": 123})
        check("B4 chat tipe salah -> 422", r.status_code == 422, str(r.status_code))
        r = post("/api/v1/ai/chat", token=tok_b, json={"message": "x" * 8001})
        check(
            "B5 chat pesan >8000 char -> 422 (tanpa panggil AI)",
            r.status_code == 422,
            str(r.status_code),
        )

        # ================= C. AUTHZ ADMIN =================
        section("C. Authz admin (user biasa -> 403)")
        for path in (
            "/api/v1/admin/stats",
            "/api/v1/admin/metrics",
            "/api/v1/admin/ai/overview",
            "/api/v1/admin/ai/conversations",
            "/api/v1/admin/ai/credentials",
        ):
            r = get(path, token=tok_b)
            check(
                "C user-biasa DENY %s -> 403" % path,
                r.status_code == 403,
                str(r.status_code),
            )
        r = get("/api/v1/admin/stats")
        check("C6 admin tanpa token -> 401", r.status_code == 401, str(r.status_code))

        # ================= D. LINTAS-USER =================
        section("D. Kepemilikan lintas-user (B vs data A)")
        # Panen milik A (insert langsung via service key — fixture uji)
        plant = admin.table("master_plants").select("id").limit(1).execute()
        plant_id = plant.data[0]["id"]
        crop = (
            admin.table("user_crops")
            .insert(
                {
                    "user_id": uid_a,
                    "plant_id": plant_id,
                    "media_tanam": "pot",
                    "luas_lahan": 1,
                    "budget": 100,
                    "status": "growing",
                }
            )
            .execute()
        )
        crop_a = crop.data[0]["id"]
        harv = (
            admin.table("harvest_records")
            .insert(
                {
                    "user_id": uid_a,
                    "user_crop_id": crop_a,
                    "plant_id": plant_id,
                    "quantity": 3,
                    "unit": "kg",
                }
            )
            .execute()
        )
        harv_a = harv.data[0]["id"]

        r = get("/api/v1/harvests/%s" % harv_a, token=tok_a)
        check("D1 A baca panen sendiri -> 200", r.status_code == 200, str(r.status_code))
        r = get("/api/v1/harvests/%s" % harv_a, token=tok_b)
        check("D2 B baca panen A -> 404", r.status_code == 404, str(r.status_code))
        r = put(
            "/api/v1/harvests/%s" % harv_a,
            token=tok_b,
            json={"quantity": 999},
        )
        check("D3 B ubah panen A -> 404", r.status_code == 404, str(r.status_code))
        r = delete("/api/v1/harvests/%s" % harv_a, token=tok_b)
        check("D4 B hapus panen A -> 404", r.status_code == 404, str(r.status_code))
        still = admin.table("harvest_records").select("id").eq("id", harv_a).execute()
        check("D5 panen A tetap ada setelah probe B", len(still.data) == 1)

        # Percakapan milik A
        conv = (
            admin.table("ai_conversations")
            .insert({"user_id": uid_a, "title": "Uji T25", "type": "chat"})
            .execute()
        )
        conv_a = conv.data[0]["id"]
        r = get("/api/v1/ai/conversations/%s" % conv_a, token=tok_a)
        check("D6 A baca percakapan sendiri -> 200", r.status_code == 200, str(r.status_code))
        r = get("/api/v1/ai/conversations/%s" % conv_a, token=tok_b)
        check("D7 B baca percakapan A -> 404", r.status_code == 404, str(r.status_code))
        r = delete("/api/v1/ai/conversations/%s" % conv_a, token=tok_b)
        check("D8 B hapus percakapan A -> 404", r.status_code == 404, str(r.status_code))
        still = admin.table("ai_conversations").select("id").eq("id", conv_a).execute()
        check("D9 percakapan A tetap ada", len(still.data) == 1)

        # ================= E. SQL INJECTION =================
        section("E. SQL injection & input berbahaya")
        sqli = "' OR '1'='1"
        r = get("/api/v1/ai/conversations", token=tok_b, params={"search": sqli})
        check(
            "E1 search SQLi conversations -> 200 tanpa bocor DB",
            r.status_code == 200 and no_db_leak(r),
            "status=%s" % r.status_code,
        )
        if r.status_code == 200:
            try:
                ids = [x.get("user_id") for x in r.json().get("data", [])]
                check(
                    "E2 hasil SQLi conversations hanya milik B",
                    all(x in (None, uid_b) for x in ids),
                    "rows=%d" % len(ids),
                )
            except Exception as e:
                check("E2 parse hasil conversations", False, type(e).__name__)

        r = get("/api/v1/harvests", token=tok_b, params={"crop": sqli})
        check(
            "E3 filter crop SQLi -> 200/4xx tanpa bocor DB",
            r.status_code in (200, 400, 404, 422) and no_db_leak(r),
            "status=%s" % r.status_code,
        )

        # Path injection (kutip & kata SQL di path)
        bad_path = "/api/v1/harvests/x%27%20OR%20%271%27%3D%271"
        r = get(bad_path, token=tok_b)
        check(
            "E4 path SQLi harvest -> 4xx (bukan 500)",
            400 <= r.status_code < 500,
            "status=%s" % r.status_code,
        )
        check("E5 path SQLi tidak bocorkan detail DB", no_db_leak(r))

        r = get("/api/v1/roadmap/crop/%s" % uuid.uuid4().hex, token=tok_b)
        check(
            "E6 roadmap crop id asing -> 4xx/404",
            r.status_code in (400, 404, 422),
            "status=%s" % r.status_code,
        )
        r = get("/api/v1/roadmap/crop/not-a-uuid", token=tok_b)
        check(
            "E7 roadmap crop id rusak -> 4xx (bukan 500)",
            400 <= r.status_code < 500,
            "status=%s" % r.status_code,
        )
        check("E8 roadmap crop id rusak tidak bocor DB", no_db_leak(r))

        # [T25 fix] Endpoint yang DULU 500 pada id bukan-UUID
        r = get("/api/v1/roadmap/template/not-a-uuid", token=tok_b)
        check(
            "E8b template plant_id rusak -> 4xx (bukan 500)",
            400 <= r.status_code < 500,
            "status=%s" % r.status_code,
        )
        r = get("/api/v1/harvests/not-a-uuid", token=tok_b)
        check(
            "E8c harvest id rusak -> 422 (bukan 500)",
            r.status_code == 422,
            "status=%s" % r.status_code,
        )

        # ================= F. VALIDASI INPUT =================
        section("F. Validasi input & pagination")
        r = get("/api/v1/harvests", token=tok_b, params={"limit": 999999})
        ok = r.status_code == 200 and r.json().get("limit", 0) <= 200
        check("F1 limit=999999 di-clip <=200", ok, "status=%s" % r.status_code)
        r = get("/api/v1/harvests", token=tok_b, params={"limit": -5, "offset": -9})
        ok = r.status_code == 200 and r.json().get("offset", -1) == 0
        check("F2 offset negatif di-clip 0", ok, "status=%s" % r.status_code)
        r = get(
            "/api/v1/ai/conversations/%s" % conv_a,
            token=tok_a,
            params={"before": "bukan-tanggal"},
        )
        check("F3 kursor before invalid -> 400", r.status_code == 400, str(r.status_code))
        r = post(
            "/api/v1/harvests",
            token=tok_b,
            json={"user_crop_id": "x" * 32, "quantity": "bukan-angka"},
        )
        check(
            "F4 harvest tipe salah -> 422",
            r.status_code == 422,
            str(r.status_code),
        )

        # Gambar base64 raksasa -> 413 handler chat (validasi SEBELUM
        # rate limit & provider — lihat T23 §H; di sini dibuktikan di server LIVE)
        import base64 as _b64

        big_b64 = _b64.b64encode(os.urandom(9 * 1024 * 1024)).decode()
        r = post(
            "/api/v1/ai/chat",
            token=tok_b,
            json={"message": "cek ukuran", "image_base64": big_b64, "image_mime": "image/jpeg"},
        )
        check(
            "F5 gambar base64 9MB -> 413 (batas handler)",
            r.status_code == 413 and "8MB" in (r.json().get("detail") or ""),
            "status=%s" % r.status_code,
        )

        # ================= G. XSS RENDERER =================
        section("G. XSS renderer frontend (renderContent)")
        node = "node"
        test_file = os.path.join(REPO, "t25_xss_node.mts")
        try:
            subprocess.run([node, "--version"], capture_output=True, check=True)
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(
                    "import { renderContent } from './frontend/utils/renderContent.ts'\n"
                    "const evil = renderContent('Halo <img src=x onerror=alert(1)> "
                    "<script>alert(2)</script>')\n"
                    "const bad = /<img|<script/i.test(evil)\n"
                    "const bold = renderContent('**teks <b>x</b>**')\n"
                    "const boldOk = bold.includes('<strong') && !bold.includes('<b>')\n"
                    "console.log(JSON.stringify({ bad, boldOk }))\n"
                )
            p = subprocess.run(
                [node, test_file],
                capture_output=True,
                text=True,
                timeout=60,
                cwd=REPO,
            )
            out = json.loads((p.stdout or "{}").strip().splitlines()[-1])
            check("G1 tag HTML di-escape (tidak dieksekusi)", not out.get("bad"), p.returncode)
            check("G2 markdown **bold** tetap dirender", bool(out.get("boldOk")))
        except FileNotFoundError:
            check("G1 renderContent escape (SKIP: node tak ada)", True, "skip")
            check("G2 markdown bold (SKIP: node tak ada)", True, "skip")
        except Exception as e:
            check("G1 renderContent escape", False, "%s: %s" % (type(e).__name__, e))
        finally:
            if os.path.exists(test_file):
                os.remove(test_file)

        # ================= H. KEBOCORAN SECRET =================
        section("H. Secret tidak bocor di response publik")
        secret_vars = [
            "GEMINI_API_KEY",
            "GEMINI_API_KEY_2",
            "GEMINI_API_KEY_3",
            "GROQ_API_KEY",
            "GROQ_API_KEY_2",
            "OPENROUTER_API_KEY",
            "OPENROUTER_API_KEY_2",
            "RESEND_API_KEY",
            "SUPABASE_SERVICE_ROLE_KEY",
            "AI_CREDENTIAL_SECRET",
        ]
        values = {k: os.getenv(k, "") for k in secret_vars}
        values = {k: v for k, v in values.items() if len(v) >= 10}
        probe_paths = ["/", "/health", "/docs", "/openapi.json"]
        leaked = []
        for path in probe_paths:
            r = get(path)
            body = r.text or ""
            for k, v in values.items():
                if v in body:
                    leaked.append(k)
        check(
            "H1 nilai secret .env tidak ada di response publik",
            not leaked,
            "bocor: %s" % ",".join(sorted(set(leaked))) if leaked else "bersih",
        )
        # Endpoint admin tetap menolak anonim (tanpa info internal)
        r = get("/api/v1/admin/ai/credentials")
        check(
            "H2 /admin/ai/credentials anonim -> 401 tanpa data",
            r.status_code == 401 and "key_masked" not in (r.text or ""),
            str(r.status_code),
        )

        # ================= I. CORS =================
        section("I. CORS")
        r = get("/health", origin="https://evil.example.com")
        check(
            "I1 origin asing TIDAK dapat access-control-allow-origin",
            "access-control-allow-origin" not in {k.lower() for k in r.headers},
            r.headers.get("access-control-allow-origin", "-"),
        )
        r = get("/health", origin="http://localhost:3000")
        check(
            "I2 origin dev (localhost:3000) dapat ACAO",
            r.headers.get("access-control-allow-origin") in ("http://localhost:3000", "*"),
            r.headers.get("access-control-allow-origin", "-"),
        )

        # ================= SQLi via endpoint ADMIN (dipromosikan sementara) =================
        section("E9-E11. SQLi pencarian admin (role dipromosikan sementara)")
        promoted = False
        try:
            admin.table("user_profiles").update({"role": "admin"}).eq(
                "user_id", uid_b
            ).execute()
            prof = (
                admin.table("user_profiles")
                .select("role")
                .eq("user_id", uid_b)
                .execute()
            )
            promoted = bool(prof.data) and prof.data[0].get("role") == "admin"
            check("E9 promosi role admin B berhasil", promoted)
            if promoted:
                r = get(
                    "/api/v1/admin/ai/conversations",
                    token=tok_b,
                    params={"search": sqli + ";--"},
                )
                check(
                    "E10 search SQLi admin conversations -> 200/4xx tanpa bocor",
                    r.status_code in (200, 400, 404, 422) and no_db_leak(r),
                    "status=%s" % r.status_code,
                )
                # [T25 §9] Pencarian kata BIASA dulu selalu 500 (pola %...%
                # tak ter-encode -> Cloudflare 1101) — kini wajib 200.
                r = get(
                    "/api/v1/admin/ai/conversations",
                    token=tok_b,
                    params={"search": "panen"},
                )
                check(
                    "E11 pencarian kata biasa (admin) -> 200",
                    r.status_code == 200 and no_db_leak(r),
                    "status=%s" % r.status_code,
                )
                r = get(
                    "/api/v1/admin/ai/conversations",
                    token=tok_b,
                    params={"search": "x" * 500},
                )
                ok = no_db_leak(r) and r.status_code < 500
                check("E12 search raksasa admin di-cap (tanpa 500/leak)", ok,
                      "status=%s" % r.status_code)
                r = get("/api/v1/admin/ai/conversations/not-a-uuid", token=tok_b)
                check(
                    "E13 admin conv detail id rusak -> 422 (bukan 500)",
                    r.status_code == 422,
                    "status=%s" % r.status_code,
                )

                # ============ J. Fungsionalitas endpoint role admin ============
                # [T25 §9] BUG FIX: dulu asyncio.to_thread(async def) membuat
                # koreutin tak pernah di-await -> endpoint SELALU 200 tapi
                # role tidak pernah berubah. Kini wajib benar-benar update.
                section("J. Endpoint role admin (bug to_thread fixed)")
                uid_c, tok_c = login(admin, EMAIL_C)
                r = httpx.patch(
                    "%s/api/v1/admin/users/%s/role" % (BASE, uid_c),
                    headers={"Authorization": "Bearer %s" % tok_b},
                    json={"role": "admin"},
                    timeout=30,
                )
                check("J1 PATCH role user -> admin = 200", r.status_code == 200,
                      "status=%s" % r.status_code)
                row = (admin.table("user_profiles").select("role")
                       .eq("user_id", uid_c).execute().data)
                check("J2 role BENAR-BENAR berubah di DB (admin)",
                      bool(row) and row[0].get("role") == "admin",
                      str(row))
                r = httpx.patch(
                    "%s/api/v1/admin/users/%s/role" % (BASE, uid_c),
                    headers={"Authorization": "Bearer %s" % tok_b},
                    json={"role": "user"},
                    timeout=30,
                )
                row = (admin.table("user_profiles").select("role")
                       .eq("user_id", uid_c).execute().data)
                check("J3 PATCH kembali user -> 200 & DB=user",
                      r.status_code == 200 and row and row[0].get("role") == "user",
                      "status=%s role=%s" % (r.status_code, row))
                r = httpx.patch(
                    "%s/api/v1/admin/users/%s/role" % (BASE, uuid.uuid4()),
                    headers={"Authorization": "Bearer %s" % tok_b},
                    json={"role": "admin"},
                    timeout=30,
                )
                check("J4 target tidak ada -> 404 (bukan sukses palsu)",
                      r.status_code == 404, "status=%s" % r.status_code)
                r = httpx.patch(
                    "%s/api/v1/admin/users/bukan-uuid/role" % BASE,
                    headers={"Authorization": "Bearer %s" % tok_b},
                    json={"role": "admin"},
                    timeout=30,
                )
                check("J5 user_id bukan UUID -> 422", r.status_code == 422,
                      "status=%s" % r.status_code)
                r = httpx.patch(
                    "%s/api/v1/admin/users/%s/role" % (BASE, uid_c),
                    headers={"Authorization": "Bearer %s" % tok_b},
                    json={"role": "super_admin"},
                    timeout=30,
                )
                check("J6 role tak diizinkan (super_admin) -> 400",
                      r.status_code == 400, "status=%s" % r.status_code)
        finally:
            if promoted:
                admin.table("user_profiles").update({"role": "user"}).eq(
                    "user_id", uid_b
                ).execute()

    finally:
        # ================= PBERSIHAN =================
        try:
            if harv_a:
                admin.table("harvest_records").delete().eq("id", harv_a).execute()
        except Exception:
            pass
        try:
            if crop_a:
                admin.table("user_crops").delete().eq("id", crop_a).execute()
        except Exception:
            pass
        try:
            if conv_a:
                admin.table("ai_conversations").delete().eq("id", conv_a).execute()
        except Exception:
            pass
        for uid in (uid_a, uid_b, uid_c):
            if uid:
                try:
                    admin.auth.admin.delete_user(uid)
                except Exception:
                    pass

    # ================= RINGKASAN =================
    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    print("\n" + "=" * 60)
    print("HASIL: %d/%d PASS" % (passed, total))
    if passed != total:
        print("GAGAL:")
        for name, ok, detail in results:
            if not ok:
                print("  - %s %s" % (name, ("[%s]" % detail) if detail else ""))
    print("=" * 60)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
