"""Unit test Circuit Breaker AI (in-process) — dua tingkat cooldown.

Jalankan: cd backend && python -X utf8 scripts/test_circuit_breaker.py

Kasus yang dijamin:
  1. ITPM/RPM (429 per-menit)      -> cooldown PENDEK (75s)
  2. Kuota harian / exhausted      -> cooldown PANJANG (900s)
  3. Default exhausted tanpa tanda -> cooldown PANJANG (aman)
  4. OPEN -> (cooldown habis) -> HALF_OPEN probe -> sukses -> CLOSED
  5. record_success mereset state & failures
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.ai import circuit_breaker as cb  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


# --- 0. Bersihkan state ---
cb.reset()
check("reset awal: breaker closed", cb.is_open("groq") is False and cb.is_open("gemini") is False)

# --- 1. ITPM Groq (429 per-menit) -> cooldown pendek ---
err_itpm = "Groq HTTP 413: Rate limit reached ... per minute (ITPM): Limit 7000, Requested 21036"
cb.record_quota_failure("groq", err_itpm)
st = cb.get_status()["groq"]
check("ITPM -> breaker OPEN", st["state"] == "open")
check("ITPM -> cooldown PENDEK ~75s", 70 <= st["remaining_seconds"] <= 75, f"remaining={st['remaining_seconds']}s")
check("ITPM -> is_open True", cb.is_open("groq") is True)

# --- 2. Kuota harian -> cooldown panjang ---
cb.record_quota_failure("gemini", "GenerateRequestsPerDayPerProjectPerModel exhausted")
st = cb.get_status()["gemini"]
check("Daily -> cooldown PANJANG ~900s", 880 <= st["remaining_seconds"] <= 900, f"remaining={st['remaining_seconds']}s")

# --- 3. 'exhausted' tanpa penanda per-menit -> panjang (default aman) ---
cb.record_quota_failure("groq", "Gemini quota exhausted, next model...")
st = cb.get_status()["groq"]
check("exhausted tanpa tanda -> PANJANG", 880 <= st["remaining_seconds"] <= 900, f"remaining={st['remaining_seconds']}s")

# --- 4. Rate-limit Groq eksplisit -> pendek (kasus nyata dari uvicorn.log) ---
cb.record_quota_failure("groq", "Groq rate limit / quota exhausted per minute")
st = cb.get_status()["groq"]
check("Groq per-minute -> PENDEK", 70 <= st["remaining_seconds"] <= 75, f"remaining={st['remaining_seconds']}s")

# --- 5. OPEN -> cooldown habis -> HALF_OPEN (probe) -> sukses -> CLOSED ---
cb.reset()
cb.record_quota_failure("groq", "429 per minute (ITPM)")
# Majukan opened_at secara manual (simulasi waktu berjalan) tanpa sleep 75s
with cb._lock:
    b = cb._get("groq")
    b["opened_at"] = cb._now() - 76.0  # cooldown RATE 75s sudah lewat
check("cooldown habis -> is_open False (boleh probe)", cb.is_open("groq") is False)
st = cb.get_status()["groq"]
check("state HALF_OPEN", st["state"] == "half_open", st["state"])
cb.record_success("groq")
st = cb.get_status()["groq"]
check("probe sukses -> CLOSED", st["state"] == "closed" and st["failures"] == 0)
check("closed -> is_open False", cb.is_open("groq") is False)

# --- 6. HALF_OPEN gagal kuota lagi -> OPEN diperpanjang ---
with cb._lock:
    b = cb._get("groq")
    b["state"] = "half_open"  # paksa state probe
cb.record_quota_failure("groq", "429 per minute (ITPM)")
check("probe gagal -> OPEN lagi", cb.is_open("groq") is True)

# --- 7. record_success reset cooldown field ---
cb.reset()
cb.record_quota_failure("groq", "daily exhausted")
cb.record_success("groq")
st = cb.get_status()["groq"]
check("record_success -> bersih", st["state"] == "closed" and st["remaining_seconds"] == 0)

cb.reset()
print()
failed = [r for r in results if not r[1]]
print(f"{'SEMUA PASS' if not failed else 'ADA YANG GAGAL'}: {len(results) - len(failed)}/{len(results)}")
sys.exit(1 if failed else 0)
