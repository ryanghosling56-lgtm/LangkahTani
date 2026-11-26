"""
LangkahTani - Admin Router: Kelola Chat AI
==========================================
6 modul (additive, tidak mengubah endpoint existing):
  1. Overview        — statistik ringkas
  2. Percakapan      — monitoring (READ-ONLY) semua percakapan user
  3. Model & Provider— CRUD ai_providers / ai_models (registry router AI)
  4. Knowledge & Prompt — ai_admin_settings (prompt, sumber knowledge)
  5. Penggunaan & Limit — ai_usage_events + limit dinamis
  6. API Keys        — CRUD ai_credentials (Tahap 4/5, key TERENKRIPSI)

SEMUA endpoint memverifikasi role admin via get_admin_user (pola admin.py).
KEAMANAN API key: nilai key TIDAK PERNAH diekspos — response credential
hanya masking ("AIzaS…abcd"); plaintext dienkripsi (Fernet) di DB dan
hanya dekripsi di memori backend saat stream berjalan. Provider tetap
mendukung env key (.env) sebagai fallback bila credential kosong.
"""
import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi import Request
from pydantic import BaseModel, Field

from ..services.supabase import get_supabase
from ..config import get_settings
from ..services.ai import model_catalog, model_registry, admin_settings
from ..services.ai import credentials as ai_credentials
# [T25 §9] impor tak terpakai (_exec_with_retry) dihapus — dipakai di chat/admin_settings, bukan di sini.
from ..services.rate_limit import admin_ai_test_limiter
from .admin import get_admin_user, _is_uuid

router = APIRouter(prefix="/api/v1/admin/ai", tags=["admin-chat-ai"])


def _run(fn):
    """Jalankan query Supabase sync di thread pool."""
    import asyncio
    return asyncio.get_event_loop().run_in_executor(None, fn)


# ============================================================
# 1. OVERVIEW
# ============================================================
@router.get("/overview")
async def overview(admin: dict = Depends(get_admin_user)):
    since = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()

    def _q_all():
        sb = get_supabase()
        return {
            "convs": sb.table("ai_conversations").select("id,user_id,type,created_at", count="exact").execute(),
            "msgs_user": sb.table("ai_messages").select("id,created_at,message_type,role", count="exact").eq("role", "user").execute(),
            "events": sb.table("ai_usage_events").select("provider,status,request_type,created_at,input_tokens,output_tokens")
                .gte("created_at", since).order("created_at").limit(5000).execute(),
        }

    try:
        res = await _run(_q_all)
        convs = res["convs"].data or []
        total_convs = res["convs"].count or 0
        total_requests = res["msgs_user"].count or 0
        img_requests = sum(1 for m in (res["msgs_user"].data or []) if m.get("message_type") == "image")
        events = res["events"].data or []
    except Exception as e:
        # Tabel belum di-migrate -> overview tetap terbuka (nol, bukan 500)
        print(f"[AdminAI] overview fallback: {type(e).__name__}: {e}")
        convs, total_convs, total_requests, img_requests, events = [], 0, 0, 0, []

    users = len({c.get("user_id") for c in convs if c.get("user_id")})

    # Status & breakdown dari usage events (fallback: hitung dari convs type)
    ok = sum(1 for e in events if e.get("status") == "success")
    err = sum(1 for e in events if e.get("status") == "error")
    rl = sum(1 for e in events if e.get("status") == "rate_limited")
    in_tok = sum(e.get("input_tokens") or 0 for e in events)
    out_tok = sum(e.get("output_tokens") or 0 for e in events)

    by_provider: dict[str, dict] = {}
    for e in events:
        p = e.get("provider") or "unknown"
        d = by_provider.setdefault(p, {"provider": p, "requests": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0})
        d["requests"] += 1
        if e.get("status") == "error":
            d["errors"] += 1
        d["input_tokens"] += e.get("input_tokens") or 0
        d["output_tokens"] += e.get("output_tokens") or 0

    # Grafik 14 hari (requests + errors per hari)
    days: dict[str, dict] = {}
    base = datetime.now(timezone.utc).date()
    for i in range(13, -1, -1):
        d = (base - timedelta(days=i)).isoformat()
        days[d] = {"date": d, "requests": 0, "errors": 0, "image_analysis": 0}
    for e in events:
        d = str(e.get("created_at") or "")[:10]
        if d in days:
            days[d]["requests"] += 1
            if e.get("status") == "error":
                days[d]["errors"] += 1
            if e.get("request_type") == "image_analysis":
                days[d]["image_analysis"] += 1

    # Model efektif yang sedang dipakai router (DB -> fallback env)
    models_in_use = model_registry.list_active_models()

    # Status circuit breaker per provider (kuota habis = dilumpuhkan sementara)
    from ..services.ai import circuit_breaker as _cb
    breaker_status = _cb.get_status()
    # Lengkapi provider terdaftar yang breaker-nya closed (tidak ada entri)
    try:
        prov_rows = (
            await _run(lambda: get_supabase().table("ai_providers").select("slug").execute())
        ).data or []
        for p in prov_rows:
            breaker_status.setdefault(p["slug"], {
                "state": "closed", "reason": "", "failures": 0, "remaining_seconds": 0,
            })
    except Exception:
        pass  # tabel belum ada -> cukup status breaker in-process

    return {
        "totals": {
            "conversations": total_convs,
            "requests": total_requests,
            "image_analysis": img_requests,
            "users": users,
            "success": ok,
            "error": err,
            "rate_limited": rl,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
        },
        "by_provider": list(by_provider.values()),
        "daily": list(days.values()),
        "models_in_use": models_in_use,
        "breaker_status": breaker_status,
    }


