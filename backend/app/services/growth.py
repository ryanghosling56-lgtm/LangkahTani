"""
LangkahTani Backend - Growth Visualization Service (T30)
========================================================
Berisi dua hal:

1. FUNGSI MURNI (tanpa I/O, mudah diuji):
   - `estimate_day_number()`  : MENIRU rumus `getDayNumber()` di
     `frontend/composables/useDashboard.ts` (hari efektif = tanggal tanam
     -> hari ini, dikurangi total hari dijeda; minimal 1).
   - `estimate_phase()`       : roadmap TANAMAN INI (bukan jadwal universal)
     -> nomor fase pada hari ke-N.
   Keduanya murni & idempoten: dipakai ulang saat refresh/render ulang dan
   tidak pernah menulis ke user_crops, jadi TIDAK ADA auto-maju fase.

2. AKSES DATA (service-role client, jadi SETIAP query wajib memfilter
   user_id dari token yang sudah diverifikasi - sama seperti services/harvest.py).

KONSEKUENSI DENGAN LOGIKA EXISTING (tidak diubah):
   - Roadmap, tugas harian, achievement, dan siklus panen memakai
     user_crops + crop_roadmaps apa adanya.
   - Tidak ada data pertumbuhan fiktif: metrik yang tidak dicatat user
     selalu NULL (bukan 0).
"""

from __future__ import annotations

from datetime import datetime, timezone, date
from typing import Optional, Any

from .supabase import get_supabase

# Nilai valid untuk jenis pengukuran batang/kanopi (sinkron dgn schema).
CANOPY_MEASURE_TYPES = {"canopy_width", "stem_diameter"}

# Folder di bucket 'content' untuk foto dokumentasi user (migrasi 052).
GROWTH_PHOTO_FOLDER = "growth-logs"


