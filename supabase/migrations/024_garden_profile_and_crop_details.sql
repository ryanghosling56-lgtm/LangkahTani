-- ============================================================
-- LangkahTani - Migration 024: Garden Profile + Crop Details
-- ============================================================
-- Pemisahan tanggung jawab:
--   Onboarding   = profil/kondisi KEBUN user  -> disimpan permanen di user_profiles
--                  (media tanam, budget, luas lahan, lokasi kebun, pengalaman)
--   Tambah Tanam = detail TANAMAN yang dirawat -> di user_crops
--                  (plant_count, notes; media/lokasi default dari profil, bisa diubah)
--
-- Migrasi ini idempotent - aman dijalankan berulang.

-- =====================
-- 1. user_profiles: kolom profil kebun
-- =====================
ALTER TABLE user_profiles
  ADD COLUMN IF NOT EXISTS media_tanam TEXT,
  ADD COLUMN IF NOT EXISTS budget NUMERIC,
  ADD COLUMN IF NOT EXISTS luas_lahan NUMERIC,
  ADD COLUMN IF NOT EXISTS garden_latitude NUMERIC,
  ADD COLUMN IF NOT EXISTS garden_longitude NUMERIC,
  ADD COLUMN IF NOT EXISTS garden_location_name TEXT,
  ADD COLUMN IF NOT EXISTS experience_level TEXT DEFAULT 'pemula';

-- =====================
-- 2. user_crops: detail tanaman
-- =====================
ALTER TABLE user_crops
  ADD COLUMN IF NOT EXISTS plant_count INTEGER DEFAULT 1,
  ADD COLUMN IF NOT EXISTS notes TEXT;

-- =====================
-- 3. Backfill ringan: isi profil kebun dari crop TERBARU setiap user
--    yang belum punya profil kebun (agar user lama tidak kehilangan data).
-- =====================
UPDATE user_profiles up
SET
  media_tanam          = c.media_tanam,
  budget               = c.budget,
  luas_lahan           = c.luas_lahan,
  garden_latitude      = c.latitude,
  garden_longitude     = c.longitude,
  garden_location_name = c.location_name
FROM (
  -- Crop terbaru per user (deterministik dengan DISTINCT ON)
  SELECT DISTINCT ON (user_id)
    user_id, media_tanam, budget, luas_lahan, latitude, longitude, location_name
  FROM user_crops
  ORDER BY user_id, created_at DESC
) c
WHERE up.user_id = c.user_id
  AND up.media_tanam IS NULL;
