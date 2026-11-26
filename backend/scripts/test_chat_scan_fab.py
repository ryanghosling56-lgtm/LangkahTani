"""Uji regresi BROWSER: tombol melayang (FAB) Analisis Foto di Chat AI.

Kenapa skrip ini ada
--------------------
Untuk scan/kamera, user dulu harus membuka menu (+) di dalam composer chat.
Sekarang ada tombol melayang sekali-tap di atas composer (gaya FAB dashboard)
berisi "Scan Foto" (galeri) dan "Kamera". Foto yang dipilih langsung dikirim
tanpa teks = ANALISIS FOTO, dan hasilnya harus tersimpan di Riwayat Chat pada
filter "Analisis Foto" (percakapan bertipe image_analysis).

Yang diuji (browser asli via Playwright + Chrome):
  1. FAB ADA    : tombol "Analisis foto tanaman" tampil, tidak tertutup apa pun
  2. POSISI     : FAB berada DI ATAS composer, tetap begitu walau composer
                  tumbuh saat tulisan panjang (pembungkus h-0)
  3. MENU       : tap FAB -> pilihan Scan Foto & Kamera muncul
  4. KAMERA     : memilih Kamera membuka pemilih file; batal = tidak terkirim
  5. SCAN FOTO  : foto terkirim, bubble user + header "Hasil Analisis Tanaman"
  6. TERSIMPAN  : percakapan bertipe image_analysis + pesan berfoto tersimpan,
                  dan baris muncul saat filter "Analisis Foto" dipilih

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terinstal, playwright Python terpasang, env Supabase service key tersedia):
    cd backend
    python -X utf8 scripts/test_chat_scan_fab.py

Catatan: pengiriman foto tetap menembak backend sungguhan, tetapi percakapan
sudah dibuat SEBELUM provider AI dipanggil, jadi uji ini tetap sah walau
kuota Gemini/Groq sedang habis. Fixture foto dibuat lokal (PNG noise >1 KB —
backend menolak gambar <1024 byte). Data uji DIHAPUS (cascade) di akhir.

Env optional: FRONTEND_BASE (http://localhost:3000), HEADLESS=0 untuk
melihat browser.
"""
import os
import struct
import sys
import time
import uuid
import zlib

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "TestChat123!"
EMAIL = f"scanfab-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

def buat_png_uji(path: str, w: int = 96, h: int = 96) -> int:
    """Tulis PNG RGB kecil berisi noise (valid & > 1 KB).

    Backend menolak gambar < 1024 byte ("Gambar tidak valid"), jadi fixture
    uji tidak boleh berupa PNG 1x1 kosong.
    """
    baris = b""
    for y in range(h):
        baris += b"\x00"  # filter type 0
        for x in range(w):
            baris += bytes(((x * 7 + y * 13) % 256, (x * 3 + y * 29) % 256, (x * 17 + y) % 256))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(baris, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)

