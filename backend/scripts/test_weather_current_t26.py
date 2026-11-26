"""Test Kondisi Cuaca Saat Ini (T26) — offline, fixture tiruan, tanpa jaringan.

Jalankan: cd backend && python -X utf8 scripts/test_weather_current_t26.py

10 skenario wajib (revisi widget cuaca):
  [1] Kondisi saat ini cerah, hujan diperkirakan sore  -> current cerah
  [2] Kondisi saat ini berawan tanpa hujan             -> current berawan
  [3] Kondisi saat ini gerimis                         -> current gerimis
  [4] Kondisi saat ini hujan sedang/lebat              -> current hujan
  [5] Probabilitas harian tinggi, saat ini tidak hujan -> current TIDAK hujan
  [6] Data kosong / hari ini tak ada                   -> current None
  [7] Zona waktu & pencocokan jam berjalan             -> slot tepat
  [8] Perubahan lokasi                                 -> kunci cache per koordinat
  [9] Cache antar lokasi                               -> tidak berbagi data
 [10] Konsistensi label/ikon/background                -> util TS (lihat
      frontend/scripts/test_weather_condition.ts — dijalankan Node)

Catatan: skenario 1-7 diuji via derive_current (fungsi murni) + fetch_weather
dengan httpx TIRUAN (monkeypatch) untuk jalur cache; skenario 10 di sisi
frontend. TANPA panggilan jaringan nyata.
"""
import asyncio
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(BACKEND / ".env")

