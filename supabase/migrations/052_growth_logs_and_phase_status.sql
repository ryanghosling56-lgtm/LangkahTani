-- ============================================================
-- LangkahTani - Migration 052: Visualisasi Progress & Evolusi Tanaman
-- ============================================================
-- FITUR BARU (ADDITIVE - tidak mengubah/menghapus tabel atau kolom existing):
--   1. growth_logs          : catatan pertumbuhan berkala (pengukuran AKTUAL
--                             oleh user). Semua metrik nullable: "belum
--                             dicatat" != 0.
--   2. plant_phase_status   : status fase EFEKTIF per tanaman + sumbernya
--                             (estimasi sistem vs dikonfirmasi user).
--                             1 baris per user_crops.
--   3. plant_phase_events   : jejak audit perubahan / konfirmasi / koreksi
--                             fase (historis, tidak pernah dihapus otomatis).
--   4. master_plants.phase_images : referensi ilustrasi per fase (PATH, bukan
--                             BLOB/base64) - kolom nullable, default '{}'.
--
-- KONSEKUENSI DENGAN YANG SUDAH ADA (sengaja TIDAK diubah):
--   - user_crops / crop_roadmaps / daily_tasks / harvest_records UTUH.
--   - Kemampuan 'Siap Dipanen' (fase bernama 'Panen' + hari >= start_day,
--     lihat composable useHarvest.ts) TIDAK diubah -> tidak ada risiko regresi
--     pada modul Panen, Prestasi, dan Tab Panen di Kebun Saya.
--   - Hitung hari (getDayNumber di useDashboard.ts) tetap SATU-SATUNYA sumber
--     "hari ke-" untuk seluruh aplikasi; backend hanya MENIRU rumus yang sama
--     (lihat services/growth.py) dan TIDAK menulis ulang user_crops.
--
-- KOREKSI FASE:
--   - Fase TIDAK pernah dimajukan otomatis oleh refresh/render/waktu.
--     Estimasi sistem dihitung saat BACA (pure function dari tanggal tanam +
--     roadmap) dan tidak pernah dipersistakan sebagai "kemajuan".
--   - plant_phase_status hanya berisi baris yang DIPBUAT USER (konfirmasi /
--     koreksi). Bila baris tidak ada -> sumber fase = 'system_estimate'.
--     Bila baris ada dengan source='user_confirmed' -> fase itu yang dipakai
--     untuk tampilan, dan estimasi sistem ditampilkan terpisah sebagai
--     "estimasi" (tidak menimpa pilihan user diam-diam).
--   - Koreksi tanggal tanam = kolom existing user_crops.planted_at; status
--     fase terkonfirmasi TIDAK ikut berubah, cukup muncul notifikasi mismatch
--     di UI + aksi "Ikuti estimasi" yang eksplisit.
--
-- IDEMPOTENT: aman dijalankan berulang.
-- CARA PASANG: Supabase SQL Editor (DDL tidak bisa lewat PostgREST).
-- ============================================================

-- =====================
-- 1. master_plants.phase_images
-- =====================
-- Struktur: {"semai":"/images/plants/cabai-rawit-semai.svg", ...}
-- Kunci = tahap visual kanonik (lihat frontend/utils/plantPhases.ts):
--   semai | vegetatif | berbunga | pra_panen | panen
-- Nilai = PATH/URL aset. BUKAN base64, BUKAN BLOB.
-- Sengaja nullable + default '{}': tanaman yang belum punya ilustrasi
-- khusus tetap berjalan memakai ilustrasi parametrik (growth form).
ALTER TABLE master_plants
  ADD COLUMN IF NOT EXISTS phase_images JSONB NOT NULL DEFAULT '{}'::jsonb;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'chk_master_plants_phase_images_object'
  ) THEN
    ALTER TABLE master_plants
      ADD CONSTRAINT chk_master_plants_phase_images_object
      CHECK (
        phase_images IS NULL
        OR jsonb_typeof(phase_images) = 'object'
      ) NOT VALID;
  END IF;
END $$;

COMMENT ON COLUMN master_plants.phase_images IS
  'Referensi ilustrasi per tahap visual (semai|vegetatif|berbunga|pra_panen|panen). Menyimpan PATH aset, bukan BLOB/base64. Kosong = pakai ilustrasi parametrik.';