# ============================================================
# 2. PERCAKAPAN (read-only monitoring)
# ============================================================
@router.get("/conversations")
async def list_all_conversations(
    type: str | None = None,
    search: str | None = None,
    limit: int = 30,
    offset: int = 0,
    admin: dict = Depends(get_admin_user),
):
    limit = max(1, min(limit, 100))
    # [T23 §10] offset & panjang pencarian dibatasi — cegah range/ILIKE raksasa
    offset = max(0, min(offset, 100_000))
    if search:
        search = search[: get_settings().RATE_MAX_SEARCH_CHARS]

    def _q():
        sb = get_supabase()
        q = sb.table("ai_conversations").select(
            "id,user_id,title,type,created_at,updated_at,"
            "ai_messages(count)"
        ).order("updated_at", desc=True).range(offset, offset + limit - 1)
        if type in ("chat", "image"):
            q = q.eq("type", type)
        if search:
            # [T25 §9] Pola gaya PostgREST ("*kata*"), BUKAN "%kata%":
            # postgrest-py 0.17.2 mengirim % mentah -> URL tidak valid ->
            # Cloudflare 1101 dan pencarian kata BIASA (mis. "panen") selalu
            # gagal 500. Karakter % dibuang agar input tak merusak pola
            # (bintang dari user dibiarkan — tetap wildcard PostgREST yang sah).
            q = q.ilike("title", "*%s*" % search.replace("%", ""))
        return q.execute()

    try:
        res = await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal memuat percakapan") from e

    items = []
    user_ids = {c.get("user_id") for c in (res.data or []) if c.get("user_id")}
    emails: dict[str, str] = {}
    if user_ids:
        def _users():
            return get_supabase().table("user_profiles").select("id,email,full_name").in_("id", list(user_ids)).execute()
        try:
            ures = await _run(_users)
            emails = {u["id"]: (u.get("email") or u.get("full_name") or "—") for u in (ures.data or [])}
        except Exception:
            pass

    for c in (res.data or []):
        mc = c.get("ai_messages") or []
        items.append({
            "id": c["id"],
            "user_id": c.get("user_id"),
            "user_email": emails.get(c.get("user_id"), "—"),
            "title": c.get("title") or "(tanpa judul)",
            "type": c.get("type") or "chat",
            "messages": mc[0]["count"] if mc else 0,
            "created_at": c.get("created_at"),
            "updated_at": c.get("updated_at"),
        })
    return {"data": items, "limit": limit, "offset": offset}


@router.get("/conversations/{conversation_id}")
async def conversation_detail(conversation_id: str, admin: dict = Depends(get_admin_user)):
    # [T25 §3] Bukan-UUID -> 422 (dulu cast uuid gagal -> 500).
    if not _is_uuid(conversation_id):
        raise HTTPException(422, "conversation_id tidak valid")

    def _q():
        sb = get_supabase()
        conv = sb.table("ai_conversations").select("*").eq("id", conversation_id).limit(1).execute()
        if not conv.data:
            return None
        msgs = sb.table("ai_messages").select("*").eq("conversation_id", conversation_id).order("created_at").execute()
        user = sb.table("user_profiles").select("id,email,full_name,role").eq("id", conv.data[0]["user_id"]).limit(1).execute()
        return conv.data[0], msgs.data or [], (user.data or [None])[0]

    try:
        res = await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal memuat detail percakapan") from e
    if not res:
        raise HTTPException(404, "Percakapan tidak ditemukan")
    conv, msgs, user = res
    # Pemantauan read-only: konten pesan TIDAK diekspos mentah selain utk admin
    return {
        "conversation": {
            "id": conv["id"], "title": conv.get("title"), "type": conv.get("type"),
            "created_at": conv.get("created_at"), "updated_at": conv.get("updated_at"),
        },
        "user": {"id": user.get("id"), "email": user.get("email"), "name": user.get("full_name")} if user else None,
        "messages": [
            {
                "role": m.get("role"), "content": m.get("content"),
                "message_type": m.get("message_type"), "provider": m.get("provider"),
                "image_url": m.get("image_url"), "created_at": m.get("created_at"),
            }
            for m in msgs if m.get("role") in ("user", "assistant")
        ],
    }


# ============================================================
# 3. MODEL & PROVIDER
# ============================================================
class ProviderIn(BaseModel):
    """Sesuai skema migrasi 039: api_key_env = NAMA env var (BUKAN nilai key)."""
    name: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9-]+$")
    api_key_env: str = Field(default="", max_length=80)
    priority: int = 100
    is_active: bool = True


class ModelIn(BaseModel):
    provider_id: str = Field(min_length=36, max_length=36)
    name: str = Field(min_length=1, max_length=120)
    label: str = Field(default="", max_length=80)
    supports_text: bool = True
    supports_image: bool = False
    supports_streaming: bool = True
    notes: str | None = Field(default=None, max_length=160)
    priority: int = 100
    is_active: bool = True


# Sinkron model bersifat SELEKTIF — bukan impor seluruh katalog.
# Masalah lama: provider seperti OpenRouter menyisipkan 359 model sekaligus
# sehingga registry penuh model yang tak dipakai, sulit dikelola, dan
# berisiko memakai model mahal tanpa sengaja. Admin kini memilih subset.
SYNC_MIN_MODELS = 5
SYNC_MAX_MODELS = 60


class SyncModelsIn(BaseModel):
    """Daftar nama model yang DIPILIH admin untuk diimpor/diperbarui."""
    # "model_names" bertabrakan dengan protected namespace "model_" Pydantic
    # (hanya warning) — matikan namespace agar log tetap bersih.
    model_config = {"protected_namespaces": ()}

    model_names: list[str] = Field(default_factory=list, max_length=SYNC_MAX_MODELS)


