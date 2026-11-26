"""
LangkahTani Backend - Growth Visualization Schemas (T30)
=========================================================
Pydantic models untuk endpoint "Visualisasi Progress & Evolusi Pertumbuhan
Tanaman": catatan pertumbuhan berkala + status/konfirmasi fase.

Aturan validasi yang ditegakkan di layer ini (bukan hanya di frontend):
  - metrik nullable; NULL = belum dicatat, TIDAK sama dengan 0.
  - satuan eksplisit untuk pengukuran batang/kanopi (canopy_measure_type).
  - rentang & panjang teks dibatasi supaya payload dan DB tidak bisa
    dibanjiri / merusak tampilan.
  - foto harus URL http(s) (path/URL, tidak boleh data: base64).
"""

from typing import Optional, List, Literal
from datetime import datetime, date
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

PhaseSource = Literal["system_estimate", "user_confirmed"]
CanopyMeasureType = Literal["canopy_width", "stem_diameter"]


# =====================
# Validasi bersama
# =====================
def _validate_http_url(v: Optional[str], field: str) -> Optional[str]:
    """Hanya URL http/https atau path relatif yang.starts with('/').

    Menolak data: (base64) & javascript: supaya kolom foto/ilustrasi tidak
    bisa dipakai sebagai vektor XSS atau menyimpan gambar inline raksasa.
    """
    if v is None:
        return None
    v = v.strip()
    if not v:
        return None
    if v.startswith("/"):
        return v
    parsed = urlparse(v)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"{field} harus berupa URL http(s) atau path yang diawali '/'")
    return v


