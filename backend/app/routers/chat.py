"""
LangkahTani Backend - Chat AI Router
======================================
Fitur CHAT AI (additive — endpoint Scan AI existing tidak disentuh):
  POST /api/v1/ai/chat                chat streaming (SSE) teks + gambar
  GET  /api/v1/ai/conversations       daftar riwayat (filter ?type=&search=)
  GET  /api/v1/ai/conversations/{id}  buka conversation lengkap
  DELETE /api/v1/ai/conversations/{id}
  GET  /api/v1/ai/info                mode & provider info untuk UI

Prinsip:
  - KNOWLEDGE FIRST: context dari artikel/panduan existing sebelum AI.
  - Context Engine: tanaman aktif user + progress/fase (data real DB).
  - Smart Router: image/complex -> Gemini, ringan -> Groq (fallback Gemini).
  - AI Gateway : routing + retry/fallback/breaker via services/ai/gateway
                 (endpoint ini TIDAK memanggil SDK provider secara langsung).
  - Streaming SSE; API key HANYA di backend.

KEAMANAN: token Supabase diverifikasi via GoTrue (pola harvest router);
ownership semua conversation dicek per user_id.
"""

import asyncio
import base64
import binascii
import json
import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config import get_settings
from ..schemas.chat import (
    ChatRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    DeleteResponse,
    ProviderInfoResponse,
)
from ..services.ai import conversations as conv_service
from ..services.ai import context as ctx_service
from ..services.ai import image_guard
from ..services.ai import knowledge as kb_service
from ..services.ai import admin_settings
from ..services.ai import scope as scope_policy
from ..services.ai import circuit_breaker as cb
from ..services.ai.gateway import AIResponse, VisionUnavailable, get_gateway
from ..services.rate_limit import SlidingWindowLimiter, chat_image_limiter
from ..services import observability as obs
import logging
from ..services.supabase import get_supabase
from ..services.auth_verify import verify_token_to_user_id

router = APIRouter(prefix="/api/v1/ai", tags=["chat-ai"])


def _log_usage(
    user_id: str | None,
    conversation_id: str | None,
    provider: str | None,
    model: str | None,
    request_type: str,
    status: str,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    duration_ms: int | None = None,
    error_code: str | None = None,
) -> None:
    """Catat event penggunaan ke ai_usage_events (Admin → Penggunaan & Limit).
    T13: duration_ms (response time) & error_code (klasifikasi) — kolom baru
    migrasi 041. Bila 041 belum dijalankan, otomatis insert TANPA kolom baru
    (backward compatible — log tetap tercatat, chat tidak pernah terganggu).
    Fire-and-forget: kegagalan logging TIDAK PERNAH memengaruhi chat user.
    Jangan simpan API key di sini (tidak pernah ada — hanya metadata request).
    """
    def _ins():
        try:
            payload = {
                "user_id": user_id,
                "conversation_id": conversation_id,
                "provider": provider,
                "model": model,
                "request_type": request_type,
                "status": status,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }
            if duration_ms is not None:
                payload["duration_ms"] = int(duration_ms)
            if error_code is not None:
                payload["error_code"] = str(error_code)[:64]
            try:
                get_supabase().table("ai_usage_events").insert(payload).execute()
            except Exception:
                # Kolom duration_ms/error_code belum ada (migrasi 041 belum
                # dijalankan) -> ulangi tanpa kolom baru agar log tetap masuk.
                legacy = {
                    k: v for k, v in payload.items()
                    if k not in ("duration_ms", "error_code")
                }
                get_supabase().table("ai_usage_events").insert(legacy).execute()
        except Exception as e:
            # Tabel belum di-migrate / DB error -> chat tetap jalan
            print(f"[ChatAI][usage] log gagal (abaikan): {type(e).__name__}")
    try:
        import asyncio as _aio
        _aio.get_running_loop().run_in_executor(None, _ins)
    except RuntimeError:
        _ins()


def _error_code(e: Exception | None) -> str:
    """T13 — klasifikasi error Chat AI -> kode ringkas ai_usage_events.error_code.

    Hanya kategori operasional (tanpa detail internal/credential):
    rate_limit | invalid_credential | timeout | vision_unavailable |
    empty_response | provider_unavailable | provider_error.
    """
    if e is None:
        return "provider_error"
    s = str(e).lower()
    if "429" in s or "quota" in s or "rate limit" in s or "resource_exhausted" in s:
        return "rate_limit"
    if isinstance(e, VisionUnavailable) or "vision" in s:
        return "vision_unavailable"
    if "401" in s or "403" in s or "api key" in s or "unauthenticated" in s or "belum dikonfigurasi" in s:
        return "invalid_credential"
    if "timeout" in s or "timed out" in s:
        return "timeout"
    if "empty response" in s or "respons kosong" in s:
        return "empty_response"
    if "tidak terdaftar" in s or "tidak tersedia" in s or "belum tersedia" in s:
        return "provider_unavailable"
    return "provider_error"


