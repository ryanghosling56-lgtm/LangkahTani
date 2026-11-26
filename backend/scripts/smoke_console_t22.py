"""Smoke T22: muat route utama di preview produksi, laporkan error console/hydration."""
import os
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from playwright.sync_api import sync_playwright  # noqa: E402

BASE = os.environ.get("FRONTEND_BASE", "http://localhost:3001").rstrip("/")
ROUTES = ["/", "/auth", "/pengetahuan"]


def main() -> int:
    total_bad = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        for route in ROUTES:
            errors: list[str] = []
            page = ctx.new_page()
            page.on(
                "console",
                lambda m: errors.append(m.text[:200])
                if m.type in ("error", "warning")
                else None,
            )
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"[:200]))
            resp = page.goto(BASE + route, wait_until="networkidle", timeout=45000)
            page.wait_for_timeout(800)
            bad = [e for e in errors if "Hydration" in e or "hydrat" in e.lower() or "[vite]" in e]
            real = [e for e in errors if e not in bad]
            print(
                f"{route:16} status={resp.status if resp else '?'} "
                f"console_err/warn={len(errors)} hydration={len(bad)}"
            )
            for e in real[:5]:
                print("   !", e)
            for e in bad[:5]:
                print("   H", e)
            total_bad += len(errors)
            page.close()
        browser.close()
    print("HASIL:", "PASS" if total_bad == 0 else f"{total_bad} pesan console")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
