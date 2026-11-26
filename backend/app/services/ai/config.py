"""LangkahTani Backend - AI Config & API Keys.

API key HANYA di backend env (GEMINI_API_KEY, GROQ_API_KEY).
Jangan pernah mengirim nilai key ke frontend/response API.
"""
from ...config import get_settings


def get_gemini_keys() -> list[str]:
    """Daftar API key Gemini yang tersedia (rotasi bawaan service health)."""
    settings = get_settings()
    keys = []
    for key in [
        settings.GEMINI_API_KEY,
        settings.GEMINI_API_KEY_2,
        settings.GEMINI_API_KEY_3,
    ]:
        if key and str(key).strip():
            keys.append(str(key).strip())
    return keys


def get_groq_keys() -> list[str]:
    """Daftar API key Groq yang tersedia."""
    settings = get_settings()
    keys = []
    for key in [settings.GROQ_API_KEY]:
        if key and str(key).strip():
            keys.append(str(key).strip())
    return keys


def get_openrouter_keys() -> list[str]:
    """Daftar API key OpenRouter yang tersedia (setara gemini/groq)."""
    settings = get_settings()
    keys = []
    for key in [settings.OPENROUTER_API_KEY, settings.OPENROUTER_API_KEY_2]:
        if key and str(key).strip():
            keys.append(str(key).strip())
    return keys


def get_gemini_model() -> str:
    return get_settings().GEMINI_MODEL


def get_groq_model() -> str:
    return get_settings().GROQ_MODEL


def get_openrouter_model() -> str:
    """Model OpenRouter fallback dari env (kosong = wajib via Admin)."""
    return get_settings().OPENROUTER_MODEL


def get_ai_settings():
    """Expose subset config AI (rate limit, context, dsb) untuk modul lain."""
    return get_settings()
