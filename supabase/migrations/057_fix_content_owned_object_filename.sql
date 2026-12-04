-- ============================================================
-- LangkahTani - Migration 057: Perbaiki fungsi is_owned_content_object
-- ============================================================
-- BUG DITEMUKAN (Phase 0.1):
--
-- Migrasi 050 dan 052 mendefinisikan fungsi public.is_owned_content_object()
-- yang menggunakan (storage.foldername(object_name))[2] untuk mendapatkan
-- prefix nama berkas. Namun storage.foldername() hanya mengembalikan
-- text[] segmen FOLDER (tanpa filename), sehingga:
--
--   storage.foldername('harvests/abc-123.jpg') = ['harvests']
--   [1] = 'harvests'
--   [2] = NULL
--
-- Akibatnya starts_with(NULL, auth.uid() || '-') = NULL,
-- COALESCE(..., FALSE) = FALSE untuk SEMUA upload user.
-- Semua upload ke harvests/ dan growth-logs() ditolak meski path valid.
--
-- PERBAIKAN: gunakan storage.filename(object_name) untuk mengambil nama
-- berkas, bukan (storage.foldername(object_name))[2].
--
-- Path yang divalidasi:
--   harvests/<uid>-image.jpg        -> user biasa, folder harvests
--   growth-logs/<uid>-image.jpg     -> user biasa, folder growth-logs
--   articles/<uid>-image.jpg        -> admin only (lewat is_admin())
--   plants/<uid>-image.jpg          -> admin only (lewat is_admin())
--
-- Forward-only: CREATE OR REPLACE FUNCTION, tidak menghapus policy existing.
-- ============================================================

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
    AND starts_with(storage.filename(object_name), auth.uid()::text || '-'),
    FALSE
  );
$$;

REVOKE ALL ON FUNCTION public.is_owned_content_object(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_owned_content_object(text)
  TO authenticated, service_role;

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '057',
    'fix_content_owned_object_filename',
    'Perbaiki fungsi is_owned_content_object: gunakan storage.filename() untuk prefix nama berkas. Sebelumnya (storage.foldername(object_name))[2] selalu NULL karena foldername mengembalikan segmen folder tanpa filename, sehingga semua upload user ke harvests/ dan growth-logs() ditolak (COALESCE NULL -> FALSE).'
  )
ON CONFLICT (version) DO NOTHING;
