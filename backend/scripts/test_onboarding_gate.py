"""
Uji regresi BROWSER — Gerbang Onboarding & Header (revisi).

Kenapa skrip ini ada
--------------------
Revisi mengubah ATURAN AKSES tanpa mengubah fitur:

  TERKUNCI (butuh onboarding selesai):
    Dashboard, Kebun Saya, Tugas, Panen & Prestasi
    -> tampil notifikasi "Lengkapi Onboarding Dulu" (bukan data)
  BEBAS (cukup auth + login):
    Pengetahuan (artikel & panduan), Chat AI, Pengaturan
  Tombol "Lewati dulu" hanya di step 1-2 onboarding (step 3 wajib selesai)
  Header /pengetahuan: hanya menu "Beranda"
  /onboarding: tanpa header menu

Yang diuji di sini (akun uji TANPA tanaman -> belum onboarded):
  [1] 4 halaman terkunci menampilkan gerbang, bukan konten
  [2] Sidebar: menu terkunci + mengarah ke /onboarding saat diklik
  [3] Halaman bebas (chat, settings, knowledge) TIDAK menampilkan gerbang
  [4] Header /pengetahuan hanya "Beranda"
  [5] /onboarding tanpa menu header + ada "Lewati dulu"
  [5b] Notifikasi "lengkapi onboarding" di Beranda, Pengetahuan, Pengaturan
  [6] Klik "Lewati dulu" -> mendarat di /dashboard dengan gerbang (tak loop)
  [7] Tidak ada error console fatal
  [8] REGRESI: user yang sudah onboarding tetap melihat dashboard normal

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome
terpasang, playwright Python, env Supabase service key):
    cd backend
    python -X utf8 scripts/test_onboarding_gate.py
Data uji user DIHAPUS di akhir; data real tidak disentuh.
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

PASS = "TestGate123!"
EMAIL = f"gate-test-{uuid.uuid4().hex[:8]}@test-langkahtani.local"

results: list[tuple[str, bool, str]] = []

GATE_TEXT = "Lengkapi Onboarding Dulu"

# Halaman yang WAJIB terkunci sampai onboarding selesai
# (path, label, penanda konten yang TIDAK boleh muncul saat terkunci)
LOCKED = [
    ("/dashboard", "Dashboard", "Aksi Cepat"),
    ("/dashboard/kebun", "Kebun Saya", "Tambah Tanaman"),
    ("/dashboard/tugas", "Tugas", "Tugas Hari Ini"),
    ("/dashboard/panen", "Panen & Prestasi", "Riwayat Panen"),
]
# Halaman yang tetap BEBAS (cukup auth + login)
FREE = [
    ("/dashboard/chat", "Chat AI"),
    ("/dashboard/settings", "Pengaturan"),
    ("/dashboard/knowledge", "Pengetahuan"),
]


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def wait_gate(page, expect=True, timeout=25000):
    """Tunggu (atau sengaja tidak menunggu) teks gerbang onboarding."""
    try:
        page.wait_for_selector(f"text={GATE_TEXT}", timeout=timeout if expect else 4000)
        return True
    except Exception:
        return False


def main():
    from playwright.sync_api import sync_playwright

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id = None

    console_errors: list[str] = []
    try:
        print("\n[0] Setup user uji (tanpa tanaman = belum onboarding) + login")
        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        # Pastikan benar-benar kosong (pragma): tidak ada user_crops
        crops = admin.table("user_crops").select("id").eq("user_id", user_id).execute().data
        check("user uji benar-benar belum onboarding", not crops, f"{len(crops or [])} crop")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.on(
                "console",
                lambda m: console_errors.append(m.text)
                if m.type == "error"
                else None,
            )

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

            # ---- [1] Halaman terkunci -> gerbang, bukan konten ----
            print("\n[1] Halaman TERKUNCI menampilkan gerbang")
            for path, label, marker in LOCKED:
                page.goto(f"{FRONT}{path}", wait_until="domcontentloaded")
                shown = wait_gate(page)
                check(f"{label} → gerbang tampil", shown, path)
                # Penanda konten unik halaman tsb tidak boleh tampil (halaman
                # tidak boleh bocor data sebelum onboarding selesai).
                leaked = page.locator(f"text={marker}").count() > 0
                check(f"{label} → konten halaman tidak bocor", not leaked, f"marker='{marker}'")

            # ---- [2] Sidebar: menu terkunci (gembok) & klik -> /onboarding ----
            print("\n[2] Sidebar: menu terkunci")
            page.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            wait_gate(page)
            # Link menu terkunci harus mengarah ke /onboarding
            locked_href = page.locator('aside a[href="/onboarding"]').count()
            check("sidebar punya menu terkunci -> /onboarding", locked_href >= 2, f"{locked_href} item")
            # Pengetahuan & Chat AI TIDAK terkunci (tetap arahnya sendiri)
            check(
                "menu bebas tetap ke tujuannya",
                page.locator('aside a[href="/dashboard/knowledge"]').count() >= 1
                and page.locator('aside a[href="/dashboard/chat"]').count() >= 1,
                "",
            )

            # ---- [3] Halaman bebas -> TIDAK ada gerbang ----
            print("\n[3] Halaman BEBAS tetap bisa diakses")
            for path, label in FREE:
                page.goto(f"{FRONT}{path}", wait_until="domcontentloaded")
                page.wait_for_timeout(2500)
                has_gate = page.locator(f"text={GATE_TEXT}").count() > 0
                check(f"{label} → tidak terkunci", not has_gate, path)

            # ---- [4] Header /pengetahuan hanya "Beranda" ----
            print("\n[4] Header /pengetahuan")
            page.goto(f"{FRONT}/pengetahuan", wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            nav = page.locator("header nav").first
            nav_text = nav.inner_text() if nav.count() else ""
            check("nav hanya berisi Beranda", "Beranda" in nav_text, nav_text.replace("\n", "|")[:60])
            for gone in ("Fitur", "Cara Kerja", "Tentang", "Mulai Bertani"):
                check(f"nav tidak menampilkan '{gone}'", gone not in nav_text, "")

            # ---- [5] /onboarding: tanpa menu header + ada "Lewati dulu" ----
            print("\n[5] /onboarding")
            page.goto(f"{FRONT}/onboarding", wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            has_nav_menu = page.locator("header nav").count() > 0
            check("onboarding tanpa header menu", not has_nav_menu, f"nav={has_nav_menu}")
            has_skip = page.locator("text=Lewati dulu").count() > 0
            check("tombol 'Lewati dulu' ada di step 1", has_skip, "")

            # ---- [5b] Notifikasi lengkapi onboarding di 3 halaman ----
            print("\n[5b] Notifikasi 'Lengkapi onboarding' (Belum onboarded)")
            for path, label in (
                ("/", "Beranda"),
                ("/pengetahuan", "Pengetahuan"),
                ("/dashboard/settings", "Pengaturan"),
            ):
                page.goto(f"{FRONT}{path}", wait_until="domcontentloaded")
                try:
                    page.wait_for_selector("text=Lengkapi", timeout=20000)
                    found = page.locator("text=Lengkapi").count() > 0
                except Exception:
                    found = False
                check(f"{label} → notifikasi onboarding tampil", found, path)
                if found:
                    check(
                        f"{label} → ada tombol menuju /onboarding",
                        page.locator('a[href="/onboarding"]').count() > 0,
                        "",
                    )

            # ---- [6] Klik Lewati -> /dashboard + gerbang (tidak loop) ----
            print("\n[6] Klik 'Lewati dulu'")
            # [5b] tadi sudah pindah-pindah halaman -> balik ke /onboarding dulu
            page.goto(f"{FRONT}/onboarding", wait_until="domcontentloaded")
            page.wait_for_selector("text=Lewati dulu", timeout=30000)
            page.locator("text=Lewati dulu").first.click()
            page.wait_for_url(lambda u: "/dashboard" in u, timeout=30000)
            page.wait_for_timeout(2500)
            on_dash = "/dashboard" in page.url
            gate_again = wait_gate(page, timeout=8000)
            check("mendarat di /dashboard", on_dash, page.url.replace(FRONT, ""))
            check("dashboard tetap terkunci (gerbang muncul lagi)", gate_again, "")
            check("tidak terlempar balik ke /onboarding", "/onboarding" not in page.url, "")

            # ---- [7] Console error fatal ----
            print("\n[7] Console error scan")
            bad = [
                e for e in console_errors
                if re.search(r"onboarding|is not defined|Cannot read|500", e, re.I)
            ]
            check("tanpa error console fatal", len(bad) == 0, f"{len(bad)}: {bad[:1]}")

            # ---- [8] REGRESI: user yang SUDAH onboarding tetap normal ----
            print("\n[8] User sudah onboarding → dashboard normal (tanpa gerbang)")
            plant = admin.table("master_plants").select("id").limit(1).execute().data[0]
            admin.table("user_crops").insert({
                "user_id": user_id,
                "plant_id": plant["id"],
                "media_tanam": "pot_polybag",
                "luas_lahan": 1,
                "budget": 100000,
                "status": "growing",
            }).execute()
            # Hard reload agar state onboarding dihitung ulang dari server
            page.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page.wait_for_timeout(12000)
            gate_gone = page.locator(f"text={GATE_TEXT}").count() == 0
            check("dashboard tanpa gerbang setelah onboarding", gate_gone, "")
            body = page.locator("body").inner_text()
            check(
                "halaman dashboard render (konten atau state memuat)",
                ("Aksi Cepat" in body)
                or ("Memuat dashboard" in body)
                or re.search(r"Selamat (Pagi|Siang|Sore|Malam)", body) is not None,
                re.sub(r"\s+", " ", body)[-160:],
            )
            check(
                "sidebar tidak ada menu terkunci lagi",
                page.locator('aside a[href="/onboarding"]').count() == 0,
                f"{page.locator('aside a[href=\"/onboarding\"]').count()} item",
            )
            # Notifikasi onboarding harus HILANG setelah onboarding selesai
            page.goto(f"{FRONT}/", wait_until="domcontentloaded")
            page.wait_for_timeout(3500)
            check(
                "notifikasi onboarding hilang setelah selesai",
                page.locator("text=Lengkapi onboarding kamu").count() == 0,
                "",
            )

            browser.close()

    except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
        check("skrip berjalan tanpa exception", False, repr(e)[:200])
    finally:
        print("\n[Cleanup]")
        if user_id:
            try:
                admin.auth.admin.delete_user(user_id)
                print("  user uji dihapus (cascade)")
            except Exception as e:  # noqa: BLE001
                print(f"  cleanup gagal: {e}")

    print("\n" + "=" * 66)
    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        if not ok:
            print(f"  FAIL  {name}  [{detail}]")
    print(f"HASIL: {passed}/{total} PASS")
    print("=" * 66)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
