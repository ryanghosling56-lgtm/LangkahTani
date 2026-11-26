"""
LangkahTani Backend - Weather Router
Endpoint for fetching weather data.
"""

from fastapi import APIRouter, Depends, HTTPException
from ..schemas.weather import WeatherResponse
from ..services.rate_limit import check_weather_limit
from ..services.weather import fetch_weather

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])


@router.get("", response_model=WeatherResponse)
@router.get("/", response_model=WeatherResponse)
async def get_weather(
    latitude: float,
    longitude: float,
    _rl: None = Depends(check_weather_limit),
) -> WeatherResponse:
    """
    Mengambil data cuaca dari Open-Meteo berdasarkan koordinat.

    Parameters:
    - **latitude**: Latitude lokasi (-90 sampai 90)
    - **longitude**: Longitude lokasi (-180 sampai 180)

    Returns:
    - Data cuaca 7 hari termasuk suhu, hujan, angin, dan kondisi cuaca
    """
    # Validasi koordinat
    if not (-90 <= latitude <= 90):
        raise HTTPException(
            status_code=400,
            detail="Latitude harus antara -90 dan 90",
        )
    if not (-180 <= longitude <= 180):
        raise HTTPException(
            status_code=400,
            detail="Longitude harus antara -180 dan 180",
        )

    try:
        weather = await fetch_weather(latitude, longitude)
        return WeatherResponse(success=True, data=weather)
    except Exception as e:
        # §19: detail mentah (bisa memuat URL/internal provider) hanya di log
        print(f"[Weather] fetch error: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=502,
            detail="Gagal mengambil data cuaca. Coba lagi beberapa saat lagi.",
        )