def _blank_to_none(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    return v or None


# =====================
# Growth log
# =====================
class GrowthLogBase(BaseModel):
    recorded_at: Optional[datetime] = None

    # --- Metrik aktual (semuanya opsional & nullable) ---
    height_cm: Optional[float] = Field(None, ge=0, le=100000)
    leaf_count: Optional[int] = Field(None, ge=0, le=100000)
    canopy_width_cm: Optional[float] = Field(None, ge=0, le=100000)
    canopy_measure_type: Optional[CanopyMeasureType] = None

    # --- Perawatan ---
    watering_volume_ml: Optional[int] = Field(None, ge=0, le=1000000)
    watering_frequency: Optional[str] = Field(None, max_length=120)
    fertilizer_type: Optional[str] = Field(None, max_length=120)
    fertilizer_dose: Optional[str] = Field(None, max_length=120)

    # --- Kondisi fisik & gejala ---
    condition_status: Optional[str] = Field(None, max_length=60)
    leaf_color: Optional[str] = Field(None, max_length=60)
    symptoms: Optional[str] = Field(None, max_length=1000)
    description: Optional[str] = Field(None, max_length=2000)

    # --- Dokumentasi ---
    photo_url: Optional[str] = Field(None, max_length=1000)
    illustration_path: Optional[str] = Field(None, max_length=1000)

    @field_validator("watering_frequency", "fertilizer_type", "fertilizer_dose",
                     "condition_status", "leaf_color", "symptoms", "description")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _blank_to_none(v)

    @field_validator("photo_url", "illustration_path")
    @classmethod
    def _check_url(cls, v: Optional[str], info):
        return _validate_http_url(v, info.field_name)

    @field_validator("recorded_at")
    @classmethod
    def _check_recorded_at(cls, v: Optional[datetime]) -> Optional[datetime]:
        # Toleransi 1 hari untuk selisih zona waktu klien (sama dgn CHECK DB).
        if v is None:
            return None
        from datetime import timezone, timedelta
        now = datetime.now(timezone.utc)
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        if v > now + timedelta(days=1):
            raise ValueError("recorded_at tidak boleh lebih dari 1 hari ke depan")
        if v.year < 2000:
            raise ValueError("recorded_at tidak valid")
        return v


class GrowthLogCreate(GrowthLogBase):
    """POST body. User TIDAK mengirim user_id — ownership dari token."""
    # Konfirmasi fase IKUTIKAN pencatatan? (explicit, default TIDAK).
    # Kalau true, backend memakai fase saat ini sebagai phase snapshot dan
    # (opsional) menandai konfirmasi di plant_phase_status.
    confirm_phase: bool = False


class GrowthLogUpdate(BaseModel):
    """PATCH body — semua field opsional; yang dikirim & bukan null yang berubah.

    Mengirim null berarti "hapus nilai ini" (untuk metrik = kembali ke
    'belum dicatat'), jadi Update sengaja TIDAK memakai exclude_none.
    """
    recorded_at: Optional[datetime] = None
    height_cm: Optional[float] = Field(None, ge=0, le=100000)
    leaf_count: Optional[int] = Field(None, ge=0, le=100000)
    canopy_width_cm: Optional[float] = Field(None, ge=0, le=100000)
    canopy_measure_type: Optional[CanopyMeasureType] = None
    watering_volume_ml: Optional[int] = Field(None, ge=0, le=1000000)
    watering_frequency: Optional[str] = Field(None, max_length=120)
    fertilizer_type: Optional[str] = Field(None, max_length=120)
    fertilizer_dose: Optional[str] = Field(None, max_length=120)
    condition_status: Optional[str] = Field(None, max_length=60)
    leaf_color: Optional[str] = Field(None, max_length=60)
    symptoms: Optional[str] = Field(None, max_length=1000)
    description: Optional[str] = Field(None, max_length=2000)
    photo_url: Optional[str] = Field(None, max_length=1000)
    illustration_path: Optional[str] = Field(None, max_length=1000)

    @field_validator("watering_frequency", "fertilizer_type", "fertilizer_dose",
                     "condition_status", "leaf_color", "symptoms", "description")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _blank_to_none(v)

    @field_validator("photo_url", "illustration_path")
    @classmethod
    def _check_url(cls, v: Optional[str], info):
        return _validate_http_url(v, info.field_name)

    @field_validator("recorded_at")
    @classmethod
    def _check_recorded_at(cls, v: Optional[datetime]) -> Optional[datetime]:
        return GrowthLogBase._check_recorded_at(v)  # type: ignore[attr-defined]


class GrowthLogOut(BaseModel):
    id: str
    user_crop_id: str
    recorded_at: Optional[datetime] = None
    observed_on: Optional[date] = None

    phase_number: Optional[int] = None
    phase_name: Optional[str] = None
    phase_source: Optional[PhaseSource] = None

    height_cm: Optional[float] = None
    leaf_count: Optional[int] = None
    canopy_width_cm: Optional[float] = None
    canopy_measure_type: Optional[str] = None

    watering_volume_ml: Optional[int] = None
    watering_frequency: Optional[str] = None
    fertilizer_type: Optional[str] = None
    fertilizer_dose: Optional[str] = None

    condition_status: Optional[str] = None
    leaf_color: Optional[str] = None
    symptoms: Optional[str] = None
    description: Optional[str] = None

    photo_url: Optional[str] = None
    illustration_path: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================
# Fase
# =====================
class PhaseConfirm(BaseModel):
    """PUT /plants/{crop_id}/phase - konfirmasi atau koreksi fase manual."""
    phase_number: int = Field(..., ge=1, le=99)
    phase_name: Optional[str] = Field(None, max_length=120)
    note: Optional[str] = Field(None, max_length=500)

    @field_validator("phase_name", "note")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _blank_to_none(v)


class PhaseStatusOut(BaseModel):
    """Status fase efektif + jejak konfirmasi/koreksi."""
    crop_id: str
    effective_phase_number: Optional[int] = None
    effective_phase_name: Optional[str] = None
    source: PhaseSource = "system_estimate"
    estimated_phase_number: Optional[int] = None
    estimated_phase_name: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    basis_day_number: Optional[int] = None
    # True bila fase terkonfirmasi user BEDA dari estimasi sistem saat ini.
    diverges_from_estimate: bool = False


class PhaseEventOut(BaseModel):
    id: str
    user_crop_id: str
    from_phase_number: Optional[int] = None
    to_phase_number: Optional[int] = None
    to_phase_name: Optional[str] = None
    estimated_phase_number: Optional[int] = None
    action: str
    source: Optional[str] = None
    note: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================
# Agregat (isi modal + kartu)
# =====================
class PlantGrowthOut(BaseModel):
    """
    Satu respons untuk KEDUA permukaan UI (kartu Kebun Saya & modal Detail
    Progress Tanaman) supaya keduanya dijamin konsisten - tidak ada dua
    sumber fase.
    """
    plant_id: str
    plant_name: str
    scientific_name: Optional[str] = None

    # Konteks (& yang dipakai untuk menentukan tahap visual)
    planting_date: Optional[datetime] = None
    media_tanam: Optional[str] = None
    location_name: Optional[str] = None
    location_kind: Optional[Literal["indoor", "outdoor", "unknown"]] = "unknown"
    crop_status: Optional[str] = None

    # Fase & umur
    current_phase: Optional[int] = None
    current_phase_name: Optional[str] = None
    phase_source: PhaseSource = "system_estimate"
    phase_description: Optional[str] = None
    estimated_phase: Optional[int] = None
    estimated_phase_name: Optional[str] = None
    estimated_phase_differs: bool = False
    phase_confirmed_at: Optional[datetime] = None

    age_days: int = 1
    progress_percent: Optional[int] = None
    remaining_days: Optional[int] = None
    total_duration_days: Optional[int] = None

    # Timeline fase (roadmap milik tanaman ini)
    phases: List[dict] = []

    # Metrik
    latest_log: Optional[GrowthLogOut] = None
    metrics: dict = {}

    # Catatan
    growth_logs: List[GrowthLogOut] = []
    growth_log_total: int = 0
    has_measurements: bool = False

    # Referensi ilustrasi per tahap (dari master_plants.phase_images)
    phase_images: dict = {}


class GrowthListResponse(BaseModel):
    success: bool = True
    data: List[GrowthLogOut]
    total: int
    limit: int
    offset: int


class PhaseStatusResponse(BaseModel):
    success: bool = True
    data: PhaseStatusOut


class PhaseEventListResponse(BaseModel):
    success: bool = True
    data: List[PhaseEventOut]
    total: int
    limit: int
    offset: int


class PhaseActionResponse(BaseModel):
    success: bool = True
    data: PhaseStatusOut


# ============================================================
# Analisis Tanaman (AI) - riwayat terpisah dari growth_logs
# ============================================================
class GrowthAnalysisCreate(BaseModel):
    """Body POST /plants/{crop_id}/analyses.

    Identitas SELALU dari token; image_url WAJIB objek Storage project
    ini milik user sendiri (divalidasi router)."""
    image_url: str = Field(..., min_length=10, max_length=1000)
    # Catatan pengguna opsional ("daun menguning sejak minggu lalu") -
    # konteks untuk AI, disimpan juga sebagai user_note baris analisis.
    user_note: Optional[str] = Field(None, max_length=500)


class GrowthAnalysisUpdate(BaseModel):
    """PATCH: konfirmasi hasil +/catatan tinjauan user."""
    is_confirmed: Optional[bool] = None
    user_note: Optional[str] = Field(None, max_length=500)


class GrowthAnalysisOut(BaseModel):
    # `model_used` adalah nama kolomya (bukan metadata pydantic v2)
    model_config = ConfigDict(protected_namespaces=())

    id: str
    user_crop_id: str
    photo_url: str

    headline: Optional[str] = None
    overall_condition: Optional[str] = None
    confidence: Optional[int] = None
    photo_quality: Optional[str] = None
    needs_better_photo: bool = False
    phase_estimate_name: Optional[str] = None
    plant_detected_name: Optional[str] = None

    # Struktur lengkap hasil AI (ditemukan visual, issues, rekomendasi, dll.)
    result: dict = {}

    model_used: Optional[str] = None
    analysis_duration_ms: Optional[int] = None

    is_confirmed: bool = False
    confirmed_at: Optional[datetime] = None
    user_note: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class GrowthAnalysisListResponse(BaseModel):
    success: bool = True
    data: List[GrowthAnalysisOut]
    total: int
    limit: int
    offset: int
    latest: Optional[GrowthAnalysisOut] = None
