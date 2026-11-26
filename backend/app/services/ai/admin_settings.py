"""LangkahTani Backend - Admin AI Settings (prompt, knowledge, limits).

Membaca ai_admin_settings (singleton, migrasi 039) dengan cache TTL 30s.
SEMUA nilai bersifat opsional: NULL/absen = pakai default kode — jadi
modul ini non-breaking terhadap Chat AI existing.

Knowledge source toggles: matikan sumber tanpa menyentuh kode:
  plant_guide | articles | plant_data | plant_tasks
"""
import time
from typing import Any

from ...config import get_settings
from ..supabase import get_supabase
from .knowledge import _exec_with_retry

_CACHE_TTL = 30
_cache: dict[str, Any] = {"data": None, "at": 0.0}

# Default toggles knowledge (jika baris settings tidak ada)
DEFAULT_KNOWLEDGE_SOURCES = {
    "plant_guide": True,
    "articles": True,
    "plant_data": True,
    "plant_tasks": True,
}

# Default limit (fallback settings env)
DEFAULT_LIMITS = {"rpm": None, "daily": None, "image_daily": None}


def _load() -> dict | None:
    now = time.monotonic()
    if _cache["data"] is not None and now - _cache["at"] < _CACHE_TTL:
        return _cache["data"]
    try:
        sb = get_supabase()

        def _q():
            return sb.table("ai_admin_settings").select("*").eq("id", 1).limit(1)

        row = (_exec_with_retry(_q).data or [None])[0]
        _cache["data"] = row
        _cache["at"] = now
        return row
    except Exception:
        # Tabel belum ada -> None (default kode dipakai)
        _cache["data"] = None
        _cache["at"] = now
        return None


def invalidate_settings_cache() -> None:
    _cache["data"] = None
    _cache["at"] = 0.0


# ============================================================
# Prompt
# ============================================================
def get_system_prompt() -> str:
    """System prompt efektif — admin override atau default providers."""
    row = _load()
    if row and (row.get("system_prompt") or "").strip():
        return row["system_prompt"].strip()
    from . import providers
    return providers.SYSTEM_PROMPT


def get_image_analysis_prompt() -> str:
    row = _load()
    if row and (row.get("image_analysis_prompt") or "").strip():
        return row["image_analysis_prompt"].strip()
    from . import providers
    return providers.IMAGE_ANALYSIS_PROMPT


# ============================================================
# Knowledge sources
# ============================================================
def knowledge_enabled(key: str) -> bool:
    row = _load()
    sources = DEFAULT_KNOWLEDGE_SOURCES.copy()
    if row and isinstance(row.get("knowledge_sources"), dict):
        sources.update(row["knowledge_sources"])
    return bool(sources.get(key, True))


# ============================================================
# Limit dinamis
# ============================================================
def get_limits() -> dict:
    """Limit efektif: DB > env > fallback bawaan."""
    settings = get_settings()
    row = _load()
    limits = dict(DEFAULT_LIMITS)
    if row and isinstance(row.get("limits"), dict):
        limits.update({k: v for k, v in row["limits"].items() if v is not None})
    return {
        "rpm": int(limits.get("rpm") or settings.AI_CHAT_RPM_LIMIT),
        "daily": int(limits.get("daily") or settings.AI_CHAT_DAILY_LIMIT),
        "image_daily": int(limits.get("image_daily") or 20),
    }
