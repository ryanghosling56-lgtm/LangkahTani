"""
LangkahTani Backend - Health Scan Router
Endpoint for plant health scanning using Gemini Vision.
"""

import httpx
import traceback
import logging
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..config import get_settings
from ..schemas.health import (
    HealthScanRequest,
    HealthScanResponse,
)
from ..services.auth_verify import verify_token_to_user_id
from ..services.health import analyze_plant_image
from ..services.rate_limit import check_scan_limit, check_user_limit, scan_user_limiter
from ..services import observability as obs
from ..services.supabase import save_health_scan

router = APIRouter(prefix="/api/v1/health", tags=["health"])


def _log_scan_rejected(reason: str, detail: str = "") -> None:
    """[T24 §9] Gambar/analisis ditolak — WARNING + metrik (tanpa konten gambar)."""
    obs.log_event(
        logging.WARNING, "upload_rejected",
        endpoint="/api/v1/health/scan", category="UPLOAD_ERROR",
        reason=reason, detail=detail or None, logger="upload",
    )
    obs.metrics.inc("storage.rejected")

bearer_scheme = HTTPBearer(auto_error=False)


@router.post("/scan", response_model=HealthScanResponse)
async def scan_plant_health(
    request: HealthScanRequest,
    http_request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    _rl: None = Depends(check_scan_limit),
) -> HealthScanResponse:
    """
    Menganalisis kesehatan tanaman menggunakan Gemini Vision.

    KEAMANAN (T21 §10):
    - Wajib Bearer token Supabase (login) — user_id diambil DARI TOKEN,
      field `user_id` di body DIABAIKAN (siapa pun tidak bisa menulis scan
      ke akun orang lain).
    - `image_url` wajib menunjuk ke Storage milik project ini sendiri
      (mencegah server mengunduh URL sembarang / SSRF).

    Body request:
    - **user_id**: UUID user (legacy — diabaikan, identitas dari token)
    - **crop_id**: UUID user_crops (opsional)
    - **image_url**: URL foto di Supabase Storage
    - **context**: Konteks tambahan (opsional)
    """
    settings = get_settings()

    # [T21 §10] Identitas WAJIB dari token, bukan dari body.
    token = credentials.credentials if credentials and credentials.credentials else None
    if not token:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")
    user_id = await verify_token_to_user_id(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")

    # [T24 §3] ikat user_id ke context request untuk korrelasi log
    obs.set_user_context(user_id)

    # [T23 §3/§5] Lapis identitas: batas per AKUN (user_id dari token),
    # bukan hanya IP — satu akun tak bisa menghabiskan kuota Gemini Vision
    # membanjiri dari banyak IP, dan user di belakang IP bersama tidak
    # saling menghabiskan kuota. Lapis IP di atas tetap berlaku lebih dulu.
    check_user_limit(
        scan_user_limiter, http_request, user_id,
        "Terlalu banyak analisis foto untuk akun ini",
    )

    # SECURITY: jangan catat potongan API key di log (log bisa terbaca
    # luas saat deploy) — cukup ada/tidaknya.
    print(f"[HealthScan] API Key configured: {bool(settings.GEMINI_API_KEY)}")
    print(f"[HealthScan] Request: user_id={user_id}, image_url={request.image_url[:80]}...")

    # Validate image URL
    if not request.image_url:
        raise HTTPException(status_code=400, detail="image_url wajib diisi")

    # [T21 §7] SSRF: gambar HANYA boleh diambil dari storage project ini.
    # Frontend selalu meng-upload ke bucket plant-scans project ini, jadi
    # URL lain (host internal / metadata cloud / domain asing) ditolak.
    _storage_prefix = f"{(settings.SUPABASE_URL or '').rstrip('/')}/storage/v1/object/"
    if not settings.SUPABASE_URL or not request.image_url.startswith(_storage_prefix):
        _log_scan_rejected("foreign_image_url")
        raise HTTPException(
            status_code=400,
            detail="image_url harus berasal dari storage LangkahTani",
        )

    # Download image from URL (maks 10 MB — gambar kamera/HP jauh di bawah ini;
    # melindungi memori server dari URL yang mengarah ke file raksasa)
    MAX_IMAGE_BYTES = 10 * 1024 * 1024
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(request.image_url)
            if response.status_code != 200:
                _log_scan_rejected("download_failed", f"http={response.status_code}")
                raise HTTPException(
                    status_code=400,
                    detail=f"Gagal mengunduh gambar: HTTP {response.status_code}",
                )
            if len(response.content) > MAX_IMAGE_BYTES:
                _log_scan_rejected("file_too_large", f"bytes={len(response.content)}")
                raise HTTPException(status_code=413, detail="Ukuran gambar terlalu besar (maks 10 MB)")
            image_bytes = response.content
    except httpx.TimeoutException:
        _log_scan_rejected("download_timeout")
        raise HTTPException(status_code=408, detail="Timeout saat mengunduh gambar")
    except httpx.RequestError as e:
        _log_scan_rejected("download_error", type(e).__name__)
        raise HTTPException(status_code=400, detail=f"Gagal mengunduh gambar: {str(e)}")

    # Determine MIME type
    content_type = response.headers.get("content-type", "image/jpeg")
    if "png" in content_type:
        mime_type = "image/png"
    elif "webp" in content_type:
        mime_type = "image/webp"
    else:
        mime_type = "image/jpeg"

    print(f"[HealthScan] Image downloaded: {len(image_bytes)} bytes, mime={mime_type}")

    # Analyze with Gemini Vision
    try:
        scan_result = await analyze_plant_image(
            image_bytes=image_bytes,
            mime_type=mime_type,
            context=request.context,
        )
        print(f"[HealthScan] Analysis successful: {scan_result.get('diagnosis', 'N/A')}")
    except ValueError as e:
        print(f"[HealthScan] ValueError: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        error_detail = str(e)
        print(f"[HealthScan] Exception: {type(e).__name__}: {error_detail}")
        traceback.print_exc()
        # Provide more specific error messages
        if 'API_KEY_INVALID' in error_detail or '401' in error_detail:
            raise HTTPException(status_code=500, detail="API Key Gemini tidak valid. Pastikan GEMINI_API_KEY benar.")
        elif 'NOT_FOUND' in error_detail or '404' in error_detail:
            raise HTTPException(status_code=500, detail=f"Model '{settings.GEMINI_MODEL}' tidak ditemukan. Pastikan nama model benar.")
        elif 'PERMISSION_DENIED' in error_detail or '403' in error_detail:
            raise HTTPException(status_code=500, detail="Akses ditolak. Pastikan API Key memiliki akses ke model ini.")
        elif '429' in error_detail or 'RESOURCE_EXHAUSTED' in error_detail.upper() or 'quota' in error_detail.lower():
            raise HTTPException(status_code=429, detail="Kuota API Gemini habis. Coba lagi beberapa menit atau gunakan model lain.")
        else:
            # §12: detail mentah HANYA di log server — response memakai pesan
            # aman (error_detail bisa memuat info internal provider/DB).
            raise HTTPException(
                status_code=500,
                detail="Gagal menganalisis gambar. Coba lagi beberapa saat lagi.",
            )

    # Save to database (user_id SELALU dari token — §10)
    scan_id = None
    try:
        scan_id = await save_health_scan(
            user_id=user_id,
            crop_id=request.crop_id,
            image_url=request.image_url,
            scan_result=scan_result,
        )
        print(f"[HealthScan] Scan saved to database, id: {scan_id}")
    except Exception as e:
        print(f"[HealthScan] Failed to save scan to database: {type(e).__name__}: {e}")
        # Save is non-critical, return result without saving

    return HealthScanResponse(
        success=True,
        data=scan_result,
        scan_id=scan_id,
    )
