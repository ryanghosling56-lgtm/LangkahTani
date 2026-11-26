"""Uji BROWSER Tahap 27 — Tur Panduan Interaktif dashboard LangkahTani.

Cakupan (sesuai spesifikasi T27):
  [A] Desktop: pengguna onboarded + sambutan T26 sudah ditangani
      - kunjungan /dashboard -> overlay tur auto-buka (sorot + tooltip)
      - indikator "1 dari 7", target profil disorot (ring ada)
      - Berikutnya -> langkah bertambah; Sebelumnya -> mundur
      - langkah 7 -> tombol "Selesai"; klik -> kartu penutup dengan pesan
        persis "Semua siap! Yuk, mulai perjalanan berkebunmu bersama
        LangkahTani." + CTA (user punya tanaman -> "Lihat Tugas
        Perawatan" -> /dashboard/tugas)
      - reload /dashboard -> tur TIDAK auto-buka lagi (persist completed_at)
  [B] Skip: klik "Lewati" -> overlay tutup; keluar-balik dashboard &
      reload -> tur tidak muncul kembali (skipped_at persisten)
  [C] Jalankan ulang dari Pengaturan (user B yang sudah skip):
      kartu "Tur Panduan Dashboard" -> "Jalankan Tur" -> /dashboard ->
      tur terbuka lagi dari langkah 1
  [D] Mobile 390x844: tur auto-buka; tooltip terlihat penuh dalam viewport
      (tidak terpotong); target nav memakai bottom-nav; semua 7 langkah
      bisa dinavigasi sampai selesai
  [E] Pengguna BELUM onboarding: tur TIDAK muncul (gerbang onboarding)
  [F] DB: baris interactive_tour_progress terisi (started/completed/skipped)
      — hanya bila migrasi 048 sudah dijalankan; jika belum, mode
      degradasi localStorage dipakai (assert disesuaikan)

Anti-bertumpukan (diuji diam-diam di [A]/[D]): sambutan T26 (bila masih
tampil) didahulukan — tur baru auto-buka di kunjungan berikutnya.

CATATAN MODE: bila migrasi 048 BELUM dijalankan, state tur jatuh ke
localStorage (mode degradasi); assert A-E tetap valid. Yang TIDAK bisa
diuji tanpa migrasi: persistensi lintas perangkat & RLS antar user.

Cara jalan (prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome/
playwright terpasang, env Supabase service key tersedia):
    cd backend
    python -X utf8 scripts/test_t27_interactive_tour.py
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

PASS = "TestTour123!"
HEX = uuid.uuid4().hex[:8]
EMAIL_A = f"tour-a-{HEX}@test-langkahtani.local"
EMAIL_B = f"tour-b-{HEX}@test-langkahtani.local"
EMAIL_D = f"tour-d-{HEX}@test-langkahtani.local"
EMAIL_E = f"tour-e-{HEX}@test-langkahtani.local"

SHOT_DIR = os.path.dirname(os.path.abspath(__file__))

FINISH_TEXT = (
    "Semua siap! Yuk, mulai perjalanan berkebunmu bersama LangkahTani."
)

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


def seed_crop(admin, uid: str):
    """Seed satu tanaman -> user dianggap onboarded (gerbang terbuka)."""
    plant = admin.table("master_plants").select("id").limit(1).execute().data
    assert plant, "master_plants kosong (prasyarat test)"
    from datetime import datetime, timedelta, timezone
    planted = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    admin.table("user_crops").insert(
        {
            "user_id": uid,
            "plant_id": plant[0]["id"],
            "media_tanam": "pot_polybag",
            "luas_lahan": 1,
            "budget": 100,
            "status": "growing",
            "planted_at": planted,
        }
    ).execute()


def predismiss_welcome(admin, uid: str) -> bool:
    """Tandai sambutan T26 sudah ditangani (insert guide_onboarding_steps).

    Return False bila migrasi 047 belum jalan (tabel tidak ada) — test
    lalu fallback menutup sambutan lewat UI.
    """
    from datetime import datetime, timezone
    try:
        admin.table("guide_onboarding_steps").insert(
            {
                "user_id": uid,
                "dismissed_at": datetime.now(timezone.utc).isoformat(),
                "winback_state": "dismissed",
            }
        ).execute()
        return True
    except Exception as e:  # noqa: BLE001 — mode degradasi: tabel belum ada
        print(f"  (info) pre-dismiss sambutan via DB gagal: {str(e)[:80]}")
        return False


def dismiss_welcome_ui(page, timeout=8000) -> bool:
    """Fallback UI: tutup sambutan T26 bila masih tampil ('Nanti Saja')."""
    try:
        btn = page.locator(
            '[role="dialog"] button:has-text("Nanti Saja")'
        )
        btn.wait_for(state="visible", timeout=timeout)
        btn.first.click()
        page.wait_for_selector('[role="dialog"]', state="detached", timeout=10000)
        return True
    except Exception:
        return False


def login_ui(page, email: str):
    """Login lewat UI /auth (pola retry test_t26_initial_guide)."""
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


def open_dashboard(page):
    """Ke /dashboard + pastikan sambutan T26 (kalau ada) sudah ditangani.

    Return True bila sambutan ditutup lewat UI (fallback tanpa migrasi 047).
    Dalam mode fallback, sambutan ditutup di sesi yang sama -> sesi
    berikutnya baru tur auto-buka (anti-tumpuk by design) -> sekali
    navigate /dashboard lagi agar test fokus ke tur.
    """
    page.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
    page.wait_for_selector(
        "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
    )
    dismissed = dismiss_welcome_ui(page, timeout=3000)
    if dismissed:
        page.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
        page.wait_for_selector(
            "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
        )
    return dismissed


def wait_tour_open(page, timeout=30000):
    page.wait_for_selector("[data-tour-tooltip]", timeout=timeout)


def tour_closed(page) -> bool:
    return page.locator("[data-tour-tooltip]").count() == 0


def main():
    from playwright.sync_api import sync_playwright

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)
    uid_a = uid_b = uid_d = uid_e = None

    try:
        print("\n[0] Setup user uji A/B/D/E + seed tanaman (onboarded)")
        uid_a = create_confirmed(admin, anon, EMAIL_A)
        uid_b = create_confirmed(admin, anon, EMAIL_B)
        uid_d = create_confirmed(admin, anon, EMAIL_D)
        uid_e = create_confirmed(admin, anon, EMAIL_E)
        for uid in (uid_a, uid_b, uid_d):
            seed_crop(admin, uid)  # uid_e sengaja TANPA tanaman = belum onboarded
        check("user uji A/B/D/E siap (E belum onboarding)", True)

        # Sambutan T26 sudah ditangani di DB agar fokus test = tur murni.
        db_dismiss = all(
            predismiss_welcome(admin, uid) for uid in (uid_a, uid_b, uid_d)
        )
        print(
            f"  (info) pre-dismiss sambutan T26 via DB: "
            f"{'OK' if db_dismiss else 'gagal (mode degradasi — fallback UI)'}"
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # ============ [A] Desktop: auto-open + navigasi + selesai ============
            print("\n[A] Desktop — auto-open, navigasi 7 langkah, Selesai")
            ctx_a = browser.new_context(viewport={"width": 1280, "height": 800})
            page_a = ctx_a.new_page()
            track_console(page_a)

            login_ui(page_a, EMAIL_A)
            check("A: login browser OK", True)

            dismissed_ui = open_dashboard(page_a)
            if not db_dismiss and not dismissed_ui:
                check("A: sambutan T26 ditangani (DB/UI)", False, "masih tampil")
            wait_tour_open(page_a)
            check("A: tur auto-buka di /dashboard", True)

            # Indikator langkah + sorotan profil (langkah 1)
            tip = page_a.locator("[data-tour-tooltip]")
            check("A: tooltip langkah 1 tampil", tip.count() == 1)
            check(
                "A: indikator '1 dari 7'",
                tip.inner_text().find("1 dari 7") >= 0,
                tip.inner_text().replace("\n", "|")[:80],
            )
            check(
                "A: ring sorot ada (target profil terlihat)",
                page_a.locator("[data-tour-ring]").count() == 1,
            )
            check(
                "A: judul langkah profil sesuai",
                page_a.locator("text=Profil & Pengaturan Akun").count() > 0,
            )
            page_a.screenshot(
                path=os.path.join(SHOT_DIR, "t27_step1_desktop.png"), full_page=False
            )

            # Berikutnya -> "2 dari 7"; Sebelumnya -> "1 dari 7" (navigasi valid)
            page_a.locator('[data-tour-tooltip] button:has-text("Berikutnya")').first.click()
            page_a.wait_for_selector("text=Cuaca & Insight Kebun", timeout=10000)
            check(
                "A: Berikutnya -> langkah 2 ('2 dari 7')",
                "2 dari 7" in page_a.locator("[data-tour-tooltip]").inner_text(),
            )
            check(
                "A: target langkah 2 (widget cuaca) disorot",
                page_a.locator("[data-tour-ring]").count() == 1,
            )
            page_a.locator('[data-tour-tooltip] button:has-text("Sebelumnya")').first.click()
            page_a.wait_for_selector("text=Profil & Pengaturan Akun", timeout=10000)
            check(
                "A: Sebelumnya -> kembali langkah 1",
                "1 dari 7" in page_a.locator("[data-tour-tooltip]").inner_text(),
            )

            # Sisa langkah sampai 7 (semua menu ada target -> ring tampil)
            titles = [
                "Cuaca & Insight Kebun",
                "Progres Kebun",
                "Menu Kebun Saya",
                "Menu Tugas",
                "Menu Pengetahuan",
                "Menu Chat AI",
            ]
            ok_all_ring = True
            for i, title in enumerate(titles, start=2):
                page_a.locator(
                    '[data-tour-tooltip] button:has-text("Berikutnya")'
                ).first.click()
                page_a.wait_for_selector(f"text={title}", timeout=10000)
                step_txt = page_a.locator("[data-tour-tooltip]").inner_text()
                if f"{i} dari 7" not in step_txt:
                    ok_all_ring = False
                if page_a.locator("[data-tour-ring]").count() != 1:
                    ok_all_ring = False
            check("A: langkah 2..7 tampil + indikator benar + ring tiap target",
                  ok_all_ring)

            # Tombol terakhir = "Selesai" -> kartu penutup + CTA tanaman
            check(
                "A: tombol langkah terakhir 'Selesai'",
                page_a.locator(
                    '[data-tour-tooltip] button:has-text("Selesai")'
                ).count()
                > 0,
            )
            page_a.locator('[data-tour-tooltip] button:has-text("Selesai")').first.click()
            page_a.wait_for_selector("[data-tour-finish]", timeout=10000)
            finish_txt = page_a.locator("[data-tour-finish]").inner_text()
            check(
                "A: kartu penutup + pesan persis sesuai spesifikasi",
                FINISH_TEXT in finish_txt,
                finish_txt.replace("\n", "|")[:90],
            )
            check(
                "A: CTA sesuai (punya tanaman -> Lihat Tugas Perawatan)",
                page_a.locator(
                    '[data-tour-cta]:has-text("Lihat Tugas Perawatan")'
                ).count()
                > 0,
            )
            page_a.screenshot(
                path=os.path.join(SHOT_DIR, "t27_finish_desktop.png"),
                full_page=False,
            )
            # Klik CTA -> halaman tugas
            page_a.locator("[data-tour-cta]").first.click()
            page_a.wait_for_url("**/dashboard/tugas", timeout=30000)
            check("A: CTA menuju /dashboard/tugas", True)

            # Reload /dashboard -> tur TIDAK auto-buka lagi (persisten)
            page_a.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page_a.wait_for_selector(
                "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
            )
            page_a.wait_for_timeout(4000)
            check("A: setelah selesai, tur tidak auto-buka lagi", tour_closed(page_a))
            ctx_a.close()

            # ============ [B] Desktop: Lewati persisten ============
            print("\n[B] Desktop — 'Lewati' -> tur tidak muncul kembali")
            ctx_b = browser.new_context(viewport={"width": 1280, "height": 800})
            page_b = ctx_b.new_page()
            track_console(page_b)

            login_ui(page_b, EMAIL_B)
            check("B: login browser OK", True)

            open_dashboard(page_b)
            wait_tour_open(page_b)
            check("B: tur auto-buka (user baru)", True)
            page_b.locator('[data-tour-tooltip] button:has-text("Lewati")').first.click()
            page_b.wait_for_selector("[data-tour-tooltip]", state="detached", timeout=10000)
            check("B: 'Lewati' menutup tur", True)

            # Keluar-balik halaman dashboard (kebun -> dashboard)
            page_b.goto(f"{FRONT}/dashboard/kebun", wait_until="domcontentloaded")
            page_b.wait_for_timeout(1500)
            page_b.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page_b.wait_for_selector(
                "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
            )
            page_b.wait_for_timeout(4000)
            check("B: kunjungan dashboard berikutnya tanpa tur", tour_closed(page_b))

            # Reload keras pun tetap tanpa tur
            page_b.reload(wait_until="domcontentloaded")
            page_b.wait_for_selector(
                "text=/Selamat (Pagi|Siang|Sore|Malam)/", timeout=60000
            )
            page_b.wait_for_timeout(4000)
            check("B: setelah reload tetap tanpa tur", tour_closed(page_b))
            ctx_b.close()

            # ============ [C] Desktop: jalankan ulang dari Pengaturan ============
            print("\n[C] Desktop — Jalankan Tur dari Pengaturan")
            ctx_c = browser.new_context(viewport={"width": 1280, "height": 800})
            page_c = ctx_c.new_page()
            track_console(page_c)

            login_ui(page_c, EMAIL_B)  # user yang sudah skip di [B]
            page_c.goto(f"{FRONT}/dashboard/settings", wait_until="domcontentloaded")
            page_c.wait_for_selector("text=Tur Panduan Dashboard", timeout=30000)
            check("C: opsi 'Tur Panduan Dashboard' ada di Pengaturan", True)
            page_c.locator('button:has-text("Jalankan Tur")').first.click()
            page_c.wait_for_url("**/dashboard", timeout=30000)
            wait_tour_open(page_c)
            check("C: 'Jalankan Tur' membuka tur lagi dari langkah 1", True)
            check(
                "C: kembali ke indikator '1 dari 7'",
                "1 dari 7" in page_c.locator("[data-tour-tooltip]").inner_text(),
            )
            page_c.screenshot(
                path=os.path.join(SHOT_DIR, "t27_restart_settings.png"),
                full_page=False,
            )
            # Tutup agar user B tidak meninggalkan tur terbuka (lanjut [F])
            page_c.locator('[data-tour-tooltip] button:has-text("Lewati")').first.click()
            page_c.wait_for_selector("[data-tour-tooltip]", state="detached", timeout=10000)
            ctx_c.close()

            # ============ [D] Mobile: auto-open + 7 langkah + tidak terpotong ============
            print("\n[D] Mobile 390x844 — auto-open, tooltip utuh, bottom-nav target")
            ctx_m = browser.new_context(
                viewport={"width": 390, "height": 844}, is_mobile=True
            )
            page_m = ctx_m.new_page()
            track_console(page_m)

            login_ui(page_m, EMAIL_D)
            check("D: login browser OK", True)

            open_dashboard(page_m)
            wait_tour_open(page_m)
            check("D: tur auto-buka (mobile)", True)

            # Tooltip tidak terpotong: bounding box wajib dalam viewport
            box = page_m.locator("[data-tour-tooltip]").bounding_box()
            in_view = (
                box is not None
                and box["x"] >= -1
                and box["y"] >= -1
                and box["x"] + box["width"] <= 391
                and box["y"] + box["height"] <= 845
            )
            check(
                "D: tooltip tidak terpotong viewport mobile",
                in_view,
                f"box={box}",
            )
            page_m.screenshot(
                path=os.path.join(SHOT_DIR, "t27_step1_mobile.png"), full_page=False
            )

            # Navigasi penuh 1 -> 7 di mobile; ring tiap langkah tampil
            ok_mobile = True
            fail_notes: list[str] = []
            mobile_titles = [
                "Cuaca & Insight Kebun",
                "Progres Kebun",
                "Menu Kebun Saya",
                "Menu Tugas",
                "Menu Pengetahuan",
                "Menu Chat AI",
            ]
            for i, title in enumerate(mobile_titles, start=2):
                page_m.locator(
                    '[data-tour-tooltip] button:has-text("Berikutnya")'
                ).first.click()
                page_m.wait_for_selector(f"text={title}", timeout=10000)
                page_m.wait_for_timeout(400)  # biar posisi target stabil dulu
                step_txt = page_m.locator("[data-tour-tooltip]").inner_text()
                if f"{i} dari 7" not in step_txt:
                    ok_mobile = False
                    fail_notes.append(f"langkah {i}: indikator hilang")
                if page_m.locator("[data-tour-ring]").count() != 1:
                    ok_mobile = False
                    fail_notes.append(
                        f"langkah {i} ({title}): ring={page_m.locator('[data-tour-ring]').count()}"
                    )
                bx = page_m.locator("[data-tour-tooltip]").bounding_box()
                if not (
                    bx
                    and bx["x"] >= -1
                    and bx["y"] >= -1
                    and bx["x"] + bx["width"] <= 391
                    and bx["y"] + bx["height"] <= 845
                ):
                    ok_mobile = False
                    fail_notes.append(f"langkah {i}: tooltip terpotong {bx}")
            check(
                "D: 7 langkah mobile — indikator, ring, tooltip utuh",
                ok_mobile,
                "; ".join(fail_notes[:4]),
            )

            # Target nav mobile memakai bottom-nav (bukan sidebar tersembunyi):
            # dari langkah 7 mundur 3x -> langkah 4 (Menu Kebun Saya).
            for _ in range(3):
                page_m.locator(
                    '[data-tour-tooltip] button:has-text("Sebelumnya")'
                ).first.click()
                page_m.wait_for_timeout(400)
            page_m.wait_for_selector("text=Menu Kebun Saya", timeout=10000)
            ring_box = page_m.locator("[data-tour-ring]").bounding_box()
            check(
                "D: target nav mobile = bottom-nav (setengah bawah layar)",
                ring_box is not None and ring_box["y"] > 844 / 2,
                f"ring={ring_box}",
            )

            # Selesai di mobile -> kartu penutup tampil utuh
            for _ in range(3):
                page_m.locator(
                    '[data-tour-tooltip] button:has-text("Berikutnya")'
                ).first.click()
                page_m.wait_for_timeout(500)
            page_m.locator('[data-tour-tooltip] button:has-text("Selesai")').first.click()
            page_m.wait_for_selector("[data-tour-finish]", timeout=10000)
            check(
                "D: kartu penutup mobile + pesan persis",
                FINISH_TEXT in page_m.locator("[data-tour-finish]").inner_text(),
            )
            # User D punya tanaman -> CTA tugas
            check(
                "D: CTA mobile -> Lihat Tugas Perawatan",
                page_m.locator(
                    '[data-tour-cta]:has-text("Lihat Tugas Perawatan")'
                ).count()
                > 0,
            )
            page_m.screenshot(
                path=os.path.join(SHOT_DIR, "t27_finish_mobile.png"),
                full_page=False,
            )
            ctx_m.close()

            # ============ [E] Desktop: belum onboarding -> tanpa tur ============
            print("\n[E] Desktop — pengguna BELUM onboarding")
            ctx_e = browser.new_context(viewport={"width": 1280, "height": 800})
            page_e = ctx_e.new_page()
            track_console(page_e)

            login_ui(page_e, EMAIL_E)
            check("E: login browser OK", True)

            page_e.goto(f"{FRONT}/dashboard", wait_until="domcontentloaded")
            page_e.wait_for_selector(
                "text=Lengkapi Onboarding Dulu", timeout=60000
            )
            page_e.wait_for_timeout(3000)
            check("E: gerbang onboarding tampil (regresi)", True)
            check(
                "E: tur TIDAK tampil sebelum onboarding",
                page_e.locator("[data-tour-tooltip]").count() == 0,
            )
            ctx_e.close()

            browser.close()

        # ============ [F] DB: state tur persisten (bila migrasi 048 jalan) ============
        print("\n[F] DB — baris interactive_tour_progress")
        try:
            rows = (
                admin.table("interactive_tour_progress")
                .select("user_id, started_at, completed_at, skipped_at, last_step")
                .in_("user_id", [u for u in (uid_a, uid_b, uid_d) if u])
                .execute()
                .data
            )
            by_uid = {r["user_id"]: r for r in rows}
            ra, rb, rd = by_uid.get(uid_a), by_uid.get(uid_b), by_uid.get(uid_d)
            check(
                "F: user A — completed_at terisi + last_step=6",
                bool(ra and ra["completed_at"] and (ra["last_step"] or 0) == 6),
                f"{ra}",
            )
            check(
                "F: user B — skipped_at terisi (tanpa completed_at)",
                bool(rb and rb["skipped_at"] and not rb["completed_at"]),
                f"{rb}",
            )
            check(
                "F: user D — completed_at terisi (mobile)",
                bool(rd and rd["completed_at"]),
                f"{rd}",
            )
        except Exception as e:  # noqa: BLE001 — migrasi 048 belum jalan = mode degradasi
            check(
                "F: migrasi 048 belum dijalankan -> mode degradasi diterima",
                "interactive_tour_progress" in str(e) or "PGRST" in str(e),
                str(e)[:120],
            )

        # ---- Console error scan (yang relevan dengan fitur ini) ----
        print("\n[4] Console error scan")
        bad = [
            e
            for e in console_errors
            if re.search(
                r"PGRST|interactive_tour|useInteractiveTour|Uncaught|is not defined",
                e,
                re.I,
            )
        ]
        check(
            "tanpa error console terkait tur/query",
            len(bad) == 0,
            f"{len(bad)} error: {bad[:2]}",
        )
        other = [e for e in console_errors if e not in bad]
        if other:
            print(f"  (info) {len(other)} console error non-tur: {other[:2]}")

    except Exception as e:  # noqa: BLE001 — test runner: gagal = FAIL, tetap cleanup
        check("skrip berjalan tanpa exception", False, repr(e)[:200])
    finally:
        print("\n[Cleanup]")
        for uid, label in ((uid_a, "A"), (uid_b, "B"), (uid_d, "D"), (uid_e, "E")):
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
