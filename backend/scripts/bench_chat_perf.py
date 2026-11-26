"""Benchmark Chat AI — TTFT & total response time (§2, §18).

Mengukur NYATA dari sisi klien (bukan angka perkiraan):
  meta_ms   = waktu sampai event SSE `meta` pertama (indikator typing muncul)
  ttft_ms   = TIME TO FIRST TOKEN — sampai delta `delta` pertama (§2-3)
  total_ms  = sampai event `done` / stream tertutup (total generation)

Pola request dibuat sama untuk BEFORE dan AFTER supaya perbandingan adil:
  1 run dingin (super_cepat) + 2 run super_cepat + 2 run otomatis,
  pesan teks sederhana, conversation baru tiap run.

Pemakaian:
  cd backend && python -X utf8 scripts/bench_chat_perf.py [port] [runs]
  (default port 8001 — port TERPISAH dari server dev :8000)
"""
import asyncio
import json
import os
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.getenv("API_BASE", "http://localhost:8001")
if len(sys.argv) > 1:
    BASE = f"http://localhost:{sys.argv[1]}"
RUNS_SUPER = int(sys.argv[2]) if len(sys.argv) > 2 else 3
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

import httpx
from supabase import create_client

PASS = "BenchChat123!"
EMAIL = f"bench-{uuid.uuid4().hex[:8]}@test-langkahtani.local"
MESSAGE = "Berapa kali menyiram kangkung dalam seminggu?"


def ensure_user() -> str:
    """User uji benchmark (dipertahankan antar run agar cache konsisten)."""
    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)
    email = os.getenv("BENCH_EMAIL") or EMAIL
    try:
        admin.auth.admin.create_user(
            {"email": email, "password": PASS, "email_confirm": True}
        )
        print(f"[bench] user dibuat: {email}")
    except Exception:
        print(f"[bench] pakai user existing: {email}")
    login = anon.auth.sign_in_with_password({"email": email, "password": PASS})
    return login.session.access_token


async def run_one(client: httpx.AsyncClient, token: str, mode: str) -> dict:
    t0 = time.monotonic()
    meta_ms = ttft = total = None
    provider = None
    chars = 0
    async with client.stream(
        "POST",
        f"{BASE}/api/v1/ai/chat",
        json={"message": MESSAGE, "conversation_id": None, "mode": mode},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
        timeout=90.0,
    ) as resp:
        assert resp.status_code == 200, f"HTTP {resp.status_code}"
        buf = ""
        async for chunk in resp.aiter_text():
            buf += chunk
            while "\n\n" in buf:
                raw, buf = buf.split("\n\n", 1)
                raw = raw.strip()
                if not raw.startswith("data: "):
                    continue
                try:
                    evt = json.loads(raw[6:])
                except json.JSONDecodeError:
                    continue
                now = time.monotonic()
                if evt.get("type") == "meta" and meta_ms is None:
                    meta_ms = int((now - t0) * 1000)
                    provider = evt.get("provider")
                elif evt.get("type") == "delta" and ttft is None:
                    ttft = int((now - t0) * 1000)
                elif evt.get("type") == "delta":
                    chars += len(evt.get("text") or "")
                elif evt.get("type") == "done":
                    total = int((now - t0) * 1000)
    if total is None:
        total = int((time.monotonic() - t0) * 1000)
    if ttft is not None:
        chars += 1  # delta pertama ikut terhitung (payload kecil)
    return {
        "mode": mode,
        "meta": meta_ms,
        "ttft": ttft,
        "total": total,
        "provider": provider,
    }


async def main() -> None:
    token = ensure_user()
    plan = (
        [("super_cepat", True)]  # run pertama = dingin (cold cache)
        + [("super_cepat", False)] * (RUNS_SUPER - 1)
        + [("otomatis", False)] * 2
    )
    results = []
    async with httpx.AsyncClient() as client:
        for i, (mode, cold) in enumerate(plan, 1):
            r = await run_one(client, token, mode)
            results.append(r)
            tag = " (cold)" if cold else ""
            print(
                f"run {i} | {mode:<11}{tag:<6} | meta: {r['meta']}ms"
                f" | TTFT: {r['ttft']}ms | total: {r['total']}ms"
                f" | provider: {r['provider']}"
            )
    warm = [r for r in results[1:]]
    ok = [r for r in warm if r["ttft"] is not None]
    failed = len(warm) - len(ok)
    if warm:
        print("-" * 88)
        if ok:
            note = f" ({failed} run gagal di-skip — error provider)" if failed else ""
            print(f"RERATA (tanpa run dingin){note}:")
            print(
                f"  meta  : {sum(r['meta'] for r in ok if r['meta'] is not None) // len(ok)}ms\n"
                f"  TTFT  : {sum(r['ttft'] for r in ok) // len(ok)}ms\n"
                f"  total : {sum(r['total'] for r in ok) // len(ok)}ms"
            )
        else:
            print(f"SEMUA {failed} run warm gagal mendapat token — cek log server.")


if __name__ == "__main__":
    asyncio.run(main())
