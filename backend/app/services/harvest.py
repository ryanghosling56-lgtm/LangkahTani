"""
LangkahTani Backend - Harvest & Achievement Service
====================================================
Fitur HARVEST (additive):
  - Catat hasil panen -> harvest_records (HISTORIS, 1 tanaman boleh
    punya BANYAK record panen).
  - Tanaman yang dipanen -> user_crops.status = 'harvested' (status
    lifecycle existing yang sama dengan finalizeCompletedCrop frontend).
  - Setelah harvest tersimpan -> evaluasi achievement dari data REAL
    user (bukan counter palsu). Achievement yang sudah terbuka tidak
    pernah hilang.

KEAMANAN: service ini memakai service-role client (bypass RLS), jadi
SETIAP query wajib memfilter user_id dari token yang terverifikasi
(di lakukan di router via get_current_user + cek ownership di sini).
"""

from typing import Optional
from concurrent.futures import ThreadPoolExecutor

from .supabase import get_supabase

# [T21 §5/§6] Pool untuk MENJALANKAN query independen SECARA BERSAMAAN.
# Tiap thread memanggil get_supabase() SENDIRI (client thread-local —
# klien supabase-py shared tidak aman antar-thread di Windows).
# Dipakai evaluasi achievement: 5-7 query sekensial x RTT ~300ms ke
# Supabase cloud = ~2 detik; diparalelkan jadi ~1-2 RTT.
_ach_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="ach")


def _parallel(*fns):
    """Jalankan fungsi-fungsi sinkron paralel, kembalikan hasil urut.
    Exception diteruskan persis seperti jalur sekensial."""
    futs = [_ach_pool.submit(f) for f in fns]
    return [f.result() for f in futs]

# Nilai valid sesuai kontrak form frontend (migrasi 036)
VALID_UNITS = {"kg", "g", "buah", "ikat"}
VALID_QUALITIES = {"baik", "cukup", "kurang"}

# Status tanaman yang boleh dipanen (aktif). 'harvested' tidak boleh
# dipanen lagi; 'failed' memang bukan panen.
HARVESTABLE_STATUSES = {"planned", "growing", "paused"}


