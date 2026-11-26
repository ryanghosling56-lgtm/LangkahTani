"""LangkahTani Backend - Context Engine.

Mengambil context user secara TERSTRUKTUR dan SEADANYA (bukan seluruh DB):
- tanaman aktif user (user_crops + master_plants)
- progress/fase roadmap per tanaman (crop_roadmaps JSONB existing)
- cuaca (fetch_weather existing, hanya jika pertanyaan relevan cuaca)
- profil kebun (garden_profiles) untuk konteks dataran/media

Prinsip: hemat token, hanya data relevan per pertanyaan.
"""
import asyncio
import re
import time
from typing import Any

from ..supabase import get_supabase
from ..weather import fetch_weather
from .knowledge import _exec_with_retry

# --- Deteksi intent cuaca (hindari panggil API cuaca jika tidak relevan) ---
_WEATHER_PATTERNS = [
    r"\bhujan\b", r"\bcuaca\b", r"\bmenyiram", r"\bpenyiraman\b", r"\bsiram\b",
    r"\bpanas\b", r"\bkelembap", r"\blembab\b", r"\bangin\b", r"\bpanen hujan\b",
    r"\bkering\b", r"\bsuhu\b", r"\bgerah\b", r"\bmendung\b",
]
_WEATHER_RE = re.compile("|".join(_WEATHER_PATTERNS), re.IGNORECASE)

# Referral umum: "tanaman saya", "tanamanku", "tanaman ini" ...
_GENERIC_REF_RE = re.compile(
    r"\b(tanaman\s*(saya|aku|ku|kami|kita)?|tanamanku|tanaman ini|tanaman itu)\b",
    re.IGNORECASE,
)

# Pertanyaan berbasis WILAYAH juga butuh context lokasi (elevasi/iklim).
# CATATAN: tanpa trailing \b — "wilayahku"/"daerahku" harus ikut match.
_WEATHER_PATTERNS.extend([r"\bwilayah", r"\bdaerah", r"\bdataran", r"\belevasi", r"\bmdpl\b"])
# RECOMPILE wajib: _WEATHER_RE di atas sudah di-compile SEBELUM extend ini.
_WEATHER_RE = re.compile("|".join(_WEATHER_PATTERNS), re.IGNORECASE)

# --- Profil kebun user (kolom existing user_profiles, migrasi 024) ---
# Cache TTL pendek: profil jarang berubah; edit tetap terlihat <= 2 menit.
_GARDEN_TTL = 120  # detik
_garden_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def get_garden_profile_sync(user_id: str) -> dict[str, Any]:
    """Profil kebun user dari user_profiles (SATU-satunya sumber kebenaran).

    CATATAN PENTING: tabel 'garden_profiles' TIDAK PERNAH ADA — kolomnya
    garden_latitude/garden_longitude/garden_location_name/media_tanam/budget/
    luas_lahan/experience_level di tabel user_profiles (migrasi 024).
    Dulu context cuaca/AI men-query tabel hantu itu -> exception diam ->
    AI tidak pernah tahu lokasi user ("belum tahu wilayah Anda").
    """
    cached = _garden_cache.get(user_id)
    now = time.monotonic()
    if cached and (now - cached[0]) < _GARDEN_TTL:
        return cached[1]
    try:
        def _q():
            return (
                get_supabase()
                .table("user_profiles")
                .select(
                    "garden_latitude,garden_longitude,garden_location_name,"
                    "latitude,longitude,location,"
                    "media_tanam,budget,luas_lahan,experience_level"
                )
                .eq("user_id", user_id)
                .limit(1)
            )

        resp = _exec_with_retry(_q)
        row = (resp.data or [{}])[0] or {}
        _garden_cache[user_id] = (now, row)
        return row
    except Exception:
        return {}


async def get_garden_profile(user_id: str) -> dict[str, Any]:
    """Versi ASYNC get_garden_profile_sync — dipakai di coroutine (weather
    context). Query sync + retry sleep dijalankan di THREAD POOL agar
    event loop tidak pernah diblokir (SSE chat lain tetap mengalir)."""
    cached = _garden_cache.get(user_id)
    now = time.monotonic()
    if cached and (now - cached[0]) < _GARDEN_TTL:
        return cached[1]
    try:
        def _q():
            return (
                get_supabase()
                .table("user_profiles")
                .select(
                    "garden_latitude,garden_longitude,garden_location_name,"
                    "latitude,longitude,location,"
                    "media_tanam,budget,luas_lahan,experience_level"
                )
                .eq("user_id", user_id)
                .limit(1)
            )

        resp = await asyncio.to_thread(_exec_with_retry, _q)
        row = (resp.data or [{}])[0] or {}
        _garden_cache[user_id] = (now, row)
        return row
    except Exception:
        return {}


