-- ============================================================
-- LangkahTani - Migration 016: Admin CMS
-- ============================================================
-- Menambahkan dukungan Admin CMS:
--   1. Kolom role di user_profiles (user / admin)
--   2. Fungsi is_admin() untuk RLS
--   3. Tabel plant_tasks (tugas per tanaman berdasarkan tahapan)
--   4. Tabel app_settings (modul settings yang dikelola admin)
--   5. Kolom status di knowledge_articles (draft/published)
--   6. Kolom is_active di master_plants
--   7. RLS + bucket storage 'content' untuk gambar artikel/tanaman
-- ============================================================

-- =====================
-- 1. Role di user_profiles
-- =====================
ALTER TABLE user_profiles
  ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'user';

-- =====================
-- 2. Fungsi is_admin() untuk RLS
-- =====================
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
STABLE
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.user_profiles
    WHERE user_id = auth.uid() AND role = 'admin'
  );
$$;

-- Grant usage agar bisa dipakai di policy
GRANT EXECUTE ON FUNCTION public.is_admin() TO authenticated, anon, service_role;

-- =====================
-- 3. Kolom status knowledge_articles (draft / published)
-- =====================
ALTER TABLE knowledge_articles
  ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'published';

-- =====================
-- 4. Kolom is_active master_plants
-- =====================
ALTER TABLE master_plants
  ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;

-- =====================
-- 5. Tabel plant_tasks
--    Tugas template per tanaman berdasarkan tahapan progress.
--    Tahapan: persiapan, penanaman, pertumbuhan, perawatan, panen
-- =====================
CREATE TABLE IF NOT EXISTS plant_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Relasi ke tanaman
  plant_id UUID NOT NULL REFERENCES master_plants(id) ON DELETE CASCADE,

  -- Tahapan progress
  phase TEXT NOT NULL,               -- persiapan, penanaman, pertumbuhan, perawatan, panen

  -- Konten tugas
  title TEXT NOT NULL,
  description TEXT,
  duration_minutes INTEGER DEFAULT 30,

  -- Urutan & status
  sort_order INTEGER DEFAULT 0,
  is_active BOOLEAN DEFAULT TRUE,

  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index untuk filter cepat
CREATE INDEX IF NOT EXISTS idx_plant_tasks_plant ON plant_tasks(plant_id);
CREATE INDEX IF NOT EXISTS idx_plant_tasks_phase ON plant_tasks(phase);

-- RLS
ALTER TABLE plant_tasks ENABLE ROW LEVEL SECURITY;

-- Semua user login bisa baca (referensi untuk dashboard/tugas)
CREATE POLICY "plant_tasks_select_auth"
  ON plant_tasks FOR SELECT
  TO authenticated
  USING (true);

