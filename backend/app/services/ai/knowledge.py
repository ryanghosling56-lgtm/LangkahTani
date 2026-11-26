"""LangkahTani Backend - Knowledge-First Retrieval.

Prinsip KNOWLEDGE FIRST, AI SECOND:
sebelum memanggil model AI, cari informasi relevan di Knowledge Base
existing (tabel knowledge_articles — revisi migrasi 044, plant_tasks,
master_plants). Hasilnya dipakai sebagai context model AI.

Hanya artikel PUBLISHED yang dipakai. Tidak ada data hardcode.
"""
import re
import time
from typing import Any

from ..supabase import get_supabase
from .config import get_ai_settings

# Stopword Indonesia/umum agar keyword search lebih bermakna
_STOPWORDS = {
    "yang", "dan", "atau", "di", "ke", "dari", "untuk", "dengan", "pada",
    "adalah", "apa", "bagaimana", "kenapa", "mengapa", "kapan", "apakah",
    "saya", "aku", "kami", "kita", "itu", "ini", "ada", "tidak", "bisa",
    "harus", "cara", "the", "a", "an", "of", "to", "in", "is", "are",
    "tanaman", "tanamanku", "plant", "mohon", "tolong", "dong", "ya",
    "seperti", "juga", "akan", "sudah", "belum", "masih", "kok", "sih",
}

# Jumlah sumber maksimal dilampirkan ke context.
# 3 (bukan 4): hemat ITPM Groq free tier (7.000 tok/menit) — konteks
# knowledge adalah blok teks terbesar di prompt.
MAX_SOURCES = 3

# --- Cache in-process (menghemat RTT Supabase ~0,5-2s per chat) ---
# Korpus artikel & ringkasan panduan jarang berubah (dikelola admin),
# TTL pendek agar edit admin tetap terlihat maksimal 2 menit kemudian.
_KNOWLEDGE_TTL = 120  # detik
_article_cache: tuple[float, list[dict[str, Any]]] | None = None
_GUIDE_CACHE: dict[str, tuple[float, str]] = {}


def _get_published_articles() -> list[dict[str, Any]]:
    """Korpus artikel published (cache TTL 2 menit, in-process)."""
    global _article_cache
    now = time.monotonic()
    if _article_cache and (now - _article_cache[0]) < _KNOWLEDGE_TTL:
        return _article_cache[1]
    try:
        sb = get_supabase()

        def _q():
            return (
                sb.table("knowledge_articles")
                .select("id,title,summary,content,category,plant_id,image_url,tags,status")
                .eq("status", "published")
                .limit(500)
            )

        resp = _exec_with_retry(_q)
        rows = _filter_published(resp.data or [])
        _article_cache = (now, rows)
        return rows
    except Exception:
        # Gagal refresh -> pakai cache lama bila ada (stale-while-error)
        return _article_cache[1] if _article_cache else []


def _exec_with_retry(fn, attempts: int = 3, delay: float = 0.7):
    """Eksekusi query Supabase dengan retry — infra Supabase kadang
    melempar error Cloudflare 'Worker threw exception' (transient).
    Behavior normal tidak berubah; hanya lebih tahan gangguan sementara."""
    last_exc: Exception | None = None
    for i in range(attempts):
        try:
            return fn().execute()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if i < attempts - 1:
                time.sleep(delay * (i + 1))
    raise last_exc  # type: ignore[misc]


def _safe_exec(fn):
    """_exec_with_retry tapi gagal = None (keyword lain tetap jalan)."""
    try:
        return _exec_with_retry(fn)
    except Exception:
        return None


def _extract_keywords(question: str, limit: int = 8) -> list[str]:
    """Ambil kata kunci bermakna dari pertanyaan user."""
    words = re.findall(r"[a-zA-Z\u00C0-\u024F]{3,}", (question or "").lower())
    seen: list[str] = []
    for w in words:
        if w in _STOPWORDS or w in seen:
            continue
        seen.append(w)
        if len(seen) >= limit:
            break
    return seen


