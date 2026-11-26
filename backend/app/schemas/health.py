"""
LangkahTani Backend - Health Scan Schemas
Pydantic v2 models for plant health scanning.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional
import uuid


class HealthScanRequest(BaseModel):
    """Request model for health scan."""

    user_id: str = Field(..., description="UUID user dari Supabase (legacy — identitas asli diambil dari token)")
    crop_id: Optional[str] = Field(None, description="UUID dari user_crops (opsional)")
    image_url: str = Field(..., description="URL foto di Supabase Storage")
    context: Optional[str] = Field(None, description="Konteks tambahan (usia tanaman, dll)")

    @field_validator("user_id", "crop_id")
    @classmethod
    def _uuid_fields(cls, v):
        """[T21 §13] ID wajib UUID valid — tolak input bebas sembarang."""
        if v is None or v == "":
            return v
        try:
            uuid.UUID(str(v))
        except (ValueError, AttributeError, TypeError):
            raise ValueError("ID tidak valid (bukan UUID)")
        return str(v)

    @field_validator("image_url")
    @classmethod
    def _url_shape(cls, v: str) -> str:
        """[T21 §7] Bentuk URL wajib http(s) — cek host storage ada di router."""
        if not v.startswith(("http://", "https://")) or len(v) > 2048:
            raise ValueError("image_url tidak valid")
        return v


class DetectedIssue(BaseModel):
    """A detected issue from the scan."""

    issue: str = Field(..., description="Nama masalah")
    severity: str = Field(..., description="Tingkat keparahan: low, medium, high, critical")
    description: str = Field(..., description="Deskripsi masalah")


class Recommendation(BaseModel):
    """A recommendation for treatment."""

    action: str = Field(..., description="Nama tindakan")
    priority: str = Field(..., description="Prioritas: low, medium, high")
    description: str = Field(..., description="Deskripsi tindakan")


class HealthScanResult(BaseModel):
    """AI analysis result."""

    model_config = {"protected_namespaces": ()}

    diagnosis: str = Field(..., description="Diagnosis utama")
    confidence: float = Field(..., ge=0, le=100, description="Confidence score 0-100")
    plant_health: str = Field(
        default="unknown",
        description="Kategori kesehatan: healthy, mild_issue, moderate_issue, severe_issue, unknown",
    )
    plant_identification: str = Field(default="Tidak diketahui", description="Identifikasi tanaman")
    detected_issues: list[DetectedIssue] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    raw_response: Optional[dict] = Field(None, description="Raw response dari AI")
    model_used: str = Field(default="gemini-1.5-flash")
    scan_duration_ms: Optional[int] = Field(None, description="Durasi scan dalam ms")


class HealthScanResponse(BaseModel):
    """Response model for health scan."""

    success: bool = True
    data: HealthScanResult
    scan_id: Optional[str] = Field(None, Description="ID scan yang tersimpan")


class HealthScanSaved(BaseModel):
    """Response when scan is saved to Supabase."""

    success: bool = True
    scan_id: str
    message: str = "Hasil scan berhasil disimpan"
