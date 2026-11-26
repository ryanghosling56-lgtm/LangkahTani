"""Ukur performa frontend Nuxt (TAHAP 22 §31) via Chrome/Playwright.

Yang diukur per route (load ulang penuh, sesi login tetap):
  - jumlah request total & request API (backend /api/v1 + Supabase REST/auth)
  - byte JS & byte transfer total
  - LCP, CLS, load event end, network quiet (request terakhir)
  - jumlah stylesheet (termasuk stylesheet eksternal seperti Leaflet)

Cara jalan (prasyarat: frontend :3000 + backend :8000 hidup):
    cd backend
    API_BASE=http://127.0.0.1:8000 FRONTEND_BASE=http://localhost:3000 \
        python -X utf8 scripts/measure_frontend_t22.py before
Hasil ditulis ke /tmp/t22_<label>.json
"""
import json
import os
import statistics
import sys
import tempfile
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

FRONT = os.getenv("FRONTEND_BASE", "http://localhost:3000")
BACKEND = os.getenv("API_BASE", "http://127.0.0.1:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

LABEL = sys.argv[1] if len(sys.argv) > 1 else "run"
RUNS = int(os.getenv("PERF_RUNS", "2"))

ROUTES = [
    "/",
    "/auth",
    "/dashboard",
    "/dashboard/kebun",
    "/pengetahuan",
    "/dashboard/chat",
    "/dashboard/settings",
]

# Instrumentasi: hitung resource + LCP/CLS sebelum load pertama.
INIT_SCRIPT = """
window.__perf = { lcp: 0, cls: 0 };
try {
  new PerformanceObserver((l) => {
    const e = l.getEntries();
    if (e.length) window.__perf.lcp = e[e.length - 1].startTime;
  }).observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver((l) => {
    for (const e of l.getEntries()) { if (!e.hadRecentInput) window.__perf.cls += e.value; }
  }).observe({ type: 'layout-shift', buffered: true });
} catch (e) {}
"""

MEASURE_JS = """
(h) => {
  const hosts = h || [];
  const nav = performance.getEntriesByType('navigation')[0] || {};
  const res = performance.getEntriesByType('resource');
  let js = 0, css = 0, font = 0, img = 0, transfer = 0, api = 0, apiBytes = 0;
  let lastEnd = 0;
  for (const r of res) {
    const size = r.transferSize || 0;
    transfer += size;
    const path = r.name.split('?')[0];
    const ext = path.split('.').pop().toLowerCase();
    if (r.initiatorType === 'script' || ext === 'js') js += size;
    if (r.initiatorType === 'link' || ext === 'css') css += size;
    if (r.initiatorType === 'font' || ['woff2', 'woff'].includes(ext)) font += size;
    if (r.initiatorType === 'img' || ['png', 'jpg', 'jpeg', 'webp', 'svg', 'avif'].includes(ext)) img += size;
    const isApi = hosts.some((h) => r.name.startsWith(h));
    if (isApi) { api += 1; apiBytes += size; }
    lastEnd = Math.max(lastEnd, r.responseEnd || 0);
  }
  const perf = window.__perf || { lcp: 0, cls: 0 };
  return {
    requests: res.length + 1,
    api: api,
    api_bytes: apiBytes,
    js_bytes: js,
    css_bytes: css,
    font_bytes: font,
    img_bytes: img,
    transfer_bytes: transfer,
    stylesheets: res.filter((r) => r.initiatorType === 'link' && (r.name.endsWith('.css') || r.name.includes('.css?'))).length,
    lcp_ms: Math.round(perf.lcp),
    cls: Math.round(perf.cls * 1000) / 1000,
    load_ms: Math.round(nav.loadEventEnd || 0),
    network_quiet_ms: Math.round(lastEnd),
  };
}
"""


def build_context(pw, email, password):
    from supabase import create_client

    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)
    email = email
    created = admin.auth.admin.create_user(
        {"email": email, "password": password, "email_confirm": True}
    )
    uid = None
    for g in (lambda: created.user.id, lambda: created.id, lambda: created["user"]["id"]):
        try:
            uid = g()
            break
        except Exception:
            continue
    anon.auth.sign_in_with_password({"email": email, "password": password})

    browser = pw.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 1000})
    ctx.add_init_script(INIT_SCRIPT)
    page = ctx.new_page()
    page.goto("%s/auth" % FRONT, wait_until="domcontentloaded")
    page.wait_for_selector("#login-email", timeout=30000)
    submit = page.locator("form:has(#login-email) button[type=submit]").first
    for _ in range(15):
        page.fill("#login-email", email)
        page.fill("#login-password", password)
        page.wait_for_timeout(600)
        if page.input_value("#login-email") == email and not submit.is_disabled():
            break
    submit.click()
    page.wait_for_url(lambda u: "/auth" not in u, timeout=45000)
    return admin, uid, browser, ctx