def _print_perf(p: dict[str, int]) -> None:
    """[AI PERF] (§2) — timing per-tahap request Chat AI.

    Hanya angka milidetik: TANPA API key, credential, token, atau isi pesan.
    Baris 1 = semua tahap pre-stream sampai token pertama (TTFT);
    baris 2 (stream_complete/total) dicetak di finally generator.
    """
    print(
        "[AI PERF] "
        f"request_received:0ms "
        f"auth:{p.get('auth', 0)}ms "
        f"knowledge:{p.get('knowledge', 0)}ms "
        f"plant_context:{p.get('plant', 0)}ms "
        f"weather:{p.get('weather', 0)}ms "
        f"daily:{p.get('daily', 0)}ms "
        f"conversation:{p.get('conversation', 0)}ms "
        f"context_total:{p.get('context_total', 0)}ms "
        f"smart_router:{p.get('smart_router', 0)}ms "
        f"prompt_building:{p.get('prompt_building', 0)}ms "
        f"history:{p.get('history', 0)}ms "
        f"provider_connection:{p.get('provider_connection', 0)}ms "
        f"first_token:{p.get('first_token', 0)}ms"
    )

bearer_scheme = HTTPBearer(auto_error=False)


def _log_upload_rejected(reason: str, detail: str = "") -> None:
    """[T24 §9] Upload/analisis gambar ditolak — WARNING + metrik.
    Hanya metadata alasan (bukan konten/base64 gambar)."""
    obs.log_event(
        logging.WARNING, "upload_rejected",
        endpoint="/api/v1/ai/chat", category="UPLOAD_ERROR",
        reason=reason, detail=detail or None, logger="upload",
    )
    obs.metrics.inc("storage.rejected")

# Rate limit AI (per user): 10/menit + 100/hari (configurable di config.py)
rpm_limiter = SlidingWindowLimiter(
    max_requests=get_settings().AI_CHAT_RPM_LIMIT, window_seconds=60
)


# ============================================================
# Autentikasi (pola harvest router — verifikasi GoTrue)
# ============================================================
# Verifikasi token dipusatkan di services/auth_verify.py: JWKS lokal
# (verifikasi kriptografis ~1ms tanpa panggilan jaringan per request,
# JWKS di-cache + refresh saat kid tak dikenal) + fallback GoTrue —
# implementasi IDENTIK dipakai harvest & admin, jadi perilaku 401
# konsisten di semua router dan harvest/admin ikut cepat.


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    # [AI PERF] (§2): timestamp terima request + durasi auth — METRIK SAJA,
    # tanpa API key/token di log.
    import time as _tmod
    _auth_t0 = _tmod.monotonic()
    try:
        request.state.t_recv = _auth_t0
        request.state.auth_ms = 0
    except Exception:
        pass
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    user_id = await verify_token_to_user_id(credentials.credentials)
    if user_id:
        # [T24 §3] ikat user_id ke context request -> semua log berikutnya
        # (AI gateway, DB, stream) otomatis terhubung ke user ini.
        obs.set_user_context(user_id)
        try:
            request.state.auth_ms = int((_tmod.monotonic() - _auth_t0) * 1000)
        except Exception:
            pass
        return user_id

    raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")


def _get_rpm_limiter() -> SlidingWindowLimiter:
    """Limiter RPM dengan limit DINAMIS dari admin (Penggunaan & Limit).
    Limiter di-recreate hanya saat nilai limit berubah — bucket lama hangus
    (perubahan limit jarang; user normal tidak terdampak)."""
    limit = admin_settings.get_limits()["rpm"]
    global _rpm_limiter, _rpm_limit_value
    if _rpm_limiter is None or _rpm_limit_value != limit:
        _rpm_limiter = SlidingWindowLimiter(max_requests=limit, window_seconds=60)
        _rpm_limit_value = limit
    return _rpm_limiter


_rpm_limiter: SlidingWindowLimiter | None = None
_rpm_limit_value: int | None = None


