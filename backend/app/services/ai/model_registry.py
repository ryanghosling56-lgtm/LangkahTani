"""LangkahTani Backend - Model Registry (Admin-managed).

Membaca konfigurasi model/provider dari tabel ai_providers + ai_models
(migrasi 039) dengan CACHE in-process TTL singkat.

PRINSIP NON-BREAKING (penting):
- Jika tabel kosong / belum di-migrate / error DB -> SEMUA fungsi
  fallback ke konfigurasi ENV existing (GEMINI_MODEL, GROQ_MODEL, dll).
- Chat AI user TIDAK PERNAH rusak karena modul ini — worst case:
  perilaku sama seperti sebelum admin mengelola model.
"""
import time
from typing import Any

from ...config import get_settings
from ..supabase import get_supabase
from .knowledge import _exec_with_retry

_CACHE_TTL = 30  # detik — perubahan admin muncul maksimal 30s kemudian
_cache: dict[str, Any] = {"data": None, "at": 0.0}


def _load_registry() -> dict | None:
    """Muat registry dari DB (dengan cache). None = fallback env."""
    now = time.monotonic()
    if _cache["data"] is not None and now - _cache["at"] < _CACHE_TTL:
        return _cache["data"]

    try:
        sb = get_supabase()
        sb2 = get_supabase()

        def _qp():
            return sb.table("ai_providers").select("*").order("priority").order("slug")

        def _qm():
            return sb2.table("ai_models").select("*").order("priority").order("name")

        provs = _exec_with_retry(_qp).data or []
        models = _exec_with_retry(_qm).data or []

        if not provs:
            data: dict | None = None  # registry kosong -> fallback env
        else:
            by_provider: dict[str, list[dict]] = {}
            for m in models:
                by_provider.setdefault(m["provider_id"], []).append(m)
            for p in provs:
                p["models"] = by_provider.get(p["id"], [])
            data = {"providers": provs, "models": models}

        _cache["data"] = data
        _cache["at"] = now
        return data
    except Exception as e:
        # Tabel belum ada / DB error -> fallback env (non-breaking)
        print(f"[AIRegistry] fallback ke env config: {type(e).__name__}: {e}")
        _cache["data"] = None
        _cache["at"] = now
        return None


def invalidate_registry_cache() -> None:
    """Paksa muat ulang (dipanggil admin mengubah provider/model)."""
    _cache["data"] = None
    _cache["at"] = 0.0


# ============================================================
# Konfigurasi efektif per provider (DB aktif -> fallback env)
# ============================================================
def get_gemini_model_effective() -> str:
    """Model Gemini utama: model aktif prioritas-tertinggi dari DB,
    fallback ke settings.GEMINI_MODEL."""
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if p.get("slug") == "gemini" and p.get("is_active"):
                for m in p.get("models", []):
                    if m.get("is_active") and m.get("supports_text"):
                        return m["name"]
    return get_settings().GEMINI_MODEL


def get_gemini_vision_model_effective() -> str:
    """Model Gemini vision utama: model aktif ber-capability image dari DB.

    Dipakai mesin vision bersama (Scan Kesehatan + Analisis Tanaman) supaya
    perubahan model di Admin > Chat AI > Models ikut berlaku — bukan hanya
    model teks/`GEMINI_MODEL` env. Tanpa registry -> fallback env.
    """
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if p.get("slug") == "gemini" and p.get("is_active"):
                for m in sorted(
                    p.get("models", []), key=lambda x: x.get("priority", 100)
                ):
                    if m.get("is_active") and m.get("supports_image"):
                        return m["name"]
    return get_settings().GEMINI_MODEL


def get_groq_model_effective() -> str:
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if p.get("slug") == "groq" and p.get("is_active"):
                for m in p.get("models", []):
                    if m.get("is_active") and m.get("supports_text"):
                        return m["name"]
    return get_settings().GROQ_MODEL


def get_openrouter_model_effective(require_image: bool = False) -> str | None:
    """Model OpenRouter efektif: model aktif (supports_text) prioritas
    tertinggi dari DB, fallback ke settings.OPENROUTER_MODEL (env — setara
    gemini/groq). Keduanya kosong = None -> adapter menolak dengan pesan
    ramah (provider aktif ≠ model otomatis aktif).

    T19 §3 (capability matching per-MODEL): require_image=True memilih model
    aktif yang capability image-nya YES (vision), bukan model teks prioritas
    biasa. Tanpa ini, request foto bisa ditolak padahal provider-nya PUNYA
    model vision (mis. admin mengubah prioritas ke flash-lite).
    """
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if p.get("slug") == "openrouter" and p.get("is_active"):
                models = sorted(
                    p.get("models", []), key=lambda x: x.get("priority", 100)
                )
                for m in models:
                    if not (m.get("is_active") and m.get("supports_text")):
                        continue
                    if require_image and not m.get("supports_image"):
                        continue
                    return m["name"]
    # Fallback env (setara GEMINI_MODEL/GROQ_MODEL) — kosong = None
    env_model = (get_settings().OPENROUTER_MODEL or "").strip()
    return env_model or None


