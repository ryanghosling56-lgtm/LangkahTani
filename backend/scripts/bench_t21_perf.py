"""Benchmark Tahap 21 (29) - ukur sebelum/sesudah optimasi.

WAJIB memakai http://127.0.0.1:8000 (29): `localhost` di Windows bisa
resolve ke ::1 dan menambah ~2,2 detik per koneksi baru yang BUKAN milik
backend. Semua request pakai satu koneksi keep-alive + warm-up.

Cara jalan:
    cd backend
    API_BASE=http://127.0.0.1:8000 python -X utf8 scripts/bench_t21_perf.py
"""
import os
import statistics
import sys
import time
import uuid

from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")
SUPABASE_URL = os.getenv("SUPABASE_URL")
ANON_KEY = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_KEY")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

import httpx
from supabase import create_client

RUNS = int(os.getenv("BENCH_RUNS", "10"))
WARMUP = 3
PASS = "Bench21Pass!"


def user_id_of(created):
    for getter in (
        lambda: created.user.id,
        lambda: created.id,
        lambda: created["user"]["id"],
    ):
        try:
            return getter()
        except Exception:
            continue
    raise RuntimeError("tak bisa baca id user")


def measure(client, url, token=None, runs=RUNS):
    h = {"Authorization": "Bearer %s" % token} if token else {}
    # warm-up (isi cache & pool)
    for _ in range(WARMUP):
        r = client.get(url, headers=h, timeout=60)
    times, size, status = [], 0, 0
    for _ in range(runs):
        t0 = time.perf_counter()
        r = client.get(url, headers=h, timeout=60)
        times.append((time.perf_counter() - t0) * 1000.0)
        size, status = len(r.content), r.status_code
    times.sort()
    return {
        "status": status,
        "median": statistics.median(times),
        "p95": times[max(0, int(len(times) * 0.95) - 1)],
        "best": times[0],
        "bytes": size,
    }


def main():
    admin = create_client(SUPABASE_URL, SERVICE_KEY)
    anon = create_client(SUPABASE_URL, ANON_KEY)

    email = "bench21-%s@example.com" % uuid.uuid4().hex[:8]
    created = admin.auth.admin.create_user(
        {"email": email, "password": PASS, "email_confirm": True}
    )
    uid = user_id_of(created)
    sess = anon.auth.sign_in_with_password({"email": email, "password": PASS})
    token = sess.session.access_token

    targets = [
        ("GET /health", "/health", None),
        ("GET /weather", "/api/v1/weather/?latitude=-6.2&longitude=106.8", token),
        ("GET /ai/info", "/api/v1/ai/info", token),
        ("GET /ai/conversations", "/api/v1/ai/conversations", token),
        ("GET /harvests", "/api/v1/harvests", token),
        ("GET /achievements/me", "/api/v1/achievements/me", token),
    ]

    print("BASE = %s   runs=%d warmup=%d" % (BASE, RUNS, WARMUP))
    print("%-24s %-7s %9s %9s %9s %9s" % ("endpoint", "status", "median", "p95", "best", "bytes"))
    try:
        with httpx.Client(base_url=BASE, http2=False) as client:
            for name, url, tk in targets:
                m = measure(client, url, tk)
                print("%-24s %-7s %8.1fms %8.1fms %8.1fms %8d"
                      % (name, m["status"], m["median"], m["p95"], m["best"], m["bytes"]))
    finally:
        try:
            admin.auth.admin.delete_user(uid)
            print("user bench dihapus")
        except Exception as e:
            print("(cleanup: %s: %s)" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
