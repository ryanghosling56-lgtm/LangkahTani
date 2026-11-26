"""LangkahTani Backend - Katalog & Klasifikasi Model AI (T29)
=============================================================
Menyaring daftar model mentah dari API provider lalu mengklasifikasikannya
ke dalam 3 kategori eksklusif:

  chat_teks    — mendukung teks saja       (supports_text,  tanpa image)
  analisis_foto— mendukung gambar saja     (supports_image, tanpa teks)
  keduanya     — mendukung teks DAN gambar (vision / multimodal)

Model yang tak punya kemampuan apa pun (mis. embedding, audio-only,
moderation, TTS) Dibuang — bukan kategori yang bisa dipakai Chat AI.

PRINSIP:
- Fungsi MURNI (tanpa jaringan/DB) -> unit test offline deterministik.
- Filter per provider meniru kebijakan endpoint available-models yang
  sudah berjalan (tts/embedding/aqa bukan model chat; Groq non-chat
  dibuang; OpenRouter memakai architecture.input_modalities).
- Klasifikasi diturunkan dari capability, BUKAN dari nama model.
"""
from typing import Any, Iterable

# Label tampil (dipakai frontend dkk.)
CATEGORY_CHAT = "chat_teks"
CATEGORY_IMAGE = "analisis_foto"
CATEGORY_BOTH = "keduanya"
CATEGORY_LABELS = {
    CATEGORY_CHAT: "Chat Teks",
    CATEGORY_IMAGE: "Analisis Foto",
    CATEGORY_BOTH: "Chat & Foto",
}


def categorize(supports_text: bool, supports_image: bool) -> str | None:
    """Peta capability -> 3 kategori. None = tak bisa dipakai Chat AI."""
    if supports_text and supports_image:
        return CATEGORY_BOTH
    if supports_text:
        return CATEGORY_CHAT
    if supports_image:
        return CATEGORY_IMAGE
    return None


def _finish(name: str, label: str, supports_text: bool, supports_image: bool,
            supports_streaming: bool, notes: str | None = None) -> dict | None:
    cat = categorize(supports_text, supports_image)
    if cat is None:
        return None
    return {
        "name": name,
        "label": (label or name).strip()[:80],
        "supports_text": supports_text,
        "supports_image": supports_image,
        "supports_streaming": supports_streaming,
        "category": cat,
        "notes": notes,
    }


# ============================================================
# Groq — GET /openai/v1/models (OpenAI-compatible)
# ============================================================
# Non-chat: whisper (ASR), guard (safety), tts, riffusion (audio)
GROQ_DROP_TOKENS = ("whisper", "guard", "tts", "riffusion", "distil")


def groq_vision_hint(model_id: str) -> bool:
    """Petunjuk awal vision dari ID Groq (endpoint list tak mengekspos
    capability). TIDAK mengasumsikan seluruh keluarga sama — hanya token
    yang memang menandai multimodal: 'vision', '-vl', atau keluarga
    llama-4 (Scout/Maverick multimodal di Groq)."""
    low = model_id.lower()
    return ("vision" in low) or ("-vl" in low) or low.startswith("llama-4")


def filter_groq_models(items: Iterable[dict]) -> list[dict]:
    """Saring daftar mentah Groq -> model chat yang valid + kategori."""
    out: list[dict] = []
    for m in items:
        mid = (m.get("id") or "").strip()
        if not mid or m.get("active") is False:
            continue
        low = mid.lower()
        if any(tok in low for tok in GROQ_DROP_TOKENS):
            continue
        row = _finish(
            name=mid,
            label=m.get("label") or mid,
            supports_text=True,
            supports_image=groq_vision_hint(mid),
            supports_streaming=True,
        )
        if row:
            out.append(row)
    out.sort(key=lambda x: x["name"])
    return out


# ============================================================
# Gemini — google-generativeai list_models()
# ============================================================
# Bukan model chat: TTS, embedding, visual QA tertutup, video gen, imagen
GEMINI_DROP_TOKENS = ("tts", "embedding", "aqa", "imagen", "videogen", "learnlm")


