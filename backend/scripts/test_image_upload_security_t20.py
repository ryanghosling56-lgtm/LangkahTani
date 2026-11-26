"""Uji keamanan TAHAP 20 — Image Storage & Upload Security (Chat AI).

Kenapa skrip ini ada
--------------------
Mengunci semua perbaikan Tahap 20:
  [1] Signature sniff (magic bytes) — §2
  [2] Schema ChatRequest — MIME allowlist + bentuk image_path
  [3] Kepemilikan path storage (unit) — §8 (User A -> foto User B = DENY)
  [4] Endpoint live DENY (D/E/F/G/H/I/J) — otoritas backend §13
  [5] Endpoint live ACCEPT — gambar valid lolos sampai tahap meta (§13 A/B/C)
  [6] Storage RLS live — B tidak bisa tulis/hapus folder A (butuh migrasi 046)
  [7] §11 — hapus conversation ikut membersihkan object storage
  [8] Frontend statis + browser — ext dari sniff (bukan nama file), composer
      menolak executable menyamar & menampilkan preview foto valid (§18)

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome +
playwright Python, env Supabase service key):
    cd backend
    python -X utf8 scripts/test_image_upload_security_t20.py
Data uji user DIHAPUS di akhir; file uji di storage ikut dibersihkan.
"""
import base64
import os
import struct
import sys
import uuid
import zlib
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # backend/ -> import app
BASE = os.getenv("API_BASE", "http://localhost:8000")
FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

REPO = Path(__file__).resolve().parents[2]

import httpx
from supabase import create_client

PASS = "TestT20Image123!"
EMAIL_A = f"t20a-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
EMAIL_B = f"t20b-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def section(title: str) -> None:
    print(f"\n{title}")


