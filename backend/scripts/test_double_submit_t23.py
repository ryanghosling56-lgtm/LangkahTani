"""
T23 §11/§14-K — Frontend handling rate limit (Chat AI)
======================================================
Menguji dua hal di Nuxt (browser asli Playwright + Chrome):

  K1. HTTP 429 ditampilkan dengan ramah, TANPA automatic retry
      -> response 429 (+ header Retry-After) DIINTERCEPT di browser;
         dicek banner error tampil berisi detail dari backend, tombol kirim
         kembali aktif, dan jumlah POST /api/v1/ai/chat tetap 1 (tak ada
         retry otomatis yang terus-menerus).
  K2. Cegah double submit
      -> dua klik cepat pada tombol kirim hanya menghasilkan SATU request
         (guard `sending` di composable + tombol berubah jadi Stop).

ZERO panggilan provider AI: SEMUA request chat di-intercept di browser
(tidak menyentuh backend AI), sehingga skrip ini murah & deterministik.

Cara jalan (prasyarat: frontend dev :3000 hidup, Chrome terinstal,
playwright Python terpasang, env Supabase tersedia):
    cd backend
    python -X utf8 scripts/test_double_submit_t23.py

Env optional: FRONTEND_BASE (http://localhost:3000), HEADLESS=0.
Data uji dihapus (cascade percakapan) di akhir.
"""
import json
import os
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

PASS = "T23Double#1"
EMAIL = f"t23dbl-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

DETAIL_429 = "Terlalu banyak permintaan. Coba lagi dalam 30 detik."

results: list[tuple[str, bool, str]] = []


def check(name, ok, detail="") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def main() -> int:
    from playwright.sync_api import sync_playwright
    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None

    print("\n[0] Setup user uji")
    anon = create_client(SUPABASE_URL, ANON_KEY)
    signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
    user_id = signup.user.id
    admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
    check("user uji siap", bool(user_id), EMAIL[:28])

    chat_posts = {"n": 0}

    def _fulfill_429(route, delay_ms: int = 0):
        if delay_ms:
            time.sleep(delay_ms / 1000)
        route.fulfill(
            status=429,
            headers={"retry-after": "30", "content-type": "application/json"},
            body=json.dumps({
                "success": False,
                "error": "Error",
                "detail": DETAIL_429,
            }),
        )

    def on_chat(route, request):
        chat_posts["n"] += 1
        _fulfill_429(route, 0)

    def on_chat_slow(route, request):
        chat_posts["n"] += 1
        _fulfill_429(route, 2500)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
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
            check("login via UI berhasil", True)

            print("\n[2] Buka Chat AI")
            page.goto(f"{FRONT}/dashboard/chat", wait_until="domcontentloaded")
            page.wait_for_selector("textarea", timeout=30000)
            page.wait_for_timeout(1500)
            SEND = "button[aria-label='Kirim']"
            page.wait_for_selector(SEND, timeout=15000)
            check("composer chat siap (tombol Kirim ada)", True)

            # ---------- K1: 429 tampil ramah + tanpa auto-retry ----------
            print("\n[3] K1 — 429 dari server (di-intercept)")
            page.route("**/api/v1/ai/chat", on_chat)
            n0 = chat_posts["n"]
            page.fill("textarea", "Halo, cek rate limit T23")
            page.wait_for_selector(SEND)
            page.click(SEND)
            banner = page.locator("text=Terlalu banyak permintaan").first
            try:
                banner.wait_for(state="visible", timeout=15000)
                banner_ok = True
            except Exception as e:  # noqa: BLE001
                banner_ok = False
                print("      banner tidak tampil:", str(e)[:120])
            check("K1. pesan 429 tampil ramah di UI", banner_ok, DETAIL_429[:40])
            page.wait_for_timeout(5000)  # beri waktu retry otomatis (kalau ada)
            k1_posts = chat_posts["n"] - n0
            check("K1. TIDAK ada automatic retry (request tetap 1)", k1_posts == 1,
                  f"posts={k1_posts}")
            try:
                page.fill("textarea", "T23 retry manual setelah 429")
                page.wait_for_timeout(400)
                page.wait_for_selector(SEND, timeout=8000)
                btn = page.locator(SEND).first
                btn_ok = btn.count() > 0 and btn.is_enabled()
            except Exception:  # noqa: BLE001
                btn_ok = False
            check("K1. tombol kirim kembali aktif (bisa coba lagi manual)", btn_ok)

            # ---------- K2: double submit = 1 request ----------
            print("\n[4] K2 — dua klik cepat saat request masih berjalan")
            page.unroute("**/api/v1/ai/chat")
            page.route("**/api/v1/ai/chat", on_chat_slow)
            n1 = chat_posts["n"]
            page.fill("textarea", "Halo, cek double submit T23")
            page.wait_for_selector(SEND)
            # Klik dua kali secepat mungkin di titik yang sama (dblclick) —
            # guard `sending` di composable seharusnya memblokir klik kedua.
            page.locator(SEND).first.dblclick()
            deadline = time.time() + 25
            while time.time() < deadline and chat_posts["n"] == n1:
                page.wait_for_timeout(200)
            page.wait_for_timeout(5000)  # sisa waktu: pastikan tak ada request susulan
            k2_posts = chat_posts["n"] - n1
            check("K2. double submit menghasilkan HANYA 1 request", k2_posts == 1,
                  f"posts={k2_posts}")

            page.unroute("**/api/v1/ai/chat")
            browser.close()
    finally:
        if user_id:
            try:
                req_url = f"{SUPABASE_URL}/rest/v1/user_profiles?user_id=eq.{user_id}"
                import urllib.request

                urllib.request.urlopen(
                    urllib.request.Request(
                        req_url, method="DELETE",
                        headers={"apikey": SERVICE_KEY,
                                 "Authorization": f"Bearer {SERVICE_KEY}"},
                    ), timeout=15,
                )
            except Exception:  # noqa: BLE001
                pass
            try:
                admin.auth.admin.delete_user(user_id)
            except Exception:  # noqa: BLE001
                pass

    failed = [n for n, ok, _ in results if not ok]
    print("=" * 70)
    print(f"HASIL: {len(results) - len(failed)}/{len(results)} PASS")
    for n in failed:
        print("  GAGAL:", n)
    print("=" * 70)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
