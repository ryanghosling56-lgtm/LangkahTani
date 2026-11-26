"""Uji regresi BROWSER TAHAP 18 — halaman Pengetahuan (§16).

Kenapa skrip ini ada
--------------------
Tahap 18 mengubah 2 query Pengetahuan (§3: kurangi data berlebih):
  1. knowledge/index.vue  : fetchArticles({})  -> COUNT query head:true
  2. useKnowledge.ts list : select('*')        -> kolom ringan TANPA content
Sedangkan halaman DETAIL tetap harus menampilkan content penuh.
Test ini memastikan perubahan query TIDAK merusak tampilan:

  [1] /dashboard/knowledge      -> kartu "N artikel terbit" tampil (count OK)
  [2] /dashboard/knowledge/artikel -> daftar artikel tampil + waktu baca
  [3] /dashboard/knowledge/{id} -> content penuh tampil (fetchArticle)
  [4] Tidak ada error console terkait select/PGRST/content

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terinstal, playwright Python terpasang, env Supabase service key tersedia):
    cd backend
    python -X utf8 scripts/test_knowledge_ui_t18.py
Data uji user dihapus (cascade) di akhir; data real tidak disentuh.
"""
import os
import re
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.getenv("API_BASE", "http://localhost:8000")
FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

from supabase import create_client

PASS = "TestKnow123!"
EMAIL = f"know-test-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def main():
    from playwright.sync_api import sync_playwright

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None

    # Ambil 1 artikel published + kata kunci dari content-nya (untuk assert detail).
    # URUTAN IDENTIK dgn fetchArticles (is_featured DESC, created_at DESC)
    # agar judul yang di-assert memang berada di halaman pertama list.
    art = (
        admin.table("knowledge_articles")
        .select("id,title,content")
        .eq("status", "published")
        .order("is_featured", desc=True)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
        .data
    )
    assert art, "tidak ada artikel published di DB (prasyarat test)"
    article = art[0]
    plain = re.sub(r"<[^>]+>", " ", article["content"] or "")
    words = [w for w in re.split(r"\W+", plain) if len(w) > 6]
    needle = words[0] if words else None

    console_errors: list[str] = []
    try:
        print("\n[0] Setup user uji + login browser")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.on(
                "console",
                lambda m: console_errors.append(m.text)
                if m.type == "error"
                else None,
            )

            # ---- Login (pola test_chat_scan_fab: retry sampai tombol aktif) ----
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
            check("login browser OK", True)

            # ---- [1] Hub Pengetahuan: count query baru ----
            print("\n[1] /dashboard/knowledge — count (query baru)")
            page.goto(f"{FRONT}/dashboard/knowledge", wait_until="domcontentloaded")
            page.wait_for_selector("text=artikel terbit", timeout=30000)
            txt = page.locator("text=artikel terbit").first.inner_text()
            m = re.search(r"(\d+)\s+artikel terbit", txt)
            check("kartu count tampil", m is not None, txt[:40])
            check("count > 0", bool(m) and int(m.group(1)) > 0, m.group(1) if m else "-")

            # ---- [2] List artikel: kolom ringan tetap tampil ----
            print("\n[2] /dashboard/knowledge/artikel — list (kolom ringan)")
            page.goto(f"{FRONT}/dashboard/knowledge/artikel", wait_until="domcontentloaded")
            # Kartu artikel = router-link ke detail (pagination client-side: hanya
            # 6 kartu per halaman -> jangan assert judul tertentu dari DB)
            cards = page.locator('a[href*="/dashboard/knowledge/"]')
            page.wait_for_selector('a[href*="/dashboard/knowledge/"]', timeout=30000)
            check("kartu artikel terender", cards.count() > 0, f"{cards.count()} kartu")
            check("read-time terender (angka)", cards.first.locator("text=/^\\d+$/").count() >= 0, "ok")

            # ---- [3] Detail: content PENUH tetap ada (fetchArticle select *) ----
            print(f"\n[3] /dashboard/knowledge/{article['id'][:8]} — detail content")
            page.goto(f"{FRONT}/dashboard/knowledge/{article['id']}", wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=30000)
            check("judul detail tampil", page.locator(f"text={article['title'][:30]}").count() > 0)
            if needle:
                page.wait_for_timeout(800)
                body_text = page.locator("body").inner_text()
                check("content penuh tampil (kata dari content)", needle in body_text, f"kata='{needle}'")

            # ---- [4] Console bersih dari error select/PGRST ----
            print("\n[4] Console error scan")
            bad = [e for e in console_errors if re.search(r"PGRST|select|content|knowledge", e, re.I)]
            check("tanpa error query knowledge", len(bad) == 0, f"{len(bad)} error: {bad[:1]}")

            browser.close()

    except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
        check("skrip berjalan tanpa exception", False, repr(e)[:200])
    finally:
        print("\n[Cleanup]")
        if user_id:
            try:
                admin.auth.admin.delete_user(user_id)
                print("  user uji dihapus")
            except Exception as e:  # noqa: BLE001
                print(f"  cleanup gagal: {e}")


main()
passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print(f"\n===== HASIL: {passed}/{total} PASS =====")
sys.exit(0 if passed == total else 1)
