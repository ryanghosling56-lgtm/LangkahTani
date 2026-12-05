-- ============================================================
-- LangkahTani - Migration 036: Harvest + Achievement
-- ============================================================
-- FITUR BARU (ADDITIVE — tidak mengubah/menghapus apapun):
--   1. harvest_records      : catatan hasil panen (HISTORIS, 1 tanaman
--                             boleh punya BANYAK record panen)
--   2. achievements         : master achievement (7 achievement awal)
--   3. user_achievements    : achievement yang terbuka per user
--                             (SEKALI terbuka, tidak pernah hilang)
--
-- Hubungan dengan existing:
--   harvest_records.user_crop_id -> user_crops.id  (tanaman user)
--   user_crops.status 'harvested' TETAP jadi status lifecycle yang sama
--   (finalizeCompletedCrop frontend sudah memakainya sejak 019).
--   harvested TIDAK dihitung limit 5 aktif (migrasi 021) - kompatibel.
--
-- IDEMPOTENT: aman dijalankan berulang.
-- ============================================================

-- =====================
-- 1. Tabel harvest_records
-- =====================
CREATE TABLE IF NOT EXISTS harvest_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Kepemilikan & relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  user_crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,
  -- Denormalisasi untuk baca ringan (nama/foto tanaman); SET NULL jika
  -- tanaman master dinonaktifkan/dihapus, riwayat panen TETAP ada.
  plant_id UUID REFERENCES master_plants(id) ON DELETE SET NULL,

  -- Data hasil panen
  harvest_date DATE NOT NULL DEFAULT CURRENT_DATE,
  quantity NUMERIC NOT NULL CHECK (quantity > 0),
  unit TEXT NOT NULL DEFAULT 'kg',            -- kg, g, buah, ikat
  quality TEXT NOT NULL DEFAULT 'baik',       -- baik, cukup, kurang
  notes TEXT,
  photo_url TEXT,

  -- Timestamps
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index query paling panas: riwayat per user (urut tanggal), per tanaman
CREATE INDEX IF NOT EXISTS idx_harvest_records_user_date
  ON harvest_records(user_id, harvest_date DESC);
CREATE INDEX IF NOT EXISTS idx_harvest_records_crop
  ON harvest_records(user_crop_id);
CREATE INDEX IF NOT EXISTS idx_harvest_records_plant
  ON harvest_records(plant_id);

-- updated_at otomatis (pola yang sama dengan migrasi 001)
DROP TRIGGER IF EXISTS update_harvest_records_updated_at ON harvest_records;
CREATE TRIGGER update_harvest_records_updated_at
  BEFORE UPDATE ON harvest_records
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 2. Tabel achievements (master)
-- =====================
CREATE TABLE IF NOT EXISTS achievements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  code TEXT NOT NULL UNIQUE,                  -- 'first_plant', 'first_harvest', ...
  name TEXT NOT NULL,                         -- 'Panen Pertama'
  description TEXT NOT NULL,
  icon TEXT NOT NULL DEFAULT 'Award',         -- nama ikon Lucide di frontend

  -- Kondisi unlock dievaluasi backend dari data REAL user (bukan counter palsu)
  condition_type TEXT NOT NULL,               -- first_crop | completed_lifecycle |
                                              -- first_harvest | harvest_count |
                                              -- active_crops | completed_lifecycles |
                                              -- articles_read
  target INTEGER NOT NULL DEFAULT 1,

  sort_order INTEGER NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================
-- 3. Tabel user_achievements
-- =====================
CREATE TABLE IF NOT EXISTS user_achievements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  achievement_id UUID NOT NULL REFERENCES achievements(id) ON DELETE CASCADE,

  unlocked_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  -- Satu user tidak bisa unlock achievement yang sama dua kali
  CONSTRAINT uq_user_achievements UNIQUE (user_id, achievement_id)
);

CREATE INDEX IF NOT EXISTS idx_user_achievements_user
  ON user_achievements(user_id, unlocked_at DESC);