def _filter_published(rows: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Defense-in-depth: paksa hanya published (selain filter query)."""
    return [r for r in (rows or []) if r.get("status") == "published"]


def search_articles(keywords: list[str], plant_id: str | None = None) -> list[dict[str, Any]]:
    """
    Cari artikel published relevan berdasarkan keyword (full-text ILIKE)
    dan/atau relasi plant_id. Score sederhana: match keyword + plant match.

    OPTIMISASI LATENSI: korpus artikel published di-CACHE in-process (TTL 2
    menit — artikel dikelola admin, jarang berubah), lalu pencocokan keyword
    dilakukan di Python. Dulu tiap pesan chat menembak 4 query ILIKE paralel
    (masing-masing buka koneksi TLS baru ~0,5-2s) = biang kerok meta lambat.
    Sekarang: 0 query DB di jalur ini saat cache hangat.
    """
    corpus = _get_published_articles()
    if not corpus:
        return []

    def _match(kw: str, a: dict[str, Any]) -> bool:
        kw_l = kw.lower()
        return (
            kw_l in str(a.get("title") or "").lower()
            or kw_l in str(a.get("summary") or "").lower()
            or kw_l in str(a.get("content") or "").lower()
        )

    rows: list[dict[str, Any]] = []
    # 1) Pencocokan keyword di title/summary/content (published saja) — di
    #    memori, semantik sama dengan ILIKE %kw% (case-insensitive substring).
    for kw in keywords[:4]:
        rows.extend(a for a in corpus if _match(kw, a))

    # 2) Artikel yang terhubung ke plant_id tertentu
    if plant_id:
        rows.extend(a for a in corpus if a.get("plant_id") == plant_id)

    # Dedupe + scoring
    by_id: dict[str, dict[str, Any]] = {}
    for r in rows:
        if not r or not r.get("id"):
            continue
        aid = r["id"]
        if aid not in by_id:
            r = dict(r)
            r["_score"] = 0
            by_id[aid] = r
        entry = by_id[aid]
        hay = " ".join(
            str(entry.get(f) or "").lower() for f in ("title", "summary", "tags")
        )
        for kw in keywords:
            if kw in hay:
                entry["_score"] += 2 if kw in str(entry.get("title") or "").lower() else 1
        if plant_id and entry.get("plant_id") == plant_id:
            entry["_score"] += 3

    ranked = sorted(by_id.values(), key=lambda x: x["_score"], reverse=True)
    return ranked[:MAX_SOURCES]


def build_knowledge_context(question: str, plant_id: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    """
    Kembalikan (context_text, sources) untuk prompt AI.
    sources: ringkasan id/title/category/plant_id untuk ditampilkan di UI.
    """
    settings = get_ai_settings()
    # Toggle sumber knowledge dari Admin (Knowledge & Prompt) — artikel
    # dinonaktifkan -> context kosong (tanpa query). Non-breaking.
    from . import admin_settings
    if not admin_settings.knowledge_enabled("articles"):
        return "", []
    keywords = _extract_keywords(question)
    articles = search_articles(keywords, plant_id)
    if not articles:
        return "", []

    max_chars = settings.AI_KNOWLEDGE_SNIPPET_CHARS
    blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    for a in articles:
        content = str(a.get("content") or "")
        snippet = content[:max_chars] + ("…" if len(content) > max_chars else "")
        blocks.append(
            f"### {a.get('title')}\n"
            f"Kategori: {a.get('category') or '-'}\n"
            f"{a.get('summary') or ''}\n\n{snippet}"
        )
        sources.append(
            {
                "id": a["id"],
                "title": a.get("title"),
                "category": a.get("category"),
                "plant_id": a.get("plant_id"),
            }
        )

    context = (
        "INFORMASI DARI PENGETAHUAN LANGKAHTANI (prioritaskan jika relevan):\n"
        + "\n\n".join(blocks)
    )
    return context, sources


def get_plant_guide_summary(plant_id: str) -> str:
    """Ringkasan panduan (plant_tasks existing) untuk context tanaman.

    OPTIMISASI: hasil di-cache in-process per plant_id (TTL 2 menit).
    plant_tasks hanya berubah saat admin edit panduan — chat beruntun
    tidak perlu membayar 1 RTT (~0,5-2s) untuk data yang sama berulang.
    """
    if not plant_id:
        return ""
    # Toggle sumber knowledge dari Admin (Knowledge & Prompt)
    from . import admin_settings
    if not admin_settings.knowledge_enabled("plant_guide"):
        return ""
    now = time.monotonic()
    cached = _GUIDE_CACHE.get(plant_id)
    if cached and (now - cached[0]) < _KNOWLEDGE_TTL:
        return cached[1]
    try:
        sb = get_supabase()

        def _tasks_query():
            return (
                sb.table("plant_tasks")
                .select("phase_name,day_start,day_end,title,description")
                .eq("plant_id", plant_id)
                .order("day_start")
                .limit(12)
            )

        resp = _exec_with_retry(_tasks_query)
        tasks = resp.data or []
        if not tasks:
            return ""
        lines = [f"- Hari {t.get('day_start')}-{t.get('day_end')}: {t.get('title')}" for t in tasks]
        summary = "Fase panduan tanaman:\n" + "\n".join(lines)
        _GUIDE_CACHE[plant_id] = (now, summary)
        return summary
    except Exception:
        return ""