from app.services import weather as wmod  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(item: str, name: str, ok: bool, detail: str = "") -> None:
    results.append((f"[{item}] {name}", bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  [{item}] {name}" + (f"  [{detail}]" if detail else ""))


def hourly_fixture(day: str, entries: list[dict]) -> dict:
    """Bangun array hourly Open-Meteo tiruan dari entri {h, code, temp, mm, prob, is_day}."""
    return {
        "time": [f"{day}T{e['h']:02d}:00" for e in entries],
        "weather_code": [e.get("code", 0) for e in entries],
        "temperature_2m": [e.get("temp", 30.0) for e in entries],
        "precipitation": [e.get("mm", 0.0) for e in entries],
        "precipitation_probability": [e.get("prob", 0.0) for e in entries],
        "is_day": [e.get("is_day", 1) for e in entries],
    }


TODAY = "2026-10-11"


def main() -> int:
    print("\n[T26 cuaca] derive_current — fixture tiruan")

    # [1] Pagi cerah, hujan diperkirakan 14:00-16:00 (mm & prob sore tinggi).
    fx1 = hourly_fixture(TODAY, [
        {"h": 8, "code": 0, "temp": 27.0},
        {"h": 9, "code": 1, "temp": 29.0},
        {"h": 14, "code": 61, "temp": 30.0, "mm": 1.2, "prob": 65},
        {"h": 15, "code": 63, "temp": 28.0, "mm": 2.5, "prob": 80},
    ])
    cur = wmod.derive_current(fx1, TODAY, now_hour=9)
    check("1", "Cerah sekarang + hujan sore -> current CERAH",
          cur is not None and cur.weather_code == 1 and cur.precipitation == 0.0,
          f"code={cur.weather_code if cur else None} jam={cur.time if cur else '-'}")

    # [2] Berawan sekarang, tanpa hujan sama sekali seharian.
    fx2 = hourly_fixture(TODAY, [
        {"h": 10, "code": 2, "temp": 28.0},
        {"h": 11, "code": 3, "temp": 29.0},
    ])
    cur = wmod.derive_current(fx2, TODAY, now_hour=11)
    check("2", "Berawan tanpa hujan -> current berawan",
          cur is not None and cur.weather_code in (2, 3))

    # [3] Gerimis pada jam berjalan.
    fx3 = hourly_fixture(TODAY, [
        {"h": 7, "code": 1, "temp": 25.0},
        {"h": 8, "code": 53, "temp": 25.5, "mm": 0.4, "prob": 55},
    ])
    cur = wmod.derive_current(fx3, TODAY, now_hour=8)
    check("3", "Gerimis sekarang -> current gerimis (53)",
          cur is not None and cur.weather_code == 53 and cur.precipitation > 0)

    # [4] Hujan sedang/lebat pada jam berjalan.
    fx4 = hourly_fixture(TODAY, [
        {"h": 13, "code": 65, "temp": 26.0, "mm": 8.4, "prob": 95},
    ])
    cur = wmod.derive_current(fx4, TODAY, now_hour=13)
    check("4", "Hujan lebat sekarang -> current hujan (65)",
          cur is not None and cur.weather_code == 65 and cur.precipitation >= 5)

    # [5] Probabilitas harian TINGGI tapi jam berjalan cerah kering.
    fx5 = hourly_fixture(TODAY, [
        {"h": 10, "code": 0, "temp": 31.0, "mm": 0.0, "prob": 10},
        {"h": 16, "code": 61, "temp": 29.0, "mm": 1.0, "prob": 70},
    ])
    cur = wmod.derive_current(fx5, TODAY, now_hour=10)
    check("5", "Prob harian tinggi tapi sekarang cerah -> current cerah, mm=0",
          cur is not None and cur.weather_code == 0 and cur.precipitation == 0.0
          and cur.precipitation_probability <= 10)

    # [6] Data kosong / hari ini tidak ada dalam hourly.
    check("6a", "Hourly kosong -> None", wmod.derive_current({}, TODAY, 10) is None)
    fx6 = hourly_fixture("2026-10-12", [{"h": 10, "code": 0}])
    check("6b", "Hari ini tak ada di data -> None",
          wmod.derive_current(fx6, TODAY, 10) is None)

    # [7] Pencocokan jam berjalan: 13:47 -> slot 13:00 (bukan 14:00 mendatang).
    fx7 = hourly_fixture(TODAY, [
        {"h": 12, "code": 2, "temp": 30.0},
        {"h": 13, "code": 1, "temp": 31.5},
        {"h": 14, "code": 61, "temp": 30.0, "mm": 1.0},
    ])
    cur = wmod.derive_current(fx7, TODAY, now_hour=13)
    check("7", "Jam 13:xx -> slot 13:00 (bukan slot mendatang)",
          cur is not None and cur.time == "13:00" and cur.weather_code == 1)

    # ===== Jalur cache fetch_weather (httpx tiruan) =====
    class _FakeResp:
        def __init__(self, payload: dict):
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    def fake_openmeteo(hourly_by_point: dict) -> dict:
        """Payload Open-Meteo tiruan per 'lat,lon'."""
        def make_payload(lat: float, lon: float) -> dict:
            key = f"{lat:.2f},{lon:.2f}"
            return {
                "elevation": 10.0,
                "daily": {
                    "time": [TODAY],
                    "temperature_2m_max": [33.0],
                    "temperature_2m_min": [25.0],
                    "precipitation_sum": [3.0],
                    "precipitation_probability_max": [60.0],
                    "weather_code": [61],  # dominan seharian = hujan
                    "wind_speed_10m_max": [12.0],
                },
                "hourly": hourly_by_point[key],
            }

        class _FakeAsyncClient:
            def __init__(self, *a, **k):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc) -> bool:
                return False

            async def get(self, url, params=None):
                lat, lon = float(params["latitude"]), float(params["longitude"])
                return _FakeResp(make_payload(lat, lon))

        return _FakeAsyncClient

    wmod._weather_cache.clear()
    hx_hour = hourly_fixture(TODAY, [
        {"h": 8, "code": 0, "temp": 28.0, "is_day": 1},
        {"h": 9, "code": 0, "temp": 30.0, "is_day": 1},
    ])
    hn_hour = hourly_fixture(TODAY, [
        {"h": 8, "code": 63, "temp": 24.0, "mm": 3.0, "prob": 90, "is_day": 1},
        {"h": 9, "code": 65, "temp": 24.5, "mm": 6.0, "prob": 95, "is_day": 1},
    ])
    # Kunci fixture harus ikut pembulatan 2dp yang dipakai fetch_weather.
    P_JKT = (-6.2088, 106.8456)   # Jakarta: cerah
    P_DPS = (-8.6510, 115.2190)   # Denpasar: hujan deras
    orig_httpx = wmod.httpx
    try:
        wmod.httpx = type("M", (), {"AsyncClient": fake_openmeteo({
            f"{P_JKT[0]:.2f},{P_JKT[1]:.2f}": hx_hour,
            f"{P_DPS[0]:.2f},{P_DPS[1]:.2f}": hn_hour,
        })})

        import datetime as _dt
        from zoneinfo import ZoneInfo
        now_h = _dt.datetime.now(ZoneInfo("Asia/Jakarta")).hour

        # [8] Perubahan lokasi -> koordinat baru menghasilkan data barunya sendiri.
        s1 = asyncio.run(wmod.fetch_weather(*P_JKT))
        s2 = asyncio.run(wmod.fetch_weather(*P_DPS))
        ok8 = (
            s1.current is not None and s2.current is not None
            and s1.current.weather_code == 0          # Jakarta cerah
            and s2.current.weather_code in (63, 65)   # Denpasar hujan
            # daily TETAP ber-code hujan (61) di kedua titik — pemisahan terbukti:
            and s1.daily[0].weather_code == 61
        )
        check("8", "Perubahan lokasi: current mengikuti koordinat baru "
                   "(Jakarta cerah vs Denpasar hujan; daily tetap dominan)",
              ok8, f"j1={s1.current.weather_code if s1.current else None} "
                   f"j2={s2.current.weather_code if s2.current else None} "
                   f"now_hour={now_h}")

        # [9] Cache antar lokasi: panggilan ulang tidak mengubah milik titik lain
        # DAN current tetap ter-derive (bukan snapshot basi).
        s1b = asyncio.run(wmod.fetch_weather(*P_JKT))
        ok9 = (
            s1b.current is not None and s1b.current.weather_code == 0
            and s2.current.weather_code in (63, 65)
        )
        check("9", "Cache per-lokasi: panggilan ulang tidak tertukar", ok9)

        # [10] Cache hit juga meng-derive current (entry cache menyimpan hourly).
        # Kunci cache dibulatkan 2dp — cek via isi cache langsung.
        keys = list(wmod._weather_cache.keys())
        hit_ok = any(
            isinstance(v, tuple) and len(v) == 3 and v[2].get("time")
            for v in wmod._weather_cache.values()
        )
        check("10", "Entry cache menyimpan hourly mentah (derive current on-request)",
              hit_ok, f"keys={keys}")
    finally:
        wmod.httpx = orig_httpx
        wmod._weather_cache.clear()

    failed = [n for n, ok, _ in results if not ok]
    print("\n" + "=" * 60)
    print(f"HASIL: {len(results) - len(failed)}/{len(results)} PASS"
          + (f"  | GAGAL: {', '.join(failed)}" if failed else ""))
    print("=" * 60)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