results: list[tuple[str, bool, str]] = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def main():
    from playwright.sync_api import sync_playwright
    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None
    png_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tmp_scan_sample.png")
    ukuran = buat_png_uji(png_path)
    print(f"\n[fixture] PNG uji {ukuran} byte (> 1024 agar lolos validasi backend)")

    try:
        print("\n[0] Setup user uji")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        check("user uji siap", True, EMAIL[:26])

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            ctx.add_init_script(
                "(() => { try { localStorage.setItem('langkahtani:chat-history-open','1'); } catch (e) {} })();"
            )
            page = ctx.new_page()
            page.on("pageerror", lambda e: print("      pageerror:", str(e)[:160]))

            print("\n[1] LOGIN")
            page.goto(f"{FRONT}/auth", wait_until="domcontentloaded")
            page.wait_for_selector("#login-email", timeout=30000)
            submit = page.locator("form:has(#login-email) button[type=submit]").first
            for _ in range(15):
                page.fill("#login-email", EMAIL)
                page.fill("#login-password", PASS)
                page.wait_for_timeout(700)
                if page.input_value("#login-email") == EMAIL and not submit.is_disabled():
                    break
            submit.click()
            page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)

            print("\n[2] Buka Chat AI — FAB harus ada")
            page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
            page.wait_for_selector("textarea", timeout=30000)
            # Label berubah saat menu terbuka ("Tutup menu analisis foto"),
            # jadi selektor harus menerima keduanya.
            FAB_SEL = (
                "button[aria-label='Analisis foto tanaman'], "
                "button[aria-label='Tutup menu analisis foto']"
            )
            fab = page.locator(FAB_SEL).first
            fab.wait_for(state="visible", timeout=15000)
            check("FAB 'Analisis foto tanaman' tampil", fab.is_visible())
            fab_box = page.locator(FAB_SEL).first.bounding_box()
            card_box = page.locator("textarea").locator("xpath=..").bounding_box()
            check(
                "FAB berada DI ATAS composer (tidak menutupi input)",
                fab_box["y"] + fab_box["height"] <= card_box["y"] + 1,
                f"FAB bawah={round(fab_box['y'] + fab_box['height'])}px vs composer atas={round(card_box['y'])}px",
            )
            check("FAB tidak tertutup menu lain", page.evaluate(
                "() => { const b = document.querySelector(\"button[aria-label='Analisis foto tanaman']\");"
                " const r = b.getBoundingClientRect();"
                " const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);"
                " return !!(el && (el === b || b.contains(el))); }"
            ))

            print("\n[3] Buka menu FAB → Scan Foto / Kamera")
            fab.click()
            page.wait_for_timeout(300)
            menu = page.locator("button:has-text('Scan Foto')")
            menu.wait_for(state="visible", timeout=5000)
            check("menu 'Scan Foto' tampil", menu.is_visible())
            check("menu 'Kamera' tampil", page.locator("button:has-text('Kamera')").first.is_visible())
            check(
                "catatan penyimpanan riwayat tampil",
                "Analisis Foto" in page.locator("text=Hasil analisis tersimpan otomatis").first.inner_text()
                or page.locator("text=Hasil analisis tersimpan otomatis").first.is_visible(),
            )

            print("\n[3b] Menu Kamera juga membuka pemilih file (menu masih terbuka)")
            with page.expect_file_chooser() as fc_kamera:
                page.locator("button:has-text('Kamera')").first.click()
            fc_kamera.value.set_files([])  # batalkan (uji jalur kamera saja)
            page.wait_for_timeout(300)
            check("menu Kamera membuka pemilih file", True)
            check("membatalkan pilih foto tidak mengirim apa pun", page.locator("[class*='animate-bounce']").count() == 0)

            print("\n[4] Pilih foto lewat FAB → langsung dikirim untuk analisis")
            page.locator(FAB_SEL).first.click()
            menu.wait_for(state="visible", timeout=5000)
            with page.expect_file_chooser() as fc:
                menu.click()
            fc.value.set_files(png_path)
            # Sampling: foto + header analisis bisa muncul bergantian, jadi
            # dicatat (bukan dicek sesaat) agar tidak flaky.
            img_ada = header_ada = False
            deadline = time.time() + 60
            while time.time() < deadline and not (img_ada and header_ada):
                if not img_ada:
                    img_ada = page.locator("img[alt='Foto tanaman']").count() > 0
                if not header_ada:
                    header_ada = page.locator("text=Hasil Analisis Tanaman").count() > 0
                page.wait_for_timeout(150)
            check("foto user tampil di chat", img_ada)
            check("header 'Hasil Analisis Tanaman' muncul", header_ada)

            # Tunggu stream berakhir (titik-tiga hilang) sebelum cek DB.
            deadline = time.time() + 60
            while time.time() < deadline:
                if page.locator("[class*='animate-bounce']").count() == 0:
                    break
                page.wait_for_timeout(300)
            page.wait_for_timeout(3000)

            print("\n[5] Tersimpan di Riwayat?")
            rows = admin.table("ai_conversations").select("id,title,type").eq("user_id", user_id).execute()
            convs = rows.data or []
            check("percakapan tersimpan di DB", len(convs) >= 1, f"{len(convs)} percakapan")
            check(
                "tipe percakapan = image_analysis",
                any(c["type"] == "image_analysis" for c in convs),
                str([c["type"] for c in convs]),
            )
            msgs = admin.table("ai_messages").select("role,message_type,image_url").eq("user_id", user_id).execute()
            pesan = msgs.data or []
            check(
                "pesan user + foto tersimpan",
                any(m["role"] == "user" and m.get("image_url") for m in pesan),
                f"{len(pesan)} pesan",
            )

            print("\n[6] Filter 'Analisis Foto' di panel Riwayat")
            filter_btn = page.locator("button:has-text('Analisis Foto'):visible").first
            filter_btn.wait_for(state="visible", timeout=10000)
            filter_btn.click()
            baris = page.locator("div.group:visible")
            deadline = time.time() + 20
            while time.time() < deadline and baris.count() == 0:
                page.wait_for_timeout(300)
            check("riwayat menampilkan baris", baris.count() >= 1, f"{baris.count()} baris")
            teks = baris.first.inner_text().replace("\n", " · ") if baris.count() else ""
            check("baris berlabel 'Analisis Foto'", "Analisis Foto" in teks, teks[:60])

            print("\n[7] FAB tetap di atas composer saat composer tumbuh")
            page.fill("textarea", "\n".join([f"baris {i}" for i in range(1, 7)]))
            page.wait_for_timeout(400)
            fab_box2 = page.locator(FAB_SEL).first.bounding_box()
            card_box2 = page.locator("textarea").locator("xpath=..").bounding_box()
            check(
                "FAB tidak tertimpa composer yang membesar",
                fab_box2["y"] + fab_box2["height"] <= card_box2["y"] + 1,
                f"FAB bawah={round(fab_box2['y'] + fab_box2['height'])}px vs composer atas={round(card_box2['y'])}px",
            )

            if any(not ok for _, ok, _ in results):
                shot = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_scan_fab_fail.png")
                page.screenshot(path=shot)
                print(f"      screenshot kegagalan: {shot}")

            ctx.close()
            browser.close()
    except Exception as e:
        check(f"EXCEPTION {type(e).__name__}", False, str(e)[:250])
    finally:
        try:
            if os.path.exists(png_path):
                os.remove(png_path)
        except Exception:
            pass
        try:
            if user_id:
                admin.auth.admin.delete_user(user_id)
                print("  user uji dihapus (cascade percakapan)")
        except Exception as e:
            print("  cleanup gagal:", e)

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n===== HASIL: {passed}/{len(results)} PASS =====")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
