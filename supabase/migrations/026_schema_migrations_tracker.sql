-- ============================================================
-- LangkahTani - Migration 026: Tabel schema_migrations (tracker)
-- ============================================================
-- FUNGSI:
--   Mencatat migrasi mana yang SUDAH dijalankan, sehingga:
--   - tidak ada migrasi yang tak sengaja dijalankan dua kali
--   - jelas file migrasi baru mana yang masih pending
--   - ada audit trail: kapan dijalankan, berapa lama, catatan
--
--   Latar belakang (insiden dedupe 025): seed 003 pernah dijalankan
--   berulang tanpa catatan -> master_plants 3x lipat. Tracker ini
--   mencegah kejadian yang sama.
--
-- CARA PAKAI (setelah ini, untuk SETIAP migrasi baru):
--   1. Jalankan isi file migrasi di SQL Editor
--   2. Jalankan 1 baris pencatatan:
--      INSERT INTO schema_migrations (version, name, notes)
--      VALUES ('027', 'nama_migrasi', 'catatan singkat');
--   3. Cek yang pending:
--      SELECT version, name FROM schema_migrations ORDER BY version;
--      (bandingkan dengan ls supabase/migrations/)
--
-- IDEMPOTENT: aman dijalankan ulang.
-- ============================================================

-- =====================
-- 1. Tabel tracker
-- =====================
CREATE TABLE IF NOT EXISTS schema_migrations (
  version TEXT PRIMARY KEY,            -- '001', '002', ... (unik)
  name TEXT NOT NULL,                  -- nama file tanpa .sql
  executed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  duration_ms INTEGER,                 -- opsional: lama eksekusi
  executed_by TEXT,                    -- opsional: siapa yang menjalankan
  notes TEXT                           -- opsional: catatan khusus
);

COMMENT ON TABLE schema_migrations IS
  'Tracker migrasi manual (026). Catat SETIAP migrasi setelah dijalankan di SQL Editor supaya tidak dobel.';

-- =====================
-- 2. RLS: hanya service_role (backend) & admin yang boleh baca;
--    penulisan cukup via SQL Editor / service role — tidak untuk client.
-- =====================
ALTER TABLE schema_migrations ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE tablename = 'schema_migrations' AND policyname = 'schema_migrations_select_admin'
  ) THEN
    CREATE POLICY schema_migrations_select_admin
      ON schema_migrations FOR SELECT
      TO authenticated
      USING (public.is_admin());
  END IF;
END $$;

-- =====================
-- 3. Backfill riwayat 001-025: status DISET JUJUR sesuai kondisi nyata
--    di database (bukan asal centang semua):
--    - 001-024, 026 : terpasang (kolom/tabel/policy sudah ada)
--    - 025          : terverifikasi (28 aktif / 56 non-aktif)
--    - 008          : SUDAH pernah jalan (20 artikel ada), tapi file
--                     lamanya punya bug quote - diperbaiki 16/09/2026,
--                     TIDAK perlu dijalankan ulang (data sudah benar)
--    - 003          : SUDAH pernah jalan 3x (insiden duplikat, sudah
--                     dibersihkan oleh 025) - file kini idempotent
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  ('001', 'create_tables',                    'backfill-026', 'Tabel inti terpasang'),
  ('002', 'rls_policies',                     'backfill-026', 'RLS dasar terpasang'),
  ('003', 'seed_plants',                      'backfill-026', 'Insiden: pernah dijalankan 3x tanpa guard (duplikat 84 baris); dibersihkan oleh 025; file kini idempotent'),
  ('004', 'create_crop_roadmaps',             'backfill-026', NULL),
  ('005', 'create_daily_tasks',               'backfill-026', NULL),
  ('006', 'create_health_scans',              'backfill-026', NULL),
  ('007', 'create_knowledge_articles',        'backfill-026', NULL),
  ('008', 'seed_knowledge_articles',          'backfill-026', '20 artikel ada; bug quote di file lama diperbaiki 16/09/2026 (tidak perlu re-run, data sudah benar)'),
  ('009', 'create_user_profiles',             'backfill-026', NULL),
  ('010', 'add_health_scans_delete_policy',   'backfill-026', NULL),
  ('011', 'fix_health_scans_rls',             'backfill-026', NULL),
  ('012', 'fix_avatars_bucket',               'backfill-026', NULL),
  ('013', 'add_plant_scans_storage_policies', 'backfill-026', NULL),
  ('014', 'add_username_to_user_profiles',    'backfill-026', NULL),
  ('015', 'add_climate_tags',                 'backfill-026', NULL),
  ('016', 'admin_cms',                        'backfill-026', NULL),
  ('017', 'seed_plant_tasks',                 'backfill-026', 'Template per tanaman; korban duplikasi 003 (1000 baris) - dibersihkan oleh 025'),
  ('018', 'task_per_task_data',               'backfill-026', NULL),
  ('019', 'crop_lifecycle',                   'backfill-026', NULL),
  ('020', 'app_announcements',                'backfill-026', NULL),
  ('021', 'enforce_active_crop_limit',        'backfill-026', 'Trigger batas 5 tanaman aktif'),
  ('022', 'unique_active_crop_per_user_plant','backfill-026', NULL),
  ('023', 'plant_elevation_tags',             'backfill-026', NULL),
  ('024', 'garden_profile_and_crop_details',  'backfill-026', 'Diverifikasi terpasang 16/09/2026'),
  ('025', 'dedupe_master_plants',             'backfill-026', 'Diverifikasi 16/09/2026: 28 aktif / 56 non-aktif; guard uniq_master_plants_active_name terpasang')
ON CONFLICT (version) DO NOTHING;

-- Catatan versi ini sendiri
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  ('026', 'schema_migrations_tracker', 'sql-editor', 'Tracker dibuat; mulai versi ini SETIAP migrasi dicatat manual setelah dijalankan')
ON CONFLICT (version) DO NOTHING;

-- =====================
-- 4. Helper: lihat migrasi yang ada di folder tapi BELUM dicatat
--    (jalankan manual bila perlu; tidak dibuat sebagai view supaya
--    tidak menambah objek yang harus dirawat)
-- =====================
-- SELECT version, name FROM schema_migrations ORDER BY version;
-- Bandingkan dengan: ls supabase/migrations/
