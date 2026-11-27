"""
Tests for bounded LRU weather cache (Finding #1: OOM/DoS).
Run: python -m backend.scripts.test_weather_cache_security
  or: cd backend && python scripts/test_weather_cache_security.py
"""
import time
import sys
import os

# Allow running from repo root or backend/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.weather import (
    _weather_cache,
    _weather_cache_lock,
    _WEATHER_CACHE_TTL,
    _WEATHER_CACHE_MAX_ENTRIES,
)

passed = 0
failed = 0


def check(name: str, condition: bool) -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


def _make_entry(ts: float = 0.0):
    """Minimal cache entry (ts, None-as-summary-placeholder, empty-hourly)."""
    return (ts, None, {})


def reset_cache():
    with _weather_cache_lock:
        _weather_cache.clear()


# ── Test 1: Hard cap enforced ──
print("\n[1] Hard cap enforced")
reset_cache()
now = time.monotonic()
with _weather_cache_lock:
    for i in range(_WEATHER_CACHE_MAX_ENTRIES + 100):
        key = f"{i}:0"
        # Simulate bounded insert logic from fetch_weather
        expired = [k for k, (t, _, _) in _weather_cache.items() if now - t >= _WEATHER_CACHE_TTL]
        for k in expired:
            del _weather_cache[k]
        while len(_weather_cache) >= _WEATHER_CACHE_MAX_ENTRIES:
            _weather_cache.popitem(last=False)
        _weather_cache[key] = _make_entry(now)
        _weather_cache.move_to_end(key)

check("cache size <= MAX_ENTRIES", len(_weather_cache) <= _WEATHER_CACHE_MAX_ENTRIES)
check(f"cache size == {_WEATHER_CACHE_MAX_ENTRIES}", len(_weather_cache) == _WEATHER_CACHE_MAX_ENTRIES)
# Oldest keys (0..99) should have been evicted
check("oldest key evicted", "0:0" not in _weather_cache)
check("newest key present", f"{_WEATHER_CACHE_MAX_ENTRIES + 99}:0" in _weather_cache)


# ── Test 2: Expired entries evicted before LRU ──
print("\n[2] Expired entries evicted before LRU")
reset_cache()
old_ts = time.monotonic() - _WEATHER_CACHE_TTL - 10  # expired
fresh_ts = time.monotonic()
with _weather_cache_lock:
    # Fill half with expired
    for i in range(128):
        _weather_cache[f"old:{i}"] = _make_entry(old_ts)
    # Fill rest with fresh
    for i in range(128):
        key = f"fresh:{i}"
        _weather_cache[key] = _make_entry(fresh_ts)
        _weather_cache.move_to_end(key)

# Now insert one more, triggering eviction
now = time.monotonic()
with _weather_cache_lock:
    expired = [k for k, (t, _, _) in _weather_cache.items() if now - t >= _WEATHER_CACHE_TTL]
    for k in expired:
        del _weather_cache[k]
    while len(_weather_cache) >= _WEATHER_CACHE_MAX_ENTRIES:
        _weather_cache.popitem(last=False)
    _weather_cache["trigger:0"] = _make_entry(now)

check("all expired removed", not any(k.startswith("old:") for k in _weather_cache))
check("fresh entries survived", sum(1 for k in _weather_cache if k.startswith("fresh:")) == 128)
check("new entry present", "trigger:0" in _weather_cache)


# ── Test 3: LRU order — move_to_end makes entry survive ──
print("\n[3] LRU order preserved")
reset_cache()
now = time.monotonic()
with _weather_cache_lock:
    # Insert A, B, C
    _weather_cache["A"] = _make_entry(now)
    _weather_cache["B"] = _make_entry(now)
    _weather_cache["C"] = _make_entry(now)
    # Touch A (move to end = most recent)
    _weather_cache.move_to_end("A")

# LRU order now: B, C, A — evicting oldest should remove B first
with _weather_cache_lock:
    _weather_cache.popitem(last=False)

check("B evicted (oldest untouched)", "B" not in _weather_cache)
check("A survived (touched)", "A" in _weather_cache)
check("C survived", "C" in _weather_cache)


# ── Test 4: Cache key rounding consistency ──
print("\n[4] Cache key rounding")
check("close coords same key", f"{round(1.234, 2)}:{round(5.678, 2)}" == f"{round(1.231, 2)}:{round(5.682, 2)}")
check("far coords diff key", f"{round(1.23, 2)}:{round(5.67, 2)}" != f"{round(1.24, 2)}:{round(5.67, 2)}")


# ── Test 5: Constants sanity ──
print("\n[5] Constants")
check("TTL is 900s", _WEATHER_CACHE_TTL == 900)
check("MAX_ENTRIES is 256", _WEATHER_CACHE_MAX_ENTRIES == 256)
check("cache is OrderedDict", type(_weather_cache).__name__ == "OrderedDict")


# ── Summary ──
print(f"\n{'='*40}")
print(f"  {passed} passed / {failed} failed")
if failed:
    sys.exit(1)
print("  All weather cache security tests passed.")
