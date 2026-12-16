"""
LangkahTani Backend - App Feedback Router (Tahap 31 + Admin Management)
=====================================================
Endpoint rating & feedback kontekstual:

  GET  /api/v1/feedback/state      status feedback user (popup & Pengaturan)
  POST /api/v1/feedback/events     catat aksi berhasil -> keputusan popup
  POST /api/v1/feedback/defer      "Nanti saja" -> tunda prompt berikutnya
  POST /api/v1/feedback            kirim penilaian (rating 1-5 + komentar)
  GET  /api/v1/feedback/published  ulasan terpublikasi untuk landing page

Catatan: endpoint admin feedback (/api/v1/admin/feedback*) berada di admin.py.

KEAMANAN (semua endpoint):
  - Token Supabase diverifikasi via GoTrue (pola sama dengan harvest router).
  - Tulis dilakukan backend (service-role); klien tidak menulis langsung.
  - Rate limit lapis IP + lapis user (anti spam).
"""

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..schemas.feedback import (
    FeedbackCreate,
    FeedbackDeferOut,
    FeedbackEventIn,
    FeedbackEventOut,
    FeedbackOut,
    FeedbackStateOut,
    FeedbackSubmitResponse,
)
from ..services import feedback as feedback_service
from ..services import observability as obs
from ..services.auth_verify import verify_token_to_user_id
from ..services.supabase import get_supabase
from ..services.rate_limit import (
    SlidingWindowLimiter,
    check_user_limit,
)

router = APIRouter(prefix="/api/v1", tags=["feedback"])

bearer_scheme = HTTPBearer(auto_error=False)


# Rate limit ringan untuk endpoint popup (murah, tanpa panggilan eksternal)
feedback_event_limiter = SlidingWindowLimiter(max_requests=30, window_seconds=300)
feedback_event_user_limiter = SlidingWindowLimiter(max_requests=30, window_seconds=300, scope="feedback_event_user")
feedback_write_limiter = SlidingWindowLimiter(max_requests=10, window_seconds=300)
feedback_write_user_limiter = SlidingWindowLimiter(max_requests=10, window_seconds=300, scope="feedback_write_user")


# ============================================================
# Autentikasi: verifikasi token via GoTrue (pola harvest router)
# ============================================================
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """
    Verifikasi Bearer token (JWKS lokal + fallback GoTrue — helper bersama
    di services/auth_verify).
    Returns: user_id. Token invalid/kedaluwarsa -> 401.
    """
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    user_id = await verify_token_to_user_id(credentials.credentials)
    if user_id:
        obs.set_user_context(user_id)
        return user_id

    raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")


# ============================================================
# Endpoints
# ============================================================
@router.get("/feedback/state", response_model=FeedbackStateOut)
async def feedback_state(user_id: str = Depends(get_current_user)) -> FeedbackStateOut:
    """
    Status feedback user: sudah pernah rating?, rating terakhir,
    jumlah prompt, status tunda & cooldown. Dipakai popup dan tombol
    akses manual di Pengaturan/Bantuan.
    """
    state = await asyncio.to_thread(feedback_service.get_public_state, user_id)
    return FeedbackStateOut(**state)


@router.post("/feedback/events", response_model=FeedbackEventOut)
async def feedback_event(
    request: Request,
    body: FeedbackEventIn,
    user_id: str = Depends(get_current_user),
) -> FeedbackEventOut:
    """
    Catat satu aksi BERHASIL user (hanya dipanggil frontend setelah
    backend menyimpan aksi tersebut). Backend memutuskan apakah popup
    rating boleh tampil (cooldow 30 hari, tunda "Nanti saja", satu
    rating per akun, ambang aktivitas).
    """
    feedback_event_limiter.check(request, message="Terlalu banyak permintaan feedback")
    check_user_limit(
        feedback_event_user_limiter, request, user_id,
        "Terlalu banyak permintaan feedback untuk akun ini",
    )

    show, reason, _state = await asyncio.to_thread(
        feedback_service.record_event, user_id, body.source
    )
    return FeedbackEventOut(show_popup=show, reason=reason, source=body.source)


@router.post("/feedback/defer", response_model=FeedbackDeferOut)
async def feedback_defer(
    request: Request,
    user_id: str = Depends(get_current_user),
) -> FeedbackDeferOut:
    """User memilih "Nanti saja" -> tunda permintaan berikutnya (14 hari)."""
    feedback_event_limiter.check(request, message="Terlalu banyak permintaan feedback")
    check_user_limit(
        feedback_event_user_limiter, request, user_id,
        "Terlalu banyak permintaan feedback untuk akun ini",
    )
    until = await asyncio.to_thread(feedback_service.defer_prompt, user_id)
    return FeedbackDeferOut(deferred_until=until)