-- =====================
-- 2. growth_logs
-- =====================
CREATE TABLE IF NOT EXISTS growth_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Kepemilikan & relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  user_crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,

  -- Kapan dicatat (bisa diisi user = tanggal pengukuran, default now()).
  -- Disimpan UTC (timestamptz); konversi ke zona waktu aplikasi di client.
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  -- Snapshot fase SAAT pencatatan (riwayat tidak boleh ikut berubah
  -- ketika tanggal tanam dikoreksi di kemudian hari).
  phase_number INTEGER,
  phase_name TEXT,
  phase_source TEXT CHECK (phase_source IS NULL OR phase_source IN ('system_estimate', 'user_confirmed')),

  -- Metrik AKTUAL hasil pengukuran user. Semua nullable:
  -- belum dicatat (NULL) berbeda dari tercatat nol (0).
  height_cm NUMERIC(7,2) CHECK (height_cm IS NULL OR height_cm >= 0),
  leaf_count INTEGER CHECK (leaf_count IS NULL OR leaf_count >= 0),
  -- Pengukuran batang/kanopi: nilai + jenis pengukuran + satuan eksplisit
  -- supaya "lebar batang 1.2" dan "kanopi 40" tidak tercampur.
  canopy_width_cm NUMERIC(7,2) CHECK (canopy_width_cm IS NULL OR canopy_width_cm >= 0),
  canopy_measure_type TEXT CHECK (
    canopy_measure_type IS NULL OR canopy_measure_type IN ('canopy_width', 'stem_diameter')
  ),

  -- Perawatan
  watering_volume_ml INTEGER CHECK (watering_volume_ml IS NULL OR watering_volume_ml >= 0),
  watering_frequency TEXT,
  fertilizer_type TEXT,
  fertilizer_dose TEXT,

  -- Kondisi fisik & kesehatan (deskripsi user, BUKAN diagnosis sistem)
  condition_status TEXT,
  leaf_color TEXT,
  symptoms TEXT,
  description TEXT,

  -- Foto dokumentasi AKTUAL milik user (Supabase Storage 'content',
  -- folder growth-logs/). Path/URL - tidak pernah BLOB/base64.
  photo_url TEXT,

  -- Ilustrasi fase yang relevan saat pencatatan (path aset, bukan foto).
  illustration_path TEXT,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_growth_logs_crop_recorded
  ON growth_logs(user_crop_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_growth_logs_user
  ON growth_logs(user_id, recorded_at DESC);

DROP TRIGGER IF EXISTS update_growth_logs_updated_at ON growth_logs;
CREATE TRIGGER update_growth_logs_updated_at
  BEFORE UPDATE ON growth_logs
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- recorded_at tidak boleh jauh di masa depan (toleransi 1 hari untuk
-- ketidaktepatan zona waktu klien).
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'chk_growth_logs_recorded_at_future'
  ) THEN
    ALTER TABLE growth_logs
      ADD CONSTRAINT chk_growth_logs_recorded_at_future
      CHECK (recorded_at <= now() + INTERVAL '1 day') NOT VALID;
  END IF;
END $$;

