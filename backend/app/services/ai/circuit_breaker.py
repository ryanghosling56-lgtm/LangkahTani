"""LangkahTani Backend - Circuit Breaker Provider AI (in-process).

Mencegah latensi berulang saat provider kehabisan kuota:
  Tanpa breaker : setiap chat -> coba Gemini (retry 1x + rotasi key)
                  -> gagal -> fallback Groq  => +1.5-3s SETIAP chat
  Dengan breaker: 429 kuota pertama MELUMPUKAN provider selama cooldown
                  -> chat berikutnya LANGSUNG ke fallback tanpa nyangkut

Pola state machine klasik:
  CLOSED   (sehat)      --failure kuota-->  OPEN
  OPEN    (melumpuhkan; request di-skip)    --cooldown habis-->  HALF_OPEN
  HALF_OPEN (probing 1 request) --sukses-->  CLOSED
                                     --kuota lagi-->  OPEN (cooldown baru)

DUA TINGKAT COOLDOWN (penting untuk free tier):
  RATE  (75 detik)  -> 429 per-menit (RPM/ITPM/TPM). Limit per-menit pulih
                       sendiri <1 menit; 15 menit terlalu lama (user dibuang
                       ke provider mahal padahal provider murah sudah sehat).
  QUOTA (15 menit)  -> kuota harian/exhausted (429 daily, resource_exhausted
                       daily). Tidak pulih dalam 1 menit -> cooldown panjang.

CATATAN DESAIN:
- In-process (dict + threading.Lock) — tanpa Redis, sesuai aturan project.
- HANYA error kuota/429 yang melumpuhkan. Error lain (timeout, 5x, jaringan)
  tetap lewat jalur retry normal — jangan lumpuhkan provider karena masalah
  sesaat yang retry bisa atasi.
- Reset/restart server = breaker kosong = perilaku normal lagi (aman).
"""
import threading
import time
from typing import Any

# Cooldown rate-limit per-menit (detik). 75s: melewati sisa jendela menit
# ini + margin — sesudahnya provider murah langsung diprobe kembali.
RATE_COOLDOWN_SECONDS = 75

# Cooldown kuota harian/exhausted (detik). Kuota harian tidak pulih cepat;
# probe tiap 15 menit cukup — gagal -> cooldown diperpanjang otomatis.
QUOTA_COOLDOWN_SECONDS = 15 * 60

_lock = threading.Lock()
# key: provider slug -> {"state": "closed"|"open"|"half_open", "opened_at": ts,
#                        "reason": str, "failures": int, "cooldown": int}
_breakers: dict[str, dict[str, Any]] = {}


def _now() -> float:
    return time.monotonic()


def _get(key: str) -> dict[str, Any]:
    b = _breakers.get(key)
    if b is None:
        b = {"state": "closed", "opened_at": 0.0, "reason": "", "failures": 0,
             "cooldown": QUOTA_COOLDOWN_SECONDS}
        _breakers[key] = b
    return b


def _classify(reason: str) -> int:
    """Pilih cooldown dari isi pesan error.

    Daily/exhausted TANPA kata 'per minute'/'minute'/'rpm'/'tpm'/'itpm' ->
    kuota harian (panjang). Sebaliknya -> rate per-menit (pendek).
    Pesan Groq: '... per minute (ITPM): Limit 7000, Requested ...'
    Pesan Gemini daily: 'GenerateRequestsPerDayPerProjectPerModel...'
    Pesan Gemini per-menit: '...PerMinute...'
    """
    s = (reason or "").lower()
    if "per minute" in s or "perminute" in s or " rpm" in s or "itpm" in s \
            or "tpm" in s or "per-minute" in s:
        return RATE_COOLDOWN_SECONDS
    if "daily" in s or "per day" in s or "perday" in s:
        return QUOTA_COOLDOWN_SECONDS
    # Default: exhausted tanpa penanda = asumsi paling aman (panjang) supaya
    # tidak probe terus pada kuota harian; probe gagal hanya +1 request.
    return QUOTA_COOLDOWN_SECONDS


def is_open(provider: str) -> bool:
    """True = provider sedang MELUMPUHAN (skip tanpa mencoba).

    Transisi otomatis OPEN -> HALF_OPEN saat cooldown habis: satu request
    berikutnya boleh mencoba probe; jika gagal lagi -> OPEN diperpanjang.
    """
    with _lock:
        b = _get(provider)
        if b["state"] == "open":
            elapsed = _now() - b["opened_at"]
            if elapsed >= b.get("cooldown", QUOTA_COOLDOWN_SECONDS):
                # Cooldown habis -> izinkan SATU probe (half-open)
                b["state"] = "half_open"
                return False
            return True
        return False


def record_quota_failure(provider: str, reason: str = "") -> None:
    """Provider kena kuota -> LUMPUHKAN (OPEN) + reset cooldown.

    Cooldown dipilih otomatis dari isi error: rate-limit per-menit = pendek
    (75s), kuota harian = panjang (15 menit).
    """
    with _lock:
        b = _get(provider)
        b["state"] = "open"
        b["opened_at"] = _now()
        b["reason"] = reason or "quota"
        b["failures"] = b["failures"] + 1
        b["cooldown"] = _classify(reason)


def record_success(provider: str) -> None:
    """Request berhasil (probe half-open atau normal) -> tutup breaker."""
    with _lock:
        b = _get(provider)
        b["state"] = "closed"
        b["opened_at"] = 0.0
        b["reason"] = ""
        b["failures"] = 0
        b["cooldown"] = QUOTA_COOLDOWN_SECONDS


def get_status() -> dict[str, dict[str, Any]]:
    """Snapshot status semua breaker (untuk admin Overview/Usage).

    remaining: detik lagi sampai probe (0 kalau closed).
    """
    with _lock:
        now = _now()
        out: dict[str, dict[str, Any]] = {}
        for key, b in _breakers.items():
            remaining = 0
            state = b["state"]
            if state == "open":
                remaining = max(0, int(b.get("cooldown", QUOTA_COOLDOWN_SECONDS) - (now - b["opened_at"])))
            elif state == "half_open":
                remaining = 0
            out[key] = {
                "state": state,
                "reason": b["reason"],
                "failures": b["failures"],
                "remaining_seconds": remaining,
            }
        return out


def reset(provider: str | None = None) -> None:
    """Reset breaker (dipakai test & admin 'reset status')."""
    with _lock:
        if provider:
            _breakers.pop(provider, None)
        else:
            _breakers.clear()
