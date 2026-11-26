"""Uji BROWSER Tahap 26 — Panduan Awal Interaktif LangkahTani.

Cakupan (sesuai spesifikasi T26):
  [A] Pengguna pasca-onboarding (data lengkap):
      - sambutan pertama tampil di /dashboard (Mulai Panduan / Nanti Saja)
      - checklist 4 langkah tampil, progres 4/4 dari DATA AKTUAL
      - klik "Mulai Panduan" -> modal tertutup + panduan auto-selesai
        (keempat langkah terpenuhi -> status "Selesai" tanpa centang manual)
      - navigasi langkah "Periksa Profil" -> /dashboard/settings -> kembali
      - reload -> sambutan TIDAK muncul lagi (persistensi pilihan)
  [B] Pengguna data-separuh (mobile 390x844):
      - progres otomatis 2/4 (profil+tanaman ada; tugas & artikel belum)
      - klik "Nanti Saja" -> reload -> sambutan tidak muncul lagi
      - checklist tetap bisa dibuka, 2 langkah ber-badge "Selesai"
  [C] Pengguna BELUM onboarding:
      - gerbang "Lengkapi Onboarding Dulu" tampil (regresi)
      - sambutan & checklist TIDAK tampil sebelum onboarding selesai

CATATAN MODE: bila migrasi 047 BELUM dijalankan (tabel
guide_onboarding_steps tidak ada), fitur berjalan mode degradasi
(state lokal + localStorage). Assert dirancang valid di KEDUA mode;
yang TIDAK bisa diuji tanpa migrasi: persistensi lintas perangkat &
RLS antar user (lihat laporan).

CATATAN T27 (Tur Panduan Interaktif): setelah sambutan T26 ditangani,
kunjungan /dashboard BERIKUTNYA menampilkan overlay tur (by design).
Test ini TIDAK menguji tur (lihat test_t27_interactive_tour.py) —
helper dismiss_tour_if_open menutup overlay agar langkah klik di bawah
tidak terblokir penangkap-klik tur.

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome/
playwright terpasang, env Supabase service key tersedia):
    cd backend
    python -X utf8 scripts/test_t26_initial_guide.py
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

PASS = "TestGuide123!"
HEX = uuid.uuid4().hex[:8]
EMAIL_A = f"guide-a-{HEX}@test-langkahtani.local"
EMAIL_B = f"guide-b-{HEX}@test-langkahtani.local"
EMAIL_C = f"guide-c-{HEX}@test-langkahtani.local"

SHOT_DIR = os.path.dirname(os.path.abspath(__file__))

results: list[tuple[str, bool, str]] = []
console_errors: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def create_confirmed(admin, anon, email: str) -> str:
    """Buat user uji + konfirmasi email (pola test baku repo)."""
    signup = anon.auth.sign_up({"email": email, "password": PASS})
    uid = signup.user.id
    admin.auth.admin.update_user_by_id(uid, {"email_confirm": True})
    return uid


def seed(admin, uid: str, *, profile=True, crop=True, task=False, read=False):
    """Seed data aktual yang menentukan progres panduan (bukan centang manual)."""
    if profile:
        existing = (
            admin.table("user_profiles")
            .select("user_id")
            .eq("user_id", uid)
            .limit(1)
            .execute()
            .data
        )
        payload = {
            "full_name": "Uji Panduan",
            "location": "Jakarta Selatan",
        }
        if existing:
            admin.table("user_profiles").update(payload).eq(
                "user_id", uid
            ).execute()
        else:  # trigger profile belum membuat baris -> insert
            admin.table("user_profiles").insert(
                {"user_id": uid, **payload}
            ).execute()
    crop_id = None
    if crop:
        plant = (
            admin.table("master_plants").select("id").limit(1).execute().data
        )
        assert plant, "master_plants kosong (prasyarat test)"
        from datetime import datetime, timedelta, timezone
        planted = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        row = (
            admin.table("user_crops")
            .insert(
                {
                    "user_id": uid,
                    "plant_id": plant[0]["id"],
                    "media_tanam": "pot_polybag",
                    "luas_lahan": 1,
                    "budget": 100,
                    "status": "growing",
                    "planted_at": planted,
                }
            )
            .execute()
            .data
        )
        crop_id = row[0]["id"]
    if task and crop_id:
        from datetime import datetime, timezone
        admin.table("daily_tasks").insert(
            {
                "user_id": uid,
                "crop_id": crop_id,
                "day_number": 1,
                "phase_number": 1,
                "task_index": 0,
                "task_text": "Siram tanaman secukupnya",
                "is_completed": True,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }
        ).execute()
    if read:
        art = (
            admin.table("knowledge_articles")
            .select("id")
            .eq("status", "published")
            .limit(1)
            .execute()
            .data
        )
        assert art, "tidak ada artikel published (prasyarat test)"
        admin.table("article_reads").insert(
            {"user_id": uid, "article_id": art[0]["id"]}
        ).execute()


def login_ui(page, email: str):
    """Login lewat UI /auth (pola retry test_chat_scan_fab)."""
    page.goto(f"{FRONT}/auth", wait_until="domcontentloaded")
    page.wait_for_selector("#login-email", timeout=30000)
    submit = page.locator("form:has(#login-email) button[type=submit]").first
    for _ in range(15):
        page.fill("#login-email", email)
        page.fill("#login-password", PASS)
        page.wait_for_timeout(700)
        if page.input_value("#login-email") == email and not submit.is_disabled():
            break
    submit.click()
    page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)


def track_console(page):
    page.on(
        "console",
        lambda m: console_errors.append(m.text) if m.type == "error" else None,
    )


def dismiss_tour_if_open(page, timeout=2500):
    """[T27] Tutup overlay Tur Panduan bila tampil (kunjungan /dashboard
    berikutnya pasca-sambutan). Lewati -> tur tidak muncul lagi; ini hanya
    agar alur test T26 tidak terblokir penangkap-klik overlay."""
    try:
        tip = page.locator("[data-tour-tooltip]")
        tip.wait_for(state="visible", timeout=timeout)
        page.locator('[data-tour-tooltip] button:has-text("Lewati")').first.click()
        page.wait_for_selector("[data-tour-tooltip]", state="detached", timeout=8000)
        print("  (info) overlay tur T27 dibuka -> di-Lewati untuk test T26")
        return True
    except Exception:
        return False


def main():
    from playwright.sync_api import sync_playwright

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)
    uid_a = uid_b = uid_c = None

    try:
        print("\n[0] Setup user uji A/B/C + seed data aktual")
        uid_a = create_confirmed(admin, anon, EMAIL_A)
        uid_b = create_confirmed(admin, anon, EMAIL_B)
        uid_c = create_confirmed(admin, anon, EMAIL_C)
        seed(admin, uid_a, profile=True, crop=True, task=True, read=True)  # 4/4
        seed(admin, uid_b, profile=True, crop=True)                        # 2/4
        # uid_c: tanpa seed -> belum onboarding
        check("user uji A/B/C + seed siap", bool(uid_a and uid_b and uid_c))

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # ============ [A] Desktop: pasca-onboarding, data lengkap ============
            print("\n[A] Desktop — pengguna pasca-onboarding (progres 4/4)")
            ctx_a = browser.new_context(viewport={"width": 1280, "height": 800})
            page_a = ctx_a.new_page()
            track_console(page_a)

            login_ui(page_a, EMAIL_A)
            check("A: login browser OK", True)

            page_a.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            # Greeting spesifik (banner pengumuman layout juga mengandung
            # "Selamat" -> jangan pakai selector ambigu itu)
            page_a.wait_for_selector(
                "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
            )
            check(
                "A: gerbang onboarding tidak tampil",
                page_a.locator("text=Lengkapi Onboarding Dulu").count() == 0,
            )

            # Sambutan pertama tampil
            page_a.wait_for_selector(
                "text=Halo! Kenali LangkahTani dulu, yuk", timeout=30000
            )
            check("A: sambutan pertama tampil", True)

            # Checklist + progres OTOMATIS 4/4 dari data aktual
            check(
                "A: checklist tampil (Panduan Awal)",
                page_a.locator("text=Panduan Awal").count() > 0,
            )
            check(
                "A: progres otomatis 4/4 dari data aktual",
                page_a.locator("text=4/4 langkah selesai").count() > 0,
            )
            check(
                "A: tanpa checkbox manual (tidak ada input checkbox)",
                page_a.locator(
                    'div:has(> button[aria-expanded]) input[type="checkbox"]'
                ).count()
                == 0,
            )
            page_a.screenshot(
                path=os.path.join(SHOT_DIR, "t26_welcome_desktop.png"),
                full_page=False,
            )

            # Mulai Panduan -> modal tutup + auto-selesai (semua langkah terpenuhi)
            page_a.locator(
                '[role="dialog"] button:has-text("Mulai Panduan")'
            ).first.click()
            page_a.wait_for_selector(
                '[role="dialog"]', state="detached", timeout=15000
            )
            check("A: 'Mulai Panduan' menutup sambutan", True)
            page_a.wait_for_selector(
                "text=Semua langkah terpenuhi", timeout=15000
            )
            check("A: panduan auto-selesai (tanpa centang manual)", True)

            # Navigasi langkah -> halaman target terbuka
            page_a.locator(
                'a[href="/dashboard/settings"]:has-text("Periksa Profil")'
            ).first.click()
            page_a.wait_for_url("**/dashboard/settings", timeout=30000)
            check("A: navigasi 'Periksa Profil' -> /dashboard/settings", True)
            page_a.go_back()
            page_a.wait_for_selector("text=Selamat", timeout=30000)
            check("A: kembali ke dashboard OK", True)
            # [T27] Sambutan sudah ditangani -> kunjungan dashboard ini bisa
            # membuka overlay tur; tutup agar reload & assert berikutnya bersih.
            dismiss_tour_if_open(page_a)

            # Reload -> sambutan TIDAK muncul lagi (persistensi pilihan)
            page_a.reload(wait_until="domcontentloaded")
            page_a.wait_for_selector("text=Panduan Awal", timeout=60000)
            page_a.wait_for_timeout(1500)
            check(
                "A: setelah reload sambutan tidak muncul lagi",
                page_a.locator("text=Halo! Kenali LangkahTani dulu, yuk").count()
                == 0,
            )
            ctx_a.close()

            # ============ [B] Mobile: data separuh (2/4) + Nanti Saja ============
            print("\n[B] Mobile 390x844 — pengguna data-separuh (progres 2/4)")
            ctx_b = browser.new_context(
                viewport={"width": 390, "height": 844}, is_mobile=True
            )
            page_b = ctx_b.new_page()
            track_console(page_b)

            login_ui(page_b, EMAIL_B)
            check("B: login browser OK", True)

            page_b.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page_b.wait_for_selector(
                "text=Halo! Kenali LangkahTani dulu, yuk", timeout=60000
            )
            check("B: sambutan pertama tampil (mobile)", True)
            # Tunggu konten utama (greeting) -> checklist ikut terender,
            # baru assert angka progres.
            page_b.wait_for_selector(
                "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
            )
            check(
                "B: progres otomatis 2/4 (tugas & artikel belum ada)",
                page_b.locator("text=2/4 langkah selesai").count() > 0,
            )
            page_b.screenshot(
                path=os.path.join(SHOT_DIR, "t26_welcome_mobile.png"),
                full_page=False,
            )

            # Nanti Saja -> sambutan tertutup
            page_b.locator(
                '[role="dialog"] button:has-text("Nanti Saja")'
            ).first.click()
            page_b.wait_for_selector(
                '[role="dialog"]', state="detached", timeout=15000
            )
            check("B: 'Nanti Saja' menutup sambutan", True)

            # Reload -> tidak muncul lagi, progres tetap 2/4
            page_b.reload(wait_until="domcontentloaded")
            page_b.wait_for_selector("text=Panduan Awal", timeout=60000)
            page_b.wait_for_timeout(1500)
            check(
                "B: setelah reload sambutan tidak muncul lagi",
                page_b.locator("text=Halo! Kenali LangkahTani dulu, yuk").count()
                == 0,
            )
            check(
                "B: progres bertahan 2/4 setelah reload",
                page_b.locator("text=2/4 langkah selesai").count() > 0,
            )
            # [T27] Reload pasca-"Nanti Saja" -> sambutan tidak muncul, tapi
            # overlay tur panduan bisa tampil (by design) -> tutup dulu agar
            # klik checklist & banner di bawah tidak terblokir.
            dismiss_tour_if_open(page_b)
            # Banner pengumuman melayang (z-70) bisa menutupi header checklist
            # di mobile -> tutup dulu (user juga melakukan ini)
            ban_close = page_b.locator('button[aria-label="Tutup pengumuman"]')
            if ban_close.count() > 0:
                ban_close.first.click()
                page_b.wait_for_timeout(700)
            # Buka kembali checklist: 2 langkah ber-badge Selesai, 2 tidak
            page_b.locator(
                'div.bg-white:has-text("Panduan Awal") button[aria-expanded]'
            ).first.click()
            page_b.wait_for_selector(
                "text=Tambah Tanaman Pertama", timeout=10000
            )
            badges = page_b.locator(
                'div.bg-white:has-text("Panduan Awal") span:text-is("Selesai")'
            )
            check(
                "B: tepat 2 langkah ber-status Selesai (otomatis)",
                badges.count() == 2,
                f"{badges.count()} badge",
            )
            check(
                "B: keempat langkah dirender",
                page_b.locator("text=Jelajahi Pengetahuan").count() > 0,
            )
            page_b.screenshot(
                path=os.path.join(SHOT_DIR, "t26_checklist_mobile.png"),
                full_page=False,
            )
            ctx_b.close()

            # ============ [C] Desktop: belum onboarding ============
            print("\n[C] Desktop — pengguna BELUM onboarding")
            ctx_c = browser.new_context(viewport={"width": 1280, "height": 800})
            page_c = ctx_c.new_page()
            track_console(page_c)

            login_ui(page_c, EMAIL_C)
            check("C: login browser OK", True)

            page_c.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page_c.wait_for_selector(
                "text=Lengkapi Onboarding Dulu", timeout=60000
            )
            check("C: gerbang onboarding tampil (regresi)", True)
            check(
                "C: sambutan TIDAK tampil sebelum onboarding",
                page_c.locator("text=Halo! Kenali LangkahTani dulu, yuk").count()
                == 0,
            )
            check(
                "C: checklist TIDAK tampil sebelum onboarding",
                page_c.locator("text=Panduan Awal").count() == 0,
            )
            ctx_c.close()

            browser.close()

        # ---- Console error scan (yang relevan dengan fitur ini) ----
        print("\n[4] Console error scan")
        bad = [
            e
            for e in console_errors
            if re.search(r"PGRST|guide_onboarding|useInitialGuide|Uncaught", e, re.I)
        ]
        check(
            "tanpa error console terkait panduan/query",
            len(bad) == 0,
            f"{len(bad)} error: {bad[:2]}",
        )
        other = [e for e in console_errors if e not in bad]
        if other:
            print(f"  (info) {len(other)} console error non-panduan: {other[:2]}")

    except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
        check("skrip berjalan tanpa exception", False, repr(e)[:200])
    finally:
        print("\n[Cleanup]")
        for uid, label in ((uid_a, "A"), (uid_b, "B"), (uid_c, "C")):
            if uid:
                try:
                    admin.auth.admin.delete_user(uid)
                    print(f"  user uji {label} dihapus (cascade)")
                except Exception as e:  # noqa: BLE001
                    print(f"  cleanup {label} gagal: {e}")


main()
passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print(f"\n===== HASIL: {passed}/{total} PASS =====")
sys.exit(0 if passed == total else 1)
