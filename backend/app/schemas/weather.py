"""
LangkahTani Backend - Weather Schemas
Pydantic v2 models for weather API request/response.
"""

from typing import Optional

from pydantic import BaseModel, Field


class WeatherRequest(BaseModel):
    """Request model for weather endpoint."""

    latitude: float = Field(
        ...,
        description="Latitude koordinat lokasi",
        ge=-90,
        le=90,
        examples=[-6.2088],
    )
    longitude: float = Field(
        ...,
        description="Longitude koordinat lokasi",
        ge=-180,
        le=180,
        examples=[106.8456],
    )


class DailyWeather(BaseModel):
    """Daily weather data from Open-Meteo."""

    date: str = Field(..., description="Tanggal (YYYY-MM-DD)")
    temperature_max: float = Field(..., description="Suhu maksimum (Celsius)")
    temperature_min: float = Field(..., description="Suhu minimum (Celsius)")
    precipitation_sum: float = Field(..., description="Total curah hujan (mm)")
    precipitation_probability: float = Field(
        ..., description="Probabilitas curah hujan (%)"
    )
    weather_code: int = Field(..., description="Kode cuaca WMO")
    wind_speed_max: float = Field(..., description="Kecepatan angin maksimum (km/h)")


class HourlyRainWindow(BaseModel):
    """Jendela waktu hujan dalam sehari (dari data per-jam Open-Meteo)."""

    start: str = Field(..., description="Mulai hujan (HH:MM waktu lokal)")
    end: str = Field(..., description="Akhir hujan (HH:MM waktu lokal)")
    probability: float = Field(..., description="Probabilitas hujan tertinggi (%)")
    precipitation_mm: float = Field(..., description="Total curah hujan jendela ini (mm)")


class CurrentWeather(BaseModel):
    """Kondisi cuaca SAAT INI (derived dari slot per-jam yang berjalan).

    [T26 cuaca] Terpisah dari data daily: daily weather_code adalah
    KONDISI DOMINAN SEHARIAN (bukan cuaca sekarang) — memakai daily untuk
    label/background widget membuat latar hujan tampil padahal sedang cerah.
    """

    time: str = Field(..., description="Jam slot (HH:MM, waktu Asia/Jakarta)")
    temperature: float = Field(..., description="Suhu saat ini (Celsius)")
    weather_code: int = Field(..., description="Kode cuaca WMO saat ini")
    precipitation: float = Field(
        default=0.0, description="Curah hujan jam ini (mm)"
    )
    precipitation_probability: float = Field(
        default=0.0, description="Probabilitas hujan jam ini (%)"
    )
    is_day: bool = Field(default=True, description="Siang (true) atau malam (false)")


class WeatherSummary(BaseModel):
    """Weather summary for roadmap generation."""

    location: str = Field(..., description="Nama lokasi")
    latitude: float
    longitude: float
    elevation: Optional[float] = Field(
        None, description="Elevasi lokasi (meter di atas permukaan laut)"
    )
    avg_temperature: float = Field(..., description="Rata-rata suhu (Celsius)")
    total_precipitation: float = Field(..., description="Total curah hujan (mm)")
    rainy_days: int = Field(..., description="Jumlah hari hujan")
    weather_condition: str = Field(
        ..., description="Kondisi cuaca: kering/berhujan/ekstrem"
    )
    daily: list[DailyWeather] = Field(default_factory=list, description="Data harian")
    rain_windows_today: list[HourlyRainWindow] = Field(
        default_factory=list,
        description="Prakiraan jendela hujan HARI INI (mis. 14:00-16:00) dari data per jam",
    )
    current: Optional[CurrentWeather] = Field(
        default=None,
        description="Kondisi saat ini (slot per-jam berjalan); None bila data tidak tersedia",
    )


class WeatherResponse(BaseModel):
    """Response model for weather endpoint."""

    success: bool = True
    data: WeatherSummary
