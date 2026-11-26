-- ============================================================
-- LangkahTani - Migration 046: Plant-Scans Storage Ownership (T20)
-- ============================================================
-- Audit TAHAP 20 menemukan policy INSERT & DELETE bucket 'plant-scans'
-- HANYA memeriksa auth.role() = 'authenticated' — tanpa kepemilikan path.
-- Akibatnya User A bisa meng-upload / MENGHAPUS file milik User B
-- (path <user_id>/... sudah menjadi konvensi sejak migrasi 013, tetapi
-- tidak pernah ditegakkan oleh policy).
--
-- Perubahan: INSERT & DELETE wajib memiliki segmen folder pertama =
-- auth.uid(). Upload Chat AI (useChatAI) & Health Scan (useHealthScan)
-- keduanya memakai pola `{userId}/{timestamp}.{ext}` sehingga aman.
-- SELECT dibiarkan publik (bucket memang public — keputusan produk;
-- hardening upload/kepemilikan yang diunggulkan di Tahap 20).

-- Pastikan konfigurasi bucket tidak berubah (idempoten).
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'plant-scans',
  'plant-scans',
  true,
  5242880,
  ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif']
)
ON CONFLICT (id) DO UPDATE SET
  public = true,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif'];

-- Ganti policy INSERT: wajib authenticated + path di folder milik sendiri.
DROP POLICY IF EXISTS "plant_scans_insert_auth" ON storage.objects;
CREATE POLICY "plant_scans_insert_auth"
  ON storage.objects FOR INSERT
  WITH CHECK (
    bucket_id = 'plant-scans'
    AND auth.role() = 'authenticated'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

-- Ganti policy DELETE: hanya file sendiri yang boleh dihapus.
DROP POLICY IF EXISTS "plant_scans_delete_auth" ON storage.objects;
CREATE POLICY "plant_scans_delete_auth"
  ON storage.objects FOR DELETE
  USING (
    bucket_id = 'plant-scans'
    AND auth.role() = 'authenticated'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

-- Policy SELECT TIDAK diubah (publik, konsisten dengan bucket public=true).

-- Catat ke tracker (idempotent).
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '046',
    '046_plant_scans_ownership',
    'sql-editor',
    'T20: policy INSERT/DELETE plant-scans wajib kepemilikan path (storage.foldername(name))[1] = auth.uid()'
  )
ON CONFLICT (version) DO NOTHING;
