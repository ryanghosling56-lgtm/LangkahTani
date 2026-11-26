"""LangkahTani Backend - Smart AI Router.

Menentukan provider berdasarkan input & mode:
- ada image          -> Gemini (satu-satunya yang dipakai untuk vision)
- mode 'analisis'    -> Gemini (reasoning lebih kuat)
- mode 'super_cepat' -> Groq (fallback Gemini jika Groq tak tersedia)
- mode 'otomatis'    -> Groq untuk pertanyaan teks ringan/pendek,
                        Gemini untuk konteks panjang/complex intent

Kompleksitas dinilai dari: panjang pesan+konteks, kebutuhan data personal
(tanaman/cuaca), dan intent (analisis/diagnosis/banding/hitung).
"""
import re

from ...config import get_settings

# Kata kunci intent yang menandakan pertanyaan butuh reasoning lebih
COMPLEX_INTENT_PATTERNS = [
    r"\bmengapa\b", r"\bkenapa\b", r"\bbagaimana cara\b", r"\banalisis",
    r"\bbanding", r"\blangkah demi langkah\b", r"\brencana", r"\bstrategi",
    r"\bdiagnosis\b", r"\bpenyebab", r"\bsolusi lengkap", r"\bevaluasi",
    r"\bhitung", r"\bperbandingan", r"\bapa yang harus\b", r"\baturan",
]
_COMPLEX_RE = re.compile("|".join(COMPLEX_INTENT_PATTERNS), re.IGNORECASE)

# Pertanyaan sangat pendek/ringan -> Groq
_SIMPLE_PATTERNS = [
    r"^(hai|halo|hi|pagi|siang|sore|malam|thanks|makasih|terima kasih|ok|oke)\b",
    r"^(apa itu|apa sih|kapan|dimana|di mana|siapa)\b",
]
_SIMPLE_RE = re.compile("|".join(_SIMPLE_PATTERNS), re.IGNORECASE)


def is_complex_question(question: str, context_chars: int, needs_plant: bool, needs_weather: bool) -> bool:
    """Heuristik kompleksitas — bukan sekadar hitungan kata."""
    settings = get_settings()
    q = (question or "").strip()

    if len(q) > 200 or context_chars > settings.AI_KNOWLEDGE_SNIPPET_CHARS * 3:
        return True
    if _COMPLEX_RE.search(q):
        return True
    # Pertanyaan personal yang butuh menyatukan banyak data
    if needs_plant and len(q) > 60:
        return True
    if needs_weather and len(q) > 80:
        return True
    return False


def is_simple_question(question: str) -> bool:
    q = (question or "").strip()
    return bool(q) and len(q) <= 60 and bool(_SIMPLE_RE.search(q))


def _provider_ready(slug: str) -> bool:
    """True bila provider SIAP jadi primary: aktif di registry + model aktif
    + credential tersedia (registry Admin ATAU env legacy).

    Gagal memeriksa (DB offline dsb.) -> True — routing harus tetap sama
    persis seperti perilaku lama (non-breaking).
    """
    try:
        from . import credentials, model_registry

        if not model_registry.provider_is_active(slug):
            return False
        if slug == "gemini":
            has_model = bool(model_registry.get_gemini_model_effective())
        elif slug == "groq":
            has_model = bool(model_registry.get_groq_model_effective())
        else:
            has_model = bool(model_registry.get_openrouter_model_effective())
        if not has_model:
            return False
        if credentials.resolve_provider_credentials(slug):
            return True
        from .config import get_gemini_keys, get_groq_keys, get_openrouter_keys

        if slug == "gemini":
            return bool(get_gemini_keys())
        if slug == "groq":
            return bool(get_groq_keys())
        if slug == "openrouter":
            return bool(get_openrouter_keys())  # setara gemini/groq (key .env)
        return False  # provider custom lain wajib via registry
    except Exception:  # noqa: BLE001 — tak boleh mengubah routing saat cek gagal
        return True


def route_provider(
    has_image: bool,
    mode: str,
    question: str,
    context_chars: int = 0,
    needs_plant: bool = False,
    needs_weather: bool = False,
) -> tuple[str, str]:
    """
    Keputusan routing.
    Returns: (provider, reason) — 'gemini' | 'groq' | 'openrouter' | ...

    Primary = heuristik mode (sama seperti sebelumnya); OpenRouter TIDAK
    di-hardcode di sini — ia ikut lewat (a) fallback primary generik di
    bila provider pilihan tak siap, dan (b) rantai fallback plan() berbasis
    Provider Registry + capability + priority.
    """
    # 1. Image -> provider vision menurut Model Registry (config-driven;
    #    default konvensi 'gemini' bila tak ada konfigurasi — non-breaking)
    if has_image:
        from . import model_registry

        return model_registry.vision_provider_slug(), "image_analysis"

    mode = (mode or "otomatis").lower()
    if mode == "analisis":
        primary, reason = "gemini", "mode_analisis"
    elif mode == "super_cepat":
        # Groq jika tersedia; pemanggil fallback ke Gemini bila gagal
        primary, reason = "groq", "mode_super_cepat"
    else:
        # Otomatis
        if is_simple_question(question):
            primary, reason = "groq", "otomatis_pertanyaan_ringan"
        elif is_complex_question(question, context_chars, needs_plant, needs_weather):
            primary, reason = "gemini", "otomatis_pertanyaan_kompleks"
        else:
            # Default teks ringan -> Groq (hemat & cepat), fallback Gemini
            primary, reason = "groq", "otomatis_default_cepat"

    # Primary tak siap (mati / tanpa model / tanpa credential) -> provider
    # ready pertama menurut PRIORITAS registry (generik utk provider apa pun,
    # termasuk openrouter). Primary siap -> keputusan identik persis lama.
    if not _provider_ready(primary):
        try:
            from . import model_registry

            order = model_registry.provider_slugs_by_priority() or [primary]
            alt = next(
                (s for s in order if s != primary and _provider_ready(s)), None
            )
            if alt:
                return alt, f"{reason} ({primary} tak siap -> {alt})"
        except Exception:  # noqa: BLE001 — gagal cek -> tetap primary lama
            pass
    return primary, reason
