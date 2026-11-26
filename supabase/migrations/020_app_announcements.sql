-- ============================================================
-- LangkahTani - Migration 020: App Announcements (Notifikasi Manual Admin)
-- ============================================================
-- Admin CMS dapat mengirim pengumuman manual ke seluruh user:
-- maintenance, kendala server, update fitur, dsb.
-- User melihatnya sebagai banner di aplikasi (dashboard/knowledge/tugas/kebun).

CREATE TABLE IF NOT EXISTS app_announcements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Konten
  title TEXT NOT NULL,
  message TEXT NOT NULL,

  -- Tipe menentukan warna & ikon banner:
  -- info (biru) | warning (kuning) | maintenance (kuning/amber) | critical (merah)
  type TEXT NOT NULL DEFAULT 'info',

  -- Aktif = tampil di user. Admin bisa menonaktifkan tanpa menghapus.
  is_active BOOLEAN NOT NULL DEFAULT TRUE,

  -- Show fullscreen modal on login (untuk critical/maintenance besar)
  show_modal BOOLEAN NOT NULL DEFAULT FALSE,

  -- Penjadwalan tampil (opsional). NULL = langsung tampil selama aktif.
  starts_at TIMESTAMPTZ,
  ends_at TIMESTAMPTZ,

  -- Siapa yang membuat (admin)
  created_by UUID REFERENCES auth.users(id) ON DELETE SET NULL,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index untuk query banner aktif
CREATE INDEX IF NOT EXISTS idx_app_announcements_active
  ON app_announcements (is_active, starts_at, ends_at);

-- Auto-update updated_at
DROP TRIGGER IF EXISTS update_app_announcements_updated_at ON app_announcements;
CREATE TRIGGER update_app_announcements_updated_at
  BEFORE UPDATE ON app_announcements
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- RLS
-- =====================
ALTER TABLE app_announcements ENABLE ROW LEVEL SECURITY;

-- Semua user (termasuk anonim) boleh MEMBACA pengumuman aktif
CREATE POLICY "app_announcements_select_all"
  ON app_announcements FOR SELECT
  USING (true);

-- Hanya admin yang boleh menulis
CREATE POLICY "app_announcements_admin_write"
  ON app_announcements FOR ALL
  USING (public.is_admin())
  WITH CHECK (public.is_admin());

-- =====================
-- Seed: contoh pengumuman nonaktif (template untuk admin)
-- =====================
INSERT INTO app_announcements (title, message, type, is_active)
VALUES
  ('Selamat Datang di LangkahTani', 'Terima kasih telah bergabung. Mulai perjalanan bertani Anda dengan menambahkan tanaman pertama.', 'info', FALSE)
ON CONFLICT DO NOTHING;
