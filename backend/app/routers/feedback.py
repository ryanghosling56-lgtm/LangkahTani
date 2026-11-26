"""
LangkahTani Backend - App Feedback Router (Tahap 31 + Admin Management)
=====================================================
Endpoint rating & feedback kontekstual:

  GET  /api/v1/feedback/state    status feedback user (popup & Pengaturan)
  POST /api/v1/feedback/events   catat aksi berhasil -> keputusan popup
  POST /api/v1/feedback/defer    "Nanti saja" -> tunda prompt berikutnya
  POST /api/v1/feedback          kirim penilaian (rating 1-5 + komentar)
  GET  /api/v1/admin/feedback    daftar feedback admin (filter, pagination, search)
  PATCH /api/v1/admin/feedback/{id}  update status feedback (admin only)

KEAMANAN (semua endpoint):
  - Token Supabase diverifikasi via GoTrue (pola sama dengan harvest router).
  - Tulis dilakukan backend (service-role); klien tidak menulis langsung.
  - Rate limit lapis IP + lapis user (anti spam).
  - Endpoint admin memeriksa role admin/server-role di backend.
"""

import asyncio
from datetime import datetime, timezone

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
    FeedbackSummaryOut,
    FeedbackRowOut,
    FeedbackStatusUpdate,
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
# Fungsi bantuan: verifikasi admin
# ============================================================
async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """
    Verifikasi token dan pastikan user adalah admin.
    Menggunakan pola yang sama dengan backend/admin.py.
    Returns: dict dengan user_id, email, full_name, role.
    Raised 401 jika token invalid, 403 jika bukan admin.
    """
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    token = credentials.credentials
    user_id = await verify_token_to_user_id(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")

    obs.set_user_context(user_id)

    # Check role di user_profiles menggunakan service_role client
    try:
        supabase = get_supabase()
        res = (
            supabase.table("user_profiles")
            .select("role")
            .eq("user_id", user_id)
            .maybe_single()
            .execute()
        )
        profile = res.data if res and res.data else None
    except Exception as e:
        profile = None
        print(f"[Feedback Admin] Check role error: {e}")

    if not profile:
        raise HTTPException(status_code=403, detail="Profil tidak ditemukan. Hubungi admin.")

    if profile.get("role") not in ("admin", "super_admin"):
        raise HTTPException(status_code=403, detail="Akses ditolak: bukan admin")

    return {
        "user_id": user_id,
        "email": profile.get("email"),
        "full_name": profile.get("full_name"),
        "role": profile.get("role"),
    }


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
# Baru: Admin Feedback Management Endpoints
# ============================================================

@router.get("/admin/feedback", response_model=FeedbackSummaryOut)
async def admin_feedback_list(
    admin: dict = Depends(get_current_admin),
    rating: int | None = None,
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> FeedbackSummaryOut:
    """
    Daftar feedback untuk admin dengan filter, pencarian, dan pagination.
    
    Parameters:
    - rating: filter berdasarkan rating bintang 1-5
    - status: filter berdasarkan status (pending, approved, published, hidden, rejected)
    - category: filter berdasarkan kategori (umum, pujian, saran, keluhan, bug)
    - search: pencarian berdasarkan nama user atau komentar
    - page: nomor halaman
    - per_page: jumlah data per halaman
    
    Returns:
    - Ringkasan statistik (FeedbackSummaryOut)
    - Data ditampilkan melalui tabel di antarmuka admin
    """
    supabase = get_supabase()
    from datetime import datetime, timezone, timedelta
    
    # Build query dasar
    query = supabase.table("app_feedback").select("*", count="exact")
    
    # Apply filters
    if rating is not None:
        query = query.eq("rating", rating)
    
    if status is not None:
        query = query.eq("status", status)
    
    if category is not None:
        query = query.eq("category", category)
    
    if search:
        # Pencarian berdasarkan nama atau komentar (pakai ilike untuk partial match)
        # NOTE: Ini mencari di kolom comment dan user_id; untuk nama tampil kita perlu join dengan auth.users
        query = query.or_(f"comment.ilike.%{search}%,user_id=eq.{search}")  # simplified
    
    # Order by created_at descending
    query = query.order("created_at", desc=True)
    
    # Pagination - ambil halaman yang diminta
    offset = (page - 1) * per_page
    query = query.range(offset, offset + per_page - 1)
    
    result = query.execute()
    rows = result.data or []
    
    # Hitung total untuk pagination
    total = result.count if result and result.count is not None else len(rows)
    
    # Hitung statistik ringkasan
    # Query untuk menghitung distribusi rating
    rating_query = supabase.table("app_feedback").select("rating", count="exact")
    rating_result = rating_query.execute()
    rating_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    if rating_result and rating_result.data:
        for row in rating_result.data or []:
            r = row.get("rating", 0)
            if r in rating_counts:
                rating_counts[r] = rating_counts.get(r, 0) + 1
    
    # Hitung status
    status_counts = {"pending": 0, "approved": 0, "published": 0, "hidden": 0, "rejected": 0}
    if rating_result and rating_result.data:
        for row in rating_result.data or []:
            s = row.get("status", "pending")
            if s in status_counts:
                status_counts[s] = status_counts.get(s, 0) + 1
    
    # Calculate average rating
    avg_rating = 0
    total_ratings = 0
    if rating_result and rating_result.data:
        sum_r = sum(row.get("rating", 0) for row in (rating_result.data or []))
        total_ratings = len(rating_result.data or [])
        if total_ratings > 0:
            avg_rating = round(sum_r / total_ratings, 2)
    
    # Build summary
    summary = FeedbackSummaryOut(
        total_feedback=total,
        avg_rating=avg_rating,
        rating_1=rating_counts[1],
        rating_2=rating_counts[2],
        rating_3=rating_counts[3],
        rating_4=rating_counts[4],
        rating_5=rating_counts[5],
        pending_review=status_counts.get("pending", 0),
        published=status_counts.get("published", 0),
        hidden=status_counts.get("hidden", 0),
    )
    
    return summary


@router.patch("/admin/feedback/{feedback_id}")
async def admin_update_feedback_status(
    feedback_id: str,
    body: FeedbackStatusUpdate,
    admin: dict = Depends(get_current_admin),
) -> dict:
    """
    Update status feedback oleh admin.
    
    Tindakan yang dapat dilakukan:
    - approved: menyetujui ulasan
    - published: memublikasikan ulasan (harus sudah approved lebih dulu)
    - hidden: menyembunyikan ulasan dari landing page
    - rejected: menandai ulasan tidak layak dipublikasikan
    
    Konfirmasi akan ditampilkan sebelum tindakan dieksekusi.
    """
    supabase = get_supabase()
    
    # Validasi status yang diterima
    valid_statuses = ["approved", "published", "hidden", "rejected"]
    if body.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Status tidak valid. Pilih dari: {', '.join(valid_statuses)}")
    
    # Cek feedback apakah ada
    existing = (
        supabase.table("app_feedback")
        .select("id, status, published_at, comment, rating")
        .eq("id", feedback_id)
        .maybe_single()
        .execute()
    )
    
    if not existing or not existing.data:
        raise HTTPException(status_code=404, detail="Feedback tidak ditemukan")
    
    feedback = existing.data
    current_status = feedback.get("status", "pending")
    
    # Logika validasi transisi status
    new_status = body.status
    
    # Jika admin mencoba publish, pastikan feedback sudah approved
    if new_status == "published":
        if current_status != "approved":
            raise HTTPException(
                status_code=400, 
                detail="Feedback harus disetujui admin terlebih dahulu sebelum dipublikasikan"
            )
        # Ulasan tanpa komentar tidak berguna di landing page.
        if not (feedback.get("comment") or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Feedback tanpa komentar tidak dapat dipublikasikan"
            )
    
    # Update status dan published_at jika relevant
    update_data = {
        "status": new_status,
    }

    # Simpan timestamp sungguhan (string 'now()' ditolak Postgres).
    # app_feedback tidak punya kolom updated_at — jangan menambahkannya.
    if new_status == "published":
        update_data["published_at"] = datetime.now(timezone.utc).isoformat()
    
    # Lakukan update
    result = (
        supabase.table("app_feedback")
        .update(update_data)
        .eq("id", feedback_id)
        .execute()
    )
    
    # Kembalikan respons
    return {
        "success": True,
        "feedback_id": feedback_id,
        "previous_status": current_status,
        "new_status": new_status,
        "message": f"Feedback berhasil diupdate menjadi status: {new_status}",
    }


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
    
    rows = result.data or []
    
    # Ambil nama tampil dari user_profiles
    feedbacks = []
    for row in rows:
        # Ambil data user untuk nama tampil
        user_res = (
            supabase.table("user_profiles")
            .select("full_name")
            .eq("user_id", row.get("user_id"))
            .maybe_single()
            .execute()
        )
        up = user_res.data or {}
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