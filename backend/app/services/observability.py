"""
LangkahTani - Observability (T24): structured logging, request context,
error categories, dan metrik in-memory.

DESAIN (§20 — arsitektur tetap sederhana, tanpa service eksternal & tanpa Redis):
  Nuxt -> FastAPI (RequestLoggingMiddleware) -> DB / Storage / AI Gateway -> Provider
  Semua event penting keluar SATU BARIS (json bila LOG_FORMAT=json) berisi
  timestamp, level, event, request_id, method/path/status/durasi, kategori
  error, user_id (bila ada), plus field khusus (provider/model/token/dst).

YANG TIDAK PERNAH DICATAT (§2/§22): API key, Bearer/JWT, password, OTP,
secret, service role key, isi image, isi percakapan penuh, body request.
Sebagai jaring pengaman, setiap baris melewati `RedactionFilter` yang
mensensor pola JWT/Bearer/apikey/password/base64 panjang SEBELUM ditulis.

REQUEST ID (§3): dibuat RequestGuardMiddleware (uuid hex) dan disimpan di
`scope["state"]["request_id"]`. Modul ini menyimpan request_id + user_id di
ContextVar sehingga log dari AI Gateway / DB / stream otomatis terhubung ke
request yang sama tanpa mengubah tanda tangan fungsi lama. Request id hanya
untuk korrelasi log — tidak pernah membuka akses data user.

LOG LEVEL (§13): DEBUG (dev), INFO (request normal/AI selesai),
WARNING (slow request, rate limit, fallback, upload ditolak),
ERROR (DB/provider gagal, 5xx), CRITICAL (jarang; khusus kondisi sistem).

ROTASI (§15): default menulis ke STDOUT (aman — tidak mengisi disk; biarkan
runtime/systemd/docker yang mengrotasi). Bila `LOG_FILE` diisi, memakai
RotatingFileHandler stdlib (LOG_MAX_BYTES x LOG_BACKUP_COUNT) sehingga log
tidak pernah tumbuh tanpa batas.

METRIK (§19): counter in-memory per proses (reset saat restart) — dipakai
endpoint admin `/api/v1/admin/metrics`. Bukan dashboard baru; hanya
menyiapkan data nyata (tanpa statistik palsu) untuk Admin nanti.
"""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import re
import sys
import threading
import time
from collections import defaultdict
from contextvars import ContextVar

from ..config import get_settings

# ============================================================
# Request context (§3) — request_id + user_id per request
# ============================================================
_request_id: ContextVar[str | None] = ContextVar("t24_request_id", default=None)
_user_id: ContextVar[str | None] = ContextVar("t24_user_id", default=None)


def set_request_context(request_id: str | None, user_id: str | None = None) -> None:
    if request_id:
        _request_id.set(request_id)
    if user_id:
        _user_id.set(user_id)


def set_user_context(user_id: str | None) -> None:
    if user_id:
        _user_id.set(user_id)


def clear_request_context() -> None:
    _request_id.set(None)
    _user_id.set(None)


def current_request_id() -> str:
    return _request_id.get() or "-"


def current_user_id() -> str | None:
    return _user_id.get()


# ============================================================
# Redaksi (§2/§22) — jaring pengaman terakhir sebelum baris ditulis
# ============================================================
_REDACTIONS: list[tuple[re.Pattern, str]] = [
    # JWT / Supabase access token / service role key (semua bentuk JWT)
    (re.compile(r"eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{4,}"), "[REDACTED_JWT]"),
    # Header Authorization
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+"), "Bearer [REDACTED]"),
    # apikey / api_key / password / secret / token / otp / service_role key=value
    (re.compile(r"(?i)\b(api[_-]?key|apikey|password|secret|refresh[_-]?token|access[_-]?token|service[_-]?role|otp_code|otp)\b\s*[=:]\s*[\"']?[^\"',;\s}]+"),
     r"\1=[REDACTED]"),
    # Blob base64/gambar panjang (konten gambar tidak boleh masuk log)
    (re.compile(r"[A-Za-z0-9+/=]{200,}"), "[REDACTED_BLOB]"),
]


