-- ============================================================
-- LangkahTani - Migration 019: Crop Lifecycle (pause & harvest)
-- ============================================================
-- 1. paused_at / paused_days: agar day counter "membeku" saat tanaman
--    dijeda (Pause/Resume), bukan terus berjalan.
-- 2. Partial unique index: 1 user hanya boleh punya 1 tanaman aktif
--    (growing/planned/paused) untuk plant_id yang sama.

-- =====================
-- 1. Kolom pause di user_crops
-- =====================
ALTER TABLE user_crops
  ADD COLUMN IF NOT EXISTS paused_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS paused_days INTEGER NOT NULL DEFAULT 0;

-- =====================
-- 2. Satu tanaman aktif per jenis tanaman per user
--    (harvested TIDAK dihitung, jadi tanaman yang sama boleh ditanam lagi
--     setelah panen)
-- =====================
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_crops_active_plant
  ON user_crops (user_id, plant_id)
  WHERE status IN ('planned', 'growing', 'paused');
