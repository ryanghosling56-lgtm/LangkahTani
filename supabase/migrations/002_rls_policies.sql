-- ============================================================
-- LangkahTani - Migration 002: Row Level Security (RLS)
-- ============================================================
-- Pengamanan data di tingkat baris.
-- master_plants: dibaca semua orang, ditulis hanya admin.
-- user_crops: dibaca/ditulis hanya pemilik data.

-- =====================
-- 1. Enable RLS
-- =====================
ALTER TABLE master_plants ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_crops ENABLE ROW LEVEL SECURITY;

-- =====================
-- 2. master_plants policies
-- =====================
-- Semua orang bisa membaca data tanaman (public read)
CREATE POLICY "master_plants_select_all"
  ON master_plants
  FOR SELECT
  USING (true);

-- Hanya admin/service yang bisa insert/update/delete
-- ( menggunakan service role key dari backend )
CREATE POLICY "master_plants_insert_admin"
  ON master_plants
  FOR INSERT
  WITH CHECK (auth.role() = 'service_role');

CREATE POLICY "master_plants_update_admin"
  ON master_plants
  FOR UPDATE
  USING (auth.role() = 'service_role');

CREATE POLICY "master_plants_delete_admin"
  ON master_plants
  FOR DELETE
  USING (auth.role() = 'service_role');

-- =====================
-- 3. user_crops policies
-- =====================
-- User hanya bisa membaca data crop miliknya sendiri
CREATE POLICY "user_crops_select_own"
  ON user_crops
  FOR SELECT
  USING (auth.uid() = user_id);

-- User bisa insert crop baru untuk dirinya sendiri
CREATE POLICY "user_crops_insert_own"
  ON user_crops
  FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- User bisa update crop miliknya sendiri
CREATE POLICY "user_crops_update_own"
  ON user_crops
  FOR UPDATE
  USING (auth.uid() = user_id);

-- User bisa delete crop miliknya sendiri
CREATE POLICY "user_crops_delete_own"
  ON user_crops
  FOR DELETE
  USING (auth.uid() = user_id);

-- Admin bisa akses semua user_crops (untuk backend/admin panel)
CREATE POLICY "user_crops_admin_all"
  ON user_crops
  FOR ALL
  USING (auth.role() = 'service_role');
