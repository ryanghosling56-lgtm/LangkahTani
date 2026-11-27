"""
LangkahTani Backend - Weather Service
Fetches weather data from Open-Meteo API.
"""

import httpx
import time
import threading
from collections import OrderedDict
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo
from ..config import get_settings
from ..schemas.weather import WeatherSummary, DailyWeather, HourlyRainWindow, CurrentWeather

# =====================
# Cache cuaca in-memory (TTL 15 menit, per titik dibulatkan ~1 km)
# Cuaca bersifat publik — tidak ada risiko data user tertukar. Dashboard
# mem-poll cuaca berkala; tanpa cache setiap poll = panggilan Open-Meteo.
# TTL 15 menit: prakiraan per jam/jam-an tidak berubah drastis dalam
# interval ini, dan tetap dalam rentang 10-30 menit yang disepakati.
# [T26 cuaca] Entry cache kini menyimpan RAW hourly per-jam juga, agar
# 'current' (kondisi saat ini) dapat di-derive ULANG per request — segar
# sesuai jam berjalan walau summary berusia mendekati TTL.
#
# [SEC] Bounded LRU: hard cap _WEATHER_CACHE_MAX_ENTRIES mencegah OOM
# dari koordinat unik tanpa batas. Eviction order: expired dulu, lalu
# LRU (oldest-inserted) sampai di bawah cap.
# ponytail: jika butuh cross-process cache, pindah ke Redis/memcached.
# =====================
_WEATHER_CACHE_TTL = 900  # detik
_WEATHER_CACHE_MAX_ENTRIES = 256
_weather_cache: OrderedDict[str, tuple[float, WeatherSummary, dict]] = OrderedDict()
_weather_cache_lock = threading.Lock()


WMO_CODES = {
    0: "cerah",
    1: "cerah_sebagian",
    2: "berawan",
    3: "berawan_tebal",
    45: "berkabut",
    48: "berkabut_embun",
    51: "gerimis_ringan",
    53: "gerimis_sedang",
    55: "gerimis_lebat",
    61: "hujan_ringan",
    63: "hujan_sedang",
    65: "hujan_lebat",
    71: "salju_ringan",
    73: "salju_sedang",
    75: "salju_lebat",
    80: "hujan_badai_ringan",
    81: "hujan_badai_sedang",
    82: "hujan_badai_hebat",
    95: "petir",
    96: "petir_hujan",
    99: "petir_hujan_hebat",
}


def derive_current(hourly: dict, today_str: str, now_hour: int) -> Optional[CurrentWeather]:
    """Derive KONDISI SAAT INI dari array per-jam (fungsi murni — teruji offline).

    [T26 cuaca] Slot jam berjalan (hour <= now_hour terbesar, hari lokal
    today_str) menjadi 'current' — TERPISAH dari daily forecast yang hanya
    mewakili kondisi dominan seharian.

    Returns None bila hourly kosong / hari ini tidak ada di data (widget
    kemudian menampilkan status 'tidak tersedia' — BUKAN menebak hujan).
    """
    if not hourly:
        return None
    times = hourly.get("time") or []
    codes = hourly.get("weather_code") or []
    temps = hourly.get("temperature_2m") or []
    prob = hourly.get("precipitation_probability") or []
    precip = hourly.get("precipitation") or []
    is_day = hourly.get("is_day") or []

    best_i = -1
    best_h = -1
    for i, ht in enumerate(times):
        if "T" not in ht:
            continue
        day, hh = ht.split("T", 1)
        if day != today_str:
            continue
        try:
            h = int(hh.split(":")[0])
        except (ValueError, IndexError):
            continue
        if h <= now_hour and h > best_h:
            best_h, best_i = h, i
    if best_i < 0:
        return None

    try:
        return CurrentWeather(
            time=f"{best_h:02d}:00",
            temperature=float(temps[best_i]) if best_i < len(temps) and temps[best_i] is not None else 0.0,
            weather_code=int(codes[best_i]) if best_i < len(codes) and codes[best_i] is not None else 0,
            precipitation=float(precip[best_i]) if best_i < len(precip) and precip[best_i] is not None else 0.0,
            precipitation_probability=float(prob[best_i]) if best_i < len(prob) and prob[best_i] is not None else 0.0,
            is_day=bool(is_day[best_i]) if best_i < len(is_day) and is_day[best_i] is not None else True,
        )
    except (TypeError, ValueError):
        return None


