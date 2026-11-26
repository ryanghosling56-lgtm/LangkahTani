"""
Tahap 28 — Landing, Footer, Halaman Dukungan & Legal
=====================================================
Uji terhadap server preview (default http://localhost:3000):

A. Landing page  : CTA utama/sekunder, section preview, TIDAK ada section
                   review/rating (fitur tidak ada -> jangan dipalsukan),
                   heading hierarchy (h1 tunggal), canonical + description.
B. Footer        : 4 kolom (Produk/Dukungan/Legal), link Bantuan & Legal,
                   konsisten di desktop & mobile (tidak ada link hilang).
C. Halaman dukungan (FAQ, Bantuan, Kontak, Privasi, Syarat)
                   : status 200 TANPA login, title, canonical, deskripsi,
                   navigasi silang antar halaman.
D. OAuth legal   : FAQ/Privasi/Syarat menyebut Masuk dengan Google & OAuth.
E. Console       : 0 error console saat memuat landing + satu halaman dukungan.
F. Broken links  : seluruh href internal di landing -> route valid.

Jalankan:  python backend/scripts/test_t28_landing_support.py
(Opsional: BASE_URL=http://localhost:3000 python ...)
"""
from __future__ import annotations

import os
import re
import sys
from urllib.parse import urljoin, urlparse
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://localhost:3000").rstrip("/")
PASS = 0
FAIL = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global PASS, FAIL
    if ok:
        PASS += 1
        print(f"  [OK]   {label}")
    else:
        FAIL += 1
        print(f"  [FAIL] {label} {detail}")


def http_status(path: str) -> int:
    try:
        with urlopen(urljoin(BASE + "/", path), timeout=20) as r:
            return r.status
    except Exception as e:  # noqa: BLE001
        return getattr(e, "code", 0) or 0