-- Hanya admin / service role yang bisa menulis
CREATE POLICY "plant_tasks_insert_admin"
  ON plant_tasks FOR INSERT
  WITH CHECK (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "plant_tasks_update_admin"
  ON plant_tasks FOR UPDATE
  USING (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "plant_tasks_delete_admin"
  ON plant_tasks FOR DELETE
  USING (public.is_admin() OR auth.role() = 'service_role');

-- Auto-update updated_at
CREATE TRIGGER update_plant_tasks_updated_at
  BEFORE UPDATE ON plant_tasks
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 6. Tabel app_settings
--    Modul settings dinamis yang dikelola admin.
--    module_key: profil_saya, notifikasi, keamanan, metode_login, informasi_akun
-- =====================
CREATE TABLE IF NOT EXISTS app_settings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  module_key TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT,
  content JSONB DEFAULT '{}',
  is_active BOOLEAN DEFAULT TRUE,

  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- RLS
ALTER TABLE app_settings ENABLE ROW LEVEL SECURITY;

-- Semua user login bisa baca (untuk ditampilkan di Settings user)
CREATE POLICY "app_settings_select_auth"
  ON app_settings FOR SELECT
  TO authenticated
  USING (true);

-- Hanya admin / service role yang bisa menulis
CREATE POLICY "app_settings_insert_admin"
  ON app_settings FOR INSERT
  WITH CHECK (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "app_settings_update_admin"
  ON app_settings FOR UPDATE
  USING (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "app_settings_delete_admin"
  ON app_settings FOR DELETE
  USING (public.is_admin() OR auth.role() = 'service_role');

-- Auto-update updated_at
CREATE TRIGGER update_app_settings_updated_at
  BEFORE UPDATE ON app_settings
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 7. Update RLS master_plants: admin bisa menulis
-- =====================
DROP POLICY IF EXISTS "master_plants_insert_admin" ON master_plants;
DROP POLICY IF EXISTS "master_plants_update_admin" ON master_plants;
DROP POLICY IF EXISTS "master_plants_delete_admin" ON master_plants;

CREATE POLICY "master_plants_insert_admin"
  ON master_plants FOR INSERT
  WITH CHECK (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "master_plants_update_admin"
  ON master_plants FOR UPDATE
  USING (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "master_plants_delete_admin"
  ON master_plants FOR DELETE
  USING (public.is_admin() OR auth.role() = 'service_role');

-- =====================
-- 8. Update RLS knowledge_articles: admin bisa menulis
-- =====================
DROP POLICY IF EXISTS "knowledge_articles_admin_all" ON knowledge_articles;

CREATE POLICY "knowledge_articles_insert_admin"
  ON knowledge_articles FOR INSERT
  WITH CHECK (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "knowledge_articles_update_admin"
  ON knowledge_articles FOR UPDATE
  USING (public.is_admin() OR auth.role() = 'service_role');

CREATE POLICY "knowledge_articles_delete_admin"
  ON knowledge_articles FOR DELETE
  USING (public.is_admin() OR auth.role() = 'service_role');

-- =====================
-- 9. Bucket storage 'content' untuk gambar artikel & tanaman
-- =====================
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('content', 'content', true, 5242880, ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif'])
ON CONFLICT (id) DO UPDATE SET
  public = true,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif'];

DROP POLICY IF EXISTS "content_insert_auth" ON storage.objects;
DROP POLICY IF EXISTS "content_select_public" ON storage.objects;
DROP POLICY IF EXISTS "content_update_auth" ON storage.objects;
DROP POLICY IF EXISTS "content_delete_auth" ON storage.objects;

CREATE POLICY "content_insert_auth"
  ON storage.objects FOR INSERT
  WITH CHECK (bucket_id = 'content' AND auth.role() = 'authenticated');

CREATE POLICY "content_select_public"
  ON storage.objects FOR SELECT
  USING (bucket_id = 'content');

CREATE POLICY "content_update_auth"
  ON storage.objects FOR UPDATE
  USING (bucket_id = 'content' AND auth.role() = 'authenticated');

CREATE POLICY "content_delete_auth"
  ON storage.objects FOR DELETE
  USING (bucket_id = 'content' AND auth.role() = 'authenticated');

-- =====================
-- 10. Seed default app_settings
-- =====================
INSERT INTO app_settings (module_key, title, description, content) VALUES
('profil_saya', 'Profil Saya', 'Kelola informasi profil, nama, dan foto profil Anda.',
 '{"allow_avatar_upload": true, "allow_username_change": true, "allow_full_name_change": true}'),
('notifikasi', 'Notifikasi', 'Atur preferensi notifikasi tugas harian dan pengingat.',
 '{"task_reminders": true, "weather_alerts": true, "weekly_summary": false}'),
('keamanan', 'Keamanan', 'Kelola keamanan akun, termasuk password dan sesi login.',
 '{"allow_password_change": true, "min_password_length": 6, "session_timeout_minutes": 60}'),
('metode_login', 'Metode Login', 'Lihat metode login yang digunakan pada akun Anda.',
 '{"allow_google": true, "allow_email_password": true}'),
('informasi_akun', 'Informasi Akun', 'Informasi detail akun Anda di LangkahTani.',
 '{"show_email": true, "show_created_at": true, "show_provider": true}')
ON CONFLICT (module_key) DO NOTHING;

-- =====================
-- 11. Cara menjadikan user sebagai admin (jalankan manual sekali)
-- =====================
-- UPDATE public.user_profiles SET role = 'admin' WHERE email = 'email_admin@example.com';