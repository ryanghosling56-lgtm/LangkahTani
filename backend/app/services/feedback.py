"""
LangkahTani Backend - App Feedback Service (Tahap 31)
=====================================================
Mekanisme popup rating kontekstual:

  - Event keberhasilan (tugas selesai, simpan analisis AI, tanaman
    pertama, onboarding selesai, ambang aktivitas) dicatat di
    user_feedback_state.event_count.
  - Backend memutuskan apakah popup boleh tampil:
      * user SUDAH memberi rating        -> tidak pernah lagi
      * "Nanti saja" (deferred_until)    -> tunda sampai waktu itu
      * cooldown 30 hari sejak prompt     -> tunda dulu
      * trigger langsung (aksi berhasil)  -> tampil
      * ambang aktivitas                  -> tampil bila event_count cukup
  - Penyimpanan rating: SATU baris per user (UNIQUE user_id) —
    pengiriman ganda ditolak di level database.

KEAMANAN: service ini memakai service-role client (bypass RLS), jadi
SETIAP query wajib memfilter user_id dari token yang terverifikasi
(dilakukan di router via get_current_user + cek ownership di sini).
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from .supabase import get_supabase

# --- Konfigurasi mekanisme popup -------------------------------
PROMPT_COOLDOWN_DAYS = 30   # maksimal satu prompt / 30 hari
DEFER_DAYS = 14             # "Nanti saja" -> tunda 14 hari
ACTIVITY_THRESHOLD = 3      # minimal event keberhasilan sebelum
                            # prompt "activity_threshold" boleh tampil

# Trigger yang langsung memicu popup (aksi berhasil spesifik)
DIRECT_TRIGGERS = {
    "task_completed",
    "ai_analysis_saved",
    "first_plant_added",
    "onboarding_completed",
}

# Sumber yang dianggap memicu prompt kumulatif
THRESHOLD_TRIGGER = "activity_threshold"


class FeedbackAlreadySubmitted(ValueError):
    """User sudah pernah mengirim rating (anti pengiriman ganda)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_ts(value) -> Optional[datetime]:
    """ISO string dari Supabase -> datetime aware UTC (None bila kosong)."""
    if not value:
        return None
    try:
        s = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