def fetch_html(path: str) -> str:
    with urlopen(urljoin(BASE + "/", path), timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")


def main() -> int:
    print(f"Base: {BASE}")

    # ---------- A. Landing page (SSR HTML) ----------
    print("\nA. Landing page")
    home = fetch_html("/")
    check("GET / -> 200", http_status("/") == 200)
    check("CTA utama 'Mulai Sekarang' ada", "Mulai Sekarang" in home)
    check(
        "CTA sekunder ke /pengetahuan ada",
        home.count('href="/pengetahuan"') >= 1,
    )
    check("section preview ada", 'id="preview"' in home)
    check("CTA penutup ada", "Siap Memulai Perjalanan Bertani" in home)
    check(
        "TIDAK ada section review/rating/testimoni",
        not re.search(r"(testimonial|ulasan pengguna|rating rata)", home, re.I),
    )
    check("canonical di-set", 'rel="canonical"' in home)
    check("meta description di-set", 'name="description"' in home)
    h1s = re.findall(r"<h1[\s>]", home)
    check("h1 tunggal (hierarchy)", len(h1s) == 1, f"jumlah={len(h1s)}")
    for anchor in ("features", "how-it-works", "about", "preview", "get-started"):
        check(f"anchor #{anchor} ada", f'id="{anchor}"' in home)
    # reduced-motion: bisa inline di HTML (produksi) atau di aset CSS halaman (dev)
    css_links = re.findall(r'href="(/_nuxt/[^"]*\.css)"', home)
    css_ok = "prefers-reduced-motion" in home or any(
        "prefers-reduced-motion" in fetch_html(c) for c in css_links
    )
    check("reduced-motion menonaktifkan float", css_ok)

    # ---------- B. Footer ----------
    print("\nB. Footer")
    for label in ("Produk", "Dukungan", "Legal"):
        check(f"grup '{label}' ada", f">{label}<" in home)
    for path in (
        "/dukungan/faq",
        "/dukungan/bantuan",
        "/dukungan/kontak",
        "/dukungan/kebijakan-privasi",
        "/dukungan/syarat-ketentuan",
        "/pengetahuan",
    ):
        check(f"footer punya {path}", path in home)
    check("catatan OAuth di footer", "OAuth 2.0 via Supabase Auth" in home)
    check("copyright 2026", re.search(r"(©|&copy;)\s*2026", home) is not None)

    # ---------- C. Halaman dukungan (publik, tanpa login) ----------
    print("\nC. Halaman dukungan (akses publik)")
    pages = {
        "/dukungan/faq": "FAQ",
        "/dukungan/bantuan": "Bantuan",
        "/dukungan/kontak": "Kontak",
        "/dukungan/kebijakan-privasi": "Kebijakan Privasi",
        "/dukungan/syarat-ketentuan": "Syarat",
    }
    for path, name in pages.items():
        status = http_status(path)
        check(f"{path} -> 200 tanpa login", status == 200, f"status={status}")
        html = fetch_html(path)
        check(f"{path} punya <title>", f"<title>{name}" in html)
        check(f"{path} punya canonical", 'rel="canonical"' in html)
        check(f"{path} punya description", 'name="description"' in html)
        check(f"{path} punya DukunganNav", "/dukungan/faq" in html)

    # ---------- D. Konsistensi OAuth di dokumen legal ----------
    print("\nD. Konsistensi Google OAuth")
    faq = fetch_html("/dukungan/faq")
    priv = fetch_html("/dukungan/kebijakan-privasi")
    syar = fetch_html("/dukungan/syarat-ketentuan")
    check("FAQ menyebut Masuk dengan Google", "Masuk dengan Google" in faq)
    check("FAQ menjelaskan data Google yang diterima", "OAuth 2.0" in faq)
    check("Privasi menjelaskan login Google", "OAuth 2.0" in priv and "Google" in priv)
    check(
        "Privasi TIDAK mengklaim akses layanan Google lain",
        "Gmail" in priv and "tidak meminta" in priv.lower(),
    )
    check("Syarat menyebut Masuk dengan Google", "Masuk dengan Google" in syar)

    # ---------- E/F. Browser: console + links + navigasi ----------
    print("\nE. Browser (console, link, navigasi)")
    console_errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.on(
            "console",
            lambda m: console_errors.append(m.text) if m.type == "error" else None,
        )
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        page.goto(BASE + "/", wait_until="networkidle")
        check("landing tanpa error console", not console_errors, str(console_errors[:3]))

        # CTA utama mengarah ke /auth
        cta = page.get_by_role("link", name="Mulai Sekarang").first
        check("href CTA utama = /auth", cta.get_attribute("href") == "/auth")

        # Klik CTA sekunder -> /pengetahuan
        page.get_by_role("link", name="Jelajahi Pengetahuan").first.click()
        page.wait_for_url(re.compile(r"/pengetahuan"), timeout=15000)
        check("CTA sekunder menuju /pengetahuan", "/pengetahuan" in page.url)

        # Footer link Bantuan dari halaman lain (route lintas halaman)
        page.goto(BASE + "/pengetahuan", wait_until="networkidle")
        page.locator('footer a[href="/dukungan/bantuan"]').first.click()
        page.wait_for_url(re.compile(r"/dukungan/bantuan"), timeout=15000)
        check("footer -> /dukungan/bantuan berfungsi", "/dukungan/bantuan" in page.url)
        check("halaman Bantuan tanpa error console", not console_errors, str(console_errors[:3]))

        # DukunganNav: pindah ke Kebijakan Privasi
        page.get_by_role("link", name="Kebijakan Privasi").first.click()
        page.wait_for_url(re.compile(r"/dukungan/kebijakan-privasi"), timeout=15000)
        check("DukunganNav -> Kebijakan Privasi", "kebijakan-privasi" in page.url)

        # Akses tanpa login: tetap di halaman (tidak di-redirect ke /auth)
        check(
            "halaman dukungan tidak di-redirect login",
            "/auth" not in page.url,
        )

        # Mobile: footer tetap utuh (link Legal tetap ada, tidak ada overflow-x)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(BASE + "/", wait_until="networkidle")
        footer_html = page.locator("footer").inner_html()
        for label in ("Produk", "Dukungan", "Legal"):
            check(f"mobile: grup '{label}' tetap tampil", label in footer_html)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        check("mobile: tanpa horizontal overflow", overflow <= 1, f"overflow={overflow}px")
        check("landing mobile tanpa error console", not console_errors, str(console_errors[:3]))

        # Tablet: landing + halaman dukungan tanpa overflow, nav tetap utuh
        page.set_viewport_size({"width": 768, "height": 1024})
        for path in ("/", "/dukungan/bantuan", "/dukungan/kebijakan-privasi"):
            page.goto(BASE + path, wait_until="networkidle")
            ov = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
            )
            check(f"tablet {path}: tanpa horizontal overflow", ov <= 1, f"overflow={ov}px")

        # Mobile halaman dukungan: judul + DukunganNav tampil, tanpa overflow
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(BASE + "/dukungan/bantuan", wait_until="networkidle")
        check("mobile /dukungan/bantuan: h1 tampil", page.locator("h1").is_visible())
        check(
            "mobile /dukungan/bantuan: DukunganNav tampil",
            page.locator('nav[aria-label="Navigasi halaman dukungan"]').is_visible(),
        )
        ov = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        check("mobile /dukungan/bantuan: tanpa overflow", ov <= 1, f"overflow={ov}px")
        check("mobile dukungan tanpa error console", not console_errors, str(console_errors[:3]))

        browser.close()

    # Broken links: semua href internal unik di landing
    print("\nF. Broken links internal")
    hrefs = set(re.findall(r'href="(/[^\s"#]*)"', home))
    hrefs = {h for h in hrefs if not h.startswith("/_") and h != "/"}
    for h in sorted(hrefs):
        st = http_status(h)
        check(f"{h} -> 200", st == 200, f"status={st}")

    # ---------- G. Hydration, auth UI, 404, performa ----------
    print("\nG. Hydration, auth UI, route tak dikenal, performa")
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # Performa dasar landing. Budget: byte & waktu (indikator beban nyata).
        # Jumlah request sengaja TIDAK dijadikan assertion keras: banyaknya
        # chunk adalah code-splitting Vite/Nuxt yang sah & bervariasi antar
        # build; yang menentukan "cepat" adalah byte terkirim dan waktu muat.
        # PENTING: diukur di halaman SEGAR (kunjungan pertama) — kunjungan
        # ulang datang dari cache sehingga transferSize = 0 (vakum).
        perf_page = browser.new_page(viewport={"width": 1280, "height": 800})
        perf_page.goto(BASE + "/", wait_until="load")
        perf = perf_page.evaluate(
            """() => {
                const t = performance.getEntriesByType('navigation')[0];
                const res = performance.getEntriesByType('resource');
                return {
                    ttfb: t.responseStart - t.requestStart,
                    load: t.loadEventEnd - t.startTime,
                    nRes: res.length,
                    bytes: res.reduce((s, r) => s + (r.transferSize || 0), 0),
                };
            }"""
        )
        perf_page.close()
        print(
            f"  [INFO] TTFB={perf['ttfb']:.0f}ms load={perf['load']:.0f}ms "
            f"resources={perf['nRes']} bytes={perf['bytes']/1024:.0f}KB"
        )
        check("landing: TTFB < 1500ms (lokal)", perf["ttfb"] < 1500, f"{perf['ttfb']:.0f}ms")
        check("landing: load < 5000ms (lokal)", perf["load"] < 5000, f"{perf['load']:.0f}ms")
        check(
            "landing: total transfer < 2 MB",
            perf["bytes"] < 2 * 1024 * 1024,
            f"{perf['bytes']/1024:.0f}KB",
        )
        # Guard anti-vakum: bila ukuran tidak terukur (0), assertion di atas
        # akan selalu lolos — anggap GAGAL agar test tetap jujur.
        check("landing: byte terukur (bukan 0/vakum)", perf["bytes"] > 0)

        page = browser.new_page(viewport={"width": 1280, "height": 800})
        messages: list[str] = []
        page.on(
            "console",
            lambda m: messages.append(f"{m.type}: {m.text}")
            if m.type in ("error", "warning")
            else None,
        )
        page.on("pageerror", lambda e: messages.append(f"pageerror: {e}"))

        # Hydration: scan warning/error di landing + halaman dukungan
        for path in ("/", "/dukungan/bantuan"):
            messages.clear()
            page.goto(BASE + path, wait_until="networkidle")
            hydra = [m for m in messages if re.search(r"hydrat|mismatch", m, re.I)]
            check(f"{path}: tanpa masalah hydration", not hydra, str(hydra[:2]))

        # Halaman masuk: tombol Google tampil + tanpa error console
        messages.clear()
        page.goto(BASE + "/auth", wait_until="networkidle")
        check(
            "halaman /auth: tombol 'Masuk dengan Google' tampil",
            page.get_by_text("Masuk dengan Google").first.is_visible(),
        )
        errs = [m for m in messages if m.startswith("error") or m.startswith("pageerror")]
        check("halaman /auth tanpa error console", not errs, str(errs[:3]))

        browser.close()

    # Route callback OAuth dapat diakses publik (render, tanpa login)
    st = http_status("/auth/callback")
    check("/auth/callback -> 200 (publik)", st == 200, f"status={st}")

    # Route tak dikenal -> 404 (bukan halaman kosong / route hidup)
    st = http_status("/dukungan/tidak-ada")
    check("route tak dikenal -> 404", st == 404, f"status={st}")

    print(f"\n=== HASIL: {PASS} lulus, {FAIL} gagal ===")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