def needs_weather(question: str) -> bool:
    q = (question or "").lower()
    return bool(_WEATHER_RE.search(q))


def _roadmap_progress(phases: Any, planted_at: Any) -> dict[str, Any]:
    """Ekstrak progress & fase saat ini dari roadmap JSONB existing.

    Struktur nyata (migrasi 004 + generator backend):
      roadmap_data = {"phases": [{name, start_day, end_day, tasks, tips, tools}]}
    Tanggal tanam ada di user_crops.planted_at. Fase dianggap tercapai
    bila hari-ke-(today - planted_at) >= start_day fase.
    """
    if not isinstance(phases, list):
        return {"percent": 0, "current_phase": None, "phases": []}

    day_now = 0
    if planted_at:
        from datetime import date, datetime
        try:
            raw = planted_at
            d0 = (
                raw.date() if isinstance(raw, datetime)
                else date.fromisoformat(str(raw)[:10])
            )
            day_now = max((date.today() - d0).days, 0)
        except Exception:
            day_now = 0

    norm = []
    current = None
    for i, ph in enumerate(phases):
        if not isinstance(ph, dict):
            continue
        ds = ph.get("start_day", ph.get("day_start", 0)) or 0
        de = ph.get("end_day", ph.get("day_end", ds)) or ds
        norm.append(
            {
                "name": ph.get("name") or ph.get("phase_name") or f"Fase {i + 1}",
                "day_start": ds,
                "day_end": de,
                "tasks": [t for t in (ph.get("tasks") or []) if t][:4],
                "tips": [t for t in (ph.get("tips") or []) if t][:3],
            }
        )
        if day_now >= ds:
            current = norm[-1]

    total_days = max((p["day_end"] for p in norm), default=0)
    percent = min(round(day_now / total_days * 100), 100) if total_days else 0
    return {"percent": percent, "current_phase": current, "phases": norm, "day_now": day_now}


