"""Uji regresi BROWSER: konfirmasi sebelum menghapus riwayat chat.

Kenapa skrip ini ada
--------------------
Menghapus percakapan itu permanen (percakapan + seluruh pesannya, cascade),
tanpa undo. Karena itu klik ikon tong sampah di panel Riwayat Chat TIDAK
boleh langsung menghapus: sebuah dialog konfirmasi harus muncul lebih dulu
(menyebut judul percakapan), dan request DELETE baru boleh terkirim setelah
user menekan "Hapus".

Regresi ini tidak terlihat dari uji endpoint: API-nya benar, yang salah
adalah alur UI (klik sekali = data hilang tanpa peringatan). Hanya terlihat
dari perilaku browser nyata, jadi diuji lewat DOM + pemantauan request.

Yang diuji (browser asli via Playwright + Chrome):
  1. MUNCUL   : klik tong sampah -> dialog "Hapus Percakapan Ini?" tampil
  2. AMAN     : saat dialog terbuka, BELUM ada request DELETE & baris utuh
  3. FOKUS    : fokus awal di tombol Batal (Enter tidak menghapus tak sengaja)
  4. BATAL    : Esc, tombol Batal, dan klik di luar -> tidak ada DELETE
  5. HAPUS    : setelah konfirmasi -> DELETE terkirim, baris hilang, dan
                percakapan LAIN tidak ikut terhapus (dicek di DB)

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terinstal, playwright Python terpasang, env Supabase service key tersedia):
    cd backend
    python -X utf8 scripts/test_chat_delete_confirm.py

Env optional: FRONTEND_BASE (http://localhost:3000), HEADLESS=0 untuk
melihat browser. Tidak memanggil provider AI (percakapan uji dibuat langsung
di DB) sehingga tidak terpengaruh kuota Gemini/Groq. Data uji DIHAPUS
(cascade) di akhir.
"""
import os
import sys
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "TestChat123!"
EMAIL = f"delconfirm-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
TITLE_A = "Uji Konfirmasi Hapus Alfa"
TITLE_B = "Uji Konfirmasi Hapus Beta"

results: list[tuple[str, bool, str]] = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def main():
    from playwright.sync_api import sync_playwright
    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None
    conv_ids: list[str] = []
    try:
        print("\n[0] Setup user + 2 percakapan uji")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        now = datetime.now(timezone.utc).isoformat()
        for t in (TITLE_A, TITLE_B):
            row = admin.table("ai_conversations").insert({
                "user_id": user_id,
                "title": t,
                "type": "chat",
                "message_count": 1,
                "created_at": now,
                "updated_at": now,
            }).execute()
            conv_ids.append(row.data[0]["id"])
        check("2 percakapan uji dibuat", len(conv_ids) == 2)

        deletes: list[str] = []

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            # Buka sidebar riwayat otomatis (preferensi localStorage desktop)
            ctx.add_init_script(
                "(() => { try { localStorage.setItem('langkahtani:chat-history-open','1'); } catch (e) {} })();"
            )
            page = ctx.new_page()
            page.on("pageerror", lambda e: print("      pageerror:", str(e)[:160]))
            page.on(
                "request",
                lambda r: deletes.append(r.url.split("/")[-1])
                if r.method == "DELETE" and "/api/v1/ai/conversations" in r.url
                else None,
            )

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

            print("\n[2] Buka chat + panel riwayat")
            page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
            # Sidebar dirender DUA kali (desktop + overlay mobile) -> hitung
            # hanya yang benar-benar terlihat di viewport.
            visible_trash = "button[aria-label='Hapus percakapan']:visible"
            page.wait_for_selector(visible_trash, timeout=30000)
            page.wait_for_timeout(600)
            trash = page.locator(visible_trash)
            rows_awal = trash.count()
            check("Riwayat menampilkan percakapan uji", rows_awal >= 2, f"{rows_awal} baris")

            dialog = page.locator("[role='dialog']")
            batal = dialog.get_by_role("button", name="Batal", exact=True)
            hapus = dialog.get_by_role("button", name="Hapus", exact=True)

            print("\n[3] Klik tong sampah → dialog harus muncul, BELUM ada DELETE")
            trash.first.click()
            dialog.wait_for(state="visible", timeout=5000)
            check("dialog konfirmasi muncul", dialog.is_visible())
            teks = dialog.inner_text()
            check("judul dialog benar", "Hapus Percakapan Ini?" in teks, teks.split(chr(10))[0][:40])
            check("judul percakapan ditampilkan", TITLE_B in teks or TITLE_A in teks)
            check("belum ada request DELETE", not deletes, f"{deletes}")
            check("baris riwayat belum berkurang", trash.count() == rows_awal, f"{trash.count()} baris")
            check("fokus awal di tombol Batal (aman)", page.evaluate(
                "() => (document.activeElement && document.activeElement.innerText) || ''"
            ).strip() == "Batal")

            print("\n[4] Tekan Esc → batal tanpa menghapus")
            page.keyboard.press("Escape")
            dialog.wait_for(state="hidden", timeout=5000)
            check("dialog tertutup oleh Esc", not dialog.is_visible())
            check("tetap belum ada DELETE", not deletes, f"{deletes}")
            check("baris riwayat tetap utuh", trash.count() == rows_awal, f"{trash.count()} baris")

            print("\n[5] Klik tong sampah → klik Batal")
            trash.first.click()
            dialog.wait_for(state="visible", timeout=5000)
            batal.click()
            dialog.wait_for(state="hidden", timeout=5000)
            check("dialog tertutup oleh Batal", not dialog.is_visible())
            check("tetap belum ada DELETE setelah Batal", not deletes, f"{deletes}")

            print("\n[6] Klik tong sampah → klik di luar (overlay)")
            trash.first.click()
            dialog.wait_for(state="visible", timeout=5000)
            page.mouse.click(20, 500)
            dialog.wait_for(state="hidden", timeout=5000)
            check("dialog tertutup saat klik luar", not dialog.is_visible())
            check("tetap belum ada DELETE setelah klik luar", not deletes, f"{deletes}")

            print("\n[7] Konfirmasi Hapus → data benar-benar terhapus")
            target_row = page.locator("div.group:visible").filter(has_text=TITLE_B).first
            target_row.locator("button[aria-label='Hapus percakapan']").click()
            dialog.wait_for(state="visible", timeout=5000)
            hapus.click()
            dialog.wait_for(state="hidden", timeout=5000)
            page.wait_for_timeout(1500)
            check("request DELETE terkirim setelah konfirmasi", len(deletes) == 1, f"{deletes}")
            check("baris riwayat berkurang", trash.count() == rows_awal - 1, f"{trash.count()} baris")
            sisa = admin.table("ai_conversations").select("id,title").eq("user_id", user_id).execute()
            judul_sisa = [r["title"] for r in (sisa.data or [])]
            check("percakapan target hilang dari DB", TITLE_B not in judul_sisa, f"tersisa: {judul_sisa}")
            check("percakapan lain tidak ikut terhapus", TITLE_A in judul_sisa)

            if any(not ok for _, ok, _ in results):
                shot = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_delete_confirm_fail.png")
                page.screenshot(path=shot)
                print(f"      screenshot kegagalan: {shot}")

            ctx.close()
            browser.close()
    except Exception as e:
        check(f"EXCEPTION {type(e).__name__}", False, str(e)[:250])
    finally:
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
