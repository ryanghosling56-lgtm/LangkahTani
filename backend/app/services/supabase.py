"""
LangkahTani Backend - Supabase Service
Handles database operations with Supabase.
"""

from supabase import create_client, Client
from typing import Optional
import threading

from ..config import get_settings


# Klien per-THREAD (bukan global tunggal): klien supabase-py shared TIDAK
# aman dipakai serentak antar-thread di Windows (socket non-blocking ->
# WinError 10035 saat paralel) yang memicu retry cascade ~5-6s per chat.
# Dengan thread-local, tiap thread punya koneksi & keep-alive sendiri —
# paralel aman, tanpa rebutan socket.
_local = threading.local()


def get_supabase() -> Client:
    """Get or create thread-local Supabase client."""
    client: Optional[Client] = getattr(_local, "client", None)
    if client is None:
        settings = get_settings()
        # Use service role key if available, fallback to anon key
        key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
        client = create_client(settings.SUPABASE_URL, key)
        _local.client = client
    return client


async def save_roadmap(
    user_id: str,
    crop_id: str,
    roadmap_data: dict,
) -> str:
    """
    Save generated roadmap to crop_roadmaps table.

    Args:
        user_id: UUID user
        crop_id: UUID dari user_crops
        roadmap_data: Roadmap data dict (phases, summary, dll)

    Returns:
        ID dari roadmap yang tersimpan
    """
    supabase = get_supabase()

    result = (
        supabase.table("crop_roadmaps")
        .insert(
            {
                "user_id": user_id,
                "crop_id": crop_id,
                "roadmap_data": roadmap_data,
                "status": "active",
            }
        )
        .execute()
    )

    if not result.data:
        raise Exception("Gagal menyimpan roadmap ke database")

    return result.data[0]["id"]


async def get_roadmap_by_crop(crop_id: str) -> Optional[dict]:
    """
    Get existing roadmap for a crop.

    Args:
        crop_id: UUID dari user_crops

    Returns:
        Roadmap data atau None jika tidak ada
    """
    supabase = get_supabase()

    result = (
        supabase.table("crop_roadmaps")
        .select("*")
        .eq("crop_id", crop_id)
        .eq("status", "active")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    if result.data:
        return result.data[0]
    return None


async def get_user_crops(user_id: str) -> list[dict]:
    """
    Get all crops for a user.

    Args:
        user_id: UUID user

    Returns:
        List of user crops
    """
    supabase = get_supabase()

    result = (
        supabase.table("user_crops")
        .select("*, master_plants(*)")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return result.data or []


async def save_health_scan(
    user_id: str,
    crop_id: str | None,
    image_url: str,
    scan_result: dict,
) -> str:
    """
    Save health scan result to health_scans table.

    Args:
        user_id: UUID user
        crop_id: UUID dari user_crops (opsional)
        image_url: URL foto di Supabase Storage
        scan_result: Hasil analisis AI

    Returns:
        ID dari scan yang tersimpan
    """
    supabase = get_supabase()

    print(f"[HealthScan] Saving to Supabase: user_id={user_id}, diagnosis={scan_result.get('diagnosis', '')[:50]}")

    result = (
        supabase.table("health_scans")
        .insert(
            {
                "user_id": user_id,
                "crop_id": crop_id,
                "image_url": image_url,
                "diagnosis": scan_result.get("diagnosis", ""),
                "confidence": scan_result.get("confidence", 0),
                "plant_health": scan_result.get("plant_health", "unknown"),
                "detected_issues": scan_result.get("detected_issues", []),
                "recommendations": scan_result.get("recommendations", []),
                "raw_response": scan_result.get("raw_response"),
                "model_used": scan_result.get("model_used", "gemini-3.5-flash"),
                "scan_duration_ms": scan_result.get("scan_duration_ms"),
            }
        )
        .execute()
    )

    if not result.data:
        raise Exception("No data returned from insert")
    
    print(f"[HealthScan] Saved successfully, id: {result.data[0].get('id')}")

    if not result.data:
        raise Exception("Gagal menyimpan hasil scan ke database")

    return result.data[0]["id"]


async def get_user_scans(user_id: str, limit: int = 10) -> list[dict]:
    """
    Get recent health scans for a user.

    Args:
        user_id: UUID user
        limit: Jumlah scan yang diambil

    Returns:
        List of health scans
    """
    supabase = get_supabase()

    result = (
        supabase.table("health_scans")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )

    return result.data or []