-- =====================
-- 3. plant_phase_status
-- =====================
-- Baris HANYA ada kalau user mengonfirmasi / mengoreksi fase.
-- Tidak ada baris = fase memakai estimasi sistem.
CREATE TABLE IF NOT EXISTS plant_phase_status (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  user_crop_id UUID NOT NULL UNIQUE REFERENCES user_crops(id) ON DELETE CASCADE,

  -- Fase yang DIPILIH user (bukan hasil hitungan ulang roadmap).
  phase_number INTEGER NOT NULL,
  phase_name TEXT,

  source TEXT NOT NULL DEFAULT 'user_confirmed'
    CHECK (source IN ('system_estimate', 'user_confirmed')),

  -- Estimasi sistem pada saat konfirmasi/koreksi (untuk audit & banding).
  estimated_phase_number INTEGER,
  estimated_phase_name TEXT,

  -- Hari ke- saat keputusan diambil (agar jejak bisa ditafsirkan ulang).
  basis_day_number INTEGER,

  confirmed_at TIMESTAMPTZ,
  confirmed_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_plant_phase_status_user
  ON plant_phase_status(user_id);

DROP TRIGGER IF EXISTS update_plant_phase_status_updated_at ON plant_phase_status;
CREATE TRIGGER update_plant_phase_status_updated_at
  BEFORE UPDATE ON plant_phase_status
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 4. plant_phase_events (historis, append-only oleh aplikasi)
-- =====================
CREATE TABLE IF NOT EXISTS plant_phase_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  user_crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,

  from_phase_number INTEGER,
  to_phase_number INTEGER,
  to_phase_name TEXT,
  estimated_phase_number INTEGER,

  action TEXT NOT NULL
    CHECK (action IN ('confirmed', 'corrected', 'reset_to_estimate', 'auto_observed')),
  source TEXT CHECK (source IS NULL OR source IN ('system_estimate', 'user_confirmed')),

  note TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_plant_phase_events_crop
  ON plant_phase_events(user_crop_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_plant_phase_events_user
  ON plant_phase_events(user_id, created_at DESC);

-- =====================
-- 5. RLS
-- =====================
-- Pola identik harvest_records (migrasi 036): user hanya boleh barisnya
-- sendiri; backend (service_role) bebas penuh karena sudah memfilter
-- ownership di service layer.
ALTER TABLE growth_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE plant_phase_status ENABLE ROW LEVEL SECURITY;
ALTER TABLE plant_phase_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "growth_logs_select_own" ON growth_logs;
CREATE POLICY "growth_logs_select_own"
  ON growth_logs FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "growth_logs_insert_own" ON growth_logs;
CREATE POLICY "growth_logs_insert_own"
  ON growth_logs FOR INSERT
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "growth_logs_update_own" ON growth_logs;
CREATE POLICY "growth_logs_update_own"
  ON growth_logs FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "growth_logs_delete_own" ON growth_logs;
CREATE POLICY "growth_logs_delete_own"
  ON growth_logs FOR DELETE
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "growth_logs_admin_all" ON growth_logs;
CREATE POLICY "growth_logs_admin_all"
  ON growth_logs FOR ALL
  USING (auth.role() = 'service_role');

DROP POLICY IF EXISTS "plant_phase_status_select_own" ON plant_phase_status;
CREATE POLICY "plant_phase_status_select_own"
  ON plant_phase_status FOR SELECT
  USING (auth.uid() = user_id);

-- Tulis hanya lewat backend (service_role): klien tidak boleh "mengarang"
-- konfirmasi fase atau menulis baris dengan user_id orang lain.
DROP POLICY IF EXISTS "plant_phase_status_admin_all" ON plant_phase_status;
CREATE POLICY "plant_phase_status_admin_all"
  ON plant_phase_status FOR ALL
  USING (auth.role() = 'service_role');

DROP POLICY IF EXISTS "plant_phase_events_select_own" ON plant_phase_events;
CREATE POLICY "plant_phase_events_select_own"
  ON plant_phase_events FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "plant_phase_events_admin_all" ON plant_phase_events;
CREATE POLICY "plant_phase_events_admin_all"
  ON plant_phase_events FOR ALL
  USING (auth.role() = 'service_role');

-- =====================
-- 6. Storage: folder 'growth-logs' di bucket 'content'
-- =====================
-- Bucket 'content' (dipakai juga artikel CMS & foto panen). Policy existing
-- (migrasi 050) hanya mengizinkan folder pertama = 'harvests'. Foto
-- dokumentasi pertumbuhan user butuh folder sendiri 'growth-logs' dengan
-- KEPEMILIKAN yang sama ketatnya: segment kedua harus diawali uid pemilik.
--
-- PERILAKU LAMA TIDAK BERUBAH: folder 'harvests' tetap persis seperti
-- sebelumnya; yang ditambahkan hanya satu nilai pada daftar folder yang
-- dimiliki user.
--
-- ROLLBACK:
--   -- jalankan ulang isi fungsi dengan hanya ('harvests')
CREATE OR REPLACE FUNCTION public.is_owned_content_object(object_name text)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT COALESCE(
    auth.uid() IS NOT NULL
    AND (storage.foldername(object_name))[1] IN ('harvests', 'growth-logs')
    AND starts_with(
          (storage.foldername(object_name))[2],
          auth.uid()::text || '-'
        ),
    FALSE
  );
$$;

REVOKE ALL ON FUNCTION public.is_owned_content_object(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_owned_content_object(text)
  TO authenticated, service_role;

-- Catatan: bucket 'content' tetap bucket PUBLIK untuk SELECT (keputusan
-- produk yang sudah berjalan sejak 013/046) - foto dokumentasi dibaca lewat
-- getPublicUrl(). Yang diketatkan di sini hanya sisi TULIS.

-- ============================================================
-- Dicatat ke tracker (026) - idempotent
-- ============================================================
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '052',
    'growth_logs_and_phase_status',
    'Visualisasi progress & evolusi tanaman: growth_logs (metrik aktual nullable, bedakan belum dicatat vs nol), plant_phase_status (fase efektif + sumber estimasi vs konfirmasi user, tanpa auto-maju), plant_phase_events (audit trail), master_plants.phase_images (path ilustrasi per tahap visual), dan folder growth-logs di bucket content dengan kepemilikan uid yang sama ketatnya seperti harvests'
  )
ON CONFLICT (version) DO NOTHING;