@router.get("/models")
async def get_models(admin: dict = Depends(get_admin_user)):
    """Daftar provider+model dari DB, digabung indikator ketersediaan key env."""
    try:
        def _q():
            sb = get_supabase()
            provs = sb.table("ai_providers").select("*").order("priority").execute()
            models = sb.table("ai_models").select("*").order("priority").execute()
            return provs.data or [], models.data or []
        provs, models = await _run(_q)
    except Exception:
        provs, models = [], []

    from ..services.ai.config import get_gemini_keys, get_groq_keys, get_openrouter_keys
    key_status = {
        "gemini": bool(get_gemini_keys()),
        "groq": bool(get_groq_keys()),
        "openrouter": bool(get_openrouter_keys()),
    }
    for p in provs:
        # env_key_available: True = key env terpasang, False = belum,
        # None = provider tak dikenal backend (slug custom) -> tak bisa dipakai
        p["env_key_available"] = key_status.get(p.get("slug"), None)
        # T29: +field 'category' (chat_teks / analisis_foto / keduanya)
        p["models"] = [
            model_catalog.with_category(m)
            for m in models if m["provider_id"] == p["id"]
        ]

    # Fallback env yang berjalan sekarang (saat registry belum diisi)
    from ..config import get_settings
    s = get_settings()
    env_fallback = []
    if key_status["gemini"]:
        env_fallback.append({"provider": "gemini", "name": s.GEMINI_MODEL, "supports_image": True, "is_active": True, "source": "env"})
    if key_status["groq"]:
        env_fallback.append({"provider": "groq", "name": s.GROQ_MODEL, "supports_image": False, "is_active": True, "source": "env"})
    if key_status["openrouter"]:
        env_fallback.append({"provider": "openrouter", "name": s.OPENROUTER_MODEL or "(via Admin)", "supports_image": False, "is_active": True, "source": "env"})

    # Credential aktif per provider (Tahap 4) — hanya JUMLAH, tanpa nilai key
    cred_rows, cred_ok = ai_credentials.list_masked()
    for p in provs:
        p["credentials_active"] = sum(
            1 for c in cred_rows
            if c.get("provider_id") == p["id"] and c.get("is_active")
        )

    return {
        "data": provs,
        "env_fallback": env_fallback,
        "credentials_migrasi_pending": not cred_ok,
    }


@router.post("/providers")
async def create_provider(payload: ProviderIn, admin: dict = Depends(get_admin_user)):
    def _q():
        sb = get_supabase()
        dup = sb.table("ai_providers").select("id").eq("slug", payload.slug).limit(1).execute()
        if dup.data:
            raise HTTPException(409, f"Provider slug '{payload.slug}' sudah terdaftar")
        return sb.table("ai_providers").insert(payload.model_dump()).execute()
    try:
        res = await _run(_q)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, "Gagal menambah provider (pastikan migrasi 039 dijalankan)") from e
    model_registry.invalidate_registry_cache()
    ai_credentials.invalidate_cache()  # cache providers di credentials ikut basi
    return {"data": (res.data or [None])[0]}


@router.patch("/providers/{provider_id}")
async def update_provider(provider_id: str, payload: ProviderIn, admin: dict = Depends(get_admin_user)):
    def _q():
        return get_supabase().table("ai_providers").update(payload.model_dump()).eq("id", provider_id).execute()
    try:
        res = await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal mengubah provider") from e
    if not res.data:
        raise HTTPException(404, "Provider tidak ditemukan")
    model_registry.invalidate_registry_cache()
    ai_credentials.invalidate_cache()  # slug/priority baru -> seleksi credential segar
    return {"data": res.data[0]}


@router.delete("/providers/{provider_id}")
async def delete_provider(provider_id: str, admin: dict = Depends(get_admin_user)):
    def _q():
        sb = get_supabase()
        sb.table("ai_models").delete().eq("provider_id", provider_id).execute()
        return sb.table("ai_providers").delete().eq("id", provider_id).execute()
    try:
        await _run(_q)
    except Exception as e:
        raise HTTPException(409, "Gagal menghapus (mungkin masih dipakai)") from e
    model_registry.invalidate_registry_cache()
    ai_credentials.invalidate_cache()  # provider hilang -> jangan tampil sbg ghost
    return {"success": True}


def _friendly_ai_error(e: Exception) -> str:
    """Ubah error teknis provider menjadi pesan yang bisa ditindaklanjuti admin.

    Terutama 503 "high demand": itu murni kondisi sisi penyedia (model
    overload) — BUKAN API key salah. Tanpa pesan ini admin mengira key-nya
    rusak padahal tinggal menunggu / memilih model lain.
    """
    low = str(e).lower()
    if (
        "503" in low
        or "high demand" in low
        or "overloaded" in low
        or "unavailable" in low
    ):
        return (
            "Model sedang kelebihan beban di sisi penyedia (503). Ini bukan "
            "masalah API key — coba lagi beberapa saat atau pilih model lain."
        )
    if (
        "429" in low
        or "quota" in low
        or "resource_exhausted" in low
        or "rate limit" in low
        or "too many requests" in low
    ):
        # Gemini Free Tier: kuota HARIAN dihitung PER MODEL (mis. 20 req/hari
        # untuk gemini-3.8-flash). Pesan generik membuat admin mengira key
        # rusak, padahal cukup memakai model lain di provider yang sama.
        import re as _re
        m = _re.search(r"retry in (?:([0-9]+)h)?(?:([0-9]+)m)?", low)
        if "per day" in low or "perday" in low or "daily" in low:
            parts = []
            if m and m.group(1):
                parts.append(f"{int(m.group(1))} jam")
            if m and m.group(2):
                parts.append(f"{int(m.group(2))} menit")
            reset = (" Kuota pulih dalam \u00b1" + " ".join(parts) + ".") if parts else ""
            return (
                "Kuota HARIAN gratis model ini habis (429) — bukan masalah API "
                "key. Model lain di provider yang sama masih punya kuota "
                f"sendiri.{reset} Pilih model lain atau tunggu reset."
            )
        return (
            "Kuota atau rate limit penyedia tercapai (429). Tunggu sebentar, "
            "ganti key, atau pilih model lain."
        )
    if "timed out" in low or "timeout" in low:
        return "Penyedia tidak merespons dalam batas waktu. Coba lagi."
    if (
        "api_key_invalid" in low
        or "invalid api key" in low
        or "unauthenticated" in low
        or "401" in low
        or "403" in low
    ):
        return "API key ditolak penyedia (401/403). Periksa atau rotasi key di bagian API Keys."
    return str(e)[:300]