# ============================================================
# 1. FUNGSI MURNI (tanpa I/O)
# ============================================================
def _as_datetime(value: Any) -> Optional[datetime]:
    """Parse timestamp dari PostgREST (string ISO atau datetime)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def estimate_day_number(
    planted_at: Any,
    created_at: Any = None,
    *,
    status: str = "growing",
    paused_at: Any = None,
    paused_days: int = 0,
    now: Optional[datetime] = None,
) -> int:
    """
    Hari ke- tanaman (1-based), cermin `getDayNumber()` frontend.

    Rumus (SAMA dengan frontend, lihat komentar di useDashboard.ts):
        anchor   = paused_at bila status='paused' dan paused_at ada, else now
        elapsed  = floor((anchor - tanggal_tanam) / 1 hari)
        efektif  = max(0, elapsed - paused_days)
        return   = max(1, efektif + 1)

    `planted_at` dikosongkan -> jatuh ke `created_at` (perilaku sama dgn
    frontend). Tanpa keduanya -> hari ke-1.
    """
    anchor = now or datetime.now(timezone.utc)
    if status == "paused":
        p = _as_datetime(paused_at)
        if p:
            anchor = p

    ref = _as_datetime(planted_at) or _as_datetime(created_at)
    if ref is None:
        return 1

    try:
        prior = int(paused_days or 0)
    except (TypeError, ValueError):
        prior = 0

    elapsed_days = (anchor - ref).days
    effective_days = max(0, elapsed_days - prior)
    return max(1, effective_days + 1)


def estimate_phase(
    phases: Optional[list[dict]],
    day_number: int,
) -> Optional[dict]:
    """
    Fase roadmap yang aktif pada hari ke- N.

    ATURAN (identik dgn `getCurrentPhase()` frontend, supaya kartu, modal,
    dan tugas harian tidak pernah berbeda):
      - fase pertama yang memuat day_number (start_day..end_day)
      - lewat semua fase -> fase TERAKHIR
      - sebelum fase pertama -> fase PERTAMA
    Tidak ada ambang persentase: "progress 51%" TIDAK pernah dipakai sebagai
    bukti fase (lihat juga classify_stage di frontend/utils/plantPhases.ts).
    """
    if not phases:
        return None
    ordered = sorted(phases, key=lambda p: (p.get("phase") or 0, p.get("start_day") or 0))
    for phase in ordered:
        start = phase.get("start_day")
        end = phase.get("end_day")
        if start is None or end is None:
            continue
        if day_number >= start and day_number <= end:
            return phase
    last = ordered[-1]
    last_end = last.get("end_day")
    if last_end is not None and day_number > last_end:
        return last
    return ordered[0]


def summarize_metrics(logs: list[dict]) -> dict:
    """
    Ringkasan metrik dari catatan yang ada.

    PENTING: kalau tidak ada catatan -> dict KOSONG (bukan nol semua).
    "Belum dicatat" dan "tercatat 0" harus terlihat berbeda di UI.
    """
    if not logs:
        return {}

    chronological = sorted(logs, key=lambda r: str(r.get("recorded_at") or ""))
    latest = chronological[-1]
    previous = chronological[-2] if len(chronological) > 1 else None

    def _delta(field: str):
        if previous is None:
            return None
        a = previous.get(field)
        b = latest.get(field)
        if a is None or b is None:
            return None
        try:
            return round(float(b) - float(a), 2)
        except (TypeError, ValueError):
            return None

    def _count(field: str) -> int:
        return sum(1 for r in chronological if r.get(field) is not None)

    return {
        "height_cm": latest.get("height_cm"),
        "leaf_count": latest.get("leaf_count"),
        "canopy_width_cm": latest.get("canopy_width_cm"),
        "canopy_measure_type": latest.get("canopy_measure_type"),
        "height_delta_cm": _delta("height_cm"),
        "leaf_count_delta": _delta("leaf_count"),
        "canopy_width_delta_cm": _delta("canopy_width_cm"),
        "watering_volume_ml": latest.get("watering_volume_ml"),
        "watering_frequency": latest.get("watering_frequency"),
        "fertilizer_type": latest.get("fertilizer_type"),
        "fertilizer_dose": latest.get("fertilizer_dose"),
        "condition_status": latest.get("condition_status"),
        "leaf_color": latest.get("leaf_color"),
        "symptoms": latest.get("symptoms"),
        "recorded_field_count": sum(
            1 for f in (
                "height_cm", "leaf_count", "canopy_width_cm", "watering_volume_ml",
                "fertilizer_type", "condition_status", "leaf_color", "symptoms",
                "description", "photo_url",
            ) if latest.get(f) is not None
        ),
        "measured_fields": {
            "height_cm": _count("height_cm"),
            "leaf_count": _count("leaf_count"),
            "canopy_width_cm": _count("canopy_width_cm"),
        },
        "log_count": len(chronological),
        "first_recorded_at": chronological[0].get("recorded_at"),
        "latest_recorded_at": latest.get("recorded_at"),
    }


def infer_location_kind(media_tanam: Optional[str], location_name: Optional[str]) -> str:
    """
    Indoor/outdoor - ESTIMASI lemah dari data yang ada, selalu diberikan
    label "perkiraan" di UI. Tidak ada kolom indoor/outdoor di user_crops,
    jadi kita tidak mengarang kepastian.
    """
    haystack = f"{media_tanam or ''} {location_name or ''}".lower()
    if any(k in haystack for k in ("indoor", "dalam rumah", "dalam ruangan", "kamar", "balkon indoor")):
        return "indoor"
    if any(k in haystack for k in ("outdoor", "taman", "lapangan", "halaman", "balkon", "sawah", "kebun")):
        return "outdoor"
    return "unknown"


def _phase_description(phase: Optional[dict]) -> Optional[str]:
    """Deskripsi fase dari data roadmap yang sudah ada (tanpa data baru)."""
    if not phase:
        return None
    for key in ("summary", "description"):
        value = phase.get(key)
        if value:
            return str(value)[:400]
    tasks = phase.get("tasks") or []
    tips = phase.get("tips") or []
    parts: list[str] = []
    if tasks:
        parts.append("Tugas: " + ", ".join(str(t) for t in tasks[:3]))
    if tips:
        parts.append("Tips: " + ", ".join(str(t) for t in tips[:2]))
    return " • ".join(parts) or None


# ============================================================
# 2. AKSES DATA
# ============================================================
def get_crop_for_user(crop_id: str, user_id: str) -> Optional[dict]:
    """Tanaman milik user (bukan milik -> None). Memuat master_plants."""
    supabase = get_supabase()
    res = (
        supabase.table("user_crops")
        .select("*, master_plants(id, name, scientific_name, image_url, category, "
                "growth_duration_days, phase_images)")
        .eq("id", crop_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def get_active_roadmap(crop_id: str, user_id: str) -> Optional[dict]:
    supabase = get_supabase()
    res = (
        supabase.table("crop_roadmaps")
        .select("id, roadmap_data, status, created_at")
        .eq("crop_id", crop_id)
        .eq("user_id", user_id)
        .eq("status", "active")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def list_growth_logs(
    user_id: str,
    crop_id: str,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict], int]:
    supabase = get_supabase()
    res = (
        supabase.table("growth_logs")
        .select("*", count="exact")
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .order("recorded_at", desc=True)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return res.data or [], res.count or 0


def get_growth_log(log_id: str, user_id: str, crop_id: str) -> Optional[dict]:
    supabase = get_supabase()
    res = (
        supabase.table("growth_logs")
        .select("*")
        .eq("id", log_id)
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def insert_growth_log(user_id: str, crop_id: str, payload: dict) -> Optional[dict]:
    supabase = get_supabase()
    res = (
        supabase.table("growth_logs")
        .insert({**payload, "user_id": user_id, "user_crop_id": crop_id})
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def update_growth_log(log_id: str, user_id: str, crop_id: str, patch: dict) -> Optional[dict]:
    """Patch akan mengembalikan baris; filter owner DI query (bukan sesudah)."""
    if not patch:
        return get_growth_log(log_id, user_id, crop_id)
    supabase = get_supabase()
    res = (
        supabase.table("growth_logs")
        .update(patch)
        .eq("id", log_id)
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def delete_growth_log(log_id: str, user_id: str, crop_id: str) -> bool:
    supabase = get_supabase()
    res = (
        supabase.table("growth_logs")
        .delete()
        .eq("id", log_id)
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .execute()
    )
    return bool(res.data)


# --- Status fase -------------------------------------------------------------
def get_phase_status(crop_id: str, user_id: str) -> Optional[dict]:
    supabase = get_supabase()
    res = (
        supabase.table("plant_phase_status")
        .select("*")
        .eq("user_crop_id", crop_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def upsert_phase_status(
    user_id: str,
    crop_id: str,
    *,
    phase_number: int,
    phase_name: Optional[str],
    estimated_phase_number: Optional[int],
    estimated_phase_name: Optional[str],
    basis_day_number: Optional[int],
    note: Optional[str] = None,
) -> dict:
    """Konfirmasi/koreksi fase -> satu baris status (upsert, bukan history)."""
    supabase = get_supabase()
    now_iso = datetime.now(timezone.utc).isoformat()

    # Baca status SEBELUM ditulis: dari_phase harus fase lama, kalau tidak
    # jejak audit selalu kosong (dan konfirmasi ulang fase yang sama akan
    # menumpuk event palsu).
    previous = get_phase_status(crop_id, user_id)
    from_phase = (previous or {}).get("phase_number")

    row = {
        "user_id": user_id,
        "user_crop_id": crop_id,
        "phase_number": phase_number,
        "phase_name": phase_name,
        "source": "user_confirmed",
        "estimated_phase_number": estimated_phase_number,
        "estimated_phase_name": estimated_phase_name,
        "basis_day_number": basis_day_number,
        "confirmed_at": now_iso,
        "confirmed_by": user_id,
    }
    res = (
        supabase.table("plant_phase_status")
        .upsert(row, on_conflict="user_crop_id")
        .execute()
    )
    rows = res.data or []
    if not rows:
        raise ValueError("Gagal menyimpan konfirmasi fase")
    stored = rows[0]

    # Jejak audit (append-only) - hanya bila fase benar-benar BERUBAH, supaya
    # refresh/konfirmasi ulang fase yang sama tidak menumpuk event.
    if from_phase != phase_number:
        action = "corrected" if from_phase is not None else "confirmed"
        supabase.table("plant_phase_events").insert({
            "user_id": user_id,
            "user_crop_id": crop_id,
            "from_phase_number": from_phase,
            "to_phase_number": phase_number,
            "to_phase_name": phase_name,
            "estimated_phase_number": estimated_phase_number,
            "action": action,
            "source": "user_confirmed",
            "note": note,
        }).execute()
    return stored


def clear_phase_status(crop_id: str, user_id: str, estimated_phase_number: Optional[int],
                       estimated_phase_name: Optional[str]) -> None:
    """Kembali ke estimasi sistem (hapus konfirmasi) + catat jejak reset."""
    supabase = get_supabase()
    previous = get_phase_status(crop_id, user_id)
    supabase.table("plant_phase_status").delete().eq("user_crop_id", crop_id).eq("user_id", user_id).execute()
    supabase.table("plant_phase_events").insert({
        "user_id": user_id,
        "user_crop_id": crop_id,
        "from_phase_number": (previous or {}).get("phase_number"),
        "to_phase_number": estimated_phase_number,
        "to_phase_name": estimated_phase_name,
        "estimated_phase_number": estimated_phase_number,
        "action": "reset_to_estimate",
        "source": "system_estimate",
        "note": None,
    }).execute()


def list_phase_events(user_id: str, crop_id: str, limit: int = 50,
                     offset: int = 0) -> tuple[list[dict], int]:
    supabase = get_supabase()
    res = (
        supabase.table("plant_phase_events")
        .select("*", count="exact")
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return res.data or [], res.count or 0


# ============================================================
# 3. AGREGAT
# ============================================================
def build_growth_payload(
    crop: dict,
    roadmap: Optional[dict],
    logs: list[dict],
    phase_status: Optional[dict],
) -> dict:
    """
    Rakit respons yang dipakai kartu Kebun Saya DAN modal Detail Progress
    Tanaman -> keduanya tidak mungkin menampilkan fase berbeda.
    """
    plant = crop.get("master_plants") or {}
    roadmap_data = (roadmap or {}).get("roadmap_data") or {}
    phases = roadmap_data.get("phases") or []

    day_number = estimate_day_number(
        crop.get("planted_at"),
        crop.get("created_at"),
        status=crop.get("status") or "growing",
        paused_at=crop.get("paused_at"),
        paused_days=crop.get("paused_days") or 0,
    )
    estimated = estimate_phase(phases, day_number)
    estimated_number = estimated.get("phase") if estimated else None
    estimated_name = estimated.get("name") if estimated else None

    status_phase_number = (phase_status or {}).get("phase_number")
    status_phase_name = (phase_status or {}).get("phase_name")
    source = (phase_status or {}).get("source") or "system_estimate"

    if source == "user_confirmed" and status_phase_number is not None:
        current_number = status_phase_number
        current_name = status_phase_name or estimated_name
    else:
        current_number = estimated_number
        current_name = estimated_name
        source = "system_estimate"

    # Fase yang sedang ditampilkan = fase AKTIF berdasarkan nomor efektif.
    current_phase = None
    for p in phases:
        if p.get("phase") == current_number:
            current_phase = p
            break

    total_days = roadmap_data.get("total_duration_days") or plant.get("growth_duration_days")
    progress = None
    remaining = None
    if total_days:
        progress = max(0, min(100, round(day_number / float(total_days) * 100)))
        remaining = max(0, int(total_days) - day_number)

    phase_images = plant.get("phase_images") or {}
    if not isinstance(phase_images, dict):
        phase_images = {}

    ordered_logs = sorted(
        logs, key=lambda r: str(r.get("recorded_at") or ""), reverse=True
    )

    return {
        "plant_id": plant.get("id") or crop.get("plant_id"),
        "plant_name": plant.get("name") or "Tanaman",
        "scientific_name": plant.get("scientific_name"),
        "planting_date": crop.get("planted_at"),
        "media_tanam": crop.get("media_tanam"),
        "location_name": crop.get("location_name"),
        "location_kind": infer_location_kind(crop.get("media_tanam"), crop.get("location_name")),
        "crop_status": crop.get("status"),
        "current_phase": current_number,
        "current_phase_name": current_name,
        "phase_source": source,
        "phase_description": _phase_description(current_phase),
        "estimated_phase": estimated_number,
        "estimated_phase_name": estimated_name,
        "estimated_phase_differs": bool(
            source == "user_confirmed" and estimated_number is not None
            and estimated_number != current_number
        ),
        "phase_confirmed_at": (phase_status or {}).get("confirmed_at"),
        "age_days": day_number,
        "progress_percent": progress,
        "remaining_days": remaining,
        "total_duration_days": int(total_days) if total_days else None,
        "phases": [
            {
                "phase": p.get("phase"),
                "name": p.get("name"),
                "start_day": p.get("start_day"),
                "end_day": p.get("end_day"),
                "duration_days": p.get("duration_days"),
                "tips": p.get("tips") or [],
                "tasks": p.get("tasks") or [],
            }
            for p in sorted(phases, key=lambda x: (x.get("phase") or 0))
        ],
        "latest_log": ordered_logs[0] if ordered_logs else None,
        "metrics": summarize_metrics(ordered_logs),
        "growth_logs": ordered_logs,
        "growth_log_total": len(ordered_logs),
        # "Belum ada pengukuran" != "tercatat": dipakai untuk empty state
        # + CTA tambah catatan pertama.
        "has_measurements": any(
            row.get(f) is not None
            for row in ordered_logs
            for f in ("height_cm", "leaf_count", "canopy_width_cm", "photo_url")
        ),
        "phase_images": phase_images,
    }


def _observed_on(value: Any) -> Optional[date]:
    dt = _as_datetime(value)
    return dt.date() if dt else None


# ============================================================
# Analisis Tanaman (AI) — riwayat terpisah, SATU foto = SATU baris
# ============================================================
def save_growth_analysis(
    user_id: str,
    crop_id: str,
    image_url: str,
    result: dict,
    user_note: Optional[str] = None,
) -> Optional[dict]:
    """Simpan hasil analisis sebagai entri riwayat baru (is_confirmed=False)."""
    supabase = get_supabase()
    phase_estimate = result.get("phase_estimate") or {}
    detected = result.get("plant_detected") or {}
    payload = {
        "user_id": user_id,
        "user_crop_id": crop_id,
        "photo_url": image_url,
        "headline": result.get("headline"),
        "overall_condition": result.get("overall_condition"),
        "confidence": result.get("confidence"),
        "photo_quality": result.get("photo_quality"),
        "needs_better_photo": bool(result.get("needs_better_photo")),
        "phase_estimate_name": phase_estimate.get("phase_name"),
        "plant_detected_name": detected.get("name"),
        "result": result,
        "model_used": result.get("model_used"),
        "analysis_duration_ms": result.get("analysis_duration_ms"),
        "user_note": user_note,
        "is_confirmed": False,
    }
    row = supabase.table("growth_analyses").insert(payload).execute().data
    return row[0] if row else None


def get_growth_analysis(analysis_id: str, user_id: str, crop_id: str) -> Optional[dict]:
    """Baca SATU analisis milik user (tanaman harus cocok). Lalu 404."""
    supabase = get_supabase()
    res = (
        supabase.table("growth_analyses")
        .select("*")
        .eq("id", analysis_id)
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def list_growth_analyses(
    user_id: str, crop_id: str, limit: int = 20, offset: int = 0
) -> tuple[list[dict], int]:
    """Riwayat analisis terbaru (terpisah dari growth_logs)."""
    supabase = get_supabase()
    q = supabase.table("growth_analyses").select("*", count="exact").eq("user_id", user_id).eq("user_crop_id", crop_id)
    rows = (
        q.order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return rows.data or [], (rows.count or 0)


def update_growth_analysis(
    analysis_id: str, user_id: str, crop_id: str, patch: dict
) -> Optional[dict]:
    """Konfirmasi hasil / perbarui catatan tinjauan (ALENYA baris milik user)."""
    supabase = get_supabase()
    allowed = {k: patch[k] for k in ("is_confirmed", "user_note") if k in patch}
    if "is_confirmed" in allowed:
        allowed["confirmed_at"] = (
            datetime.now(timezone.utc).isoformat() if allowed["is_confirmed"] else None
        )
    if not allowed:
        return get_growth_analysis(analysis_id, user_id, crop_id)
    res = (
        supabase.table("growth_analyses")
        .update(allowed)
        .eq("id", analysis_id)
        .eq("user_id", user_id)
        .eq("user_crop_id", crop_id)
        .execute()
    )
    return res.data[0] if res.data else None


def delete_growth_analysis(analysis_id: str, user_id: str, crop_id: str) -> Optional[dict]:
    """Hapus analisis. Kembalikan baris (untuk membersihkan foto storage)."""
    supabase = get_supabase()
    existing = get_growth_analysis(analysis_id, user_id, crop_id)
    if not existing:
        return None
    supabase.table("growth_analyses").delete().eq("id", analysis_id).eq(
        "user_id", user_id
    ).eq("user_crop_id", crop_id).execute()
    return existing


def extract_storage_path(image_url: str, bucket: str = "plant-scans") -> Optional[str]:
    """'/storage/v1/object/public/{bucket}/{path}' -> 'path' (untuk hapus foto)."""
    if not image_url or not bucket:
        return None
    marker = f"/object/public/{bucket}/"
    idx = image_url.find(marker)
    if idx == -1:
        return None
    return image_url[idx + len(marker):].strip() or None


def remove_storage_object(image_url: str, bucket: str = "plant-scans") -> bool:
    """Hapus foto analisis dari storage (best-effort, service role)."""
    path = extract_storage_path(image_url, bucket)
    if not path:
        return False
    try:
        supabase = get_supabase()
        supabase.storage.from_(bucket).remove([path])
        return True
    except Exception:
        return False