def get_user_plant_context(user_id: str, question: str, plant_id: str | None = None) -> tuple[str, str | None]:
    """
    Bangun context tanaman milik user.

    Returns: (context_text, active_plant_id, master_plant_id)
      active_plant_id  = tanaman yang sedang dibahas (plant_id eksplisit,
                         atau satu-satunya tanaman aktif user; None jika
                         ambigu/bernama).
      master_plant_id  = plant_id master dari tanaman yang dibahas —
                         sekali fetch (hemat 1 RTT di router, dulu di-
                         query ulang untuk guide summary).

    Context selalu diawali PROFIL KEBUN (lokasi/dataran/media/pengalaman)
    sehingga pertanyaan "tanaman apa cocok di wilayahku" terjawab dari
    data nyata user — bukan AI bilang tidak tahu.
    """
    lines: list[str] = []
    # CATATAN: fungsi ini SYNC, dipanggil via asyncio.to_thread di router —
    # query sync di sini AMAN (tidak menyentuh event loop).
    prof = get_garden_profile_sync(user_id)
    if any(prof.get(k) is not None for k in (
        "garden_location_name", "media_tanam", "experience_level", "budget", "luas_lahan"
    )):
        lines.append("PROFIL KEBUN USER:")
        if prof.get("garden_location_name"):
            lines.append(f"- Lokasi kebun: {prof['garden_location_name']}")
        if prof.get("garden_latitude") is not None:
            lines.append(
                f"- Koordinat: {prof['garden_latitude']:.4f}, {prof['garden_longitude']:.4f}"
            )
        if prof.get("media_tanam"):
            lines.append(f"- Media tanam: {str(prof['media_tanam']).replace('_', ' ')}")
        if prof.get("experience_level"):
            lvl = {
                "pemula": "Pemula",
                "menengah": "Menengah",
                "mahir": "Mahir / berpengalaman",
            }.get(str(prof["experience_level"]), str(prof["experience_level"]))
            lines.append(f"- Pengalaman: {lvl}")
        if prof.get("budget"):
            try:
                lines.append(f"- Budget: Rp{float(prof['budget']):,.0f}".replace(",", "."))
            except Exception:
                pass
        if prof.get("luas_lahan"):
            try:
                lines.append(f"- Luas lahan: {float(prof['luas_lahan']):g} m2")
            except Exception:
                pass
        lines.append("")

    sb = get_supabase()

    def _crops_query():
        return (
            sb.table("user_crops")
            .select(
                "id,plant_id,status,planted_at,notes,"
                "master_plants(id,name,category,growth_duration_days,difficulty),"
                "crop_roadmaps(created_at,status,roadmap_data)"
            )
            .eq("user_id", user_id)
            .in_("status", ["planned", "growing", "paused"])
            .order("created_at", desc=True)
            .limit(10)
        )

    # Toggle sumber knowledge dari Admin (Knowledge & Prompt): plant_data
    # = detail tanaman user (master_plants/user_crops) dinonaktifkan.
    from . import admin_settings
    if not admin_settings.knowledge_enabled("plant_data"):
        return "", None, None
    try:
        resp = _exec_with_retry(_crops_query)
        crops = resp.data or []
    except Exception:
        return "", None, None

    if not crops:
        # Tetap sertakan profil kebun: user mungkin bertanya "tanaman apa
        # cocok di wilayahku" SEBELUM menambah tanaman pertama.
        notice = "USER BELUM MEMILIKI TANAMAN AKTIF."
        return ("\n".join(lines + [notice]) if lines else notice), None, None

    # Roadmap aktif per crop — EMBEDDED di query di atas (hemat 1 RTT ~400ms;
    # dulu query crop_roadmaps terpisah SETELAH crops = 2 RTT serial).
    # Fallback: bila embed tak tersedia (relasi tak terbaca), pakai query
    # in-filter lama — behavior identik, hanya lebih lambat.
    roadmaps: dict[str, dict[str, Any]] = {}
    if any("crop_roadmaps" in c for c in crops):
        for c in crops:
            rms = sorted(
                (r for r in (c.get("crop_roadmaps") or []) if r.get("status") == "active"),
                key=lambda r: str(r.get("created_at") or ""),
                reverse=True,
            )
            if rms:
                data = rms[0].get("roadmap_data") or {}
                roadmaps[c["id"]] = (data.get("phases") if isinstance(data, dict) else data) or []
    else:
        crop_ids = [c["id"] for c in crops]

        def _rm_query():
            return (
                sb.table("crop_roadmaps")
                .select("crop_id,roadmap_data,status")
                .in_("crop_id", crop_ids)
                .eq("status", "active")
                .order("created_at", desc=True)
            )

        try:
            rm_resp = _exec_with_retry(_rm_query)
            for row in rm_resp.data or []:
                cid = row.get("crop_id")
                # ambil roadmap pertama (terbaru) per crop
                if cid and cid not in roadmaps:
                    data = row.get("roadmap_data") or {}
                    roadmaps[cid] = (data.get("phases") if isinstance(data, dict) else data) or []
        except Exception:
            roadmaps = {}

    # Pilih tanaman yang sedang dibahas:
    active_id: str | None = plant_id
    if active_id is None and len(crops) == 1:
        active_id = crops[0]["id"]
    # Jika >1 tanaman dan user tak menyebut nama spesifik -> biarkan None
    # (prompt akan menginstruksikan AI bertanya klarifikasi).

    # lines sudah berisi profil kebun (di atas) -> append, jangan overwrite
    lines.append("TANAMAN AKTIF USER:")
    progs: dict[str, dict[str, Any]] = {}
    for c in crops:
        mp = c.get("master_plants") or {}
        prog = _roadmap_progress(roadmaps.get(c["id"]), c.get("planted_at"))
        progs[c["id"]] = prog
        name = mp.get("name") or "Tanaman"
        marker = " <-- SEDANG DIBAHAS" if active_id == c["id"] else ""
        lines.append(
            f"- {name} (id={c['id']}) | "
            f"status={c.get('status')} | tanam={str(c.get('planted_at') or '')[:10]} | "
            f"hari_ke={prog['day_now']} | progress={prog['percent']}% | "
            f"fase={prog['current_phase']['name'] if prog['current_phase'] else '-'}"
            f"{marker}"
        )

    # Detail tanaman yang dibahas: fase roadmap + tugas berikutnya
    detail = ""
    if active_id:
        crop = next((c for c in crops if c["id"] == active_id), None)
        if crop:
            prog = progs.get(active_id) or _roadmap_progress(None, crop.get("planted_at"))
            ph_lines = [
                f"  - {p['name']} (hari {p['day_start']}-{p['day_end']})"
                + (f": tugas {'; '.join(p['tasks'][:2])}" if p["tasks"] else "")
                for p in prog["phases"][:8]
            ]
            detail = (
                f"\nDETAIL TANAMAN YANG DIBAHAS:\n"
                f"- Nama: {(crop.get('master_plants') or {}).get('name') or '-'}\n"
                f"- Hari ke-{prog['day_now']} dari {prog['phases'][-1]['day_end'] if prog['phases'] else '-'} hari | progress {prog['percent']}%\n"
                f"- Fase saat ini: {prog['current_phase']['name'] if prog['current_phase'] else '-'}\n"
                f"- Catatan user: {crop.get('notes') or '-'}\n"
                + ("- Fase roadmap:\n" + "\n".join(ph_lines) if ph_lines else "")
            )

    master_plant_id = None
    if active_id:
        crop = next((c for c in crops if c["id"] == active_id), None)
        master_plant_id = (crop.get("master_plants") or {}).get("id") if crop else None

    return "\n".join(lines) + detail, active_id, master_plant_id


