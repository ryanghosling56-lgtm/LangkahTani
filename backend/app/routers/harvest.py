"""
LangkahTani Backend - Harvest & Achievement Router
====================================================
Fitur HARVEST (additive — tidak mengubah endpoint existing):
  GET    /api/v1/harvests              riwayat panen user (filter crop opsional)
  GET    /api/v1/harvests/{id}         detail satu record
  POST   /api/v1/harvests              catat panen -> status tanaman jadi harvested
  PUT    /api/v1/harvests/{id}         edit catatan panen
  DELETE /api/v1/harvests/{id}         hapus catatan panen
  GET    /api/v1/achievements/me       semua achievement + status unlock user
  POST   /api/v1/achievements/evaluate evaluasi manual (dipanggil frontend setelah
                                       aksi penting, mis. selesai baca artikel)

KEAMANAN (semua endpoint):
  - Token Supabase diverifikasi via GoTrue (pola sama dengan admin router).
  - Ownership: user hanya bisa melihat/mengubah harvest miliknya sendiri.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..schemas.harvest import (
    AchievementListResponse,
    HarvestCreate,
    HarvestCreateResponse,
    HarvestListResponse,
    HarvestOut,
    HarvestUpdate,
    UnlockResponse,
)
from ..services import harvest as harvest_service
from ..services import observability as obs
from ..services.rate_limit import (
    SlidingWindowLimiter,
    check_user_limit,
    harvest_write_user_limiter,
    evaluate_user_limiter,
)
from ..services.auth_verify import verify_token_to_user_id
import asyncio
import uuid as _uuid_mod

router = APIRouter(prefix="/api/v1", tags=["harvest"])

bearer_scheme = HTTPBearer(auto_error=False)


def _is_uuid(value) -> bool:
    """[T25 §3] UUID valid? — id/filter bukan-UUID ditolak 422 sebelum
    query DB (cast uuid Postgres gagal -> 500 pada versi lama)."""
    try:
        _uuid_mod.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False

# Rate limit ringan untuk endpoint tulis (anti spam; aksi ini murah,
# tanpa panggilan external API — cukup IP-based longgar)
harvest_write_limiter = SlidingWindowLimiter(max_requests=30, window_seconds=300)
evaluate_limiter = SlidingWindowLimiter(max_requests=30, window_seconds=300)


# ============================================================
# Autentikasi: verifikasi token via GoTrue (pola admin router)
# ============================================================
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """
    Verifikasi Bearer token (JWKS lokal + fallback GoTrue — helper bersama
    di services/auth_verify, implementasi identik dengan chat router).
    Returns: user_id. Token invalid/kedaluwarsa -> 401.
    """
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    user_id = await verify_token_to_user_id(credentials.credentials)
    if user_id:
        # [T24 §3] ikat user_id ke context request untuk korrelasi log
        obs.set_user_context(user_id)
        return user_id

    raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")


# ============================================================
# Harvest endpoints
# ============================================================
@router.get("/harvests", response_model=HarvestListResponse)
async def list_harvests(
    crop: str | None = None,
    limit: int = 100,
    offset: int = 0,
    user_id: str = Depends(get_current_user),
) -> HarvestListResponse:
    """Riwayat panen milik user (terbaru dulu). Filter per tanaman via ?crop=<user_crop_id>."""
    # [T25 §3] crop harus UUID — filter bukan-UUID -> 422 (bukan 500).
    if crop and not _is_uuid(crop):
        raise HTTPException(status_code=422, detail="crop harus UUID valid")
    limit = max(1, min(limit, 200))
    # [T23 §10] offset dibatasi dua sisi: negatif ditolak, offset raksasa
    # membuang-buang kerja DB (range melewati ukuran tabel) — cap wajar.
    offset = max(0, min(offset, 100_000))
    rows, total = await asyncio.to_thread(
        harvest_service.get_harvests, user_id, crop_id=crop, limit=limit, offset=offset
    )
    return HarvestListResponse(
        data=[HarvestOut(**r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/harvests/{harvest_id}", response_model=HarvestOut)
async def get_harvest_detail(
    harvest_id: str,
    user_id: str = Depends(get_current_user),
) -> HarvestOut:
    """Detail satu record panen. 404 jika bukan milik user (anti-bocor data)."""
    if not _is_uuid(harvest_id):
        raise HTTPException(status_code=422, detail="harvest_id tidak valid")
    row = await asyncio.to_thread(harvest_service.get_harvest, harvest_id, user_id)
    if not row:
        raise HTTPException(status_code=404, detail="Catatan panen tidak ditemukan")
    return HarvestOut(**row)


@router.post("/harvests", response_model=HarvestCreateResponse, status_code=201)
async def create_harvest(
    request: Request,
    body: HarvestCreate,
    user_id: str = Depends(get_current_user),
) -> HarvestCreateResponse:
    """
    Catat hasil panen:
      - validasi tanaman milik user & statusnya bisa dipanen
      - simpan riwayat panen (histories, boleh banyak per tanaman)
      - status tanaman aktif -> 'harvested'
      - evaluasi achievement -> daftar yang baru terbuka
    """
    harvest_write_limiter.check(request, message="Terlalu banyak pencatatan panen")
    # [T25 §3] user_crop_id harus UUID — id bukan-UUID -> 422 (bukan 500).
    if not _is_uuid(body.user_crop_id):
        raise HTTPException(status_code=422, detail="user_crop_id tidak valid")
    # [T23 §3] Lapis identitas per akun — lapis IP di atas tetap berlaku dulu.
    check_user_limit(
        harvest_write_user_limiter, request, user_id,
        "Terlalu banyak pencatatan panen untuk akun ini",
    )

    try:
        record, unlocked = await asyncio.to_thread(
            harvest_service.create_harvest,
            user_id=user_id,
            user_crop_id=body.user_crop_id,
            harvest_date=body.harvest_date.isoformat(),
            quantity=body.quantity,
            unit=body.unit,
            quality=body.quality,
            notes=body.notes,
            photo_url=body.photo_url,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"[Harvest] create error: {e}")
        raise HTTPException(status_code=500, detail="Gagal menyimpan hasil panen")

    # Bentuk ulang lewat get_harvest agar konsisten (plant_name dll)
    full = await asyncio.to_thread(harvest_service.get_harvest, record["id"], user_id) or record
    return HarvestCreateResponse(
        data=HarvestOut(**full),
        unlocked_achievements=unlocked,
    )


@router.put("/harvests/{harvest_id}", response_model=HarvestOut)
async def update_harvest(
    harvest_id: str,
    body: HarvestUpdate,
    user_id: str = Depends(get_current_user),
) -> HarvestOut:
    """Edit catatan panen milik sendiri."""
    if not _is_uuid(harvest_id):
        raise HTTPException(status_code=422, detail="harvest_id tidak valid")
    patch = body.model_dump(exclude_none=True)
    row = await asyncio.to_thread(harvest_service.update_harvest, harvest_id, user_id, patch)
    if not row:
        raise HTTPException(status_code=404, detail="Catatan panen tidak ditemukan")
    return HarvestOut(**row)


@router.delete("/harvests/{harvest_id}")
async def delete_harvest(
    harvest_id: str,
    user_id: str = Depends(get_current_user),
) -> dict:
    """Hapus catatan panen milik sendiri (status tanaman tidak diubah)."""
    if not _is_uuid(harvest_id):
        raise HTTPException(status_code=422, detail="harvest_id tidak valid")
    ok = await asyncio.to_thread(harvest_service.delete_harvest, harvest_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Catatan panen tidak ditemukan")
    return {"success": True}


# ============================================================
# Achievement endpoints
# ============================================================
@router.get("/achievements/me", response_model=AchievementListResponse)
async def my_achievements(
    user_id: str = Depends(get_current_user),
) -> AchievementListResponse:
    """
    Semua achievement master + status unlock milik user.
    Evaluasi dijalankan dulu: achievement yang syaratnya sudah terpenuhi
    dari data existing (mis. user lama yang sudah punya tanaman) langsung terbuka.
    """
    data = await asyncio.to_thread(harvest_service.get_achievements_for_user, user_id)
    return AchievementListResponse(data=data)


@router.get("/achievements/read-summary")
async def read_summary(user_id: str = Depends(get_current_user)) -> dict:
    """
    Ringkasan progress baca artikel (achievement 'Rajin Belajar').
    Returns {} bila tabel article_reads belum ada (migrasi 037 belum dijalankan)
    — frontend menyembunyikan panel progress-nya.
    """
    summary = await asyncio.to_thread(harvest_service.get_read_summary, user_id)
    return summary or {}


@router.post("/achievements/evaluate", response_model=UnlockResponse)
async def evaluate_achievements(
    request: Request,
    user_id: str = Depends(get_current_user),
) -> UnlockResponse:
    """
    Evaluasi ulang achievement user (idempotent). Dipanggil frontend setelah
    aksi yang relevan (mis. menyelesaikan baca artikel). Returns yang BARU terbuka.
    """
    evaluate_limiter.check(request, message="Terlalu banyak permintaan evaluasi")
    # [T23 §3] Lapis identitas per akun — lapis IP di atas tetap berlaku dulu.
    check_user_limit(
        evaluate_user_limiter, request, user_id,
        "Terlalu banyak permintaan evaluasi untuk akun ini",
    )
    unlocked = await asyncio.to_thread(harvest_service.evaluate_achievements, user_id)
    return UnlockResponse(unlocked_achievements=unlocked)