async def fetch_weather(latitude: float, longitude: float) -> WeatherSummary:
    """
    Fetch weather forecast from Open-Meteo API.

    Args:
        latitude: Latitude koordinat lokasi
        longitude: Longitude koordinat lokasi

    Returns:
        WeatherSummary dengan data cuaca 7 hari
    """
    settings = get_settings()

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
            "precipitation_probability_max",
            "weather_code",
            "wind_speed_10m_max",
        ],
        # Data per-jam: untuk deteksi "hujan pukul berapa" di widget dashboard
        # [T26 cuaca] + weather_code/temperature_2m/is_day -> derive KONDISI
        # SAAT INI (current) dari slot jam berjalan (bukan daily forecast).
        "hourly": [
            "precipitation_probability",
            "precipitation",
            "weather_code",
            "temperature_2m",
            "is_day",
        ],
        "forecast_hours": 24,
        "timezone": "Asia/Jakarta",
        "forecast_days": 7,
    }

    # Cache hit? (kunci dibulatkan 2 desimal ~1.1 km — dua titik sangat
    # berdekatan berbagi prakiraan yang sama, aman)
    cache_key = f"{round(latitude, 2)}:{round(longitude, 2)}"
    now_ts = time.monotonic()
    with _weather_cache_lock:
        cached = _weather_cache.get(cache_key)
        if cached and now_ts - cached[0] < _WEATHER_CACHE_TTL:
            _weather_cache.move_to_end(cache_key)  # LRU touch
            c_summary, c_hourly = cached[1], cached[2]
        else:
            cached = None
    if cached:
        # [T26 cuaca] current di-derive ULANG dari hourly mentah tersimpan
        # -> selalu sinkron jam berjalan (bukan snapshot 15 menit lalu).
        try:
            _now = datetime.now(ZoneInfo("Asia/Jakarta"))
        except Exception:
            _now = None
        cur = (
            derive_current(c_hourly, _now.strftime("%Y-%m-%d"), _now.hour)
            if _now else None
        )
        return c_summary.model_copy(update={"current": cur})

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            f"{settings.OPEN_METEO_BASE_URL}/forecast", params=params
        )
        response.raise_for_status()
        data = response.json()

    # Parse daily data
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    precip_sum = daily.get("precipitation_sum", [])
    precip_prob = daily.get("precipitation_probability_max", [])
    weather_codes = daily.get("weather_code", [])
    wind_max = daily.get("wind_speed_10m_max", [])

    daily_weather: list[DailyWeather] = []
    total_precip = 0.0
    total_temp = 0.0
    rainy_days = 0

    for i in range(len(dates)):
        pw = precip_prob[i] if i < len(precip_prob) else 0
        ps = precip_sum[i] if i < len(precip_sum) else 0

        daily_weather.append(
            DailyWeather(
                date=dates[i],
                temperature_max=temp_max[i] if i < len(temp_max) else 0,
                temperature_min=temp_min[i] if i < len(temp_min) else 0,
                precipitation_sum=ps,
                precipitation_probability=pw,
                weather_code=weather_codes[i] if i < len(weather_codes) else 0,
                wind_speed_max=wind_max[i] if i < len(wind_max) else 0,
            )
        )

        total_precip += ps
        # Rata-rata harian = (max + min) / 2 — DULU kurungnya salah
        # (max + min/2) sehingga 'suhu rata-rata' ~45C untuk Surabaya
        # padahal min 26/max 31.
        total_temp += (
            (temp_max[i] if i < len(temp_max) else 0)
            + (temp_min[i] if i < len(temp_min) else 0)
        ) / 2
        if ps > 0.5 or pw > 50:
            rainy_days += 1

    avg_temp = round(total_temp / max(len(dates), 1), 1)

    # Elevasi lokasi (Open-Meteo menyertakan field ini gratis di respons forecast)
    elevation_raw = data.get("elevation")
    elevation = round(float(elevation_raw), 1) if isinstance(elevation_raw, (int, float)) else None

    # =====================
    # Jendela hujan hari ini (dari data per jam) — jawab "hujan pukul berapa?"
    # Jam berurutan dengan probabilitas >= 30% ATAU curah >= 0.1 mm digabung
    # menjadi jendela (mis. 14:00-16:00). Ambang sengaja lebih rendah dari
    # harian: skala probabilitas per-jam memang lebih kecil, dan iklim
    # Indonesia banyak gerimis ringan. Hanya untuk hari lokal sekarang.
    # =====================
    rain_windows: list[HourlyRainWindow] = []
    hourly = data.get("hourly") or {}
    h_times = hourly.get("time", [])
    h_prob = hourly.get("precipitation_probability", [])
    h_precip = hourly.get("precipitation", [])
    try:
        today_str = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y-%m-%d")
    except Exception:
        today_str = ""

    if today_str and h_times:
        cur_start: Optional[str] = None
        cur_prob = 0.0
        cur_mm = 0.0
        cur_last_hour = ""

        def close_window() -> None:
            """End = jam hujan terakhir +1 jam (hujan 15&16 -> 15:00-17:00)."""
            if not cur_start:
                return
            try:
                end_h = int(cur_last_hour.split(":")[0]) + 1
                end_str = f"{end_h}:00" if end_h < 24 else "24:00"
            except Exception:
                end_str = cur_last_hour
            rain_windows.append(
                HourlyRainWindow(
                    start=cur_start,
                    end=end_str,
                    probability=cur_prob,
                    precipitation_mm=round(cur_mm, 1),
                )
            )

        for j, ht in enumerate(h_times):
            # h_times format "YYYY-MM-DDTHH:MM" (sudah Asia/Jakarta)
            day, hour = ht.split("T") if "T" in ht else ("", "")
            prob = float(h_prob[j]) if j < len(h_prob) and h_prob[j] is not None else 0.0
            mm = float(h_precip[j]) if j < len(h_precip) and h_precip[j] is not None else 0.0
            is_rainy = day == today_str and (prob >= 30 or mm >= 0.1)

            if is_rainy:
                if cur_start is None:
                    cur_start = hour
                    cur_prob = prob
                    cur_mm = mm
                else:
                    cur_prob = max(cur_prob, prob)
                    cur_mm += mm
                cur_last_hour = hour
            elif cur_start is not None:
                close_window()
                cur_start = None
                cur_prob = 0.0
                cur_mm = 0.0
                cur_last_hour = ""
        if cur_start is not None:
            close_window()

    rain_windows = rain_windows[:3]  # cukup 3 jendela pertama untuk UI

    # [T26 cuaca] Kondisi SAAT INI dari slot jam berjalan — sumber tunggal
    # untuk label/ikon/background widget (jangan pakai daily: itu dominan
    # seharian, bukan cuaca sekarang).
    try:
        _now = datetime.now(ZoneInfo("Asia/Jakarta"))
        today_now_str, now_hour = _now.strftime("%Y-%m-%d"), _now.hour
    except Exception:
        today_now_str, now_hour = "", -1
    current = derive_current(data.get("hourly") or {}, today_now_str, now_hour)

    # Determine weather condition
    if rainy_days >= 5:
        condition = "berhujan"
    elif total_precip < 5 and rainy_days <= 2:
        condition = "kering"
    else:
        condition = "normal"

    # Check for extreme weather
    for dw in daily_weather:
        if dw.temperature_max > 35 or dw.temperature_min < 10:
            condition = "ekstrem"
            break
        if dw.weather_code >= 95:
            condition = "ekstrem"
            break

    summary = WeatherSummary(
        location=f"{latitude:.4f}, {longitude:.4f}",
        latitude=latitude,
        longitude=longitude,
        elevation=elevation,
        avg_temperature=avg_temp,
        total_precipitation=round(total_precip, 1),
        rainy_days=rainy_days,
        weather_condition=condition,
        daily=daily_weather,
        rain_windows_today=rain_windows,
        current=current,
    )

    # [SEC] Simpan ke cache (bounded LRU + TTL eviction)
    # [T26 cuaca] Simpan hourly mentah ikut -> current dapat di-derive
    # ulang per request selama TTL (selalu sinkron jam berjalan).
    with _weather_cache_lock:
        # Evict expired entries first
        expired = [k for k, (t, _, _) in _weather_cache.items() if now_ts - t >= _WEATHER_CACHE_TTL]
        for k in expired:
            del _weather_cache[k]
        # Evict oldest (LRU) if still at capacity
        while len(_weather_cache) >= _WEATHER_CACHE_MAX_ENTRIES:
            _weather_cache.popitem(last=False)
        _weather_cache[cache_key] = (now_ts, summary, data.get("hourly") or {})
        _weather_cache.move_to_end(cache_key)
    return summary