-- =====================
-- 4. Seed 7 achievement awal (idempotent by code)
-- =====================
INSERT INTO achievements (code, name, description, icon, condition_type, target, sort_order)
VALUES
  ('first_plant',      'Langkah Pertama',   'Berhasil menanam tanaman pertamamu di LangkahTani.',                    'Sprout',         'first_crop',           1, 1),
  ('first_lifecycle',  'Petani Pemula',     'Menyelesaikan 1 siklus tanaman penuh hingga panen.',                    'Award',          'completed_lifecycle',  1, 2),
  ('first_harvest',    'Panen Pertama',     'Mencatat hasil panen pertamamu. Selamat, petani!',                      'Wheat',          'first_harvest',        1, 3),
  ('harvest_5',        'Panen Produktif',   'Mencatat 5 hasil panen. Kebunmu makin berkah!',                         'ShoppingBasket', 'harvest_count',        5, 4),
  ('active_3',         'Kebun Aktif',       'Merawat 3 tanaman aktif sekaligus di kebunmu.',                         'Leaf',           'active_crops',         3, 5),
  ('lifecycle_3',      'Petani Konsisten',  'Menyelesaikan 3 siklus tanaman dari tanam sampai panen.',               'Medal',          'completed_lifecycles', 3, 6),
  ('read_10',          'Rajin Belajar',     'Membaca 10 artikel pengetahuan untuk menambah wawasan bertani.',        'BookOpen',       'articles_read',       10, 7)
ON CONFLICT (code) DO NOTHING;

-- =====================
-- 5. RLS
-- =====================
ALTER TABLE harvest_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE achievements ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_achievements ENABLE ROW LEVEL SECURITY;

-- harvest_records: pemilik penuh atas datanya sendiri
DROP POLICY IF EXISTS "harvest_records_select_own" ON harvest_records;
CREATE POLICY "harvest_records_select_own"
  ON harvest_records FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "harvest_records_insert_own" ON harvest_records;
CREATE POLICY "harvest_records_insert_own"
  ON harvest_records FOR INSERT
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "harvest_records_update_own" ON harvest_records;
CREATE POLICY "harvest_records_update_own"
  ON harvest_records FOR UPDATE
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "harvest_records_delete_own" ON harvest_records;
CREATE POLICY "harvest_records_delete_own"
  ON harvest_records FOR DELETE
  USING (auth.uid() = user_id);

-- service_role (backend) akses penuh
DROP POLICY IF EXISTS "harvest_records_admin_all" ON harvest_records;
CREATE POLICY "harvest_records_admin_all"
  ON harvest_records FOR ALL
  USING (auth.role() = 'service_role');

-- achievements (master): semua user login boleh BACA; tulis hanya service_role
DROP POLICY IF EXISTS "achievements_select_auth" ON achievements;
CREATE POLICY "achievements_select_auth"
  ON achievements FOR SELECT
  TO authenticated
  USING (true);

DROP POLICY IF EXISTS "achievements_admin_all" ON achievements;
CREATE POLICY "achievements_admin_all"
  ON achievements FOR ALL
  USING (auth.role() = 'service_role');

-- user_achievements: user hanya BACA miliknya; INSERT/UPDATE/DELETE hanya
-- service_role (backend) agar unlock tidak bisa dipalsukan dari klien.
DROP POLICY IF EXISTS "user_achievements_select_own" ON user_achievements;
CREATE POLICY "user_achievements_select_own"
  ON user_achievements FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "user_achievements_admin_all" ON user_achievements;
CREATE POLICY "user_achievements_admin_all"
  ON user_achievements FOR ALL
  USING (auth.role() = 'service_role');

-- ============================================================
-- CATATAN:
--   Kondisi 'articles_read' sengaja BELUM bisa terbuka: tabel historis
--   baca artikel belum ada di sistem (tidak membuat data palsu).
--   Master achievement tetap dibuat agar siap saat sistemnya ada.
-- ============================================================

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '036',
    'harvest_achievements',
    'Tabel harvest_records, achievements, dan user_achievements beserta 7 seed achievement awal'
  )
ON CONFLICT (version) DO NOTHING;
