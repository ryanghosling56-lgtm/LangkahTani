"""
LangkahTani Backend - Growth Visualization Router (T30)
=======================================================
Fitur "Visualisasi Progress & Evolusi Pertumbuhan Tanaman" (additive):

  GET    /api/v1/plants/{crop_id}/growth                     data lengkap tanaman
  GET    /api/v1/plants/{crop_id}/growth-logs                daftar catatan pertumbuhan
  POST   /api/v1/plants/{crop_id}/growth-logs                catat pengukuran baru
  PATCH  /api/v1/plants/{crop_id}/growth-logs/{log_id}       perbarui catatan
  DELETE /api/v1/plants/{crop_id}/growth-logs/{log_id}       hapus catatan
  GET    /api/v1/plants/{crop_id}/phase                      status fase (estimasi vs konfirmasi)
  PUT    /api/v1/plants/{crop_id}/phase                      konfirmasi / koreksi fase
  DELETE /api/v1/plants/{crop_id}/phase                      kembali ke estimasi sistem
  GET    /api/v1/plants/{crop_id}/phase-history              jejak perubahan/konfirmasi
  POST   /api/v1/plants/{crop_id}/analyses                   Analisis Tanaman (foto -> AI Vision)
  GET    /api/v1/plants/{crop_id}/analyses                   riwayat analisis (terpisah dari growth_logs)
  PATCH  /api/v1/plants/{crop_id}/analyses/{id}              konfirmasi hasil / catatan user
  DELETE /api/v1/plants/{crop_id}/analyses/{id}              hapus entri analisis

KEAMANAN:
  - Token Supabase diverifikasi via helper yang sama dengan harvest router
    (services/auth_verify: JWKS lokal + fallback GoTrue).
  - user_id SELALU berasal dari token terverifikasi. Body TIDAK pernah
    diterima sebagai sumber identitas.
  - Setiap query service-layer difilter user_id + crop_id (RLS tidak berlaku
    untuk service_role) -> user lain tidak bisa baca/tambah/ubah/hapus.
  - Skema validasi Pydantic dengan range + batas panjang teks + URL check.
  - Endpoint tulis dilindungi sliding window per-IP dan per-akun.
"""

import asyncio
import logging
import uuid as _uuid_mod
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..schemas.growth import (
    GrowthAnalysisCreate,
    GrowthAnalysisListResponse,
    GrowthAnalysisOut,
    GrowthAnalysisUpdate,
    GrowthListResponse,
    GrowthLogCreate,
    GrowthLogOut,
    GrowthLogUpdate,
    PhaseActionResponse,
    PhaseConfirm,
    PhaseEventListResponse,
    PhaseEventOut,
    PhaseStatusOut,
    PhaseStatusResponse,
    PlantGrowthOut,
)
from ..services import growth as growth_service
from ..services import observability as obs
from ..services.ai.image_guard import plant_scans_rel_path, sniff_image_mime
from ..services.auth_verify import verify_token_to_user_id
from ..services.health import analyze_growth_image
from ..services.rate_limit import (
    check_growth_analysis_limit,
    check_user_limit,
    growth_analysis_user_limiter,
    growth_read_user_limiter,
    growth_write_user_limiter,
)

router = APIRouter(prefix="/api/v1", tags=["growth"])

bearer_scheme = HTTPBearer(auto_error=False)

# Batas pagination (pola sama harvest router).
MAX_LIMIT = 200
MAX_OFFSET = 100_000


def _is_uuid(value) -> bool:
    """[T25 §3] UUID valid? -> id bukan-UUID ditolak 422, bukan 500."""
    try:
        _uuid_mod.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Bearer token -> user_id terverifikasi (JWKS lokal + fallback GoTrue)."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Token tidak ditemukan")

    user_id = await verify_token_to_user_id(credentials.credentials)
    if user_id:
        obs.set_user_context(user_id)
        return user_id

    raise HTTPException(status_code=401, detail="Token tidak valid atau kedaluwarsa")


def _require_crop(crop_id: str, user_id: str) -> dict:
    """Tanaman milik user -> dict; selain itu 404 (anti bocor data)."""
    if not _is_uuid(crop_id):
        raise HTTPException(status_code=422, detail="crop_id tidak valid")
    crop = growth_service.get_crop_for_user(crop_id, user_id)
    if not crop:
        raise HTTPException(status_code=404, detail="Tanaman tidak ditemukan")
    return crop


