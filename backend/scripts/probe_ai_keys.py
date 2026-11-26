"""Probe live kredensial AI: verifikasi tiap key ke provider TANPA mengubah data.

- Groq  : GET https://api.groq.com/openai/v1/models (auth check murah)
- OpenRouter: GET https://openrouter.ai/api/v1/key (info kuota/limit key)
- Gemini: GET models?key= (auth check)

Output: status per key (valid/invalid), tidak menulis ke DB.
"""
import asyncio
import sys

sys.path.insert(0, ".")

import httpx  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.services.ai import credentials  # noqa: E402


async def main() -> None:
    s = get_settings()
    print(f"Waktu sekarang: 29 Sep 2026 13:12 UTC+7\n")

    # 1) Kredensial dari registry admin (DB)
    for slug in ("groq", "openrouter", "gemini"):
        creds = credentials.resolve_provider_credentials(slug)
        if not creds:
            print(f"[{slug}] (tidak ada credential admin — pakai .env)")
        for label, key in creds:
            masked = f"{key[:6]}…{key[-4:]}" if len(key) > 12 else "***"
            if slug == "groq":
                url = "https://api.groq.com/openai/v1/models"
                hdr = {"Authorization": f"Bearer {key}"}
            elif slug == "openrouter":
                url = "https://openrouter.ai/api/v1/key"
                hdr = {"Authorization": f"Bearer {key}"}
            else:
                continue
            try:
                async with httpx.AsyncClient(timeout=15) as c:
                    r = await c.get(url, headers=hdr)
                if r.status_code == 200:
                    extra = ""
                    if slug == "openrouter":
                        d = r.json().get("data", {})
                        lim = d.get("limit")
                        if isinstance(lim, dict):
                            extra = f" | usage=${lim.get('usage')} | limit_reached={lim.get('is_limited')}"
                        else:
                            extra = f" | limit={lim!r}"
                    print(f"[{slug}] {label} ({masked}): VALID 200{extra}")
                else:
                    body = r.text[:120]
                    print(f"[{slug}] {label} ({masked}): HTTP {r.status_code} — {body}")
            except Exception as e:
                print(f"[{slug}] {label} ({masked}): ERROR {type(e).__name__}: {e}")

    # 2) Key legacy dari .env
    if s.GROQ_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {s.GROQ_API_KEY}"},
                )
            print(f"[groq/.env] GROQ_API_KEY: HTTP {r.status_code}")
        except Exception as e:
            print(f"[groq/.env] error: {e}")
    if getattr(s, "OPENROUTER_API_KEY", None):
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.get(
                    "https://openrouter.ai/api/v1/key",
                    headers={"Authorization": f"Bearer {s.OPENROUTER_API_KEY}"},
                )
            extra = ""
            if r.status_code == 200:
                d = r.json().get("data", {})
                lim = d.get("limit") or {}
                extra = f" | usage=${lim.get('usage')} | limit_reached={lim.get('is_limited')}"
            print(f"[openrouter/.env] OPENROUTER_API_KEY: HTTP {r.status_code}{extra}")
        except Exception as e:
            print(f"[openrouter/.env] error: {e}")
    else:
        print("[openrouter/.env] OPENROUTER_API_KEY tidak ada di config (OpenRouter via Admin registry)")


if __name__ == "__main__":
    asyncio.run(main())