def redact(text: str) -> str:
    if not text:
        return text
    for pat, repl in _REDACTIONS:
        text = pat.sub(repl, text)
    return text


class RedactionFilter(logging.Filter):
    """Filter logging: sensor field string apa pun yang masuk ke record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = redact(record.msg)
            if record.args:
                if isinstance(record.args, dict):
                    record.args = {k: redact(v) if isinstance(v, str) else v for k, v in record.args.items()}
                else:
                    record.args = tuple(redact(a) if isinstance(a, str) else a for a in record.args)
        except Exception:  # noqa: BLE001 — logging tidak boleh merusak request
            pass
        return True


# ============================================================
# Formatter
# ============================================================
class JsonFormatter(logging.Formatter):
    """Satu baris JSON per event — mudah di-grep/di-parse (§2)."""

    def format(self, record: logging.LogRecord) -> str:
        try:
            payload: dict = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
                + f".{int(record.msecs):03d}Z",
                "level": record.levelname,
                "event": getattr(record, "event", record.funcName),
                "logger": record.name,
            }
            extra = getattr(record, "fields", None)
            if isinstance(extra, dict):
                payload.update(extra)
            msg = record.getMessage()
            if msg and msg != payload.get("event"):
                payload["msg"] = msg
            return redact(json.dumps(payload, ensure_ascii=False, default=str))
        except Exception:  # noqa: BLE001
            return redact(f"{record.levelname} {record.getMessage()}")


class TextFormatter(logging.Formatter):
    """Mode development: `ts level event kunci=nilai ...` (tetap satu baris)."""

    def format(self, record: logging.LogRecord) -> str:
        ts = time.strftime("%H:%M:%S", time.gmtime(record.created))
        parts = [f"{ts} {record.levelname:<7} {getattr(record, 'event', record.funcName)}"]
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            parts += [f"{k}={v}" for k, v in extra.items()]
        msg = record.getMessage()
        if msg and msg != getattr(record, "event", None):
            parts.append(msg)
        return redact(" ".join(str(p) for p in parts))


class StdoutStreamHandler(logging.StreamHandler):
    """Stream yang SELALU menunjuk sys.stdout saat ini (aman untuk skrip uji
    yang memakai contextlib.redirect_stdout)."""

    @property
    def stream(self):  # type: ignore[override]
        return sys.stdout

    @stream.setter
    def stream(self, value):  # type: ignore[override]
        pass


# ============================================================
# Setup logger (idempotent)
# ============================================================
_ROOT_NAME = "langkahtani"
_configured = False


def setup_logging() -> logging.Logger:
    """Konfigurasi logger terpusat — dipanggil sekali saat startup (§21)."""
    global _configured
    root = logging.getLogger(_ROOT_NAME)
    if _configured:
        return root
    s = get_settings()

    level = (getattr(s, "LOG_LEVEL", "INFO") or "INFO").upper()
    if getattr(s, "DEBUG", False) and (level == "INFO"):
        # Development: default lebih detail TANPA mengubah produksi.
        level = "DEBUG"
    root.setLevel(getattr(logging, level, logging.INFO))

    fmt: logging.Formatter
    if (getattr(s, "LOG_FORMAT", "json") or "json").lower() == "text":
        fmt = TextFormatter()
    else:
        fmt = JsonFormatter()

    file_path = (getattr(s, "LOG_FILE", "") or "").strip()
    handler: logging.Handler
    if file_path:
        try:
            os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
            handler = logging.handlers.RotatingFileHandler(
                file_path,
                maxBytes=int(getattr(s, "LOG_MAX_BYTES", 5 * 1024 * 1024)),
                backupCount=int(getattr(s, "LOG_BACKUP_COUNT", 5)),
                encoding="utf-8",
            )
        except Exception:  # noqa: BLE001 — gagal bikin file = fallback stdout
            handler = StdoutStreamHandler()
    else:
        handler = StdoutStreamHandler()

    handler.setFormatter(fmt)
    handler.addFilter(RedactionFilter())
    root.addHandler(handler)
    # Jangan meneruskan ke root logger Python (hindari duplikasi handler)
    root.propagate = False
    _configured = True
    return root


def get_logger(name: str = "app") -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"{_ROOT_NAME}.{name}")


def log_event(level: int, event: str, msg: str = "", **fields) -> None:
    """Satu pintu logging terstruktur — request_id/user_id otomatis ikut."""
    try:
        logger = get_logger(fields.pop("logger", "app"))
        merged: dict = {}
        rid = fields.pop("request_id", None) or current_request_id()
        if rid and rid != "-":
            merged["request_id"] = rid
        uid = fields.pop("user_id", None) or current_user_id()
        if uid:
            merged["user_id"] = uid
        merged.update({k: v for k, v in fields.items() if v is not None})
        record = logger.makeRecord(
            logger.name, level, "(observability)", 0, msg or event, None, None,
        )
        record.event = event
        record.fields = merged
        logger.handle(record)
    except Exception:  # noqa: BLE001 — logging tak boleh menggagalkan request
        pass


# ============================================================
# Kategori error (§5)
# ============================================================
CATEGORY_BY_STATUS = {
    400: "VALIDATION_ERROR",
    404: "NOT_FOUND",
    413: "UPLOAD_ERROR",
    415: "UPLOAD_ERROR",
    422: "VALIDATION_ERROR",
    401: "AUTH_ERROR",
    403: "AUTHORIZATION_ERROR",
    429: "RATE_LIMITED",
    503: "DEPENDENCY_UNAVAILABLE",
}

_AI_ERROR_CATEGORY = {
    "timeout": "AI_TIMEOUT",
    "rate_limit": "AI_RATE_LIMIT",
    "quota": "AI_RATE_LIMIT",
    "invalid_credential": "AI_PROVIDER_ERROR",
    "vision_unavailable": "AI_RATE_LIMIT",
}

_DB_MARKERS = (
    "postgrest", "postgres", "connection", "connect", "socket", "relation",
    "syntax error", "supabase", "temporary failure", "server closed",
    "operationalerror", "interfaceerror", "pool", "timeout",
)


def category_for_status(status: int) -> str | None:
    if status in CATEGORY_BY_STATUS:
        return CATEGORY_BY_STATUS[status]
    if 400 <= status < 500:
        return "VALIDATION_ERROR"
    if status >= 500:
        return "INTERNAL_ERROR"
    return None


def category_for_exception(exc: BaseException) -> str:
    """Klasifikasi error tak tertangani -> kategori (§5/§8)."""
    name = type(exc).__name__.lower()
    text = f"{name} {exc}".lower()
    if any(m in text for m in _DB_MARKERS) and "database" not in text:
        return "DATABASE_ERROR"
    if "database" in text or "db" == name:
        return "DATABASE_ERROR"
    return "INTERNAL_ERROR"


def category_for_ai_error(error_code: str | None) -> str:
    if not error_code:
        return "AI_PROVIDER_ERROR"
    return _AI_ERROR_CATEGORY.get(str(error_code).lower(), "AI_PROVIDER_ERROR")


# ============================================================
# Metrik in-memory (§19) — tanpa Redis, tanpa DB write per log
# ============================================================
class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.counters: dict[str, int] = defaultdict(int)
        self.latency: dict[str, list[float]] = defaultdict(list)  # ringkas: max 500 sampel

    def inc(self, key: str, n: int = 1) -> None:
        with self._lock:
            self.counters[key] += n

    def observe(self, bucket: str, ms: float) -> None:
        with self._lock:
            arr = self.latency[bucket]
            if len(arr) >= 500:
                arr.pop(0)
            arr.append(ms)

    def snapshot(self) -> dict:
        with self._lock:
            out: dict = {
                "uptime_seconds": int(time.time() - self.started_at),
                "counters": dict(self.counters),
                "latency_ms": {},
            }
            for k, arr in self.latency.items():
                if not arr:
                    continue
                s = sorted(arr)
                out["latency_ms"][k] = {
                    "count": len(s),
                    "avg": round(sum(s) / len(s), 1),
                    "p50": round(s[len(s) // 2], 1),
                    "p95": round(s[min(len(s) - 1, int(len(s) * 0.95))], 1),
                    "max": round(s[-1], 1),
                }
            return out


metrics = Metrics()


def record_rate_limit(scope: str, subject: str, retry_after: int) -> None:
    """Integrasi T23 §10 — hitung tiap 429 (log-nya tetap di rate_limit.py
    dengan anti-spam per bucket, sehingga metrik lengkap tapi log tidak banjir)."""
    metrics.inc("security.rate_limited")
    metrics.inc(f"security.rate_limited.{scope}")


# ============================================================
# Anti-spam log (§10) — 1 baris per bucket per window
# ============================================================
_suppress: dict[str, float] = {}
_suppress_lock = threading.Lock()


def suppress_duplicate(key: str, window: float = 60.0) -> bool:
    """True = log untuk `key` ini HARUS dilewati (sudah dicetak dalam window).
    Dipakai agar banjir 429 tidak menghasilkan ribuan baris log identik."""
    now = time.monotonic()
    with _suppress_lock:
        if len(_suppress) > 5000:  # jaga memory: buang yang sudah kedaluwarsa
            for k, ts in list(_suppress.items()):
                if now - ts > window:
                    _suppress.pop(k, None)
        last = _suppress.get(key)
        if last is not None and now - last < window:
            return True
        _suppress[key] = now
        return False


def reset_suppression(prefix: str | None = None) -> None:
    """Reset redaman log (dipanggil limiter.clear() saat skrip uji)."""
    with _suppress_lock:
        if prefix is None:
            _suppress.clear()
            return
        for k in [k for k in _suppress if k.startswith(prefix)]:
            _suppress.pop(k, None)


def record_ai(
    *,
    status: str,
    provider: str | None,
    model: str | None,
    duration_ms: int,
    request_type: str = "chat",
    mode: str | None = None,
    primary_provider: str | None = None,
    fallback: bool = False,
    fallback_reason: str | None = None,
    error_code: str | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> None:
    """Satu event AI per request (§6/§7) — dipanggil dari chat router."""
    category = None if status == "success" else category_for_ai_error(error_code)
    metrics.inc("ai.requests")
    metrics.inc(f"ai.status.{status}")
    metrics.inc(f"ai.provider.{provider or 'unknown'}")
    if fallback:
        metrics.inc("ai.fallback")
    if category:
        metrics.inc(f"ai.error.{category}")
    if input_tokens:
        metrics.inc("ai.tokens.input", int(input_tokens))
    if output_tokens:
        metrics.inc("ai.tokens.output", int(output_tokens))
    metrics.observe("ai", duration_ms)

    slow = duration_ms >= int(getattr(get_settings(), "AI_SLOW_MS", 30000))
    level = logging.WARNING if (status != "success" or slow) else logging.INFO
    log_event(
        level, "ai_request",
        provider=provider, model=model, request_type=request_type, mode=mode,
        status=status, duration_ms=duration_ms, category=category,
        primary_provider=primary_provider, fallback=fallback,
        fallback_reason=(fallback_reason or None), error_code=error_code,
        input_tokens=input_tokens, output_tokens=output_tokens,
        slow=slow or None,
        logger="ai",
    )
    if slow:
        log_event(
            logging.WARNING, "ai_slow",
            provider=provider, model=model, duration_ms=duration_ms,
            threshold_ms=int(getattr(get_settings(), "AI_SLOW_MS", 30000)),
            logger="ai",
        )