def _check_rate(user_id: str, request: Request, has_image: bool = False) -> None:
    """
    [T23 §4] Dua lapis: (1) RPM teks umum — limit DINAMIS dari admin;
    (2) RPM chat berisi FOTO — limit terpisah yang lebih ketat karena
    analisis gambar memakai model vision (jauh lebih mahal/berat).
    Urutan teks dulu supaya pesan 429 lama tidak berubah. Dipanggil SETELAH
    validasi body — request yang gagal validasi TIDAK menghabiskan kuota AI.
    """
    try:
        _get_rpm_limiter().check(request, key=f"ai:{user_id}")
        if has_image:
            chat_image_limiter.check(
                request,
                key=f"ai_img:{user_id}",
                message="Terlalu banyak analisis foto per menit",
                subject="user",
            )
    except HTTPException as e:
        # tambah Retry-After dari detail exception bila ada
        _log_usage(user_id, None, None, None, "chat", "rate_limited",
                   error_code="rate_limited")
        raise e


def _daily_check(user_id: str, has_image: bool = False) -> None:
    """Batas harian sederhana via tabel ai_messages (COUNT hari ini).
    Sliding window 24 jam — murah, tanpa infrastruktur baru.
    Limit DINAMIS dari admin (fallback env). has_image=True juga mengecek
    limit analisis foto harian (Penggunaan & Limit)."""
    from datetime import datetime, timedelta, timezone

    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    limits = admin_settings.get_limits()

    def _q():
        return (
            get_supabase()
            .table("ai_messages")
            .select("id", count="exact")
            .eq("user_id", user_id)
            .eq("role", "user")
            .gte("created_at", since)
        )

    def _q_img():
        return (
            get_supabase()
            .table("ai_messages")
            .select("id", count="exact")
            .eq("user_id", user_id)
            .eq("role", "user")
            .eq("message_type", "image")
            .gte("created_at", since)
        )

    try:
        from ..services.ai.knowledge import _exec_with_retry

        resp = _exec_with_retry(_q)
        if (resp.count or 0) >= limits["daily"]:
            raise HTTPException(
                status_code=429,
                detail="Kuota harian AI tercapai. Coba lagi besok ya 🙏",
            )
        if has_image:
            resp_img = _exec_with_retry(_q_img)
            if (resp_img.count or 0) >= limits["image_daily"]:
                raise HTTPException(
                    status_code=429,
                    detail="Kuota analisis foto harian tercapai. Coba lagi besok ya 🙏",
                )
    except HTTPException:
        raise
    except Exception:
        pass  # jangan blokir chat karena error counter


