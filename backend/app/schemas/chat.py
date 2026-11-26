"""LangkahTani Backend - Chat AI Schemas (additive)."""
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
MAX_IMAGE_MB = 8


class ChatRequest(BaseModel):
    """Request chat: teks wajib ada KECUALI jika ada image (analisis tanpa
    pertanyaan panjang tetap bisa)."""

    message: str = Field("", max_length=8000)
    conversation_id: Optional[str] = None
    plant_id: Optional[str] = None  # user_crop_id eksplisit (opsional)
    mode: str = Field("otomatis", pattern="^(otomatis|super_cepat|analisis)$")
    image_base64: Optional[str] = None
    image_mime: Optional[str] = None
    image_path: Optional[str] = None  # public URL foto (bucket plant-scans)

    @field_validator("image_mime")
    @classmethod
    def validate_mime(cls, v):
        if v and v not in ALLOWED_MIME:
            raise ValueError("Tipe gambar tidak didukung (jpeg/png/webp)")
        return v

    @field_validator("image_path")
    @classmethod
    def validate_image_path(cls, v):
        if not v:
            return None
        # §12 + audit run-1: image_path harus object bucket plant-scans
        # milik PROJECT INI — origin (scheme/host/port) dan prefix bucket
        # di-anchor, bukan sekadar URL yang "mengandung" penanda
        # plant-scans. Versi lama hanya mengecek substring sehingga
        # https://evil.example/p.png?u=/storage/v1/object/public/plant-scans/<uid>/a.jpg
        # lolos dan dirender di browser admin. Gate kepemilikan yang
        # sesungguhnya tetap ada di image_guard.owned_rel_path.
        if not v.startswith(("http://", "https://")) or len(v) > 2048:
            raise ValueError("image_path tidak valid (harus URL bucket plant-scans)")
        try:
            from ..services.ai.image_guard import is_project_plant_scans_url
        except Exception:  # modul belum siap -> jangan longgarkan aturan
            raise ValueError("image_path tidak dapat diverifikasi (harus URL bucket plant-scans)")
        if not is_project_plant_scans_url(v):
            raise ValueError("image_path harus URL bucket plant-scans milik project ini")
        return v

    @field_validator("conversation_id", "plant_id")
    @classmethod
    def validate_uuid(cls, v):
        if v is not None and v != "":
            import uuid

            try:
                uuid.UUID(str(v))
            except ValueError:
                raise ValueError("ID tidak valid")
        return v or None

    @field_validator("message", "image_base64")
    @classmethod
    def not_blank_image_or_text(cls, v, info):
        # minimal satu dari message/image harus ada — dicek di router
        return v


class ChatMeta(BaseModel):
    """Metadata routing untuk UI (tanpa API key)."""

    provider: str
    reason: str
    mode: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    marked_ai_generated: bool = False


class StreamEvent(BaseModel):
    """Event SSE tunggal."""

    event: str  # meta | delta | done | error
    data: dict[str, Any]


class ConversationOut(BaseModel):
    id: str
    title: str
    type: str
    message_count: int = 0
    thumbnail: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ConversationListResponse(BaseModel):
    data: list[ConversationOut]
    total: int


class MessageOut(BaseModel):
    id: Optional[str] = None
    role: str
    content: str
    message_type: str = "text"
    image_url: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None
    created_at: Optional[str] = None


class ConversationDetailResponse(BaseModel):
    data: ConversationOut
    messages: list[MessageOut]
    # Pagination §5: true = masih ada pesan lebih lama yang bisa dimuat
    # (klien lama mengabaikan field baru — additive/backward-compatible).
    has_more: bool = False


class DeleteResponse(BaseModel):
    success: bool


class ProviderInfoResponse(BaseModel):
    modes: list[dict[str, str]]
    default_mode: str = "otomatis"
    # Kuota harian user (additive — klien lama mengabaikan field baru)
    daily_used: int = 0
    daily_limit: int = 0
