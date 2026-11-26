"""
LangkahTani Backend - Harvest & Achievement Schemas
Pydantic models untuk endpoint panen & achievement.
"""

from typing import Optional, List
from datetime import date
from pydantic import BaseModel, Field, field_validator


# =====================
# Harvest
# =====================
class HarvestCreate(BaseModel):
    user_crop_id: str = Field(..., min_length=32, max_length=64)
    harvest_date: date
    quantity: float = Field(..., gt=0)
    unit: str = Field("kg", max_length=20)
    quality: str = Field("baik", max_length=20)
    notes: Optional[str] = Field(None, max_length=2000)
    photo_url: Optional[str] = Field(None, max_length=1000)

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, v: str) -> str:
        allowed = {"kg", "g", "buah", "ikat"}
        if v not in allowed:
            raise ValueError(f"satuan harus salah satu dari: {', '.join(sorted(allowed))}")
        return v

    @field_validator("quality")
    @classmethod
    def validate_quality(cls, v: str) -> str:
        allowed = {"baik", "cukup", "kurang"}
        if v not in allowed:
            raise ValueError(f"kualitas harus salah satu dari: {', '.join(sorted(allowed))}")
        return v


class HarvestUpdate(BaseModel):
    """Edit catatan panen. Semua field opsional; yang dikirim yang berubah."""
    harvest_date: Optional[date] = None
    quantity: Optional[float] = Field(None, gt=0)
    unit: Optional[str] = Field(None, max_length=20)
    quality: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = Field(None, max_length=2000)
    photo_url: Optional[str] = Field(None, max_length=1000)

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed = {"kg", "g", "buah", "ikat"}
        if v not in allowed:
            raise ValueError(f"satuan harus salah satu dari: {', '.join(sorted(allowed))}")
        return v

    @field_validator("quality")
    @classmethod
    def validate_quality(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed = {"baik", "cukup", "kurang"}
        if v not in allowed:
            raise ValueError(f"kualitas harus salah satu dari: {', '.join(sorted(allowed))}")
        return v


class HarvestOut(BaseModel):
    """Satu record panen + info tanaman."""
    id: str
    user_crop_id: str
    plant_id: Optional[str] = None
    plant_name: Optional[str] = None
    plant_image_url: Optional[str] = None
    harvest_date: date
    quantity: float
    unit: str
    quality: str
    notes: Optional[str] = None
    photo_url: Optional[str] = None
    planted_at: Optional[str] = None
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


class HarvestListResponse(BaseModel):
    success: bool = True
    data: List[HarvestOut]
    total: int
    limit: int
    offset: int


class HarvestCreateResponse(BaseModel):
    success: bool = True
    data: HarvestOut
    # Achievement yang BARU terbuka oleh panen ini (untuk notifikasi toast)
    unlocked_achievements: List[dict] = []


# =====================
# Achievement
# =====================
class AchievementOut(BaseModel):
    id: str
    code: str
    name: str
    description: str
    icon: str
    condition_type: str
    target: int
    sort_order: int
    unlocked: bool
    unlocked_at: Optional[str] = None


class AchievementListResponse(BaseModel):
    success: bool = True
    data: List[AchievementOut]


class UnlockResponse(BaseModel):
    """Body POST /achievements/evaluate (evaluasi manual dari klien)."""
    success: bool = True
    unlocked_achievements: List[dict] = []