# ============================================================
# READ
# ============================================================
def get_harvests(
    user_id: str,
    crop_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict], int]:
    """
    Riwayat panen milik SATU user (terbaru dulu), dengan info tanaman
    (nama + foto) dari user_crops -> master_plants.
    Returns: (rows, total)
    """
    supabase = get_supabase()

    base = (
        supabase.table("harvest_records")
        .select(
            "*, user_crops!inner(id, plant_id, planted_at, master_plants(name, image_url))",
            count="exact",
        )
        .eq("user_id", user_id)
    )
    if crop_id:
        base = base.eq("user_crop_id", crop_id)

    res = (
        base.order("harvest_date", desc=True)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    total = res.count or 0
    rows = []
    for r in res.data or []:
        crop = r.pop("user_crops", None) or {}
        plant = crop.get("master_plants") or {}
        rows.append(
            {
                **r,
                "plant_name": plant.get("name"),
                "plant_image_url": plant.get("image_url"),
                "planted_at": crop.get("planted_at"),
            }
        )
    return rows, total


def get_harvest(harvest_id: str, user_id: str) -> Optional[dict]:
    """Satu record panen; None kalau bukan milik user ini (anti-bocor)."""
    supabase = get_supabase()
    res = (
        supabase.table("harvest_records")
        .select(
            "*, user_crops!inner(id, user_id, plant_id, planted_at, master_plants(name, image_url))"
        )
        .eq("id", harvest_id)
        .execute()
    )
    rows = res.data or []
    if not rows:
        return None
    r = rows[0]
    crop = r.pop("user_crops", None) or {}
    # OWNERSHIP CHECK (RLS tidak berlaku untuk service-role)
    if crop.get("user_id") != user_id and r.get("user_id") != user_id:
        return None
    plant = crop.get("master_plants") or {}
    return {
        **r,
        "plant_name": plant.get("name"),
        "plant_image_url": plant.get("image_url"),
        "planted_at": crop.get("planted_at"),
    }


# ============================================================
# CREATE
# ============================================================
def create_harvest(
    user_id: str,
    user_crop_id: str,
    harvest_date: str,
    quantity: float,
    unit: str,
    quality: str,
    notes: Optional[str] = None,
    photo_url: Optional[str] = None,
) -> tuple[dict, list[dict]]:
    """
    Catat hasil panen:
      1. Validasi tanaman milik user ini (ownership) — WAJIB sebelum insert.
      2. Insert harvest_record (riwayat tetap ada walau tanaman selesai).
      3. Tanaman aktif -> status 'harvested' (status lifecycle existing).
         Tanaman 'harvested'/'failed' tidak diubah lagi.
      4. Evaluasi achievement -> return daftar yang BARU terbuka.

    Raises:
        ValueError: tanaman tidak ditemukan / bukan milik user / status
                    tidak bisa dipanen.
    """
    supabase = get_supabase()

    # 1. Ownership + validasi status
    crop_res = (
        supabase.table("user_crops")
        .select("id, user_id, plant_id, status")
        .eq("id", user_crop_id)
        .maybe_single()
        .execute()
    )
    crop = crop_res.data if crop_res and crop_res.data else None
    if not crop or crop.get("user_id") != user_id:
        raise ValueError("Tanaman tidak ditemukan")
    if crop.get("status") not in HARVESTABLE_STATUSES:
        raise ValueError("Tanaman ini tidak dalam status yang bisa dipanen")

    # 2. Insert riwayat panen
    row = {
        "user_id": user_id,
        "user_crop_id": user_crop_id,
        "plant_id": crop.get("plant_id"),
        "harvest_date": harvest_date,
        "quantity": quantity,
        "unit": unit,
        "quality": quality,
        "notes": (notes or "").strip() or None,
        "photo_url": photo_url,
    }
    ins = supabase.table("harvest_records").insert(row).execute()
    if not ins.data:
        raise RuntimeError("Gagal menyimpan hasil panen")
    record = ins.data[0]

    # 3. Tutup siklus tanaman: growing/planned/paused -> harvested
    #    (sekali saja; guard status agar tidak menimpa nilai lain)
    if crop.get("status") in HARVESTABLE_STATUSES:
        supabase.table("user_crops").update({"status": "harvested"}).eq(
            "id", user_crop_id
        ).eq("user_id", user_id).in_(
            "status", list(HARVESTABLE_STATUSES)
        ).execute()

    # 4. Achievement
    unlocked = evaluate_achievements(user_id)
    return record, unlocked


# ============================================================
# UPDATE / DELETE
# ============================================================
def update_harvest(harvest_id: str, user_id: str, patch: dict) -> Optional[dict]:
    """Edit catatan panen milik sendiri. None = tidak ditemukan / bukan milikmu."""
    supabase = get_supabase()
    # Ownership check dulu (service-role bypass RLS)
    existing = (
        supabase.table("harvest_records")
        .select("id, user_id")
        .eq("id", harvest_id)
        .maybe_single()
        .execute()
    )
    row = existing.data if existing and existing.data else None
    if not row or row.get("user_id") != user_id:
        return None

    clean = {k: v for k, v in patch.items() if v is not None}
    if not clean:
        return get_harvest(harvest_id, user_id)

    res = (
        supabase.table("harvest_records")
        .update(clean)
        .eq("id", harvest_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not res.data:
        return None
    return get_harvest(harvest_id, user_id)


def delete_harvest(harvest_id: str, user_id: str) -> bool:
    """Hapus catatan panen milik sendiri. Status tanaman TIDAK dikembalikan
    (riwayat siklus tetap harvested — konsisten, tidak mengubah lifecycle)."""
    supabase = get_supabase()
    existing = (
        supabase.table("harvest_records")
        .select("id, user_id")
        .eq("id", harvest_id)
        .maybe_single()
        .execute()
    )
    row = existing.data if existing and existing.data else None
    if not row or row.get("user_id") != user_id:
        return False

    res = (
        supabase.table("harvest_records")
        .delete()
        .eq("id", harvest_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(res.data)


# ============================================================
# ACHIEVEMENT
# ============================================================
def evaluate_achievements(user_id: str) -> list[dict]:
    """
    Evaluasi SEMUA achievement aktif untuk user dari data REAL:
      - jumlah tanaman (user_crops, semua status)
      - jumlah siklus selesai (status 'harvested')
      - jumlah tanaman aktif (planned/growing/paused)
      - jumlah record panen (harvest_records)
      - jumlah artikel unik dibaca (article_reads — migrasi 037)

    Idempotent: achievement yang sudah dimiliki dilewati (unique constraint
    juga melindungi dari race). Yang BARU terbuka dikembalikan untuk notifikasi.
    """
    supabase = get_supabase()

    # [T21 §5] 5 query READ independen dijalankan PARALEL (thread pool) —
    # perilaku & hasil identik dengan versi sekensial.
    def _q_crops():
        return (
            get_supabase().table("user_crops")
            .select("status")
            .eq("user_id", user_id)
            .execute()
            .data or []
        )

    def _q_harvest_count():
        return (
            get_supabase().table("harvest_records")
            .select("id", count="exact")
            .eq("user_id", user_id)
            .execute()
        )

    def _q_reads_count():
        # Artikel unik yang dibaca user (migrasi 037). Aman terhadap tabel
        # yang belum ada (PGRST205) -> dihitung 0, evaluasi tetap jalan.
        try:
            reads_res = (
                get_supabase().table("article_reads")
                .select("article_id", count="exact")
                .eq("user_id", user_id)
                .execute()
            )
            return reads_res.count or 0
        except Exception as e:
            if "PGRST205" in str(e) or "does not exist" in str(e).lower():
                print("[Harvest] article_reads belum ada (migrasi 037 belum dijalankan)")
            else:
                print(f"[Harvest] article_reads count error: {e}")
            return 0

    def _q_masters():
        return (
            get_supabase().table("achievements")
            .select("*")
            .eq("is_active", True)
            .order("sort_order")
            .execute()
            .data or []
        )

    def _q_owned():
        return (
            get_supabase().table("user_achievements")
            .select("achievement_id")
            .eq("user_id", user_id)
            .execute()
            .data or []
        )

    crops, harvest_res, articles_read, masters, owned_rows = _parallel(
        _q_crops, _q_harvest_count, _q_reads_count, _q_masters, _q_owned
    )

    total_crops = len(crops)
    completed = sum(1 for c in crops if c.get("status") == "harvested")
    active = sum(1 for c in crops if c.get("status") in HARVESTABLE_STATUSES)
    harvest_count = harvest_res.count or 0

    stats = {
        "first_crop": total_crops,
        "completed_lifecycle": completed,
        "first_harvest": harvest_count,
        "harvest_count": harvest_count,
        "active_crops": active,
        "completed_lifecycles": completed,
        "articles_read": articles_read,
    }

    owned = {r["achievement_id"] for r in owned_rows}

    unlocked_now: list[dict] = []
    for a in masters:
        if a["id"] in owned:
            continue
        if stats.get(a["condition_type"], 0) >= a["target"]:
            ins = (
                supabase.table("user_achievements")
                .insert({"user_id": user_id, "achievement_id": a["id"]})
                .execute()
            )
            if ins.data:
                unlocked_now.append(a)
    return unlocked_now


def get_achievements_for_user(user_id: str) -> list[dict]:
    """
    Semua achievement master + unlocked_at milik user (None = terkunci).
    Evaluasi dijalankan dulu agar achievement yang memenuhi syarat dari
    data lama (sebelum fitur ada) langsung terbuka saat halaman dibuka.
    """
    evaluate_achievements(user_id)

    # [T21 §5] 2 query READ terakhir paralel (hasil identik sekensial).
    def _q_masters():
        return (
            get_supabase().table("achievements")
            .select("*")
            .eq("is_active", True)
            .order("sort_order")
            .execute()
            .data or []
        )

    def _q_mine():
        return (
            get_supabase().table("user_achievements")
            .select("achievement_id, unlocked_at")
            .eq("user_id", user_id)
            .execute()
            .data or []
        )

    masters, mine_rows = _parallel(_q_masters, _q_mine)
    mine = {r["achievement_id"]: r["unlocked_at"] for r in mine_rows}

    return [
        {
            **a,
            "unlocked": a["id"] in mine,
            "unlocked_at": mine.get(a["id"]),
        }
        for a in masters
    ]


def get_read_summary(user_id: str) -> dict | None:
    """
    Ringkasan progress baca artikel untuk UI (tab Prestasi).
    Returns None bila tabel article_reads belum ada (migrasi 037 belum
    dijalankan) — frontend menyembunyikan panel progress-nya.
    """
    supabase = get_supabase()
    try:
        reads_res = (
            supabase.table("article_reads")
            .select("article_id", count="exact")
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as e:
        if "PGRST205" in str(e) or "does not exist" in str(e).lower():
            return None
        raise

    total = reads_res.count or 0

    # Target achievement baca berikutnya (yang belum terbuka)
    masters = (
        supabase.table("achievements")
        .select("id, name, target, condition_type")
        .eq("is_active", True)
        .eq("condition_type", "articles_read")
        .order("target")
        .execute()
        .data
        or []
    )
    owned_rows = (
        supabase.table("user_achievements")
        .select("achievement_id")
        .eq("user_id", user_id)
        .execute()
        .data
        or []
    )
    owned = {r["achievement_id"] for r in owned_rows}

    next_target = 0
    next_name = ""
    for a in masters:
        if a["id"] not in owned and a["target"] > total:
            next_target = a["target"]
            next_name = a["name"]
            break

    return {
        "total": total,
        "next_target": next_target,
        "next_achievement_name": next_name,
        "unlocked": bool(next_target == 0 and masters),
    }
