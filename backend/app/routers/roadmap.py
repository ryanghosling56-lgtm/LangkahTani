"""
LangkahTani Backend - Roadmap Router
Endpoint for generating and saving crop roadmaps.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..schemas.roadmap import (
    RoadmapRequest,
    RoadmapResponse,
)
from ..services.roadmap import generate_roadmap
from ..services.roadmap_template import build_roadmap_from_template, get_plant_template
from ..services.rate_limit import check_roadmap_limit, check_user_limit, roadmap_user_limiter
from ..services.weather import fetch_weather
from ..services.supabase import save_roadmap, get_roadmap_by_crop
from ..services.supabase import get_supabase
from ..services.auth_verify import verify_token_to_user_id
from ..services import observability as obs
import uuid as _uuid_mod

router = APIRouter(prefix="/api/v1/roadmap", tags=["roadmap"])

bearer_scheme = HTTPBearer(auto_error=False)


def _is_uuid(value) -> bool:
    """[T25 §3] UUID valid? — plant_id bukan-UUID -> 422 sebelum query
    (cast uuid Postgres gagal -> 500 pada versi lama)."""
    try:
        _uuid_mod.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


async def _require_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """[T21 §10] Identitas WAJIB dari token login (bukan dari body)."""
    token = credentials.credentials if credentials and credentials.credentials else None
    if not token:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")
    user_id = await verify_token_to_user_id(token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")
    # [T24 §3] ikat user_id ke context request untuk korrelasi log
    obs.set_user_context(user_id)
    return user_id


def _crop_owned_by(crop_id: str, user_id: str) -> bool:
    """Cek kepemilikan crop (query sync — panggil via asyncio.to_thread)."""
    try:
        res = (
            get_supabase()
            .table("user_crops")
            .select("id")
            .eq("id", crop_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return bool(res.data)
    except Exception:
        return False


@router.post("/generate", response_model=RoadmapResponse)
async def generate_crop_roadmap(
    request: RoadmapRequest,
    http_request: Request,
    user_id: str = Depends(_require_user_id),
    _rl: None = Depends(check_roadmap_limit),
) -> RoadmapResponse:
    """
    Menghasilkan roadmap perawatan tanaman menggunakan Gemini.

    KEAMANAN (T21 §10/§11): identitas dari TOKEN login (field user_id di
    body diabaikan); roadmap hanya disimpan ke crop yang MILIK user login.

    Roadmap mencakup:
    - Fase persiapan
    - Fase penanaman
    - Fase perawatan
    - Fase pra-panen
    - Fase panen

    Body request:
    - **user_id**: UUID user
    - **crop_id**: UUID user_crops
    - **plant_id**: UUID master_plants
    - **plant_name**: Nama tanaman
    - **media_tanam**: pot_polybag / tanah_direct / hidroponik
    - **luas_lahan**: Luas dalam m2
    - **budget**: Budget dalam ribu Rupiah
    - **growth_duration_days**: Durasi hingga panen
    """
    # [T23 §3] Lapis identitas per AKUN (user_id dari token) — lapis IP di
    # dependency atas tetap berlaku lebih dulu. Roadmap memanggil Gemini +
    # menulis DB, jadi batasnya ikut ketat (angka dari konfigurasi terpusat).
    check_user_limit(
        roadmap_user_limiter, http_request, user_id,
        "Terlalu banyak permintaan roadmap untuk akun ini",
    )

    # Validate media_tanam
    valid_media = ["pot_polybag", "tanah_direct", "hidroponik"]
    if request.media_tanam not in valid_media:
        raise HTTPException(
            status_code=400,
            detail=f"media_tanam harus salah satu dari: {', '.join(valid_media)}",
        )

    # Validate difficulty
    valid_difficulty = ["mudah", "sedang", "sulit"]
    if request.difficulty not in valid_difficulty:
        raise HTTPException(
            status_code=400,
            detail=f"difficulty harus salah satu dari: {', '.join(valid_difficulty)}",
        )

    # Fetch weather if coordinates provided
    weather = None
    if request.latitude and request.longitude:
        try:
            weather = await fetch_weather(request.latitude, request.longitude)
        except Exception:
            # Weather is optional, continue without it
            pass

    # Generate roadmap
    try:
        roadmap = await generate_roadmap(
            plant_name=request.plant_name,
            scientific_name=request.scientific_name,
            media_tanam=request.media_tanam,
            luas_lahan=request.luas_lahan,
            budget=request.budget,
            difficulty=request.difficulty,
            growth_duration_days=request.growth_duration_days,
            weather=weather,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        # §12: jangan teruskan detail exception mentah ke response produksi
        # (bisa memuat info internal provider/DB) — log lengkap di server saja.
        print(f"[Roadmap] generate error: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Gagal membuat roadmap tanaman. Coba lagi beberapa saat lagi.",
        )

    # Save to database
    roadmap_id = None
    try:
        # [T21 §11] Simpan HANYA bila crop benar-benar milik user login —
        # crop_id orang lain tidak boleh ditulis (anti-IDOR tulis).
        # Gagal/gagal-ownership = tetap kirim roadmap ke UI (behavior lama
        # save bersifat non-kritis), tapi TIDAK menulis ke crop asing.
        import asyncio as _aio

        owned = await _aio.to_thread(_crop_owned_by, request.crop_id, user_id)
        if owned:
            roadmap_dict = roadmap.model_dump()
            roadmap_id = await save_roadmap(
                user_id=user_id,
                crop_id=request.crop_id,
                roadmap_data=roadmap_dict,
            )
        else:
            print("[Roadmap] save dilewati: crop bukan milik user login")
    except Exception:
        # Save is non-critical, return roadmap without saving
        pass

    return RoadmapResponse(
        success=True,
        data=roadmap,
        roadmap_id=roadmap_id,
    )


@router.get("/template/{plant_id}", response_model=RoadmapResponse)
async def get_plant_roadmap_template(plant_id: str) -> RoadmapResponse:
    """
    Roadmap dari template admin (plant_tasks) untuk tanaman tertentu.

    Dipakai frontend sebagai fallback ke-2 saat Gemini gagal/habis kuota,
    sebelum jatuh ke default roadmap bawaan frontend.
    """
    # [T25 §3] plant_id bukan-UUID -> 422 (bukan 500 dari cast uuid).
    if not _is_uuid(plant_id):
        raise HTTPException(status_code=422, detail="plant_id tidak valid")
    try:
        roadmap = await build_roadmap_from_template(plant_id)
    except Exception as e:
        # §19: jangan teruskan detail exception mentah ke response
        print(f"[Roadmap] template error: {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail="Gagal memuat template tanaman")

    if not roadmap:
        raise HTTPException(
            status_code=404,
            detail="Template tugas belum tersedia untuk tanaman ini",
        )

    return RoadmapResponse(success=True, data=roadmap, roadmap_id=None)


@router.get("/template/{plant_id}/info")
async def get_plant_template_info(plant_id: str):
    """Info template tanaman (jumlah tugas per fase) - untuk debug/admin."""
    # [T25 §3] plant_id bukan-UUID -> 422 (bukan 500 dari cast uuid).
    if not _is_uuid(plant_id):
        raise HTTPException(status_code=422, detail="plant_id tidak valid")
    data = await get_plant_template(plant_id)
    if not data:
        raise HTTPException(status_code=404, detail="Template tidak ditemukan")
    tasks = data["tasks"]
    per_phase: dict[str, int] = {}
    for t in tasks:
        key = t.get("phase") or "lainnya"
        per_phase[key] = per_phase.get(key, 0) + 1
    return {
        "success": True,
        "plant": data["plant"],
        "total_tasks": len(tasks),
        "per_phase": per_phase,
    }


@router.get("/crop/{crop_id}", response_model=RoadmapResponse)
async def get_roadmap(
    crop_id: str,
    user_id: str = Depends(_require_user_id),
) -> RoadmapResponse:
    """
    Mengambil roadmap yang sudah ada untuk suatu crop.

    KEAMANAN (T21 §11): wajib login + crop harus MILIK user login
    (anti-IDOR baca — crop orang lain membalas 404, tanpa membocorkan
    keberadaan data).

    Parameters:
    - **crop_id**: UUID dari user_crops
    """
    import asyncio as _aio

    owned = await _aio.to_thread(_crop_owned_by, crop_id, user_id)
    if not owned:
        raise HTTPException(status_code=404, detail="Roadmap tidak ditemukan untuk crop ini")

    existing = await get_roadmap_by_crop(crop_id)

    if not existing:
        raise HTTPException(
            status_code=404,
            detail="Roadmap tidak ditemukan untuk crop ini",
        )

    try:
        from ..schemas.roadmap import RoadmapData

        roadmap_data = RoadmapData(**existing["roadmap_data"])
        return RoadmapResponse(
            success=True,
            data=roadmap_data,
            roadmap_id=existing["id"],
        )
    except Exception as e:
        # §19: detail mentah hanya di log server
        print(f"[Roadmap] load error: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Gagal memuat roadmap",
        )