# ============================================================
# STATE
# ============================================================
def _load_state(user_id: str) -> dict:
    """Baris state milik user; dict default bila belum ada."""
    supabase = get_supabase()
    res = (
        supabase.table("user_feedback_state")
        .select("*")
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    row = res.data if res and res.data else None
    if row:
        return row
    return {
        "user_id": user_id,
        "event_count": 0,
        "prompt_count": 0,
        "last_prompt_at": None,
        "deferred_until": None,
    }


def _save_state(user_id: str, state: dict) -> None:
    """Upsert state (kolom teknis yang berubah saja)."""
    supabase = get_supabase()
    payload = {
        "user_id": user_id,
        "event_count": int(state.get("event_count") or 0),
        "prompt_count": int(state.get("prompt_count") or 0),
        "last_prompt_at": state.get("last_prompt_at"),
        "deferred_until": state.get("deferred_until"),
    }
    supabase.table("user_feedback_state").upsert(payload).execute()


def _has_submitted(user_id: str) -> bool:
    supabase = get_supabase()
    res = (
        supabase.table("app_feedback")
        .select("id")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return bool(res.data)


# ============================================================
# EVENT (keputusan popup)
# ============================================================
def record_event(user_id: str, source: str) -> tuple[bool, str, dict]:
    """
    Catat satu event keberhasilan & putuskan apakah popup tampil.

    Returns: (show_popup, reason, state)
      reason: ok | already_submitted | deferred | cooldown | below_threshold
    """
    state = _load_state(user_id)

    # 1. Sudah pernah rating -> tidak pernah diminta lagi
    if _has_submitted(user_id):
        return False, "already_submitted", state

    now = _now()

    # 2. "Nanti saja" -> tunda permintaan berikutnya
    deferred_until = _parse_ts(state.get("deferred_until"))
    if deferred_until and now < deferred_until:
        return False, "deferred", state

    # 3. Cooldown 30 hari sejak prompt terakhir
    last_prompt = _parse_ts(state.get("last_prompt_at"))
    if last_prompt and (now - last_prompt) < timedelta(days=PROMPT_COOLDOWN_DAYS):
        return False, "cooldown", state

    # 4. Hitung event (ambang aktivitas)
    event_count = int(state.get("event_count") or 0) + 1
    state["event_count"] = event_count

    # 5. Keputusan tampil
    if source in DIRECT_TRIGGERS:
        show = True
        reason = "ok"
    elif source == THRESHOLD_TRIGGER:
        # Prompt kumulatif baru sah bila ambang aktivitas tercapai
        if event_count >= ACTIVITY_THRESHOLD:
            show, reason = True, "ok"
        else:
            show, reason = False, "below_threshold"
    else:
        # Sumber tak dikenal (harusnya ditolak skema) — tidak tampil
        show, reason = False, "below_threshold"

    # 6. Catat prompt bila tampil (dasar cooldown berikutnya)
    if show:
        state["prompt_count"] = int(state.get("prompt_count") or 0) + 1
        state["last_prompt_at"] = now.isoformat()
        state["deferred_until"] = None  # prompt baru -> tunda lama selesai

    _save_state(user_id, state)
    return show, reason, state


def defer_prompt(user_id: str) -> Optional[str]:
    """
    "Nanti saja" -> tunda permintaan berikutnya DEFER_DAYS hari.
    Returns deferred_until ISO string.
    """
    state = _load_state(user_id)
    until = _now() + timedelta(days=DEFER_DAYS)
    state["deferred_until"] = until.isoformat()
    _save_state(user_id, state)
    return until.isoformat()


# ============================================================
# SUBMIT (simpan rating)
# ============================================================
def submit_feedback(
    user_id: str,
    rating: int,
    comment: Optional[str] = None,
    category: str = "umum",
    source: str = "manual",
) -> dict:
    """
    Simpan penilaian user (SATU kali seumur hidup akun).

    Raises:
        FeedbackAlreadySubmitted: user sudah pernah mengirim rating.
        RuntimeError: insert gagal.
    """
    supabase = get_supabase()

    # Anti pengiriman ganda (check dulu -> pesan 409 yang jelas;
    # UNIQUE user_id tetap jadi pengaman terakhir pada race)
    if _has_submitted(user_id):
        raise FeedbackAlreadySubmitted(
            "Anda sudah pernah mengirim penilaian. Terima kasih!"
        )

    row = {
        "user_id": user_id,
        "rating": int(rating),
        "category": category,
        "comment": comment,
        "source": source,
    }
    try:
        ins = supabase.table("app_feedback").insert(row).execute()
    except Exception as e:  # noqa: BLE001
        # Race dengan UNIQUE user_id -> anggap sudah pernah kirim
        if "duplicate key" in str(e).lower() or "23505" in str(e):
            raise FeedbackAlreadySubmitted(
                "Anda sudah pernah mengirim penilaian. Terima kasih!"
            ) from e
        raise
    if not ins.data:
        raise RuntimeError("Gagal menyimpan penilaian")

    # Setelah rating terkirim, bersihkan state prompt (tidak perlu lagi)
    state = _load_state(user_id)
    state["deferred_until"] = None
    _save_state(user_id, state)

    return ins.data[0]


# ============================================================
# STATE PUBLIK (untuk popup & akses manual)
# ============================================================
def get_public_state(user_id: str) -> dict:
    """Status feedback user untuk GET /feedback/state."""
    supabase = get_supabase()
    res = (
        supabase.table("app_feedback")
        .select("rating, created_at")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    row = res.data[0] if res.data else None

    state = _load_state(user_id)
    now = _now()
    deferred_until = _parse_ts(state.get("deferred_until"))
    last_prompt = _parse_ts(state.get("last_prompt_at"))
    cooldown_active = bool(
        last_prompt and (now - last_prompt) < timedelta(days=PROMPT_COOLDOWN_DAYS)
    )

    return {
        "has_submitted": row is not None,
        "last_rating": row.get("rating") if row else None,
        "prompt_count": int(state.get("prompt_count") or 0),
        "deferred_until": _iso(deferred_until),
        "cooldown_active": cooldown_active,
    }
