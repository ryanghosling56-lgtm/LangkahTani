"""Uji regresi BROWSER: Admin Chat AI — kelola API key (credential) masked.

Kenapa skrip ini ada
--------------------
Tahap 4/5 menambahkan registry credential terpusat (tabel ai_credentials,
enkripsi Fernet) + UI "API Keys" di Admin > Chat AI > Model & Provider.
Jaminan keamanan yang diuji skrip ini lewat browser ASLI:
  - admin menambah API key  -> tampil HANYA masked (AIzaS…AAAA)
  - plaintext TIDAK PERNAH ada di DOM maupun response body API
  - DB menyimpan ciphertext (bisa didecrypt ulang oleh backend saja)
  - rotasi key (ganti key) & simpan tanpa key (tidak dirotasi)
  - nonaktif/aktifkan credential (dot hijau <-> abu)
  - hapus credential (dialog konfirmasi) + cascade bersih

Desain uji (bebas produk, aman):
  - provider KHUSUS UJI dibuat via service client (slug ujiadm…, priority
    999) -> kartunya muncul di UI tanpa menyentuh provider gemini/groq
    (registry gateway hanya mengenal slug tetap, jadi Chat AI tidak terdampak)
  - user uji dibuat + role='admin' di user_profiles (trigger 009 membuat
    profil otomatis saat signup)
  - SEMUA data uji dihapus di finally (provider cascade -> credential)

Prasyarat: backend :8000 + frontend dev :3000 hidup, Chrome terinstal,
migrasi 040_ai_credentials.sql SUDAH dijalankan, user/service key ada di
backend/.env.

Jalankan:
    cd backend
    python -X utf8 scripts/test_admin_ai_credentials.py

Artefak kegagalan: scripts/admin_ai_creds_fail.png
"""
import os
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
HEADLESS = os.getenv("HEADLESS", "1") != "0"

SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

HEX = uuid.uuid4().hex[:8]
EMAIL = f"admincreds-{HEX}@test-langkahtani.local"
PASS = "TestChat123!"
PROV_NAME = f"Uji Admin Key {HEX[:4]}"
PROV_SLUG = f"ujiadm{HEX[:6]}"  # pola ^[a-z0-9-]+$ ; BUKAN gemini/groq
CRED_NAME = "Kredensial Uji Utama"
# Key palsu ber-akhiran tetap agar mask mudah dipastikan (AIzaS…AAAA/BBBB)
KEY1 = f"AIzaSyUjiTestKey{HEX}AAAA"
KEY2 = f"AIzaSyUjiRotasiKey{HEX}BBB"  # sengaja 3 char terakhir unik utk cek

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def mask_of(key: str) -> str:
    # identik dengan credentials.mask_key — dipakai utk ekspektasi tampilan
    return f"{key[:5]}…{key[-4:]}"