async def get_weather_context(user_id: str) -> str:
    """Context cuaca (hanya dipanggil bila pertanyaan relevan cuaca/wilayah).

    Koordinat dari user_profiles (garden_* — migrasi 024), fallback lokasi
    tanaman aktif. Elevasi dari Open-Meteo dipakai untuk klasifikasi dataran.
    """
    lat = lon = None
    loc_name = ""
    # 1) Profil kebun (sumber utama) — cache pendek, 0 RTT saat hangat
    prof = await get_garden_profile(user_id)
    if prof.get("garden_latitude") is not None:
        try:
            lat = float(prof["garden_latitude"])
            lon = float(prof["garden_longitude"])
            loc_name = str(prof.get("garden_location_name") or "")
        except (TypeError, ValueError):
            lat = lon = None
    # 1b) Fallback: lokasi akun di Settings (user_profiles.latitude/longitude
    #     — kolom lama migrasi 009 yang diisi modul Settings, BUKAN garden_*)
    if lat is None and prof.get("latitude") is not None:
        try:
            lat = float(prof["latitude"])
            lon = float(prof["longitude"])
            loc_name = str(prof.get("location") or "")
        except (TypeError, ValueError):
            lat = lon = None
    # 2) Fallback: lokasi tanaman aktif pertama
    if lat is None:
        try:
            sb = get_supabase()

            def _crop():
                return (
                    sb.table("user_crops")
                    .select("latitude,longitude,location_name")
                    .eq("user_id", user_id)
                    # postgrest 0.17: `not_` adalah PROPERTY (negasi filter
                    # berikutnya) — bentuk lama .not_("lat","is",None)
                    # melempar TypeError tiap kali.
                    .not_.is_("latitude", None)
                    .limit(1)
                )

            # THREAD POOL — query sync + retry sleep (0.7s+1.4s) TIDAK BOLEH
            # jalan di event loop. Dulu baris ini sync in-loop; karena query
            # salah API selalu TypeError, retry-nya memblokir seluruh server
            # ~2,1 detik TIAP request cuaca (bottleneck TTFT Chat AI utama).
            resp = await asyncio.to_thread(_exec_with_retry, _crop)
            row = (resp.data or [None])[0]
            if row and row.get("latitude") is not None:
                lat = float(row["latitude"])
                lon = float(row["longitude"])
                loc_name = str(row.get("location_name") or "")
        except Exception:
            pass

    if lat is None:
        return ""  # tidak ada lokasi -> tanpa context cuaca (bukan data palsu)

    try:
        w = await fetch_weather(lat, lon)
        rain_today = ", ".join(
            f"{r.start}-{r.end} ({r.probability:.0f}%)" for r in (w.rain_windows_today or [])[:3]
        )
        d0 = w.daily[0] if w.daily else None
        # Klasifikasi dataran dari elevasi Open-Meteo (klasifikasi yang sama
        # dengan generator roadmap + tag elevation master_plants).
        band_label = ""
        if w.elevation is not None:
            band = (
                "dataran rendah (hangat, tropis)" if w.elevation < 300
                else "dataran sedang (sejuk)" if w.elevation <= 700
                else "dataran tinggi (dingin)"
            )
            band_label = f"- Dataran: {band}, elevasi ~{w.elevation:.0f} mdpl\n"
        header = (
            f"LOKASI USER: {loc_name}\n" if loc_name else ""
        )
        return (
            f"{header}CUACA DI LOKASI USER HARI INI:\n"
            f"{band_label}"
            f"- Kondisi: {w.weather_condition} | Suhu rata-rata {w.avg_temperature:.0f}C\n"
            + (f"- Hari ini: min {d0.temperature_min:.0f}C max {d0.temperature_max:.0f}C, "
               f"probabilitas hujan {d0.precipitation_probability:.0f}%" if d0 else "")
            + (f"\n- Jendela hujan hari ini: {rain_today}" if rain_today else "\n- Tidak ada jendela hujan signifikan hari ini")
        )
    except Exception:
        return ""


def detect_discussed_plant(question: str) -> str | None:
    """Ekstrak nama tanaman yang disebut user dari pertanyaan (heuristik
    sederhana; pencocokan final dilakukan di nama master_plants)."""
    # Dipakai router AI untuk mencocokkan ke daftar nama tanaman user.
    return None if _GENERIC_REF_RE.fullmatch((question or "").strip()) else None