def measure_route(ctx, route):
    samples = []
    for _ in range(RUNS):
        page = ctx.new_page()
        counted = {"bytes": 0, "js": 0, "css": 0, "font": 0, "img": 0, "api": 0, "api_bytes": 0}
        hosts: dict = {}
        imgs: list = []
        urls: list = []
        api_prefixes = [BACKEND + "/", SUPABASE_URL + "/rest/v1/",
                        SUPABASE_URL + "/auth/v1/", SUPABASE_URL + "/storage/v1/"]

        def on_response(r, _c=counted, _a=api_prefixes):
            try:
                cl = r.header_value("content-length")
                n = int(cl) if cl and cl.isdigit() else 0
                u = r.url.split("?")[0]
                ext = u.rsplit(".", 1)[-1].lower() if "." in u.rsplit("/", 1)[-1] else ""
                _c["bytes"] += n
                if ext in ("js", "mjs"):
                    _c["js"] += n
                elif ext == "css":
                    _c["css"] += n
                elif ext in ("woff2", "woff", "ttf"):
                    _c["font"] += n
                elif ext in ("png", "jpg", "jpeg", "webp", "svg", "avif", "gif"):
                    _c["img"] += n
                    imgs.append((n, u))
                if any(r.url.startswith(p) for p in _a):
                    _c["api"] += 1
                    _c["api_bytes"] += n
                host = r.url.split("/")[2] if "://" in r.url else "(same)"
                hosts[host] = hosts.get(host, 0) + 1
                urls.append((n, r.url))
            except Exception:
                pass

        page.on("response", on_response)
        t0 = time.perf_counter()
        page.goto(FRONT + route, wait_until="load", timeout=60000)
        # Tunggu sampai tidak ada request baru selama 1.2s (network quiet)
        last = time.time()
        prev_count = -1
        deadline = time.time() + 20
        while time.time() < deadline:
            n = page.evaluate("() => performance.getEntriesByType('resource').length")
            if n != prev_count:
                prev_count = n
                last = time.time()
            elif time.time() - last >= 1.2:
                break
            page.wait_for_timeout(200)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        api_hosts = [BACKEND + "/", SUPABASE_URL + "/rest/v1/", SUPABASE_URL + "/auth/v1/",
                     SUPABASE_URL + "/storage/v1/"]
        data = page.evaluate(MEASURE_JS, api_hosts)
        data["net_bytes"] = counted["bytes"]
        data["net_js_bytes"] = counted["js"]
        data["net_css_bytes"] = counted["css"]
        data["net_font_bytes"] = counted["font"]
        data["net_img_bytes"] = counted["img"]
        data["api"] = counted["api"]
        data["api_bytes"] = counted["api_bytes"]
        data["hosts"] = dict(sorted(hosts.items(), key=lambda x: -x[1]))
        data["top_imgs"] = ["%dKB %s" % (b // 1024, u.split("/")[-1])
                            for b, u in sorted(imgs, reverse=True)[:6]]
        if os.getenv("DEBUG_URLS"):
            print("    --- %d request terbesar:" % len(urls))
            for b, u in sorted(urls, reverse=True)[:25]:
                print("      %7d  %s" % (b, u.replace(FRONT, "")))
        data["wall_ms"] = round(wall_ms)
        samples.append(data)
        page.close()

    # median per metrik
    out = {}
    for k in samples[0]:
        if isinstance(samples[0][k], (dict, list)):
            out[k] = samples[0][k]
            continue
        vals = [s[k] for s in samples]
        out[k] = statistics.median(vals)
        if isinstance(out[k], float) and out[k].is_integer():
            out[k] = int(out[k])
    return out


def main():
    from playwright.sync_api import sync_playwright

    email = "perf22-%s@example.com" % uuid.uuid4().hex[:8]
    password = "Perf22Pass!"
    results = {}
    with sync_playwright() as pw:
        admin, uid, browser, ctx = build_context(pw, email, password)
        try:
            for route in ROUTES:
                print("  measure %s ..." % route, flush=True)
                results[route] = measure_route(ctx, route)
                r = results[route]
                print("    req=%s api=%s net=%.0fKB js=%.0fKB lcp=%sms cls=%.3f quiet=%sms css=%s"
                      % (r["requests"], r["api"], r["net_bytes"] / 1024,
                         r["net_js_bytes"] / 1024, r["lcp_ms"], r["cls"],
                         r["network_quiet_ms"], r["stylesheets"]),
                      flush=True)
        finally:
            try:
                ctx.close()
                browser.close()
            finally:
                try:
                    admin.auth.admin.delete_user(uid)
                    print("user perf dihapus")
                except Exception as e:
                    print("(cleanup: %s)" % e)

    out = os.path.join(tempfile.gettempdir(), "t22_%s.json" % LABEL)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    print("hasil ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