# ============================================================
# Pembuat byte gambar valid (tanpa Pillow)
# ============================================================
def make_png(w: int = 96, h: int = 96) -> bytes:
    """PNG RGB valid dgn piksel noise — ukuran >> 1024 byte (min backend)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter type 0
        for x in range(w):
            raw += bytes([(x * 7 + y * 13) % 256, (x * 3 + y * 29) % 256, (x * 11 + y * 5) % 256])
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


EXE_BYTES = b"MZ\x90\x00" + b"\x00" * 1200          # executable menyamar
HTML_BYTES = b"<html><script>alert(1)</script>" + b" " * 1200
GARBAGE_BYTES = bytes(range(256)) * 6                # tanpa signature valid
GIF_BYTES = b"GIF89a" + b"\x00" * 1200


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def chat_payload(**kw) -> dict:
    base = {"message": "cek", "mode": "otomatis"}
    base.update(kw)
    return base


def post_chat(token: str | None, payload: dict) -> httpx.Response:
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return httpx.post(f"{BASE}/api/v1/ai/chat", headers=h, json=payload, timeout=60)


def login(anon, email: str) -> tuple[str, str]:
    """ signup + confirm + login -> (user_id, access_token) """
    su = anon.auth.sign_up({"email": email, "password": PASS})
    uid = su.user.id
    admin.auth.admin.update_user_by_id(uid, {"email_confirm": True})
    sess = anon.auth.sign_in_with_password({"email": email, "password": PASS})
    return uid, sess.session.access_token


def storage_upload(client, path: str, data: bytes, ctype: str) -> tuple[bool, str]:
    """Upload ke plant-scans — kompatibel dgn sukses (dict) / gagal (exception)."""
    try:
        # CATATAN: jangan kirim upsert=bool — supabase-py meneruskannya sebagai
        # header httpx (harus str) -> AttributeError 'bool' object has no attribute
        # 'encode'. Default upload = tanpa overwrite (upsert false) ✓
        res = client.storage.from_("plant-scans").upload(
            path, data, {"content-type": ctype}
        )
        if isinstance(res, tuple) and len(res) == 2 and res[1]:
            return False, str(res[1])[:160]
        return True, ""
    except Exception as e:  # APIError / StorageException / ...
        return False, str(e)[:160]


def storage_remove(client, paths: list[str]) -> tuple[bool, str]:
    try:
        res = client.storage.from_("plant-scans").remove(paths)
        if isinstance(res, tuple) and len(res) == 2 and res[1]:
            return False, str(res[1])[:160]
        return True, ""
    except Exception as e:
        return False, str(e)[:160]


def main() -> int:
    from app.services.ai import image_guard
    from app.schemas.chat import ChatRequest

    global admin
    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)

    uid_a = uid_b = None
    made_conv = None
    uploaded_paths: list[str] = []

    try:
        section("[0] Setup user uji A & B + login")
        uid_a, tok_a = login(anon, EMAIL_A)
        uid_b, tok_b = login(anon, EMAIL_B)
        check("user A & B siap + token login", bool(uid_a and tok_a and uid_b and tok_b),
              f"A={uid_a[:8]} B={uid_b[:8]}")

        # ============================================================
        section("[1] Signature sniff (unit — §2/§13 A,B,C,F,G)")
        # ============================================================
        png = make_png()
        check("A. valid JPEG (magic FFD8FF) → ACCEPT", image_guard.sniff_image_mime(b"\xff\xd8\xff\xe0" + b"\x00" * 1200) == "image/jpeg")
        check("B. valid PNG (magic PNG sig) → ACCEPT", image_guard.sniff_image_mime(png) == "image/png", f"{len(png)}B")
        webp = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 1200
        check("C. valid WebP (RIFF/WEBP) → ACCEPT", image_guard.sniff_image_mime(webp) == "image/webp")
        check("F. file corrupt tanpa signature → DENY", image_guard.sniff_image_mime(GARBAGE_BYTES) is None)
        check("G. executable (MZ) → DENY", image_guard.sniff_image_mime(EXE_BYTES) is None)
        check("G. HTML/script → DENY", image_guard.sniff_image_mime(HTML_BYTES) is None)
        check("G. SVG (image/svg+xml) → DENY", image_guard.sniff_image_mime(b'<?xml version="1.0"?><svg xmlns="a">' + b" " * 1200) is None)
        check("G. GIF → DENY (di luar allowlist)", image_guard.sniff_image_mime(GIF_BYTES) is None)
        check("AVIF (ftypavif) → DENY", image_guard.sniff_image_mime(b"\x00\x00\x00\x20ftypavif" + b"\x00" * 1200) is None)
        check("MIME klaim jpeg, isi PNG → TIDAK cocok",
              not image_guard.mime_matches("image/jpeg", "image/png"))
        check("MIME klaim heif, isi heic → cocok (family)",
              image_guard.mime_matches("image/heif", "image/heic"))
        check("MIME tidak dikirim → sniff jadi otoritas",
              image_guard.mime_matches(None, "image/png"))

        # ============================================================
        section("[2] Schema ChatRequest (unit)")
        # ============================================================
        try:
            ChatRequest(message="x", image_mime="text/html")
            check("MIME 'text/html' → ditolak schema", False)
        except Exception:
            check("MIME 'text/html' → ditolak schema", True)
        try:
            ChatRequest(message="x", image_path="https://evil.example.com/foto.jpg")
            check("image_path domain asing → ditolak schema", False)
        except Exception:
            check("image_path domain asing → ditolak schema", True)
        try:
            ChatRequest(message="x", image_mime="image/gif")
            check("MIME 'image/gif' → ditolak schema", False)
        except Exception:
            check("MIME 'image/gif' → ditolak schema", True)
        ok_req = ChatRequest(message="x", image_mime="image/png",
                             image_path=f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_a}/1.png")
        check("image_path plant-scans milik sendiri → diterima schema", ok_req.image_path is not None)

        # ============================================================
        section("[3] Kepemilikan path (unit — §6/§8)")
        # ============================================================
        own = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_a}/123.jpg"
        other = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_b}/123.jpg"
        trav = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_a}/../../../etc/x.jpg"
        trav2 = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_a}\\..\\x.jpg"
        signed = f"{SUPABASE_URL}/storage/v1/object/sign/plant-scans/{uid_a}/123.jpg"
        check("url milik sendiri → rel path terbaca",
              image_guard.owned_rel_path(own, uid_a) == f"{uid_a}/123.jpg")
        check("User A akses foto User B → DENY", image_guard.owned_rel_path(other, uid_a) is None)
        check("path traversal ../ → DENY", image_guard.owned_rel_path(trav, uid_a) is None)
        check("path traversal backslash → DENY", image_guard.owned_rel_path(trav2, uid_a) is None)
        check("bukan URL publik plant-scans → DENY", image_guard.owned_rel_path(signed, uid_a) is None)
        check("URL None / kosong → aman", image_guard.owned_rel_path(None, uid_a) is None)

        # ============================================================
        section("[4] Endpoint live — DENY (§13 D,E,F,G,H,I,J)")
        # ============================================================
        r = post_chat(None, chat_payload(message="tes"))
        check("J. tanpa token → 401", r.status_code == 401, f"status={r.status_code}")

        big = b"x" * (8 * 1024 * 1024 + 1)
        r = post_chat(tok_a, chat_payload(image_base64=b64(big), image_mime="image/jpeg"))
        check("D. file > 8MB → 413", r.status_code == 413, f"status={r.status_code}")

        r = post_chat(tok_a, chat_payload(image_base64=b64(png), image_mime="image/jpeg"))
        detail = r.json().get("detail", "") if r.status_code != 200 else ""
        check("E. MIME klaim jpeg, isi PNG → 400", r.status_code == 400 and "tidak valid" in str(detail),
              f"status={r.status_code}")

        r = post_chat(tok_a, chat_payload(image_base64=b64(EXE_BYTES), image_mime="image/jpeg"))
        check("G. executable menyamar → 400", r.status_code == 400, f"status={r.status_code}")

        r = post_chat(tok_a, chat_payload(image_base64=b64(GARBAGE_BYTES), image_mime="image/png"))
        check("F. corrupt/tanpa signature → 400", r.status_code == 400, f"status={r.status_code}")

        r = post_chat(tok_a, chat_payload(image_base64=b64(HTML_BYTES), image_mime="image/png"))
        check("E/G. HTML/script menyamar → 400", r.status_code == 400, f"status={r.status_code}")

        trav_url = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{uid_a}/../../../x.jpg"
        r = post_chat(tok_a, chat_payload(image_path=trav_url))
        check("H. image_path traversal (endpoint) → 400", r.status_code == 400, f"status={r.status_code}")

        r = post_chat(tok_a, chat_payload(image_path=other))
        check("I. image_path milik User B → 400", r.status_code == 400, f"status={r.status_code}")

        # §16: pesan error aman (tanpa internal/credential/traceback)
        leaky = ("traceback", "supabase.co", "storage/v1", "stack", "file \"/")
        r = post_chat(tok_a, chat_payload(image_base64=b64(EXE_BYTES), image_mime="image/jpeg"))
        d = str(r.json().get("detail", "")).lower()
        check("§16 error aman (tanpa detail internal)", not any(x in d for x in leaky), str(d)[:60])

        # ============================================================
        section("[5] Endpoint live — ACCEPT (§13 A/B/C) + lolos sampai meta")
        # ============================================================
        saw_meta = False
        status = None
        try:
            with httpx.stream(
                "POST", f"{BASE}/api/v1/ai/chat",
                headers={"Authorization": f"Bearer {tok_a}", "Content-Type": "application/json"},
                json=chat_payload(message="cek validasi gambar", image_base64=b64(png), image_mime="image/png"),
                timeout=90,
            ) as resp:
                status = resp.status_code
                if status == 200:
                    for line in resp.iter_lines():
                        if line.startswith("data: ") and '"type": "meta"' in line:
                            saw_meta = True
                            break
        except Exception as e:
            print("   (stream:", type(e).__name__, str(e)[:80], ")")
        check("B. PNG valid → 200 & event meta (lolos validasi)", status == 200 and saw_meta,
              f"status={status} meta={saw_meta}")

        # ============================================================
        section("[6] Storage RLS live (§8) — butuh MIGRASI 046")
        # ============================================================
        cl_a = create_client(SUPABASE_URL, ANON_KEY)
        cl_a.auth.sign_in_with_password({"email": EMAIL_A, "password": PASS})
        cl_b = create_client(SUPABASE_URL, ANON_KEY)
        cl_b.auth.sign_in_with_password({"email": EMAIL_B, "password": PASS})

        obj_a = f"{uid_a}/t20-own.jpg"
        ok, err = storage_upload(cl_a, obj_a, b"\xff\xd8\xff\xe0" + b"\x00" * 1100, "image/jpeg")
        check("A upload ke folder sendiri → ALLOW", ok, err)
        if ok:
            uploaded_paths.append(obj_a)

        obj_b_in_a = f"{uid_a}/t20-intruder.jpg"
        ok_b, err_b = storage_upload(cl_b, obj_b_in_a, b"\xff\xd8\xff\xe0" + b"\x00" * 1100, "image/jpeg")
        check("B upload ke folder A → DENY (migrasi 046)", not ok_b,
              err_b if not ok_b else "BERHASIL (migrasi 046 belum dijalankan!)")
        if ok_b:
            uploaded_paths.append(obj_b_in_a)

        if ok:  # B coba hapus file A
            # CATATAN: endpoint storage remove mengembalikan 200 + [] bila RLS
            # menyaring semua baris (tidak ada yang terhapus) — jadi respons API
            # BUKAN otoritas. Yang menentukan: file A masih ada atau tidak.
            storage_remove(cl_b, [obj_a])
            try:
                sisa = admin.storage.from_("plant-scans").list(uid_a) or []
                file_ada = any(f.get("name") == "t20-own.jpg" for f in sisa)
            except Exception as e:
                file_ada = False
                print("   (verifikasi list:", str(e)[:80], ")")
            if not file_ada:
                # B benar-benar menghapus file A (policy lama) — buang dr cleanup
                uploaded_paths = [p for p in uploaded_paths if p != obj_a]
            check("B hapus file A → DENY (migrasi 046)", file_ada,
                  "file A masih ada" if file_ada else "FILE A HILANG (policy belum berlaku!)")

        # ============================================================
        section("[7] §11 — hapus conversation membersihkan object storage")
        # ============================================================
        obj_del = f"{uid_a}/t20-hapus.jpg"
        ok, err = storage_upload(cl_a, obj_del, b"\xff\xd8\xff\xe0" + b"\x00" * 1100, "image/jpeg")
        check("upload file uji delete → OK", ok, err)
        if ok:
            url_del = f"{SUPABASE_URL}/storage/v1/object/public/plant-scans/{obj_del}"
            conv = admin.table("ai_conversations").insert(
                {"user_id": uid_a, "title": "T20 hapus uji", "type": "image_analysis"}
            ).execute().data[0]
            made_conv = conv["id"]
            admin.table("ai_messages").insert({
                "conversation_id": conv["id"], "user_id": uid_a, "role": "user",
                "content": "uji hapus", "message_type": "image", "image_url": url_del,
            }).execute()
            r = httpx.delete(f"{BASE}/api/v1/ai/conversations/{conv['id']}",
                             headers={"Authorization": f"Bearer {tok_a}"}, timeout=30)
            deleted_ok = r.status_code == 200 and r.json().get("success")
            check("DELETE conversation → 200 success", deleted_ok, f"status={r.status_code}")
            conv_rows = admin.table("ai_conversations").select("id").eq("id", conv["id"]).execute().data
            check("baris conversation hilang dari DB", not conv_rows)
            names = [f["name"] for f in admin.storage.from_("plant-scans").list(uid_a) or []]
            check("object storage JUGA terhapus (tanpa orphan)", obj_del not in names,
                  f"folder berisi {len(names)} file")
            made_conv = None  # sudah terhapus

        # ============================================================
        section("[8] Frontend — aturan statis (§5/§18)")
        # ============================================================
        chat_src = (REPO / "frontend/composables/useChatAI.ts").read_text(encoding="utf-8")
        comp_src = (REPO / "frontend/components/chat/ChatComposer.vue").read_text(encoding="utf-8")
        win_src = (REPO / "frontend/components/chat/ChatWindow.vue").read_text(encoding="utf-8")
        mig_src = (REPO / "supabase/migrations/046_plant_scans_ownership.sql").read_text(encoding="utf-8")

        check("uploadImage tidak memakai nama file user (file.name.split)",
              "file.name.split" not in chat_src)
        check("ext dari hasil sniff (EXT_BY_MIME + uid + timestamp)",
              "EXT_BY_MIME" in chat_src and "`${userId}/${Date.now()}.${ext}`" in chat_src)
        check("batas upload 5MB sinkron bucket", "MAX_UPLOAD_BYTES = 5 * 1024 * 1024" in chat_src)
        check("composer memakai validateImageFile", "validateImageFile" in comp_src)
        check("ChatWindow (scan/kamera) memakai validateImageFile", "validateImageFile" in win_src)
        check("migrasi 046 menegakkan kepemilikan path",
              "storage.foldername(name)" in mig_src and "auth.uid()" in mig_src)

        # ============================================================
        section("[8b] Browser — composer tolak executable & preview foto valid (§18)")
        # ============================================================
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                page.goto(f"{FRONT}/auth", wait_until="domcontentloaded")
                page.wait_for_selector("#login-email", timeout=30000)
                submit = page.locator("form:has(#login-email) button[type=submit]").first
                for _ in range(15):
                    page.fill("#login-email", EMAIL_A)
                    page.fill("#login-password", PASS)
                    page.wait_for_timeout(700)
                    if page.input_value("#login-email") == EMAIL_A and not submit.is_disabled():
                        break
                submit.click()
                page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)

                page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
                page.wait_for_selector("textarea", timeout=30000)
                # beri waktu handler @change terikat penuh (lazy hydration Nuxt)
                page.wait_for_timeout(1500)
                inputs = page.locator('input[type="file"]')
                n_inputs = inputs.count()
                # urutan DOM: [0] scan [1] kamera-window [2] composer-file [3] composer-kamera
                check("4 input file chat (scan+kamera+composer)", n_inputs == 4, f"count={n_inputs}")
                if n_inputs == 4:
                    composer_file = inputs.nth(2)
                    # G: executable menyamar sbg foto.jpg → tolak + pesan error
                    composer_file.set_input_files({
                        "name": "foto.jpg", "mimeType": "image/jpeg",
                        "buffer": EXE_BYTES,
                    })
                    err_shown = page.locator("p[role=alert]:has-text('Format file tidak didukung')").first
                    try:
                        err_shown.wait_for(state="visible", timeout=5000)
                        rejected = True
                    except Exception:
                        rejected = False
                    check("G. composer menolak executable dgn pesan error", rejected)
                    check("G. lampiran TIDAK terpasang setelah tolak",
                          page.locator("text=Foto siap dianalisis").count() == 0)

                    # B: PNG valid → preview tampil, error hilang
                    composer_file.set_input_files({
                        "name": "tanaman.png", "mimeType": "image/png", "buffer": png,
                    })
                    try:
                        page.locator("text=Foto siap dianalisis").first.wait_for(state="visible", timeout=8000)
                        preview_ok = True
                    except Exception:
                        preview_ok = False
                    check("B. foto valid → preview tampil", preview_ok)
                    check("B. pesan error hilang setelah file valid",
                          page.locator("p[role=alert]").count() == 0)

                    # H: nama file traversal ditolak (isi HTML menyamar)
                    composer_file.set_input_files({
                        "name": "../../etc/passwd.jpg", "mimeType": "image/jpeg",
                        "buffer": HTML_BYTES,
                    })
                    try:
                        page.locator("p[role=alert]:has-text('Format file tidak didukung')").first.wait_for(
                            state="visible", timeout=5000)
                        trav_rejected = True
                    except Exception:
                        trav_rejected = False
                    check("H. filename traversal + isi HTML → ditolak", trav_rejected)

                browser.close()
        except Exception as e:
            check("seksi browser berjalan tanpa exception", False, f"{type(e).__name__}: {str(e)[:120]}")

    except Exception as e:
        check("EXCEPTION utama", False, f"{type(e).__name__}: {str(e)[:200]}")
    finally:
        print("\n[Cleanup]")
        try:
            # bersihkan sisa object uji di folder A
            if uid_a:
                names = [f["name"] for f in admin.storage.from_("plant-scans").list(uid_a) or []]
                t20 = [f"{uid_a}/{n}" for n in names if n.startswith("t20-")]
                if t20:
                    storage_remove(admin, t20)
                if made_conv:
                    admin.table("ai_conversations").delete().eq("id", made_conv).execute()
                admin.auth.admin.delete_user(uid_a)
            if uid_b:
                admin.auth.admin.delete_user(uid_b)
            print("  user uji & file uji dihapus")
        except Exception as e:
            print("  cleanup sebagian:", type(e).__name__, str(e)[:100])

    print("\n" + "=" * 66)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"HASIL: {passed}/{len(results)} PASS")
    fails = [(n, d) for n, ok, d in results if not ok]
    for n, d in fails:
        print(f"  GAGAL: {n} [{d}]")
    print("=" * 66)
    if any("migrasi 046" in n or "046" in (d or "") for n, d in fails):
        print("catatan: section Storage RLS butuh MIGRASI 046 dijalankan dulu")
        print("        -> backend/scripts/apply_migration.py 046 (paste ke SQL Editor)")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    admin = None
    sys.exit(main())