def main() -> int:
    if not (SUPABASE_URL and ANON_KEY and SERVICE_KEY):
        print("Env Supabase tidak lengkap (SUPABASE_URL / ANON_KEY / SERVICE_ROLE).")
        return 1

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright Python belum terpasang.")
        return 1

    from supabase import create_client

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app.services.ai.credentials import decrypt_key  # noqa: E402  (enkripsi identik)

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    user_id: str | None = None
    prov_id: str | None = None
    cred_bodies: list[tuple[str, str, str]] = []  # (method, url, body-response)
    # Diagnostik jaringan credential: SEMUA request (body PATCH) + SEMUA
    # response termasuk status gagal — diprint bila ada FAIL.
    req_log: list[str] = []
    resp_log: list[str] = []

    try:
        # ================================================================
        print("\n[0] Setup: provider uji + admin uji")
        # ================================================================
        prov = (
            admin.table("ai_providers")
            .insert({
                "slug": PROV_SLUG,
                "name": PROV_NAME,
                "api_key_env": "",
                "priority": 999,
                "is_active": True,
            })
            .execute()
        )
        prov_id = (prov.data or [{}])[0].get("id")
        check("provider uji terdaftar", bool(prov_id), f"{PROV_SLUG}")

        anon = create_client(SUPABASE_URL, ANON_KEY)
        signup = anon.auth.sign_up({"email": EMAIL, "password": PASS})
        assert signup.user and signup.user.id, "signup gagal"
        user_id = signup.user.id
        admin.auth.admin.update_user_by_id(user_id, {"email_confirm": True})
        # Trigger 009 membuat user_profiles otomatis -> tinggal set role
        admin.table("user_profiles").update({"role": "admin"}).eq(
            "user_id", user_id
        ).execute()
        prof = admin.table("user_profiles").select("role").eq("user_id", user_id).execute()
        check("admin uji siap (role=admin)", (prof.data or [{}])[0].get("role") == "admin")

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=HEADLESS)
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = ctx.new_page()
            # Konfirmasi hapus memakai window.confirm -> auto-accept
            page.on("dialog", lambda d: d.accept())
            # Tangani error runtime Vue/Nuxt (diagnostic bila render gagal)
            page_errors: list[str] = []
            page.on("pageerror", lambda e: page_errors.append(str(e)[:200]))

            def _on_request(r):
                # Rekam body request mutation (menguji hipotesis body salah)
                try:
                    if "/admin/ai/credentials" in r.url and r.method in ("POST", "PATCH", "DELETE"):
                        req_log.append(
                            f"{r.method} {r.url.split('/api/')[-1]} body={ (r.post_data or '')[:160] }"
                        )
                except Exception:
                    pass

            def _on_response(r):
                # Rekam SEMUA response endpoint credential (audit kebocoran + diagnostik)
                try:
                    if "/admin/ai/credentials" in r.url:
                        try:
                            body = r.text()
                        except Exception:
                            body = ""
                        resp_log.append(
                            f"{r.request.method} {r.url.split('/api/')[-1]} -> {r.status} {body[:160]}"
                        )
                        if r.status < 400:
                            cred_bodies.append((r.request.method, r.url, body))
                except Exception:
                    pass

            page.on("request", _on_request)
            page.on("response", _on_response)

            def wait_cred_dot(mask: str, color: str, timeout: int = 8000) -> bool:
                """Tunggu dot credential (baris berisi `mask`) berwarna `color`.

                Setelah mutation, UI melewati fase loading (card hilang dari
                DOM) lalu re-render hasil refetch — assert instan/sleep tetap
                mudah salah. Ini menunggu keadaan akhir yang benar.
                """
                try:
                    page.wait_for_function(
                        """([m, c]) => {
                            const rows = [...document.querySelectorAll('div.rounded-xl.border')];
                            const row = rows.find(r => (r.textContent || '').includes(m));
                            if (!row) return false;
                            const dot = row.querySelector('span');
                            return !!dot && dot.className.includes(c);
                        }""",
                        [mask, color],
                        timeout=timeout,
                    )
                    return True
                except Exception:
                    return False

            def read_dot_class(mask: str) -> str:
                try:
                    row = card.locator("div.rounded-xl.border").filter(has_text=mask).first
                    return row.locator("span").first.get_attribute("class", timeout=2000) or ""
                except Exception:
                    return ""

            # ============================================================
            print("\n[1] LOGIN admin lewat UI (/auth)")
            # ============================================================
            page.goto(f"{FRONT}/auth", wait_until="domcontentloaded")
            page.wait_for_selector("#login-email", timeout=30000)
            submit = page.locator("form:has(#login-email) button[type=submit]").first
            filled = False
            for _ in range(15):
                page.fill("#login-email", EMAIL)
                page.fill("#login-password", PASS)
                page.wait_for_timeout(700)
                if page.input_value("#login-email") == EMAIL and not submit.is_disabled():
                    filled = True
                    break
            check("form login terisi & tombol aktif", filled)
            submit.click()
            try:
                page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)
                check("login berhasil (keluar dari /auth)", True, page.url.split(FRONT)[-1])
            except Exception as e:
                check("login berhasil (keluar dari /auth)", False, str(e)[:120])

            # ============================================================
            print("\n[2] Buka Admin > Chat AI > tab Model & Provider")
            # ============================================================
            page.goto(f"{FRONT}/admin/chat", wait_until="domcontentloaded")
            try:
                page.wait_for_selector('h1:has-text("Kelola Chat AI")', timeout=45000)
                check("halaman Admin Chat AI terbuka", "/admin/chat" in page.url, page.url.split(FRONT)[-1])
            except Exception as e:
                check("halaman Admin Chat AI terbuka", False, f"{page.url.split(FRONT)[-1]} {str(e)[:80]}")

            # h1 bisa tampil dari SSR SEBELUM hydration -> klik tab harus
            # menunggu Vue siap, kalau tidak listener @click belum terpasang
            # dan klik hilang percuma (tab tak aktif -> konten tak render).
            try:
                page.wait_for_function(
                    """() => {
                        if (document.querySelector('[data-v-app]')) return true;
                        const el = document.getElementById('__nuxt');
                        return Boolean(el && el.__vue_app__);
                    }""",
                    timeout=15000,
                )
            except Exception:
                pass  # fallback: loop klik di bawah tetap mencoba

            # Klik tab + verifikasi lewat indikator konten tab models
            # ("Tambah Provider" hanya dirender saat activeTab === 'models').
            tab_aktif = False
            for _ in range(12):
                page.locator("button", has_text="Model & Provider").first.click()
                try:
                    page.wait_for_selector(
                        "button:has-text('Tambah Provider')", timeout=2500
                    )
                    tab_aktif = True
                    break
                except Exception:
                    page.wait_for_timeout(500)
            check(
                "tab Model & Provider aktif (indikator: Tambah Provider)",
                tab_aktif,
            )

            card = page.locator("div.rounded-2xl.overflow-hidden").filter(has_text=PROV_NAME).first
            try:
                card.wait_for(state="visible", timeout=20000)
                check("kartu provider uji tampil", True, PROV_NAME)
            except Exception as e:
                check("kartu provider uji tampil", False, str(e)[:100])

            check(
                "empty state: 'Belum ada credential' sebelum tambah",
                card.get_by_text("Belum ada credential").count() >= 1,
            )
            check(
                "banner migrasi 040 TIDAK tampil (sudah dijalankan)",
                page.get_by_text("040_ai_credentials.sql").count() == 0,
            )
            check(
                "kartu Smart Router (Tahap 5) tampil",
                page.get_by_text("Smart Router (AI Gateway)").count() >= 1,
            )

            # ============================================================
            print("\n[3] TAMBAH API KEY (modal -> Simpan)")
            # ============================================================
            card.get_by_role("button", name="Tambah Key").click()
            modal = page.locator("div.fixed.inset-0.z-50").filter(has_text="Tambah API Key").first
            modal.wait_for(state="visible", timeout=8000)
            check("modal 'Tambah API Key' terbuka", True)
            check(
                "penjelasan enkripsi ditampilkan (masked)",
                modal.get_by_text("tidak pernah ditampilkan penuh").count() >= 1,
            )
            modal.get_by_placeholder("Gemini utama").fill(CRED_NAME)
            modal.get_by_placeholder("AIza… / gsk_…").fill(KEY1)
            modal.get_by_placeholder("my-project").fill("proyek-uji")
            modal.locator("input[type=number]").fill("55")
            modal.get_by_role("button", name="Simpan").click()
            try:
                page.get_by_text("API key tersimpan (terenkripsi)").wait_for(
                    state="visible", timeout=8000
                )
                check("toast sukses 'API key tersimpan (terenkripsi)'", True)
            except Exception as e:
                check("toast sukses 'API key tersimpan (terenkripsi)'", False, str(e)[:80])

            m1 = mask_of(KEY1)  # AIzaS…AAAA
            try:
                card.get_by_text(m1).first.wait_for(state="visible", timeout=8000)
                check("card menampilkan MASKED key", True, m1)
            except Exception as e:
                check("card menampilkan MASKED key", False, f"ekspektasi {m1}; {str(e)[:80]}")
            check("plaintext KEY1 TIDAK ada di DOM", KEY1 not in page.content())
            check(
                "meta card: 1 API key aktif (terenkripsi)",
                card.get_by_text("1 API key aktif").count() >= 1,
            )
            check(
                "info prioritas & last-used tampil (55 / belum pernah)",
                card.get_by_text("Prioritas 55").count() >= 1
                and card.get_by_text("belum pernah").count() >= 1,
            )

            rows = (
                admin.table("ai_credentials").select("*").eq("provider_id", prov_id).execute().data
                or []
            )
            check("DB: tepat 1 credential untuk provider uji", len(rows) == 1, f"n={len(rows)}")
            if rows:
                enc = rows[0].get("api_key_encrypted") or ""
                check(
                    "DB: ciphertext — plaintext tak pernah tersimpan",
                    enc != KEY1 and KEY1 not in enc,
                )
                check(
                    "DB: backend bisa decrypt balik (Fernet roundtrip)",
                    decrypt_key(enc) == KEY1,
                )
                check(
                    "DB: metadata benar (nama/prioritas/aktif/project)",
                    rows[0].get("name") == CRED_NAME
                    and rows[0].get("priority") == 55
                    and rows[0].get("is_active") is True
                    and rows[0].get("project_id") == "proyek-uji",
                )

            # ============================================================
            print("\n[4] ROTASI KEY (Edit -> key baru) & simpan tanpa rotasi")
            # ============================================================
            row = card.locator("div.rounded-xl.border").filter(has_text=m1).first
            row.locator('button[title="Edit / rotasi key"]').click()
            modal = page.locator("div.fixed.inset-0.z-50").filter(has_text="Edit Credential").first
            modal.wait_for(state="visible", timeout=8000)
            check(
                "modal 'Edit Credential' + placeholder rotasi opsional",
                modal.get_by_placeholder("Biakan kosong jika tidak dirotasi").count() >= 0
                and modal.get_by_placeholder(
                    "Biarkan kosong jika tidak dirotasi"
                ).count()
                >= 1,
            )
            modal.get_by_placeholder("Biarkan kosong jika tidak dirotasi").fill(KEY2)
            modal.get_by_role("button", name="Simpan").click()
            try:
                page.get_by_text("Credential diperbarui").wait_for(state="visible", timeout=8000)
                check("toast 'Credential diperbarui' (rotasi)", True)
            except Exception as e:
                check("toast 'Credential diperbarui' (rotasi)", False, str(e)[:80])

            m2 = mask_of(KEY2)
            # Toast 'Credential diperbarui' muncul SEBELUM loadProviders selesai
            # -> tunggu mask BARU muncul dulu (refetch render), baru assert.
            try:
                card.get_by_text(m2).first.wait_for(state="visible", timeout=8000)
            except Exception:
                pass  # biarkan assert di bawah yang menilai dengan detail
            check(
                "mask BERUBAH ke key baru (rotasi berhasil di UI)",
                card.get_by_text(m2).count() >= 1 and card.get_by_text(m1).count() == 0,
                f"{m1} -> {m2}",
            )
            check("plaintext KEY2 TIDAK ada di DOM", KEY2 not in page.content())
            rows = (
                admin.table("ai_credentials").select("*").eq("provider_id", prov_id).execute().data
                or []
            )
            check(
                "DB: decrypt = KEY2 setelah rotasi",
                bool(rows) and decrypt_key(rows[0]["api_key_encrypted"]) == KEY2,
            )

            # Simpan LAGI tanpa mengisi api_key -> key TIDAK boleh berubah
            row = card.locator("div.rounded-xl.border").filter(has_text=m2).first
            row.locator('button[title="Edit / rotasi key"]').click()
            modal = page.locator("div.fixed.inset-0.z-50").filter(has_text="Edit Credential").first
            modal.wait_for(state="visible", timeout=8000)
            # Pin response PATCH INI lewat body-nya (tanpa "api_key") —
            # wait_for_response polos bisa salah menangkap PATCH langkah lain.
            save_status = None
            try:
                with page.expect_response(
                    lambda r: "/admin/ai/credentials" in r.url
                    and r.request.method == "PATCH"
                    and "api_key" not in (r.request.post_data or ""),
                    timeout=8000,
                ) as ri:
                    modal.get_by_role("button", name="Simpan").click()
                save_status = ri.value.status
            except Exception:
                pass  # klik TIDAK diulang (sudah terkirim); detail check mengungkap
            # Sinyal sukses: modal TERTUTUP (gagal -> tetap terbuka + toast
            # error). Toast "Credential diperbarui" bisa STALE dari rotasi
            # sebelumnya, jadi jangan dipakai. Setelah itu tunggu refetch
            # loadProviders selesai — card sempat hilang saat spinner loading.
            try:
                modal.wait_for(state="hidden", timeout=8000)
            except Exception:
                pass
            try:
                card.get_by_text(m2).first.wait_for(state="visible", timeout=8000)
            except Exception:
                pass  # assert di bawah yang menilai dengan detail
            rows = (
                admin.table("ai_credentials").select("*").eq("provider_id", prov_id).execute().data
                or []
            )
            check(
                "simpan TANPA api_key -> key tidak dirotasi (tetap KEY2)",
                bool(rows) and decrypt_key(rows[0]["api_key_encrypted"]) == KEY2
                and card.get_by_text(m2).count() >= 1,
                f"patch={save_status}",
            )

            # ============================================================
            print("\n[5] NONAKTIFKAN lalu AKTIFKAN credential")
            # ============================================================
            # --- Toggle 1: nonaktifkan (body patch harus {is_active:false}) ---
            wait_cred_dot(m2, "bg-emerald-500")  # state UI settle setelah simpan
            row = card.locator("div.rounded-xl.border").filter(has_text=m2).first
            check("dot hijau saat aktif", "bg-emerald-500" in read_dot_class(m2))
            t1_status = None
            try:
                # Dua listener SEBELUM klik: PATCH (write) lalu GET refetch
                # (sumber render loadProviders) -> baca dot SETELAH data baru
                # benar-benar sampai, bukan saat list sedang unmount.
                with page.expect_response(
                    lambda r: "/admin/ai/credentials" in r.url
                    and r.request.method == "GET" and r.status == 200,
                    timeout=12000,
                ) as _rg:
                    with page.expect_response(
                        lambda r: "/admin/ai/credentials" in r.url
                        and r.request.method == "PATCH"
                        and '"is_active":false' in (r.request.post_data or ""),
                        timeout=8000,
                    ) as ri:
                        row.locator('button[title="Aktif/Nonaktif credential"]').click()
                t1_status = ri.value.status
            except Exception:
                pass  # tidak klik ulang; detail check mengungkap patch=None
            wait_cred_dot(m2, "bg-gray-300")
            cls = read_dot_class(m2)
            check("nonaktif -> dot abu (bg-gray-300)", "bg-gray-300" in cls,
                  f"patch={t1_status} dot={cls[-40:]}")
            rows = (
                admin.table("ai_credentials").select("is_active").eq("provider_id", prov_id)
                .execute().data or []
            )
            check("DB: is_active=false setelah nonaktif",
                  bool(rows) and rows[0]["is_active"] is False,
                  f"patch={t1_status} db={rows[0]['is_active'] if rows else 'tidak ada'}")

            # --- Toggle 2: aktifkan lagi (body patch harus {is_active:true}) ---
            row = card.locator("div.rounded-xl.border").filter(has_text=m2).first
            t2_status = None
            try:
                with page.expect_response(
                    lambda r: "/admin/ai/credentials" in r.url
                    and r.request.method == "GET" and r.status == 200,
                    timeout=12000,
                ) as _rg:
                    with page.expect_response(
                        lambda r: "/admin/ai/credentials" in r.url
                        and r.request.method == "PATCH"
                        and '"is_active":true' in (r.request.post_data or ""),
                        timeout=8000,
                    ) as ri:
                        row.locator('button[title="Aktif/Nonaktif credential"]').click()
                t2_status = ri.value.status
            except Exception:
                pass
            wait_cred_dot(m2, "bg-emerald-500")
            rows = (
                admin.table("ai_credentials").select("is_active").eq("provider_id", prov_id)
                .execute().data or []
            )
            check("aktifkan lagi -> DB is_active=true",
                  bool(rows) and rows[0]["is_active"] is True,
                  f"patch={t2_status} db={rows[0]['is_active'] if rows else 'tidak ada'}")
            check(
                "dot hijau lagi setelah re-aktif",
                "bg-emerald-500" in read_dot_class(m2),
                f"patch={t2_status} dot={read_dot_class(m2)[-40:]}",
            )

            # ============================================================
            print("\n[6] HAPUS credential (dialog konfirmasi)")
            # ============================================================
            row = card.locator("div.rounded-xl.border").filter(has_text=m2).first
            row.locator('button[title="Hapus credential"]').click()
            try:
                card.get_by_text("Belum ada credential").first.wait_for(
                    state="visible", timeout=8000
                )
                check("credential terhapus (kembali ke empty state)", True)
            except Exception as e:
                check("credential terhapus (kembali ke empty state)", False, str(e)[:80])
            rows = (
                admin.table("ai_credentials").select("*").eq("provider_id", prov_id).execute().data
                or []
            )
            check("DB: 0 baris credential setelah hapus", len(rows) == 0, f"n={len(rows)}")

            # ============================================================
            print("\n[7] AUDIT KEAMANAN response API (semua langkah)")
            # ============================================================
            methods = [m for m, _, _ in cred_bodies]
            check(
                "endpoint credential terpanggil (GET/POST/PATCH/DELETE)",
                "GET" in methods and "POST" in methods
                and "PATCH" in methods and "DELETE" in methods,
                str(sorted(set(methods))),
            )
            leaks = [
                (m, u) for m, u, b in cred_bodies
                if (KEY1 in b) or (KEY2 in b)
            ]
            check(
                "NOL kebocoran plaintext di SEMUA response credential",
                not leaks,
                str(leaks[:2]),
            )
            check(
                "response POST/PATCH memuat bentuk MASKED",
                any(m1 in b for m, _, b in cred_bodies if m == "POST")
                or any(m2 in b for m, _, b in cred_bodies if m in ("POST", "PATCH")),
                f"m1_in_post={any(m1 in b for m, _, b in cred_bodies if m == 'POST')}",
            )
            check(
                "DOM akhir tetap bersih (tanpa KEY1/KEY2)",
                KEY1 not in page.content() and KEY2 not in page.content(),
            )

            if any(not ok for _, ok, _ in results):
                if page_errors:
                    print("      pageerror: " + " | ".join(page_errors[:3]))
                if req_log:
                    print("      --- request credential (mutation) ---")
                    for ln in req_log[-12:]:
                        print("      " + ln)
                if resp_log:
                    print("      --- response credential (semua status) ---")
                    for ln in resp_log[-12:]:
                        print("      " + ln)
                shot = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), "admin_ai_creds_fail.png"
                )
                try:
                    page.screenshot(path=shot, full_page=True)
                    print(f"      screenshot kegagalan: {shot}")
                except Exception:
                    pass

            ctx.close()
            browser.close()

    except Exception as e:  # noqa: BLE001
        check(f"EXCEPTION: {type(e).__name__}", False, str(e)[:300])
    finally:
        print("\n[Cleanup]")
        try:
            if prov_id:
                admin.table("ai_credentials").delete().eq("provider_id", prov_id).execute()
                admin.table("ai_providers").delete().eq("id", prov_id).execute()
                print("  provider uji + credential uji dihapus")
            if user_id:
                admin.auth.admin.delete_user(user_id)
                print("  user admin uji dihapus")
        except Exception as e:  # noqa: BLE001
            print(f"  cleanup sebagian: {e}")

    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    failed = total - passed
    print("\n" + "=" * 60)
    print(f"HASIL: {passed}/{total} PASS" + (f", {failed} FAIL" if failed else ""))
    print("=" * 60)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