# ============================================================
# POST /ai/chat — streaming SSE
# ============================================================
@router.post("/chat")
async def chat(
    req: ChatRequest,
    request: Request,
    user_id: str = Depends(get_current_user),
):
    message = (req.message or "").strip()
    image_bytes: bytes | None = None
    mime = req.image_mime or "image/jpeg"

    # Decode gambar (jika ada)
    if req.image_base64:
        try:
            raw = base64.b64decode(req.image_base64, validate=True)
        except (binascii.Error, ValueError):
            _log_upload_rejected("invalid_base64")
            raise HTTPException(status_code=400, detail="Format gambar tidak valid")
        max_bytes = 8 * 1024 * 1024
        if len(raw) > max_bytes:
            _log_upload_rejected("file_too_large", f"bytes={len(raw)}")
            raise HTTPException(status_code=413, detail="Ukuran gambar terlalu besar (maks 8MB)")
        if len(raw) < 1024:
            _log_upload_rejected("file_too_small", f"bytes={len(raw)}")
            raise HTTPException(status_code=400, detail="Gambar tidak valid")
        # [T20 §2] Otoritas backend: file signature asli harus gambar yang
        # didukung DAN kompatibel dengan MIME klaim klien. File executable /
        # HTML / SVG yang menyamar sebagai "foto.jpg" berhenti di sini.
        sniffed = image_guard.sniff_image_mime(raw)
        if sniffed is None or not image_guard.mime_matches(req.image_mime, sniffed):
            _log_upload_rejected("signature_mismatch", f"claimed={req.image_mime} sniffed={sniffed}")
            raise HTTPException(status_code=400, detail="File gambar tidak valid.")
        mime = req.image_mime or sniffed
        image_bytes = raw

    if not message and not image_bytes:
        raise HTTPException(status_code=400, detail="Tulis pertanyaan atau lampirkan foto tanaman")

    # [T20 §8] image_path harus berada di folder storage MILIK user login
    # (User A tidak boleh menyimpan referensi foto User B).
    if req.image_path and image_guard.owned_rel_path(req.image_path, user_id) is None:
        _log_upload_rejected("foreign_image_path")
        raise HTTPException(status_code=400, detail="image_path tidak valid atau bukan milik Anda")

    _t0 = asyncio.get_event_loop().time()  # awal handler (auth SELESAI)
    # [AI PERF] (§2) timer per-tahap — dict ditulis lintas thread (to_thread)
    # dan dibaca saat token pertama; hanya angka ms, tanpa data sensitif.
    _t_recv = getattr(request.state, "t_recv", None) or _t0
    _perf: dict[str, int] = {"auth": int(getattr(request.state, "auth_ms", 0) or 0)}
    _check_rate(user_id, request, has_image=image_bytes is not None)
    # Batas harian (COUNT query ~300ms) PARALEL dengan pengumpulan context —
    # hasil tetap dicek SEBELUM stream dimulai (429 tidak berubah behavior).
    def _daily_timed() -> None:
        _a = time.monotonic()
        try:
            _daily_check(user_id, image_bytes is not None)
        finally:
            _perf["daily"] = int((time.monotonic() - _a) * 1000)
    daily_task = asyncio.create_task(asyncio.to_thread(_daily_timed))

    # ---------------- Context Engine (hemat token) ----------------
    # PARALEL: plant context ∥ knowledge ∥ weather ∥ daily-check — query
    # READ independen di thread pool serentak (aman: masing-masing pakai
    # _exec_with_retry; gagal transien socket = context kosong, bukan data
    # hilang). Hanya guide summary yang serial (butuh crop_id hasil plant).
    needs_weather = ctx_service.needs_weather(message)

    def _plant_ctx():
        # Plant context + guide summary di SATU thread (guide butuh
        # master_plant_id hasil crops) — total 2 RTT dalam jalur ini,
        # berjalan serentak dengan kb/conv/daily (hemat 1 RTT serial).
        _a = time.monotonic()
        try:
            plant_text, active_id, mp_id = ctx_service.get_user_plant_context(
                user_id, message, req.plant_id
            )
            guide_text = kb_service.get_plant_guide_summary(mp_id) if mp_id else ""
            return plant_text, active_id, guide_text
        finally:
            _perf["plant"] = int((time.monotonic() - _a) * 1000)

    def _kb_ctx():
        _a = time.monotonic()
        try:
            return kb_service.build_knowledge_context(message, plant_id=None)
        finally:
            _perf["knowledge"] = int((time.monotonic() - _a) * 1000)

    # Context (read) ∥ conversation (create) ∥ daily-check ∥ prompt admin —
    # SEMUANYA dibungkus create_task sejak awal: coroutine (termasuk hasil
    # asyncio.to_thread) TIDAK jalan sampai di-await/scheduled — tanpa
    # create_task, kb & daily jadi SERIAL setelah plant (terbukti di profil
    # [AI PERF]: kb_entry = 2105ms padahal plant selesai di 174ms).
    _t_start = asyncio.get_event_loop().time()
    plant_task = asyncio.create_task(asyncio.to_thread(_plant_ctx))
    kb_task = asyncio.create_task(asyncio.to_thread(_kb_ctx))
    conv_task = asyncio.create_task(
        conv_service.get_or_create_conversation(
            user_id, req.conversation_id, message or "Analisis Foto Tanaman",
            has_image=image_bytes is not None,
        )
    )
    if needs_weather:
        weather_task = asyncio.create_task(ctx_service.get_weather_context(user_id))
    # Prefetch prompt admin PARALEL dengan context — pada cache miss (TTL
    # 30s) get_system_prompt melakukan query DB sync; kalau dipanggil di
    # loop setelah context, ia menambah ~200-400ms serial sebelum stream.
    sys_prompt_task = asyncio.create_task(
        asyncio.to_thread(admin_settings.get_system_prompt)
    )
    img_prompt_task = (
        asyncio.create_task(asyncio.to_thread(admin_settings.get_image_analysis_prompt))
        if image_bytes
        else None
    )

    plant_ctx, active_crop_id, guide = await plant_task
    _t_plant = asyncio.get_event_loop().time()
    kb_context, sources = await kb_task
    _t_kb = asyncio.get_event_loop().time()
    weather_ctx = await weather_task if needs_weather else ""
    _t_weather = asyncio.get_event_loop().time()
    await daily_task  # cek 429 harian (sudah selesai paralel tadi)
    _t_daily = asyncio.get_event_loop().time()
    conv = await conv_task
    _t_conv = asyncio.get_event_loop().time()
    # [AI PERF] durasi tahap (coroutine diukur wall-clock dari start bersama)
    _perf["weather"] = (
        int((_t_weather - _t_start) * 1000) if needs_weather else 0
    )
    _perf["conversation"] = int((_t_conv - _t_start) * 1000)
    _perf["context_total"] = int((_t_conv - _t_start) * 1000)
    print(
        f"[ChatAI][timing] pre={(_t_start-_t0)*1000:.0f}ms "
        f"plant={(_t_plant-_t_start)*1000:.0f}ms "
        f"kb={(_t_kb-_t_start)*1000:.0f}ms daily={(_t_daily-_t_start)*1000:.0f}ms "
        f"conv={(_t_conv-_t_start)*1000:.0f}ms (semua sejak awal)"
    )

    # ---------------- Smart Router ----------------
    # Kompleksitas dinilai dari konteks PERSONAL user (tanaman+panduan) —
    # BUKAN blok knowledge yang hampir selalu terisi (~2.800 chars).
    # Jika knowledge ikut dihitung, semua pertanyaan jadi 'kompleks' dan
    # selalu dialihkan ke Gemini (lambat + boros kuota).
    context_chars = len(plant_ctx) + len(guide)
    # Rencana lengkap diserahkan ke AI Gateway: Smart Router + gate vision
    # (admin registry) + alih circuit breaker + rantai fallback sehat.
    # Keputusan & format alasan IDENTIK dengan rantai langsung lama.
    gw = get_gateway()
    _t_plan0 = time.monotonic()
    try:
        # plan() di THREAD POOL: ia membaca registry/credential/breaker dan
        # pada cache miss (TTL 30s) melakukan query DB sync — dulu berjalan
        # LANGSUNG di event loop (terukur smart_router 368-696ms blokir loop).
        plan = await asyncio.to_thread(
            gw.plan,
            has_image=image_bytes is not None,
            mode=req.mode,
            question=message,
            context_chars=context_chars,
            needs_plant=bool(plant_ctx),
            needs_weather=bool(weather_ctx),
        )
    except VisionUnavailable:
        # Foto tapi tak ada provider vision aktif (Model & Provider di Admin)
        _log_usage(user_id, None, None, None, "image_analysis", "rate_limited",
                   error_code="vision_unavailable")
        raise HTTPException(
            status_code=503,
            detail="Analisis foto sementara tidak tersedia. Coba lagi nanti ya 🙏",
        )
    _perf["smart_router"] = int((time.monotonic() - _t_plan0) * 1000)
    provider, reason = plan.provider, plan.reason

    # ---------------- Buat/pakai conversation ----------------
    # (dipindah ke atas: PARALEL dengan context gathering)

    # ---------------- Bangun prompt akhir ----------------
    _t_prompt0 = time.monotonic()
    # [T26] Rakit prompt final lewat scope.build_final_system_prompt:
    #   prompt admin (DB/default) + instruksi foto + blok KONTEKS +
    #   BLOK RUANG LINGKUP non-negosiable SELALU di akhir.
    # Posisi terakhir penting: prompt admin yang dikustomisasi tidak
    # dapat melepas batasan topik (admin atur gaya, bukan kebijakan).
    # Instruksi format foto tetap HANYA saat ada gambar — chat teks
    # biasa tidak boleh terpengaruh format diagnosis.
    context_block = "\n\n".join(
        x for x in [
            plant_ctx or None,
            weather_ctx or None,
            kb_context or None,
            guide or None,
        ] if x
    )
    system_prompt = scope_policy.build_final_system_prompt(
        admin_prompt=await sys_prompt_task,
        image_prompt=(await img_prompt_task) if img_prompt_task is not None else "",
        context_block=context_block,
        has_kb_context=bool(kb_context or guide),
    )

    # ---------------- Generator SSE ----------------
    # Persistence (simpan pesan user + fetch history) berjalan DI DALAM
    # generator secara PARALEL — headers + event meta terkirim lebih dulu,
    # user melihat indikator typing sebelum token pertama.
    async def event_stream():
        _tg = asyncio.get_event_loop().time()
        # prompt_building (§2): assembly system prompt + transit sampai
        # generator benar-benar mulai berjalan.
        _perf["prompt_building"] = int((time.monotonic() - _t_prompt0) * 1000)
        print(f"[ChatAI][timing] generator-start={(_tg-_t0)*1000:.0f}ms setelah _t0")
        # [T24 §18] Siklus stream: started -> completed | cancelled | error
        # (satu baris start + satu baris akhir — TIDAK per token/chunk).
        obs.log_event(
            logging.INFO, "stream_start",
            provider=provider, mode=req.mode,
            request_type="image_analysis" if image_bytes else "text",
            logger="stream",
        )
        stream_failed = False
        # Fetch riwayat DIMULAI SEKARANG — paralel dengan transit meta ke
        # klien (dulu SERIAL setelah yield = +1 RTT ~0,5-1s sebelum token
        # pertama). Aman: pesan user disimpan SETELAH task ini berjalan,
        # strip pesan user terakhir di bawah tetap ada sebagai pengaman.
        _t_hist0 = time.monotonic()
        history_task = (
            asyncio.create_task(
                asyncio.to_thread(conv_service.build_ai_history, conv["id"], user_id)
            )
            # Conversation BARU (pesan pertama) = riwayat kosong DEFINISI —
            # skip query (170ms-1.5s) yang selama ini menunda token pertama.
            if conv.get("id") and req.conversation_id is not None
            else None
        )
        meta = {
            "type": "meta",
            "conversation_id": conv["id"],
            "provider": provider,
            "reason": reason,
            "mode": req.mode,
            "sources": sources,
            "marked_ai_generated": not bool(kb_context),
        }
        yield f"data: {json.dumps(meta, ensure_ascii=False)}\n\n"

        # Simpan pesan user -> BACKGROUND (tidak menahan token pertama);
        # ambil riwayat SEKALI di sini. Race aman: pesan user yang baru
        # masuk tidak dibutuhkan di history (pertanyaan terakhir selalu
        # ditambahkan manual di bawah).
        # PENTING (pelajaran lama): save_message adalah coroutine — cukup
        # di-spawn via spawn_bg, JANGAN dibungkus fungsi sync to_thread.
        conv_service.spawn_bg(
            conv_service.save_message(
                conv["id"],
                user_id,
                "user",
                message or "Mohon analisis foto tanaman saya.",
                message_type="image" if image_bytes else "text",
                image_url=req.image_path,
            )
        )
        history = await history_task if history_task else []
        if history_task:
            _perf["history"] = int((time.monotonic() - _t_hist0) * 1000)
        # buang pesan user terakhir (baru saja disimpan) dari history agar tidak dobel
        if history and history[-1]["role"] == "user":
            history = history[:-1]

        messages = [
            {"role": "system", "content": system_prompt},
            *history,
            {"role": "user", "content": message or "Mohon analisis foto tanaman saya."},
        ]

        full_text_parts: list[str] = []
        used_provider = provider
        saved_full = False  # guard: jawaban final sudah tersimpan (hindari dobel di finally)

        # Eksekusi provider — retry primary, fallback antar provider, trip
        # breaker kuota, dan degraded dispatch — sepenuhnya dipegang AI
        # Gateway (services/ai/gateway). Endpoint ini hanya meneruskan tiap
        # delta sebagai SSE dan membaca used_provider/tripped dari gateway.
        stream = gw.stream(plan, messages, image_bytes=image_bytes, mime_type=mime)
        # T13: response time stream provider (awal eksekusi -> selesai/error)
        t_stream0 = asyncio.get_event_loop().time()

        def _elapsed_ms() -> int:
            return int((asyncio.get_event_loop().time() - t_stream0) * 1000)

        try:
            async for chunk in stream:
                used_provider = stream.used_provider or used_provider
                full_text_parts.append(chunk)
                if "first_token" not in _perf and isinstance(chunk, str) and chunk.strip():
                    # Token pertama nyata dari provider -> cetak blok [AI PERF]
                    # (§2-3): provider_connection = stream->chunk pertama;
                    # first_token/TTFT = sejak request diterima.
                    _t_first = time.monotonic()
                    _perf["provider_connection"] = int((_t_first - t_stream0) * 1000)
                    _perf["first_token"] = int((_t_first - _t_recv) * 1000)
                    _print_perf(_perf)
                yield f"data: {json.dumps({'type': 'delta', 'text': chunk}, ensure_ascii=False)}\n\n"
            used_provider = stream.used_provider or used_provider

            if not any(p.strip() for p in full_text_parts):
                raise RuntimeError("empty response")

            full_text = "".join(full_text_parts)
            # Statistik token panggilan ini (None bila provider tak laporkan)
            usage = stream.last_usage()
            await conv_service.save_message(
                conv["id"], user_id, "assistant", full_text,
                # Analisis foto tersimpan sebagai 'image_analysis' agar header
                # "Hasil Analisis Tanaman" muncul juga saat riwayat dibuka.
                message_type="image_analysis" if image_bytes else "text",
                provider=used_provider,
                metadata={
                    "reason": reason,
                    "sources": sources,
                    "input_tokens": usage.get("input"),
                    "output_tokens": usage.get("output"),
                },
            )
            saved_full = True
            # Sukses -> breaker provider yang memproduksi jawaban ditutup
            # (probe half-open berhasil = provider pulih).
            cb.record_success(used_provider)
            _log_usage(
                user_id, conv["id"], used_provider,
                gw.model_for(used_provider),
                "image_analysis" if image_bytes else "chat", "success",
                input_tokens=usage.get("input"), output_tokens=usage.get("output"),
                duration_ms=_elapsed_ms(),
            )
            # [T24 §6/§7] Satu event AI per request: provider aktif, model,
            # mode/tipe, durasi, token, status, dan apakah terjadi fallback
            # (provider akhir != provider rencana) beserta alasannya.
            _fallback = used_provider != plan.provider
            obs.record_ai(
                status="success",
                provider=used_provider, model=gw.model_for(used_provider),
                duration_ms=_elapsed_ms(),
                request_type="image_analysis" if image_bytes else "text",
                mode=req.mode, primary_provider=plan.provider,
                fallback=_fallback,
                fallback_reason=(
                    f"primary={plan.provider} gagal/dilumpuhkan -> {used_provider}"
                    if _fallback else None
                ),
                input_tokens=usage.get("input"), output_tokens=usage.get("output"),
            )
            # T11: response ternormalisasi -> event `done` (field aman UI:
            # model/finish_reason/usage; TANPA API key/credential/secret).
            resp = AIResponse(
                content=full_text,
                provider=used_provider,
                model=gw.model_for(used_provider),
                request_type="image_analysis" if image_bytes else "chat",
                finish_reason=usage.get("finish_reason"),
                usage={
                    "input_tokens": usage.get("input"),
                    "output_tokens": usage.get("output"),
                },
                metadata={"reason": reason},
            )
            done = resp.done_event(conv["id"])
            yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"

        except Exception as e:
            stream_failed = True
            # Gateway sudah menormalisasi error + mencatat trip breaker;
            # label provider = yang terakhir benar-benar dicoba gateway.
            used_provider = stream.used_provider or used_provider
            print(f"[ChatAI] stream error: {e} (tripped: {sorted(stream.tripped) or '-'})")
            _err_code = _error_code(e)
            _log_usage(
                user_id, conv.get("id"), used_provider,
                gw.model_for(used_provider),
                "image_analysis" if image_bytes else "chat", "error",
                duration_ms=_elapsed_ms(),
                error_code=_err_code,
            )
            # [T24 §6] Event AI gagal + kategori (AI_TIMEOUT / AI_RATE_LIMIT /
            # AI_PROVIDER_ERROR) — tanpa pesan error mentah provider.
            obs.record_ai(
                status="error",
                provider=used_provider, model=gw.model_for(used_provider),
                duration_ms=_elapsed_ms(),
                request_type="image_analysis" if image_bytes else "text",
                mode=req.mode, primary_provider=plan.provider,
                fallback=(used_provider != plan.provider),
                error_code=_err_code,
            )
            err = {
                "type": "error",
                "message": "AI sedang mengalami keterbatasan sementara. Silakan coba beberapa saat lagi.",
            }
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"
        finally:
            # Label provider parsial = dispatch terakhir gateway (identik
            # stream_from lama yang men-set used_provider saat dispatch).
            used_provider = stream.used_provider or used_provider
            # [AI PERF] (§2-3): baris penutup — durasi stream provider +
            # total request. Bila gagal SEBELUM token pertama, blok pre-stream
            # dicetak di sini (first_token:-1 = tidak pernah dapat token).
            _t_end = time.monotonic()
            if "first_token" not in _perf:
                _perf["first_token"] = -1
                _print_perf(_perf)
            print(
                f"[AI PERF] stream_complete:{int((_t_end - t_stream0) * 1000)}ms "
                f"total_request_time:{int((_t_end - _t_recv) * 1000)}ms "
                f"provider:{stream.used_provider or '-'} mode:{req.mode}"
            )
            # Jawaban PARSIAL saat user menekan Stop / menutup koneksi tetap
            # disimpan ke riwayat — percakapan bisa dilanjutkan dengan konteks
            # parsial utuh. Lewati bila jawaban FINAL sudah tersimpan (guard
            # dobel). Disimpan via task BARU yang independen (asyncio melarang
            # await baru di scope yang sedang dibatalkan).
            partial = "".join(full_text_parts)
            if partial.strip() and not saved_full:
                conv_service.spawn_bg(
                    conv_service.save_message(
                        conv["id"], user_id, "assistant", partial,
                        message_type="image_analysis" if image_bytes else "text",
                        provider=used_provider,
                        metadata={
                            "reason": reason,
                            "sources": sources,
                            "partial": True,
                            "marked_ai_generated": not bool(kb_context),
                        },
                    )
                )

            # [T24 §18] Siklus stream — SATU baris penutup: selesai / dibatalkan
            # (user Stop / koneksi putus) / gagal. Tanpa log per token.
            if stream_failed:
                _stream_status, _stream_level = "error", logging.WARNING
            elif saved_full:
                _stream_status, _stream_level = "completed", logging.INFO
            else:
                _stream_status, _stream_level = "cancelled", logging.WARNING
            obs.log_event(
                _stream_level, "stream_end",
                status=_stream_status, provider=used_provider, mode=req.mode,
                duration_ms=int((_t_end - t_stream0) * 1000),
                total_ms=int((_t_end - _t_recv) * 1000),
                first_token_ms=_perf.get("first_token"),
                partial=bool(partial.strip()) or None,
                tripped=sorted(stream.tripped) or None,
                logger="stream",
            )
            obs.metrics.inc(f"ai.stream.{_stream_status}")

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ============================================================
# Riwayat percakapan
# ============================================================
@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    type: str | None = None,
    search: str | None = None,
    limit: int = 50,
    user_id: str = Depends(get_current_user),
):
    limit = max(1, min(limit, 100))
    # [T23 §10] Batas panjang pencarian — cegah query ILIKE raksasa.
    if search:
        search = search[: get_settings().RATE_MAX_SEARCH_CHARS]
    # Query sync di thread pool — jangan blokir event loop (SSE chat lain)
    items = await asyncio.to_thread(conv_service.list_conversations, user_id, type, search, limit)
    return {"data": items, "total": len(items)}


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    # §5 pagination: default = 200 pesan terakhir (bukan seluruh histori);
    # before = created_at kursor halaman sebelumnya (infinite loading ke atas).
    limit: int = 200,
    before: str | None = None,
    user_id: str = Depends(get_current_user),
):
    limit = max(1, min(limit, 500))
    if before:
        try:
            datetime.fromisoformat(before.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=400, detail="Kursor before tidak valid")
    conv = await asyncio.to_thread(
        conv_service.get_conversation_with_messages, user_id, conversation_id, limit, before
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan")
    msgs = [m for m in conv.pop("messages", []) if m.get("role") in ("user", "assistant")]
    return {
        "data": conv,
        "messages": msgs,
        "has_more": bool(conv.pop("has_more", False)),
    }


@router.delete("/conversations/{conversation_id}", response_model=DeleteResponse)
async def delete_conversation(
    conversation_id: str,
    user_id: str = Depends(get_current_user),
):
    ok = await asyncio.to_thread(conv_service.delete_conversation, user_id, conversation_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Percakapan tidak ditemukan")
    return {"success": True}


# ============================================================
# Info mode untuk UI
# ============================================================
@router.get("/info", response_model=ProviderInfoResponse)
async def provider_info(user_id: str = Depends(get_current_user)):
    # Kuota harian terpakai (COUNT ai_messages 24 jam terakhir) — fallback 0
    # bila error agar /info tidak pernah gagal hanya karena counter.
    daily_used = 0
    try:
        from datetime import datetime, timedelta, timezone

        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()

        def _q():
            return (
                get_supabase()
                .table("ai_messages")
                .select("id", count="exact")
                .eq("user_id", user_id)
                .eq("role", "user")
                .gte("created_at", since)
            )

        from ..services.ai.knowledge import _exec_with_retry

        # Thread pool — query sync jangan blokir event loop
        resp = await asyncio.to_thread(_exec_with_retry, _q)
        daily_used = min(resp.count or 0, get_settings().AI_CHAT_DAILY_LIMIT)
    except Exception:
        pass
    return {
        "modes": [
            {"id": "otomatis", "label": "Otomatis", "description": "Sistem memilih model terbaik"},
            {"id": "super_cepat", "label": "Super Cepat", "description": "Jawaban cepat untuk pertanyaan ringan"},
            {"id": "analisis", "label": "Analisis", "description": "Analisis mendalam & reasoning"},
        ],
        "default_mode": "otomatis",
        "daily_used": daily_used,
        "daily_limit": get_settings().AI_CHAT_DAILY_LIMIT,
    }