def model_supports_image(provider_slug: str) -> bool:
    """True bila provider punya model AKTIF yang mendukung image/vision.

    T19 §3 — BUG LAMA: versi sebelumnya hanya melihat model aktif PERTAMA
    yang juga supports_text, sehingga model vision    yang supports_text=false
    TERCORET (mis. gemini-3.6-flash: text=false image=true) lalu turun ke
    model lain (flash-lite) dan melaporkan 'provider tidak bisa image'
    padahal provider itu justru provider vision utama. Sekarang: True bila
    SALAH SATU model aktif provider mendukung image — konsisten dengan
    adapter (yang tetap menolak gambar bila model terpilih tak vision).

    Tanpa registry -> False (aman, non-breaking).
    """
    data = _load_registry()
    if not data:
        return False
    for p in data["providers"]:
        if p.get("slug") == provider_slug and p.get("is_active"):
            for m in p.get("models", []):
                if m.get("is_active") and m.get("supports_image"):
                    return True
    return False


def provider_is_active(slug: str) -> bool:
    """Provider aktif menurut registry. Fallback: aktif jika API key env ada.

    OpenRouter (credential Admin, tanpa env): aktif HANYA bila ada baris
    registry-nya dengan is_active=true — tanpa baris -> False.
    """
    if slug == "openrouter":
        data = _load_registry()
        if data:
            for p in data["providers"]:
                if p.get("slug") == "openrouter":
                    return bool(p.get("is_active"))
        return False  # belum dimigrasi 043 / belum didaftarkan admin
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if p.get("slug") == slug:
                # aktif di DB DAN key env-nya terpasang (key tetap dari env)
                if not p.get("is_active"):
                    return False
    # Tidak ada registry / provider tak terdaftar -> ikut ketersediaan key
    settings = get_settings()
    if slug == "gemini":
        return bool(settings.GEMINI_API_KEY.strip())
    if slug == "groq":
        return bool(settings.GROQ_API_KEY.strip())
    return False


def list_active_models(provider_slug: str | None = None) -> list[dict]:
    """Daftar model aktif (untuk endpoint /info & admin)."""
    data = _load_registry()
    if not data:
        # Fallback env: bangun daftar minimal dari settings
        settings = get_settings()
        out = []
        if settings.GEMINI_API_KEY.strip() and (provider_slug in (None, "gemini")):
            out.append({
                "provider": "gemini",
                "name": settings.GEMINI_MODEL,
                "supports_text": True,
                "supports_image": True,
                "supports_streaming": True,
            })
        if settings.GROQ_API_KEY.strip() and (provider_slug in (None, "groq")):
            out.append({
                "provider": "groq",
                "name": settings.GROQ_MODEL,
                "supports_text": True,
                "supports_image": False,
                "supports_streaming": True,
            })
        return out

    out = []
    for p in data["providers"]:
        if not p.get("is_active"):
            continue
        if provider_slug and p["slug"] != provider_slug:
            continue
        for m in p.get("models", []):
            if m.get("is_active"):
                out.append({
                    "provider": p["slug"],
                    "name": m["name"],
                    "label": m.get("label") or m["name"],
                    "supports_text": m.get("supports_text"),
                    "supports_image": m.get("supports_image"),
                    "supports_streaming": m.get("supports_streaming"),
                    "priority": m.get("priority", 100),
                })
    out.sort(key=lambda x: x.get("priority", 100))
    return out


def provider_slugs_by_priority() -> list[str]:
    """Slug provider terurut priority (kecil = lebih dulu) — dipakai Smart
    Router memilih primary pengganti & mengurutkan kandidat fallback.
    Registry kosong -> konvensi legacy [gemini, groq]."""
    data = _load_registry()
    if not data:
        return ["gemini", "groq"]
    return [
        p["slug"]
        for p in sorted(
            data["providers"],
            key=lambda x: (x.get("priority", 100), x.get("slug") or ""),
        )
        if p.get("is_active")
    ]


def vision_provider_slug() -> str:
    """Provider vision aktif (untuk routing analisis foto)."""
    data = _load_registry()
    if data:
        for p in data["providers"]:
            if not p.get("is_active"):
                continue
            for m in p.get("models", []):
                if m.get("is_active") and m.get("supports_image"):
                    return p["slug"]
    return "gemini"  # fallback konvensi existing