def filter_gemini_models(items: Iterable[dict]) -> list[dict]:
    """Saring daftar mentah Gemini (sudah diubah ke dict) -> model chat.

    Iterasi input: {name, display_name, supported_generation_methods}.
    Hanya model dengan 'generateContent'; seluruh keluarga Gemini generatif
    modern (Flash/Pro/Flash-Lite) multimodal teks+gambar.
    """
    out: list[dict] = []
    for m in items:
        name = (m.get("name") or "").removeprefix("models/").strip()
        if not name:
            continue
        methods = m.get("supported_generation_methods") or []
        if "generateContent" not in methods:
            continue
        low = name.lower()
        if any(tok in low for tok in GEMINI_DROP_TOKENS):
            continue
        row = _finish(
            name=name,
            label=m.get("display_name") or name,
            supports_text=True,
            supports_image=True,
            supports_streaming=True,
        )
        if row:
            out.append(row)
    out.sort(key=lambda x: x["name"])
    return out


# ============================================================
# OpenRouter — GET /api/v1/models (publik; arsitektur per model)
# ============================================================
OPENROUTER_DROP_TOKENS = ("whisper", "tts", "embed", "moderation")


def filter_openrouter_models(items: Iterable[dict]) -> list[dict]:
    """Saring daftar mentah OpenRouter -> model chat valid + kategori.

    Capability diambil dari architecture.input_modalities (BUKAN asumsi
    nama) — model dengan modalitas aneh (audio-only, tanpa output teks)
    dibuang. active=false dibuang.
    """
    out: list[dict] = []
    for m in items:
        mid = (m.get("id") or "").strip()
        if not mid or m.get("active") is False:
            continue
        low = mid.lower()
        if any(tok in low for tok in OPENROUTER_DROP_TOKENS):
            continue
        arch = m.get("architecture") or {}
        inputs = [str(x).lower() for x in (arch.get("input_modalities") or [])]
        outputs = [str(x).lower() for x in (arch.get("output_modalities") or [])]
        # Harus bisa menghasilkan teks (jawaban chat) — embedding/dsb dibuang
        if outputs and "text" not in outputs:
            continue
        supports_text = (not inputs) or ("text" in inputs)
        supports_image = "image" in inputs
        if not supports_text and not supports_image:
            continue
        row = _finish(
            name=mid,
            label=m.get("name") or mid,
            supports_text=supports_text,
            supports_image=supports_image,
            supports_streaming=True,
        )
        if row:
            out.append(row)
    out.sort(key=lambda x: x["name"])
    return out


# ============================================================
# Registry filter per slug (dipakai router admin & sinkronisasi)
# ============================================================
_FILTERS = {
    "groq": filter_groq_models,
    "gemini": filter_gemini_models,
    "openrouter": filter_openrouter_models,
}


def filter_for_provider(slug: str, raw_items: Iterable[dict]) -> list[dict]:
    """Filter sesuai provider; slug tak dikenal -> daftar kosong
    (jangan pernah menebak capability provider asing)."""
    fn = _FILTERS.get((slug or "").lower())
    if not fn:
        return []
    return fn(raw_items)


def count_by_category(models: Iterable[dict]) -> dict[str, int]:
    """Hitung model per kategori (untuk ringkasan sinkronisasi/UI)."""
    counts: dict[str, int] = {CATEGORY_CHAT: 0, CATEGORY_IMAGE: 0, CATEGORY_BOTH: 0}
    for m in models:
        cat = m.get("category") or categorize(
            bool(m.get("supports_text")), bool(m.get("supports_image"))
        )
        if cat in counts:
            counts[cat] += 1
    return counts


def with_category(model: dict[str, Any]) -> dict[str, Any]:
    """Tambahkan field 'category' pada baris registry DB (non-mutating)."""
    if model.get("category"):
        return model
    cat = categorize(bool(model.get("supports_text")), bool(model.get("supports_image")))
    return {**model, "category": cat}