@router.post("/providers/{provider_id}/test")
async def test_provider(
    provider_id: str,
    http_request: Request,
    admin: dict = Depends(get_admin_user),
):
    """Tes NYATA satu provider: kirim pesan uji singkat ke model efektifnya.

    Kredensial diambil terpadu (registry admin -> env), cara yang sama dengan
    gateway saat melayani user. TIDAK mengubah data — hanya catat hasil di
    response. Returns: ok, latensi, model, provider efektif, atau pesan error.

    [T23 §6] Rate limit KETAT per admin: endpoint ini MEMANGGIL provider AI
    sungguhan (biaya token) — tidak boleh ditekan-tekan burst/loop.
    """
    import time as _time

    admin_ai_test_limiter.check(
        http_request,
        key=f"admin_ai_test:{admin.get('user_id')}",
        message="Terlalu banyak tes provider. Tunggu sebentar",
        subject="user",
    )

    def _prov_row():
        return (
            get_supabase()
            .table("ai_providers")
            .select("id,slug,name")
            .eq("id", provider_id)
            .limit(1)
            .execute()
        )

    try:
        row = (await _run(_prov_row)).data or []
    except Exception:
        raise HTTPException(500, "Gagal membaca provider")
    if not row:
        raise HTTPException(404, "Provider tidak ditemukan")
    slug = (row[0].get("slug") or "").lower()
    if slug not in ("gemini", "groq", "openrouter"):
        raise HTTPException(400, "Provider tidak didukung adapter (hanya gemini/groq/openrouter)")

    # Resolusi kredensial + model — sama dengan gateway
    from ..services.ai import providers as ai_providers
    from ..services.ai.config import get_gemini_keys, get_groq_keys

    if slug == "gemini":
        keys = ai_credentials.resolve_provider_credentials("gemini")
        key_list = [k for _, k in keys] or get_gemini_keys()
        model = model_registry.get_gemini_model_effective()
    elif slug == "groq":
        keys = ai_credentials.resolve_provider_credentials("groq")
        key_list = [k for _, k in keys] or get_groq_keys()
        model = model_registry.get_groq_model_effective()
    else:
        keys = ai_credentials.resolve_provider_credentials("openrouter")
        from ..services.ai.config import get_openrouter_keys
        key_list = [k for _, k in keys] or get_openrouter_keys()
        model = model_registry.get_openrouter_model_effective()

    if not key_list:
        return {"ok": False, "error": "Tidak ada API key tersedia untuk provider ini", "model": model}
    if not model:
        return {"ok": False, "error": "Belum ada model aktif untuk provider ini — tambahkan model dulu", "model": None}

    msgs = [{"role": "user", "content": "Balas dengan satu kata: OK"}]
    t0 = _time.monotonic()

    async def _probe() -> str:
        text = ""
        if slug == "gemini":
            # Timeout per model khusus TES = 6 dtk: model yang hang/overload
            # cepat dilewati ke kandidat berikutnya (chat normal tetap 30 dtk).
            # Catatan: model yang kuota hariannya habis (429) kini dilewati ke
            # model Gemini berikutnya, jadi rantai fallback bisa beberapa model.
            stream = ai_providers.gemini_chat_stream(
                msgs, preferred_model=model, api_keys=key_list, call_timeout=6.0
            )
        elif slug == "groq":
            stream = ai_providers.groq_chat_stream(msgs, preferred_model=model, api_keys=key_list)
        else:
            stream = ai_providers.openrouter_chat_stream(msgs, preferred_model=model, api_keys=key_list)
        async for chunk in stream:
            text += chunk
            if len(text) > 5:
                break
        return text

    # Batas total tes: jangan sampai admin menunggu menit-menitan karena
    # retry internal/library provider. Cukup untuk beberapa kandidat model.
    try:
        text = await asyncio.wait_for(_probe(), timeout=25.0)
        ms = int((_time.monotonic() - t0) * 1000)
        if not text.strip():
            return {"ok": False, "error": "Provider merespons tetapi tanpa teks", "model": model, "latency_ms": ms}
        # Model yang BENAR-BENAR melayani (bisa fallback bila model pilihan
        # kena 429/503) — admin perlu tahu model mana yang sehat.
        used = (ai_providers.get_last_usage() or {}).get("model") or model
        return {
            "ok": True,
            "model": used,
            "requested_model": model,
            "latency_ms": ms,
            "sample": text.strip()[:60],
        }
    except asyncio.TimeoutError:
        ms = int((_time.monotonic() - t0) * 1000)
        return {
            "ok": False,
            "error": "Penyedia tidak merespons dalam 25 detik (timeout). Coba lagi atau pilih model lain.",
            "model": model,
            "latency_ms": ms,
        }
    except Exception as e:
        ms = int((_time.monotonic() - t0) * 1000)
        return {"ok": False, "error": _friendly_ai_error(e), "model": model, "latency_ms": ms}


async def _get_provider_row(provider_id: str) -> dict:
    """Baca baris provider (id,slug,name,api_key_env) — 404 bila tak ada."""
    def _q():
        return (
            get_supabase()
            .table("ai_providers")
            .select("id,slug,name,api_key_env")
            .eq("id", provider_id)
            .limit(1)
            .execute()
        )

    try:
        rows = (await _run(_q)).data or []
    except Exception:
        raise HTTPException(500, "Gagal membaca provider")
    if not rows:
        raise HTTPException(404, "Provider tidak ditemukan")
    return rows[0]