def _serialize_log(row: dict) -> GrowthLogOut:
    data = dict(row or {})
    data["observed_on"] = growth_service._observed_on(row.get("recorded_at"))
    return GrowthLogOut(**data)


def _log_payload(body) -> dict:
    """Body -> kolom DB (field yang tidak dikirim berarti 'tidak diubah')."""
    data = body.model_dump(exclude={"confirm_phase"}, exclude_unset=True)
    data = {k: v for k, v in data.items() if v is not None}
    return data


# ============================================================
# Agregat (satu sumber untuk kartu + modal)
# ============================================================
@router.get("/plants/{crop_id}/growth", response_model=PlantGrowthOut)
async def get_plant_growth(
    crop_id: str,
    request: Request,
    limit: int = Query(default=60, ge=1, le=MAX_LIMIT),
    user_id: str = Depends(get_current_user),
) -> PlantGrowthOut:
    """
    Data lengkap untuk kartu tanaman & modal Detail Progress Tanaman.

    Catatan penting soal fase:
      - Fase AKTIF dihitung dari roadmap tanaman ini + hari ke-N (estimasi).
      - Bila user pernah mengonfirmasi/koreksi fase, fase terkonfirmasi itu
        yang dipakai dan dikembalikan BERSAMA estimasi sistem + flag
        `estimated_phase_differs` supaya UI bisa menjelaskan bedanya.
      - Tidak ada penulisan apa pun ke user_crops di sini: refresh TIDAK
        pernah memajukan fase.
    """
    check_user_limit(
        growth_read_user_limiter, request, user_id,
        "Terlalu banyak permintaan data pertumbuhan",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    logs, _total = await asyncio.to_thread(
        growth_service.list_growth_logs, user_id, crop_id, limit, 0
    )
    phase_status = await asyncio.to_thread(
        growth_service.get_phase_status, crop_id, user_id
    )
    payload = await asyncio.to_thread(
        growth_service.build_growth_payload, crop, roadmap, logs, phase_status
    )
    payload["growth_logs"] = [
        _serialize_log(row).model_dump(mode="json") for row in payload.get("growth_logs") or []
    ]
    if payload.get("latest_log"):
        payload["latest_log"] = _serialize_log(payload["latest_log"]).model_dump(mode="json")
    return PlantGrowthOut(**payload)


# ============================================================
# Catatan pertumbuhan
# ============================================================
@router.get("/plants/{crop_id}/growth-logs", response_model=GrowthListResponse)
async def list_growth_logs(
    crop_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
    user_id: str = Depends(get_current_user),
) -> GrowthListResponse:
    check_user_limit(
        growth_read_user_limiter, request, user_id,
        "Terlalu banyak permintaan riwayat pertumbuhan",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    rows, total = await asyncio.to_thread(
        growth_service.list_growth_logs, user_id, crop_id, limit, offset
    )
    return GrowthListResponse(
        data=[_serialize_log(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/plants/{crop_id}/growth-logs", response_model=GrowthLogOut, status_code=201)
async def create_growth_log(
    crop_id: str,
    request: Request,
    body: GrowthLogCreate,
    user_id: str = Depends(get_current_user),
) -> GrowthLogOut:
    """
    Catat pengukuran berkala.

    - Fase TIDAK dikirim klien sebagai sumber kebenaran: backend memakai fase
      efektif saat ini (konfirmasi user bila ada, kalau tidak estimasi
      roadmap) sebagai snapshot `phase_*`.
    - `confirm_phase=true` sekaligus MENGONFIRMASI fase saat ini (aksi
      eksplisit user) -> writing ke plant_phase_status.
    - Metrik yang tidak diisi disimpan NULL (= belum dicatat), bukan 0.
    """
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak pencatatan pertumbuhan untuk akun ini",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    phase_status = await asyncio.to_thread(
        growth_service.get_phase_status, crop_id, user_id
    )
    context = await asyncio.to_thread(
        growth_service.build_growth_payload, crop, roadmap, [], phase_status
    )

    phase_number = context.get("current_phase")
    phase_name = context.get("current_phase_name")
    phase_source = context.get("phase_source") or "system_estimate"

    if body.confirm_phase and phase_number is not None:
        await asyncio.to_thread(
            growth_service.upsert_phase_status,
            user_id,
            crop_id,
            phase_number=phase_number,
            phase_name=phase_name,
            estimated_phase_number=context.get("estimated_phase"),
            estimated_phase_name=context.get("estimated_phase_name"),
            basis_day_number=context.get("age_days"),
            note="Dikonfirmasi saat menambah catatan pertumbuhan",
        )

    # Hanya field yang benar-benar dikirim user yang ikut; sisanya NULL
    # (= belum dicatat), bukan 0. recorded_at & illustration_path boleh
    # NULL eksplisit (koreksi aset / catatan tanpa tanggal khusus).
    payload = _log_payload(body)
    if "recorded_at" not in payload:
        payload.pop("recorded_at", None)
    payload.update({
        "phase_number": phase_number,
        "phase_name": phase_name,
        "phase_source": phase_source,
        "illustration_path": body.illustration_path,
    })
    if payload.get("recorded_at") is not None:
        payload["recorded_at"] = payload["recorded_at"].isoformat()
    else:
        payload.pop("recorded_at", None)

    row = await asyncio.to_thread(
        growth_service.insert_growth_log, user_id, crop_id, payload
    )
    if not row:
        raise HTTPException(status_code=500, detail="Gagal menyimpan catatan pertumbuhan")
    return _serialize_log(row)


@router.patch("/plants/{crop_id}/growth-logs/{log_id}", response_model=GrowthLogOut)
async def update_growth_log(
    crop_id: str,
    log_id: str,
    request: Request,
    body: GrowthLogUpdate,
    user_id: str = Depends(get_current_user),
) -> GrowthLogOut:
    """
    Perbarui catatan (PATCH). `phase_*` SENGAJA tidak bisa diubah dari sini:
    fase adalah STATUS tanaman, bukan data observasi -> pakai endpoint
    /phase supaya jejaknya tercatat di plant_phase_events.
    """
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan catatan pertumbuhan",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    if not _is_uuid(log_id):
        raise HTTPException(status_code=422, detail="log_id tidak valid")

    patch = body.model_dump(exclude_unset=True)
    patch.pop("confirm_phase", None)
    if not patch:
        raise HTTPException(status_code=400, detail="Tidak ada perubahan yang dikirim")
    if "recorded_at" in patch and patch["recorded_at"] is not None:
        patch["recorded_at"] = patch["recorded_at"].isoformat()

    row = await asyncio.to_thread(
        growth_service.update_growth_log, log_id, user_id, crop_id, patch
    )
    if not row:
        raise HTTPException(status_code=404, detail="Catatan pertumbuhan tidak ditemukan")
    return _serialize_log(row)


@router.delete("/plants/{crop_id}/growth-logs/{log_id}")
async def delete_growth_log(
    crop_id: str,
    log_id: str,
    request: Request,
    user_id: str = Depends(get_current_user),
) -> dict:
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan catatan pertumbuhan",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    if not _is_uuid(log_id):
        raise HTTPException(status_code=422, detail="log_id tidak valid")
    ok = await asyncio.to_thread(
        growth_service.delete_growth_log, log_id, user_id, crop_id
    )
    if not ok:
        raise HTTPException(status_code=404, detail="Catatan pertumbuhan tidak ditemukan")
    return {"success": True}


# ============================================================
# Fase: estimasi sistem vs konfirmasi user
# ============================================================
def _phase_status_payload(
    crop: dict, roadmap: Optional[dict], phase_status: Optional[dict]
) -> PhaseStatusOut:
    context = growth_service.build_growth_payload(crop, roadmap, [], phase_status)
    return PhaseStatusOut(
        crop_id=crop["id"],
        effective_phase_number=context.get("current_phase"),
        effective_phase_name=context.get("current_phase_name"),
        source=context.get("phase_source") or "system_estimate",
        estimated_phase_number=context.get("estimated_phase"),
        estimated_phase_name=context.get("estimated_phase_name"),
        confirmed_at=context.get("phase_confirmed_at"),
        basis_day_number=context.get("age_days"),
        diverges_from_estimate=bool(context.get("estimated_phase_differs")),
    )


@router.get("/plants/{crop_id}/phase", response_model=PhaseStatusResponse)
async def get_phase_status(
    crop_id: str,
    request: Request,
    user_id: str = Depends(get_current_user),
) -> PhaseStatusResponse:
    check_user_limit(
        growth_read_user_limiter, request, user_id,
        "Terlalu banyak permintaan status fase",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    phase_status = await asyncio.to_thread(
        growth_service.get_phase_status, crop_id, user_id
    )
    return PhaseStatusResponse(
        data=_phase_status_payload(crop, roadmap, phase_status)
    )


@router.put("/plants/{crop_id}/phase", response_model=PhaseActionResponse)
async def confirm_phase(
    crop_id: str,
    request: Request,
    body: PhaseConfirm,
    user_id: str = Depends(get_current_user),
) -> PhaseActionResponse:
    """
    Konfirmasi ATAU koreksi fase.

    - Nomor fase WAJIB ada di roadmap tanaman ini (bukan angka bebas),
      supaya pengguna tidak bisa membuat fase di luar jadwal Tanamannya.
    - Perbedaan terhadap estimasi sistem dicatat di plant_phase_events
      (action 'confirmed' / 'corrected').
    - Tidak ada auto-maju: fase hanya berubah karena keputusan user.
    """
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan fase untuk akun ini",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    phase_status = await asyncio.to_thread(
        growth_service.get_phase_status, crop_id, user_id
    )

    roadmap_data = (roadmap or {}).get("roadmap_data") or {}
    phases = roadmap_data.get("phases") or []
    if not phases:
        raise HTTPException(
            status_code=409,
            detail="Belum ada roadmap tanaman ini, fase belum dapat ditentukan",
        )

    target = next((p for p in phases if p.get("phase") == body.phase_number), None)
    if target is None:
        raise HTTPException(
            status_code=422,
            detail="Nomor fase tidak sesuai roadmap tanaman ini",
        )

    context = growth_service.build_growth_payload(crop, roadmap, [], phase_status)
    stored = await asyncio.to_thread(
        growth_service.upsert_phase_status,
        user_id,
        crop_id,
        phase_number=body.phase_number,
        phase_name=body.phase_name or target.get("name"),
        estimated_phase_number=context.get("estimated_phase"),
        estimated_phase_name=context.get("estimated_phase_name"),
        basis_day_number=context.get("age_days"),
        note=body.note,
    )
    fresh = await asyncio.to_thread(growth_service.get_phase_status, crop_id, user_id)
    return PhaseActionResponse(data=_phase_status_payload(crop, roadmap, fresh or stored))


@router.delete("/plants/{crop_id}/phase", response_model=PhaseActionResponse)
async def reset_phase(
    crop_id: str,
    request: Request,
    user_id: str = Depends(get_current_user),
) -> PhaseActionResponse:
    """Kembali ke estimasi sistem (hapus konfirmasi) & catat jejak reset."""
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan fase untuk akun ini",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    phase_status = await asyncio.to_thread(
        growth_service.get_phase_status, crop_id, user_id
    )
    if not phase_status:
        # Tidak ada yang dikonfirmasi -> idempotent, tetap balas 200.
        return PhaseActionResponse(data=_phase_status_payload(crop, roadmap, None))

    context = growth_service.build_growth_payload(crop, roadmap, [], phase_status)
    await asyncio.to_thread(
        growth_service.clear_phase_status,
        crop_id,
        user_id,
        context.get("estimated_phase"),
        context.get("estimated_phase_name"),
    )
    return PhaseActionResponse(
        data=_phase_status_payload(crop, roadmap, None)
    )


@router.get("/plants/{crop_id}/phase-history", response_model=PhaseEventListResponse)
async def list_phase_events(
    crop_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
    user_id: str = Depends(get_current_user),
) -> PhaseEventListResponse:
    check_user_limit(
        growth_read_user_limiter, request, user_id,
        "Terlalu banyak permintaan riwayat fase",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    rows, total = await asyncio.to_thread(
        growth_service.list_phase_events, user_id, crop_id, limit, offset
    )
    return PhaseEventListResponse(
        data=[PhaseEventOut(**r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


# ============================================================
# Analisis Tanaman (AI) — foto -> kondisi/dugaan masalah/dugaan fase.
# Riwayat TERPISAH dari growth_logs; hasil AI TIDAK pernah otomatis
# mengubah fase aktif (fase hanya lewat PUT /phase oleh user).
# ============================================================
def _log_analysis_rejected(reason: str, detail: str = "") -> None:
    obs.log_event(
        logging.WARNING, "growth_analysis_rejected",
        endpoint="/api/v1/plants/{crop_id}/analyses", category="UPLOAD_ERROR",
        reason=reason, detail=detail[:200],
    )


def _validate_analysis_image_url(image_url: str, user_id: str) -> str:
    """
    SSRF + kepemilikan objek storage (memakai guard yang SUDAH dipakai Chat AI):
      1. HANYA origin project ini + path persis bucket plant-scans (anchored,
         bukan pencarian penanda di tengah URL -> query/fragment tidak bisa
         dipakai untuk menyamar sebagai objek milik sendiri).
      2. Path relatif harus berada di folder `{user_id}/...` dan bebas
         traversal (`..`, backslash, `%`).
      3. URL bertanda tangan / bucket lain / host asing ditolak.
    """
    rel_path = plant_scans_rel_path(image_url)
    if rel_path is None:
        _log_analysis_rejected("foreign_image_url")
        raise HTTPException(
            status_code=400,
            detail="image_url harus berasal dari storage LangkahTani (bucket plant-scans)",
        )
    if not rel_path.startswith(f"{user_id}/"):
        _log_analysis_rejected("foreign_storage_path")
        raise HTTPException(status_code=403, detail="Foto bukan milik akun ini")
    if rel_path.count("/") < 1:
        _log_analysis_rejected("invalid_storage_path")
        raise HTTPException(status_code=400, detail="Path foto tidak valid")
    return rel_path


# Tipe gambar yang boleh dianalisis (sinkron dengan bucket plant-scans).
_ALLOWED_ANALYSIS_MIME = {"image/jpeg", "image/png", "image/webp"}


async def _download_analysis_image(image_url: str) -> tuple[bytes, str]:
    """Unduh foto (maks 10 MB), lalu tentukan MIME dari ISI file (magic bytes).

    Content-Type dari server storage TIDAK dipercaya: file non-gambar yang
    diganti ekstensinya harus ditolak sebelum dikirim ke provider AI.
    """
    MAX_IMAGE_BYTES = 10 * 1024 * 1024
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(image_url)
            if response.status_code != 200:
                _log_analysis_rejected("download_failed", f"http={response.status_code}")
                raise HTTPException(
                    status_code=400,
                    detail=f"Gagal mengunduh gambar: HTTP {response.status_code}",
                )
            if len(response.content) > MAX_IMAGE_BYTES:
                _log_analysis_rejected("file_too_large", f"bytes={len(response.content)}")
                raise HTTPException(status_code=413, detail="Ukuran gambar terlalu besar (maks 10 MB)")
            image_bytes = response.content
    except httpx.TimeoutException:
        raise HTTPException(status_code=408, detail="Timeout saat mengunduh gambar")
    except httpx.RequestError as e:
        raise HTTPException(status_code=400, detail=f"Gagal mengunduh gambar: {e!s}")

    mime_type = sniff_image_mime(image_bytes)
    if mime_type not in _ALLOWED_ANALYSIS_MIME:
        _log_analysis_rejected("invalid_image_content", f"sniffed={mime_type}")
        raise HTTPException(
            status_code=400,
            detail="File bukan gambar JPG, PNG, atau WebP yang valid",
        )
    return image_bytes, mime_type


def _serialize_analysis(row: dict) -> GrowthAnalysisOut:
    return GrowthAnalysisOut(**(row or {}))


# Batas TOTAL waktu analisis (termasuk rotasi key/model). Normalnya 10-30 dtk;
# batas ini hanya menghentikan kasus patologis agar request tidak menggantung.
ANALYSIS_TIMEOUT_SECONDS = 90.0

_MISSING_ANALYSIS_TABLE_DETAIL = (
    "Fitur riwayat analisis belum aktif di database. "
    "Jalankan migrasi 053_growth_analyses.sql di Supabase SQL Editor."
)


def _is_missing_analysis_table(exc: Exception) -> bool:
    """True bila error PostgREST/Postgres karena tabel growth_analyses belum ada."""
    text = str(exc).lower()
    return (
        "pgrst205" in text
        or "growth_analyses" in text and "schema cache" in text
        or 'relation "growth_analyses" does not exist' in text
        or "could not find the table 'public.growth_analyses'" in text
    )


@router.post("/plants/{crop_id}/analyses", response_model=GrowthAnalysisOut, status_code=201)
async def create_growth_analysis(
    crop_id: str,
    request: Request,
    body: GrowthAnalysisCreate,
    user_id: str = Depends(get_current_user),
    _rl_ip: None = Depends(check_growth_analysis_limit),
) -> GrowthAnalysisOut:
    """
    Analisis Tanaman berbasis AI Vision (Gemini — layanan yang SAME dengan
    Scan Kesehatan & roadmap, mesin vision dipakai ulang lewat
    services/health.py).

    Kepemilikan & integritas:
    - user_id dari token terverifikasi, kepemilikan tanaman diverifikasi.
    - foto HARUS objek storage milik user sendiri (di-validate).
    - hasil tersimpan sebagai entri riwayat (is_confirmed=False) — TIDAK
      pernah menimpa growth_logs (pengukuran aktual user).
    - fase aktif TIDAK diubah otomatis; dugaan fase hanya saran yang user
      bisa konfirmasi lewat PUT /plants/{id}/phase.
    - provider gagal/kuota habis -> TIDAK ada data palsu yang tersimpan.
    """
    check_user_limit(
        growth_analysis_user_limiter, request, user_id,
        "Terlalu banyak analisis tanaman untuk akun ini",
    )
    crop = await asyncio.to_thread(_require_crop, crop_id, user_id)
    image_url = str(body.image_url).strip()
    _validate_analysis_image_url(image_url, user_id)

    image_bytes, mime_type = await _download_analysis_image(image_url)
    print(f"[GrowthAnalysis] Downloaded: {len(image_bytes)} bytes, mime={mime_type}")

    # Konteks tanaman untuk prompt (nama, umur, daftar fase roadmap, tanam)
    roadmap = await asyncio.to_thread(growth_service.get_active_roadmap, crop_id, user_id)
    phase_status = await asyncio.to_thread(growth_service.get_phase_status, crop_id, user_id)
    context = growth_service.build_growth_payload(crop, roadmap, [], phase_status)
    master = (crop or {}).get("master_plants") or {}
    phases = context.get("phases") or []
    phase_names = [str(p.get("name")) for p in phases if p.get("name")]
    crop_context_bits = []
    if (crop or {}).get("media_tanam"):
        crop_context_bits.append(f"media tanam: {crop['media_tanam']}")
    if (crop or {}).get("location_name"):
        crop_context_bits.append(f"lokasi: {crop['location_name']}")
    if master.get("scientific_name"):
        crop_context_bits.append(f"nama ilmiah tercatat: {master['scientific_name']}")

    try:
        result = await asyncio.wait_for(
            analyze_growth_image(
                image_bytes=image_bytes,
                mime_type=mime_type,
                plant_name=str(master.get("name") or "Tanaman"),
                scientific_name=master.get("scientific_name"),
                age_days=context.get("age_days"),
                current_phase_name=context.get("current_phase_name"),
                phase_names=phase_names,
                crop_context="; ".join(crop_context_bits) or None,
                user_note=str(body.user_note).strip() if body.user_note else None,
            ),
            timeout=ANALYSIS_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        obs.log_event(logging.ERROR, "growth_analysis_failed",
                      reason="analysis_timeout", detail=f">{ANALYSIS_TIMEOUT_SECONDS}s")
        raise HTTPException(
            status_code=504,
            detail="Analisis melebihi batas waktu. Coba lagi dengan foto yang lebih kecil/jelas.",
        )
    except ValueError as e:
        # Konfigurasi AI hilang / respons tidak dapat diparse
        obs.log_event(logging.ERROR, "growth_analysis_failed",
                      reason="provider_or_parse_error", detail=str(e)[:200])
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        obs.log_event(logging.ERROR, "growth_analysis_failed",
                      reason="provider_quota_or_error", detail=str(e)[:200])
        raise HTTPException(
            status_code=502,
            detail="Layanan AI sedang tidak tersedia atau kehabisan kuota. Coba lagi nanti.",
        )

    try:
        row = await asyncio.to_thread(
            growth_service.save_growth_analysis,
            user_id, crop_id, image_url, result,
            user_note=str(body.user_note).strip() if body.user_note else None,
        )
    except Exception as e:
        if _is_missing_analysis_table(e):
            obs.log_event(logging.ERROR, "growth_analysis_save_failed",
                          reason="missing_table", detail="growth_analyses")
            raise HTTPException(status_code=503, detail=_MISSING_ANALYSIS_TABLE_DETAIL)
        obs.log_event(logging.ERROR, "growth_analysis_save_failed",
                      reason="db_error", detail=type(e).__name__)
        raise HTTPException(status_code=500, detail="Gagal menyimpan hasil analisis")
    if not row:
        raise HTTPException(status_code=500, detail="Gagal menyimpan hasil analisis")
    return _serialize_analysis(row)


@router.get("/plants/{crop_id}/analyses", response_model=GrowthAnalysisListResponse)
async def list_growth_analyses(
    crop_id: str,
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
    user_id: str = Depends(get_current_user),
) -> GrowthAnalysisListResponse:
    """Riwayat Analisis Tanaman (terbaru dulu) — terpisah dari catatan growth."""
    check_user_limit(
        growth_read_user_limiter, request, user_id,
        "Terlalu banyak permintaan riwayat analisis",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    try:
        rows, total = await asyncio.to_thread(
            growth_service.list_growth_analyses, user_id, crop_id, limit, offset
        )
    except Exception as e:
        if _is_missing_analysis_table(e):
            raise HTTPException(status_code=503, detail=_MISSING_ANALYSIS_TABLE_DETAIL)
        raise
    return GrowthAnalysisListResponse(
        data=[_serialize_analysis(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
        latest=_serialize_analysis(rows[0]) if rows else None,
    )


@router.patch("/plants/{crop_id}/analyses/{analysis_id}", response_model=GrowthAnalysisOut)
async def update_growth_analysis(
    crop_id: str,
    analysis_id: str,
    request: Request,
    body: GrowthAnalysisUpdate,
    user_id: str = Depends(get_current_user),
) -> GrowthAnalysisOut:
    """
    Tinjau hasil: konfirmasi (is_confirmed=true) +/catatan user.
    Kepemilikan diverifikasi di service layer (404 bila bukan miliknya).
    """
    if not _is_uuid(analysis_id):
        raise HTTPException(status_code=422, detail="analysis_id tidak valid")
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan untuk akun ini",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    patch = body.model_dump(exclude_unset=True)
    row = await asyncio.to_thread(
        growth_service.update_growth_analysis,
        analysis_id, user_id, crop_id, patch,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Hasil analisis tidak ditemukan")
    return _serialize_analysis(row)


@router.delete("/plants/{crop_id}/analyses/{analysis_id}", status_code=200)
async def delete_growth_analysis(
    crop_id: str,
    analysis_id: str,
    request: Request,
    user_id: str = Depends(get_current_user),
) -> dict:
    """Hapus entri riwayat analisis milik sendiri + bersihkan foto storage."""
    if not _is_uuid(analysis_id):
        raise HTTPException(status_code=422, detail="analysis_id tidak valid")
    check_user_limit(
        growth_write_user_limiter, request, user_id,
        "Terlalu banyak perubahan untuk akun ini",
    )
    await asyncio.to_thread(_require_crop, crop_id, user_id)
    existing = await asyncio.to_thread(
        growth_service.delete_growth_analysis, analysis_id, user_id, crop_id
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Hasil analisis tidak ditemukan")
    photo_url = existing.get("photo_url")
    if photo_url:
        removed = await asyncio.to_thread(
            growth_service.remove_storage_object, photo_url, "plant-scans"
        )
        if not removed:
            print("[GrowthAnalysis] Storage cleanup skipped/failed (non-fatal)")
    return {"success": True, "id": analysis_id}