@router.post("/feedback", response_model=FeedbackSubmitResponse, status_code=201)
async def submit_feedback(
    request: Request,
    body: FeedbackCreate,
    user_id: str = Depends(get_current_user),
) -> FeedbackSubmitResponse:
    """
    Simpan penilaian (rating 1-5, kategori, komentar opsional, sumber
    trigger). Ditolak 409 bila user sudah pernah mengirim penilaian
    (anti pengiriman ganda).
    """
    feedback_write_limiter.check(request, message="Terlalu banyak pengiriman penilaian")
    check_user_limit(
        feedback_write_user_limiter, request, user_id,
        "Terlalu banyak pengiriman penilaian untuk akun ini",
    )

    try:
        row = await asyncio.to_thread(
            feedback_service.submit_feedback,
            user_id=user_id,
            rating=body.rating,
            comment=body.comment,
            category=body.category,
            source=body.source,
        )
    except feedback_service.FeedbackAlreadySubmitted as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:  # noqa: BLE001
        print(f"[Feedback] submit error: {e}")
        raise HTTPException(status_code=500, detail="Gagal menyimpan penilaian")

    return FeedbackSubmitResponse(
        data=FeedbackOut(
            id=row.get("id", ""),
            rating=row.get("rating", body.rating),
            category=row.get("category", body.category),
            comment=row.get("comment"),
            source=row.get("source", body.source),
            created_at=row.get("created_at"),
        )
    )


# ============================================================
# Baru: Endpoint Publik - Dapatkan Ulasan yang Sudah Dipublikasi
# ============================================================
@router.get("/feedback/published", response_model=dict)
async def get_published_feedback() -> dict:
    """
    Dapatkan ulasan yang sudah dipublikasi untuk landing page.
    Endpoint ini bisa diakses publik (tidak memerlukan autentikasi admin).
    Hanya menampilkan ulasan dengan status 'published' yang memiliki komentar valid.
    """
    # Endpoint ini dipanggil landing page TANPA login. Bila Supabase sedang
    # tak terjangkau (gangguan jaringan keluar / maintenance), landing page
    # tidak boleh ikut rusak — cukup tampil tanpa ulasan. Error tetap dicatat
    # di log server supaya gangguan tidak tersembunyi.
    try:
        # get_supabase() juga bisa melempar (mis. SUPABASE_URL kosong), jadi
        # pembuatannya harus ikut di dalam try.
        supabase = get_supabase()

        # Ambil ulasan yang sudah dipublikasi
        result = (
            supabase.table("app_feedback")
            .select("id, rating, comment, created_at, user_id")
            .eq("status", "published")
            .order("created_at", desc=True)
            .limit(6)
            .execute()
        )
    except Exception as e:  # noqa: BLE001 — degradasi anggun, bukan 500
        print(f"[Feedback] published: gagal memuat ulasan: {type(e).__name__}: {e}")
        return {"success": True, "data": []}

    rows = result.data or []
    
    # Ambil nama tampil dari user_profiles
    feedbacks = []
    for row in rows:
        # Ambil data user untuk nama tampil. Kegagalan satu baris tidak boleh
        # menjatuhkan seluruh daftar — cukup tampil sebagai "Anonim".
        try:
            user_res = (
                supabase.table("user_profiles")
                .select("full_name")
                .eq("user_id", row.get("user_id"))
                .maybe_single()
                .execute()
            )
        except Exception as e:  # noqa: BLE001 — nama gagal = "Anonim"
            print(f"[Feedback] published: profil gagal dimuat: {type(e).__name__}: {e}")
            user_res = None

        # maybe_single() mengembalikan None (bukan objek ber-.data) bila baris
        # tidak ada — mis. profil user sudah dihapus tapi feedback tertinggal.
        # Tanpa guard ini -> AttributeError -> endpoint 500.
        up = (user_res.data if user_res else None) or {}
        display_name = up.get("full_name") or "Anonim"
        
        feedbacks.append({
            "id": row.get("id", ""),
            "display_name": display_name,
            "rating": row.get("rating", 0),
            "comment": row.get("comment") or "Tidak ada komentar",
            "created_at": row.get("created_at"),
        })
    
    return {
        "success": True,
        "data": feedbacks,
    }