async def _fetch_provider_catalog(prov: dict) -> list[dict]:
    """Daftar model HIDUP provider -> filter + klasifikasi 3 kategori
    (chat_teks / analisis_foto / keduanya) oleh model_catalog.

    Kredensial: env var bernama api_key_env -> fallback daftar env provider
    (kembar dengan resolusi gateway). Respons/ringkasan TIDAK PERNAH
    memuat nilai key.
    """
    slug = prov.get("slug") or ""

    import os as _os
    api_key = (_os.environ.get(prov.get("api_key_env") or "") or "").strip()

    if slug == "gemini":
        if not api_key:
            from ..services.ai.config import get_gemini_keys
            keys = get_gemini_keys()
            api_key = keys[0] if keys else ""
        if not api_key:
            raise HTTPException(400, "API key Gemini belum terpasang di backend .env")

        def _list_gemini():
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            raw = []
            for m in genai.list_models():
                raw.append({
                    "name": m.name,
                    "display_name": getattr(m, "display_name", "") or "",
                    "supported_generation_methods": getattr(m, "supported_generation_methods", None) or [],
                })
            return raw

        try:
            raw_models = await _run(_list_gemini)
        except Exception as e:
            raise HTTPException(502, f"Gagal mengambil daftar model dari Gemini: {type(e).__name__}") from e
        # T29: hanya generateContent + buang tts/embedding/aqa (model_catalog)
        return model_catalog.filter_for_provider("gemini", raw_models)

    if slug == "groq":
        if not api_key:
            from ..services.ai.config import get_groq_keys
            keys = get_groq_keys()
            api_key = keys[0] if keys else ""
        if not api_key:
            raise HTTPException(400, "API key Groq belum terpasang di backend .env")

        import httpx

        def _list_groq():
            with httpx.Client(timeout=15.0) as client:
                r = client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                r.raise_for_status()
                return r.json().get("data", [])

        try:
            raw_models = await _run(_list_groq)
        except Exception as e:
            raise HTTPException(502, f"Gagal mengambil daftar model dari Groq: {type(e).__name__}") from e
        # T29: buang non-chat (whisper/guard/tts/...); vision dari petunjuk ID
        return model_catalog.filter_for_provider("groq", raw_models)

    if slug == "openrouter":
        # Credential: Registry Admin (§5) -> fallback env (setara gemini/groq).
        if not api_key:
            reg = ai_credentials.resolve_provider_credentials("openrouter")
            api_key = reg[0][1] if reg else ""
        if not api_key:
            from ..services.ai.config import get_openrouter_keys
            keys = get_openrouter_keys()
            api_key = keys[0] if keys else ""

        import httpx

        def _list_openrouter():
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            with httpx.Client(timeout=15.0) as client:
                r = client.get(
                    "https://openrouter.ai/api/v1/models", headers=headers
                )
                r.raise_for_status()
                return r.json().get("data", [])

        try:
            raw_models = await _run(_list_openrouter)
        except Exception as e:
            raise HTTPException(502, f"Gagal mengambil daftar model dari OpenRouter: {type(e).__name__}") from e
        # T29: capability per-model dari architecture.input_modalities
        return model_catalog.filter_for_provider("openrouter", raw_models)

    raise HTTPException(
        400,
        f"Pengambilan daftar otomatis belum didukung untuk provider '{slug}' — isi nama model manual",
    )


@router.get("/providers/{provider_id}/available-models")
async def available_models(provider_id: str, admin: dict = Depends(get_admin_user)):
    """Daftar model yang BENAR-BENAR didukung API key provider ini — sudah
    difilter & diklasifikasi 3 kategori (chat_teks/analisis_foto/keduanya)
    oleh model_catalog, supaya admin tak memilih model yang tak bisa
    dipakai Chat AI (whisper/tts/embedding/dsb)."""
    prov = await _get_provider_row(provider_id)
    models = await _fetch_provider_catalog(prov)
    return {"provider": prov.get("slug"), "models": models}


# Proteksi klik berulang sinkronisasi (per provider, in-process)
_SYNC_INFLIGHT: set[str] = set()


