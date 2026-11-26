"""
LangkahTani Backend - App Feedback Schemas
Pydantic models untuk endpoint rating & feedback (Tahap 31).
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator

# Sumber trigger yang dikenal (harus sama dengan CHECK di migrasi 054)
VALID_SOURCES = {
    "task_completed",
    "ai_analysis_saved",
    "first_plant_added",
    "onboarding_completed",
    "activity_threshold",
    "manual",
}

# Kategori masukan (harus sama dengan CHECK di migrasi 054)
VALID_CATEGORIES = {"umum", "pujian", "saran", "keluhan", "bug"}


class FeedbackEventIn(BaseModel):
    """Body POST /api/v1/feedback/events — satu aksi berhasil user."""

    source: str = Field(..., min_length=1, max_length=40)

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        v = v.strip()
        if v not in VALID_SOURCES:
            raise ValueError(
                f"sumber trigger harus salah satu dari: {', '.join(sorted(VALID_SOURCES))}"
            )
        return v


class FeedbackEventOut(BaseModel):
    """Keputusan backend: apakah popup rating boleh tampil sekarang."""

    success: bool = True
    show_popup: bool
    reason: str = "ok"  # ok | already_submitted | deferred | cooldown | below_threshold
    source: str


class FeedbackCreate(BaseModel):
    """Body POST /api/v1/feedback — kirim penilaian."""

    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=1000)
    category: str = "umum"
    source: str = "manual"

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        v = (v or "umum").strip()
        if v not in VALID_CATEGORIES:
            raise ValueError(
                f"kategori harus salah satu dari: {', '.join(sorted(VALID_CATEGORIES))}"
            )
        return v

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        v = (v or "manual").strip()
        if v not in VALID_SOURCES:
            raise ValueError(
                f"sumber trigger harus salah satu dari: {', '.join(sorted(VALID_SOURCES))}"
            )
        return v

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v or None


class FeedbackOut(BaseModel):
    """Satu record feedback yang tersimpan."""

    id: str
    rating: int
    category: str
    comment: Optional[str] = None
    source: str
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


class FeedbackSubmitResponse(BaseModel):
    success: bool = True
    data: FeedbackOut


class FeedbackDeferOut(BaseModel):
    """Respons POST /api/v1/feedback/defer ("Nanti saja")."""

    success: bool = True
    deferred_until: Optional[str] = None


class FeedbackStateOut(BaseModel):
    """Status feedback user untuk popup & akses manual (Pengaturan)."""

    success: bool = True
    has_submitted: bool = False
    last_rating: Optional[int] = None
    prompt_count: int = 0
    deferred_until: Optional[str] = None
    cooldown_active: bool = False


# =====================
# Admin Feedback Management Schemas
# =====================

class FeedbackSummaryOut(BaseModel):
    """Ringkasan statistik feedback."""

    total_feedback: int
    avg_rating: float
    rating_1: int
    rating_2: int
    rating_3: int
    rating_4: int
    rating_5: int
    pending_review: int
    published: int
    hidden: int


class FeedbackRowOut(BaseModel):
    """Satu baris daftar feedback untuk tabel admin."""

    id: str
    user_id: str
    display_name: str
    rating: int
    category: str
    comment: Optional[str]
    status: str
    published_at: Optional[str]
    created_at: str

    class Config:
        from_attributes = True


class FeedbackStatusUpdate(BaseModel):
    """Update status feedback oleh admin."""

    status: str = Field(..., pattern="^(approved|published|hidden|rejected)$")