@router.post("/providers/{provider_id}/sync-models")
async def sync_provider_models(
    provider_id: str,
    http_request: Request,
    body: SyncModelsIn | None = None,
    admin: dict = Depends(get_admin_user),
):
    """Impor/PERBARUI model TERPILIH dari katalog hidup provider -> ai_models.

    Tombol 'Sinkron Model' di Admin Kelola Chat AI kini membuka dialog
    pemilihan model; HANYA nama yang dipilih yang disimpan. Ini mencegah
    perilaku lama yang mengimpor seluruh katalog (OpenRouter bisa 359 model).

    Aturan:
    - minimal SYNC_MIN_MODELS model per sinkronisasi (5, atau seluruh katalog
      bila provider memang menyediakan kurang dari 5)
    - maksimal SYNC_MAX_MODELS (60) untuk mencegah impor massal
    - hanya model yang ada di katalog hidup yang diterima (sisanya dilaporkan
      di `ignored`)
    - model baru -> is_active=false (admin aktifkan manual; hemat token)
    - model lama -> capability/label diperbarui; is_active & priority tetap
    - model hilang -> TIDAK dihapus, hanya dilaporkan (missing)

    Keamanan: admin-only, rate limit ketat [T23 §6], single-flight per
    provider, timeout 25s, respons hanya ringkasan angka tanpa nilai API key.
    """
    admin_ai_test_limiter.check(
        http_request,
        key=f"admin_ai_sync:{admin.get('user_id')}",
        message="Terlalu banyak permintaan sinkronisasi model. Tunggu sebentar",
        subject="user",
    )

    requested = [(n or "").strip() for n in (body.model_names if body else [])]
    requested = [n for n in requested if n]
    # Buang duplikat, pertahankan urutan pilihan admin.
    requested = list(dict.fromkeys(requested))
    if not requested:
        raise HTTPException(
            400,
            f"Pilih dulu model yang mau disinkronkan (minimal {SYNC_MIN_MODELS}). "
            "Sinkron tidak lagi mengambil seluruh katalog agar tidak menumpuk "
            "model yang tidak dipakai.",
        )

    if provider_id in _SYNC_INFLIGHT:
        raise HTTPException(409, "Sinkronisasi provider ini sedang berjalan")
    # Tandai INFLIGHT sebelum await pertama — event loop tunggal: antara
    # 'if' dan 'add' tak ada context switch, jadi klik berulang SERENTAK
    # dari klien manapun dijamin melihat bendera ini (single-flight).
    _SYNC_INFLIGHT.add(provider_id)
    try:
        prov = await _get_provider_row(provider_id)
        catalog = await asyncio.wait_for(_fetch_provider_catalog(prov), timeout=25.0)
    except asyncio.TimeoutError:
        raise HTTPException(504, "Provider terlalu lama merespons — coba lagi nanti")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"Gagal mengambil daftar model: {type(e).__name__}") from e
    finally:
        _SYNC_INFLIGHT.discard(provider_id)

    if not catalog:
        raise HTTPException(
            400, "Provider tidak mengembalikan model Chat/Scan yang bisa dipakai."
        )

    catalog_by_name = {m["name"]: m for m in catalog}
    unknown = [n for n in requested if n not in catalog_by_name]
    selected = [catalog_by_name[n] for n in requested if n in catalog_by_name]

    min_required = min(SYNC_MIN_MODELS, len(catalog_by_name))
    if len(selected) < min_required:
        raise HTTPException(
            400,
            f"Pilih minimal {min_required} model yang valid "
            f"(dipilih {len(selected)} dari katalog).",
        )
    if len(selected) > SYNC_MAX_MODELS:
        raise HTTPException(
            400, f"Maksimal {SYNC_MAX_MODELS} model per sinkronisasi."
        )

    def _apply():
        sb = get_supabase()
        existing = (
            sb.table("ai_models")
            .select("id,name,label,supports_text,supports_image,supports_streaming")
            .eq("provider_id", provider_id)
            .execute()
            .data
            or []
        )
        by_name = {m["name"]: m for m in existing}
        added = updated = unchanged = 0
        new_rows: list[dict] = []
        # HANYA model terpilih — bukan seluruh katalog.
        for m in selected:
            row = by_name.get(m["name"])
            caps = {
                "label": m["label"],
                "supports_text": m["supports_text"],
                "supports_image": m["supports_image"],
                "supports_streaming": m["supports_streaming"],
            }
            if row is None:
                new_rows.append(
                    {"provider_id": provider_id, "name": m["name"], **caps,
                     "is_active": False, "priority": 100}
                )
                added += 1
            elif any(row.get(k) != v for k, v in caps.items()):
                sb.table("ai_models").update(caps).eq("id", row["id"]).execute()
                updated += 1
            else:
                unchanged += 1
        # Batch insert (chunks) tetap dipakai walau maksimal 60 model.
        for i in range(0, len(new_rows), 100):
            sb.table("ai_models").insert(new_rows[i:i + 100]).execute()
        catalog_names = {m["name"] for m in catalog}
        missing = sorted(n for n in by_name if n not in catalog_names)
        return added, updated, unchanged, missing

    try:
        added, updated, unchanged, missing = await _run(_apply)
    except Exception as e:
        raise HTTPException(
            500, "Gagal menyinkronkan model ke database (pastikan migrasi 039 dijalankan)"
        ) from e

    model_registry.invalidate_registry_cache()
    return {
        "provider": prov.get("slug"),
        "selected": len(selected),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "ignored": unknown,
        "missing": missing,
        "total_catalog": len(catalog),
        "categories": model_catalog.count_by_category(selected),
    }


@router.post("/models")
async def create_model(payload: ModelIn, admin: dict = Depends(get_admin_user)):
    def _q():
        sb = get_supabase()
        dup = sb.table("ai_models").select("id").eq("provider_id", payload.provider_id).eq("name", payload.name).limit(1).execute()
        if dup.data:
            raise HTTPException(409, "Model dengan nama itu sudah ada di provider ini")
        return sb.table("ai_models").insert(payload.model_dump()).execute()
    try:
        res = await _run(_q)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, "Gagal menambah model") from e
    model_registry.invalidate_registry_cache()
    return {"data": (res.data or [None])[0]}


@router.patch("/models/{model_id}")
async def update_model(model_id: str, payload: ModelIn, admin: dict = Depends(get_admin_user)):
    def _q():
        return get_supabase().table("ai_models").update(payload.model_dump()).eq("id", model_id).execute()
    try:
        res = await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal mengubah model") from e
    if not res.data:
        raise HTTPException(404, "Model tidak ditemukan")
    model_registry.invalidate_registry_cache()
    return {"data": res.data[0]}


@router.post("/providers/{provider_id}/prune-models")
async def prune_inactive_models(provider_id: str, admin: dict = Depends(get_admin_user)):
    """Hapus SEMUA model NONAKTIF milik provider.

    Dipakai untuk membersihkan sisa impor massal lama (mis. OpenRouter yang
    dulu menyedot seluruh katalog). Model AKTIF tidak pernah disentuh —
    admin tetap mengontrol model mana yang dipakai Chat/Scan.
    """
    prov = await _get_provider_row(provider_id)

    def _q():
        sb = get_supabase()
        rows = (
            sb.table("ai_models")
            .select("id")
            .eq("provider_id", provider_id)
            .eq("is_active", False)
            .execute()
            .data
            or []
        )
        ids = [r["id"] for r in rows]
        for i in range(0, len(ids), 100):
            sb.table("ai_models").delete().in_("id", ids[i:i + 100]).execute()
        return len(ids)

    try:
        deleted = await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal membersihkan model nonaktif") from e
    model_registry.invalidate_registry_cache()
    return {"success": True, "provider": prov.get("slug"), "deleted": deleted}


@router.delete("/models/{model_id}")
async def delete_model(model_id: str, admin: dict = Depends(get_admin_user)):
    def _q():
        return get_supabase().table("ai_models").delete().eq("id", model_id).execute()
    try:
        await _run(_q)
    except Exception as e:
        raise HTTPException(409, "Gagal menghapus model") from e
    model_registry.invalidate_registry_cache()
    return {"success": True}


# ============================================================
# 4. KNOWLEDGE & PROMPT
# ============================================================
@router.get("/settings")
async def get_settings_endpoint(admin: dict = Depends(get_admin_user)):
    row = admin_settings._load()
    return {
        "system_prompt": admin_settings.get_system_prompt(),
        "image_analysis_prompt": admin_settings.get_image_analysis_prompt(),
        "knowledge_sources": {
            k: admin_settings.knowledge_enabled(k)
            for k in admin_settings.DEFAULT_KNOWLEDGE_SOURCES
        },
        "limits": admin_settings.get_limits(),
        "custom": bool(row),  # false = masih default kode (baris settings belum ada)
        "is_default_prompt": not bool((row or {}).get("system_prompt")),
    }


class SettingsIn(BaseModel):
    system_prompt: str | None = None
    chat_prompt: str | None = None
    image_analysis_prompt: str | None = None
    knowledge_sources: dict[str, bool] | None = None
    limits: dict | None = None


@router.put("/settings")
async def update_settings(payload: SettingsIn, admin: dict = Depends(get_admin_user)):
    def _q():
        sb = get_supabase()
        existing = sb.table("ai_admin_settings").select("id").eq("id", 1).limit(1).execute()
        update = {
            "system_prompt": payload.system_prompt,
            "image_analysis_prompt": payload.image_analysis_prompt,
        }
        if payload.knowledge_sources is not None:
            update["knowledge_sources"] = payload.knowledge_sources
        if payload.limits is not None:
            update["limits"] = payload.limits
        if existing.data:
            return sb.table("ai_admin_settings").update(update).eq("id", 1).execute()
        return sb.table("ai_admin_settings").insert({"id": 1, **update}).execute()
    try:
        await _run(_q)
    except Exception as e:
        raise HTTPException(500, "Gagal menyimpan settings (pastikan migrasi 039 dijalankan)") from e
    admin_settings.invalidate_settings_cache()
    model_registry.invalidate_registry_cache()
    return {"success": True}


# ============================================================
# 5. PENGGUNAAN & LIMIT
# ============================================================
@router.get("/usage")
async def usage(
    days: int = 14,
    admin: dict = Depends(get_admin_user),
):
    days = max(1, min(days, 90))
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    def _q():
        sb = get_supabase()
        cols = (
            "provider,model,request_type,status,input_tokens,output_tokens,"
            "created_at,user_id,duration_ms,error_code"
        )
        try:
            events = sb.table("ai_usage_events").select(
                cols
            ).gte("created_at", since).order("created_at", desc=True).limit(10000).execute()
            return events.data or []
        except Exception:
            # Migrasi 041 belum dijalankan (kolom duration_ms/error_code
            # tak dikenal) -> select tanpa kolom baru (backward compatible).
            events = sb.table("ai_usage_events").select(
                "provider,model,request_type,status,input_tokens,output_tokens,created_at,user_id"
            ).gte("created_at", since).order("created_at", desc=True).limit(10000).execute()
            return events.data or []

    try:
        events = await _run(_q)
    except Exception:
        events = []

    by_model: dict[str, dict] = {}
    by_user: dict[str, dict] = {}
    errors: list[dict] = []
    in_tok = out_tok = 0
    status_count = {"success": 0, "error": 0, "rate_limited": 0}
    for e in events:
        mk = f"{e.get('provider') or '?'} / {e.get('model') or '?'}"
        d = by_model.setdefault(mk, {"model": mk, "requests": 0, "errors": 0, "input_tokens": 0, "output_tokens": 0})
        d["requests"] += 1
        if e.get("status") == "error":
            d["errors"] += 1
        d["input_tokens"] += e.get("input_tokens") or 0
        d["output_tokens"] += e.get("output_tokens") or 0
        st = e.get("status")
        if st in status_count:
            status_count[st] += 1
        in_tok += e.get("input_tokens") or 0
        out_tok += e.get("output_tokens") or 0
        if e.get("user_id"):
            ud = by_user.setdefault(e["user_id"], {"user_id": e["user_id"], "requests": 0, "input_tokens": 0, "output_tokens": 0})
            ud["requests"] += 1
            ud["input_tokens"] += e.get("input_tokens") or 0
            ud["output_tokens"] += e.get("output_tokens") or 0
        if st in ("error", "rate_limited") and len(errors) < 25:
            errors.append({
                "provider": e.get("provider"), "model": e.get("model"),
                "status": st, "request_type": e.get("request_type"),
                "created_at": e.get("created_at"),
                # T13: field baru (None bila migrasi 041 belum jalan)
                "duration_ms": e.get("duration_ms"),
                "error_code": e.get("error_code"),
            })

    top_users = sorted(by_user.values(), key=lambda x: -x["requests"])[:10]
    user_ids = [u["user_id"] for u in top_users]
    if user_ids:
        def _emails():
            return get_supabase().table("user_profiles").select("id,email").in_("id", user_ids).execute()
        try:
            ures = await _run(_emails)
            emap = {u["id"]: u.get("email") for u in (ures.data or [])}
            for u in top_users:
                u["email"] = emap.get(u["user_id"], "—")
        except Exception:
            pass

    limits = admin_settings.get_limits()
    # Status circuit breaker per provider (Admin: Penggunaan & Limit)
    from ..services.ai import circuit_breaker as _cb
    breaker_status = _cb.get_status()
    return {
        "totals": {
            "requests": len(events),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            **status_count,
        },
        "limits": limits,
        "by_model": sorted(by_model.values(), key=lambda x: -x["requests"]),
        "top_users": top_users,
        "recent_errors": errors,
        "period_days": days,
        "breaker_status": breaker_status,
    }


# ============================================================
# 6. API KEYS / CREDENTIALS (Tahap 4 & 5 — registry terpusat)
# ============================================================
# Nilai key TIDAK PERNAH diekspos: semua response melewati mask_key()
# di services/ai/credentials.py; plaintext hanya hidup di memori backend
# (dienkripsi Fernet di DB, didekripsi saat stream berjalan).
class CredentialIn(BaseModel):
    provider_id: str = Field(min_length=36, max_length=36)
    name: str = Field(min_length=1, max_length=80)
    api_key: str = Field(min_length=8, max_length=400)
    project_id: str = Field(default="", max_length=120)
    priority: int = 100
    is_active: bool = True


class CredentialPatch(BaseModel):
    """api_key kosong/kirim berarti ROTASI key; None = tidak diubah.

    Credential source='environment' menolak rotasi api_key via Admin
    (nilai key milik .env) — guard ada di services/ai/credentials.py.
    """
    name: str | None = Field(default=None, min_length=1, max_length=80)
    api_key: str | None = Field(default=None, min_length=8, max_length=400)
    project_id: str | None = Field(default=None, max_length=120)
    priority: int | None = None
    is_active: bool | None = None


def _cred_http(e: Exception) -> HTTPException:
    if isinstance(e, ai_credentials.CredentialsUnavailable):
        return HTTPException(503, str(e))
    if isinstance(e, LookupError):
        return HTTPException(404, str(e))
    if isinstance(e, ValueError):
        # Termasuk guard credential environment (rotasi/hapus ditolak)
        return HTTPException(400, str(e))
    return HTTPException(500, "Gagal memproses credential")


@router.get("/credentials")
async def list_credentials(
    provider_id: str | None = None,
    admin: dict = Depends(get_admin_user),
):
    """Daftar credential MASKED (tak pernah nilai key) untuk Admin.

    Baris source='environment' tampil key_masked='env:GEMINI_API_KEY'
    (nama var, bukan nilai) + editable/deletable=false — key .env dikelola
    di .env, bukan di Admin.
    """
    rows, table_ok = await _run(lambda: ai_credentials.list_masked(provider_id))
    return {"data": rows, "migrasi_pending": not table_ok}


@router.post("/credentials/test-selection")
async def test_credential_selection(
    payload: dict,
    admin: dict = Depends(get_admin_user),
):
    """Debug-seleksi credential (TANPA mengubah data & TANPA memanggil AI).

    Body: {provider: 'gemini'|'groq'|'openrouter', rows: [...opsional mock...],
           providers: [...opsional mock...], cooldowns: [id...opsional]}
    Mock rows memungkinkan admin/tester mensimulasikan priority, source,
    status aktif, dan tanpa benar-benar menyentuh credential asli.
    Response hanya nama & urutan — TIDAK ADA plaintext key di sini.
    """
    slug = (payload or {}).get("provider") or ""
    if slug not in ("gemini", "groq", "openrouter"):
        raise HTTPException(422, "provider harus 'gemini', 'groq', atau 'openrouter'")
    rows = (payload or {}).get("rows")
    providers = (payload or {}).get("providers")
    cooling = (payload or {}).get("cooldowns") or []

    if rows is None:
        # Mode nyata: seleksi dari registry asli (hanya membaca).
        selected = ai_credentials.resolve_provider_credentials(slug)
        return {
            "data": [
                {
                    "credential_id": cid,
                    "name": next(
                        (
                            r.get("name")
                            for r in (ai_credentials._load() or {}).get(
                                "credentials", []
                            )
                            if r.get("id") == cid
                        ),
                        "(tak dikenal)",
                    ),
                }
                for cid, _key in selected
            ],
            "mode": "live-registry",
        }

    # Mode simulasi (mock in-memory) — tidak menyentuh DB.
    import app.services.ai.credentials as C

    orig = (C._load, C._cooling_ids)
    try:
        C._load = lambda: {"providers": providers or [], "credentials": rows}  # type: ignore[assignment]
        C._cooling_ids = lambda: set(cooling)  # type: ignore[assignment]
        selected = C.resolve_provider_credentials(slug)
    finally:
        C._load, C._cooling_ids = orig
    name_by_id = {r.get("id"): r.get("name") for r in rows}
    return {
        "data": [
            {"credential_id": cid, "name": name_by_id.get(cid, "?")}
            for cid, _key in selected
        ],
        "mode": "simulasi",
    }


@router.post("/credentials/bootstrap-env")
async def bootstrap_env_credentials(admin: dict = Depends(get_admin_user)):
    """Sinkronkan credential .env ke registry (idempotent, tanpa nilai key).

    Dipakai tombol 'Sinkron .env' — hasilnya sama dengan bootstrap startup.
    """
    summary = await _run(
        lambda: ai_credentials.bootstrap_environment_credentials(_sync=True)
    )
    return {"success": True, "summary": summary}


@router.post("/credentials")
async def create_credential(payload: CredentialIn, admin: dict = Depends(get_admin_user)):
    try:
        row = await _run(
            lambda: ai_credentials.create_credential(
                provider_id=payload.provider_id,
                name=payload.name,
                api_key=payload.api_key,
                project_id=payload.project_id,
                priority=payload.priority,
                is_active=payload.is_active,
            )
        )
    except (ai_credentials.CredentialsUnavailable, LookupError, ValueError) as e:
        raise _cred_http(e) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, "Gagal menyimpan credential (cek migrasi 040)") from e
    return {"data": row}


@router.patch("/credentials/{credential_id}")
async def update_credential(
    credential_id: str,
    payload: CredentialPatch,
    admin: dict = Depends(get_admin_user),
):
    try:
        row = await _run(
            lambda: ai_credentials.update_credential(
                credential_id, **payload.model_dump()
            )
        )
    except (ai_credentials.CredentialsUnavailable, LookupError, ValueError) as e:
        raise _cred_http(e) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, "Gagal mengubah credential") from e
    return {"data": row}


@router.delete("/credentials/{credential_id}")
async def delete_credential(credential_id: str, admin: dict = Depends(get_admin_user)):
    try:
        await _run(lambda: ai_credentials.delete_credential(credential_id))
    except (ai_credentials.CredentialsUnavailable, LookupError, ValueError) as e:
        raise _cred_http(e) from e
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, "Gagal menghapus credential") from e
    return {"success": True}
