-- ============================================================
-- LangkahTani - Migration 051: policy storage bucket 'avatars'
-- ============================================================
-- TUJUAN (lead audit run-1:
--         supabase/migrations/012_fix_avatars_bucket.sql:avatars_storage_policies_unscoped_write)
--
--   012 membuat policy bucket 'avatars' TANPA cek autentikasi dan TANPA
--   cek kepemilikan:
--     avatars_insert_auth  WITH CHECK (bucket_id = 'avatars')
--     avatars_update_auth  USING     (bucket_id = 'avatars')
--     avatars_delete_auth  USING     (bucket_id = 'avatars')   <- ditambah 012
--
--   Padahal 009 sudah membuatnya BENAR:
--     ... AND auth.role() = 'authenticated'
--   Jadi 012 adalah REGRESI: migrasi yang ostensibly "memperbaiki"
--   bucket justru menghapus satu-satunya penjaga autentikasinya.
--
--   Dampak konkret di bucket public:
--     1. Pengunjung TANPA login bisa menulis file ke bucket avatars
--        (penyalahgunaan kuota storage).
--     2. avatars_select_public membuat daftar file bisa dibaca semua orang,
--        sehingga path {uid}/{timestamp}.{ext} bisa dipetakan; policy
--        UPDATE yang tanpa batas apa pun membuat avatar user lain bisa
--        DITIMPA (defacement) oleh siapa pun. Frontend memakai
--        `upsert: true` (settings/index.vue:418) sehingga overwrite adalah
--        jalur yang wajar, bukan kasus tepi.
--
-- KONVENSI PATH (harus jujur dengan kode client, bukan asumsi):
--   settings/index.vue:413  -> const fileName = `${userId}/${Date.now()}.${ext}`
--   settings/index.vue:503  -> .from('avatars').list(currentUserId.value)
--   Jadi uid adalah SEGMENT FOLDER PERTAMA, persis seperti yang dipakai
--   046 untuk plant-scans. Tidak perlu helper seperti di 050, karena di
--   'content' uid berupa PREFIX NAMA FILE di dalam folder bersama.
--   Bucket 'avatars' hanya menyentuh satu tempat di seluruh project
--   (halaman Pengaturan); backend tidak pernah menulis ke sini.
--
-- ATURAN BARU:
--   SELECT  -> tetap publik (keputusan produk: foto profil dibaca via
--              getPublicUrl, sama seperti content & plant-scans)
--   INSERT/UPDATE/DELETE -> hanya authenticated DAN folder pertama = uid
--   service_role tetap tidak terkena (bypass RLS).
--
-- CARA PASANG:
--   1. Jalankan query inventoraris di bagian [CEK DULU] lebih dulu. Kalau
--      ada baris, file tersebut setelah patch tidak bisa dihapus oleh
--      pemiliknya (admin/service_role tetap bisa) -> pindahkan dulu.
--   2. Terapkan lewat dashboard > SQL Editor (paste file ini).
--   3. Uji: (a) unggah + hapus avatar -> HARUS berhasil,
--           (b) POST tanpa sesi ke /storage/v1/object/avatars/... -> HARUS
--               ditolak 400 "row-level security".
--
-- ROLLBACK:
--   DROP POLICY IF EXISTS "avatars_insert_auth" ON storage.objects;
--   DROP POLICY IF EXISTS "avatars_update_auth" ON storage.objects;
--   DROP POLICY IF EXISTS "avatars_delete_auth" ON storage.objects;
--   CREATE POLICY "avatars_insert_auth" ON storage.objects FOR INSERT
--     WITH CHECK (bucket_id = 'avatars');
--   CREATE POLICY "avatars_update_auth" ON storage.objects FOR UPDATE
--     USING (bucket_id = 'avatars');
--   CREATE POLICY "avatars_delete_auth" ON storage.objects FOR DELETE
--     USING (bucket_id = 'avatars');
--   SELECT  -> tidak disentuh, jadi rollback tidak mengubahnya.
-- ============================================================

-- ------------------------------------------------------------
-- [CEK DULU] — jalankan sebelum menerapkan. Hasilnya harus kosong.
-- Kalau tidak kosong: rename file tersebut ke {uid}/{timestamp}.{ext}
-- lebih dulu, atau biarkan (file lama tetap TERBACA karena SELECT tetap
-- publik; hanya hapus/overwrite-nya yang berubah).
-- ------------------------------------------------------------
-- SELECT name FROM storage.objects
-- WHERE bucket_id = 'avatars'
--   AND (storage.foldername(name))[1] !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
-- ORDER BY name;
--
-- Ringkasan isi bucket:
--   SELECT split_part(name,'/',1) AS folder, count(*)
--   FROM storage.objects WHERE bucket_id='avatars'
--   GROUP BY 1 ORDER BY 2 DESC;

-- ------------------------------------------------------------
-- Policy tulis: hanya pemilik foldernya sendiri
-- ------------------------------------------------------------
DROP POLICY IF EXISTS "avatars_insert_auth" ON storage.objects;
CREATE POLICY "avatars_insert_auth"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'avatars'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

DROP POLICY IF EXISTS "avatars_update_auth" ON storage.objects;
CREATE POLICY "avatars_update_auth"
  ON storage.objects FOR UPDATE
  TO authenticated
  USING (
    bucket_id = 'avatars'
    AND (storage.foldername(name))[1] = auth.uid()::text
  )
  WITH CHECK (
    bucket_id = 'avatars'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

DROP POLICY IF EXISTS "avatars_delete_auth" ON storage.objects;
CREATE POLICY "avatars_delete_auth"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'avatars'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

-- avatars_select_public SENGAJA TIDAK DISENTUH: foto profil dibaca lewat
-- getPublicUrl() tanpa sesi, jadi ini keputusan produk, bukan celah.
-- Sama seperti content_select_public (013/046) dan plant-scans.

-- ------------------------------------------------------------
-- [VERIFIKASI] — setelah diterapkan
-- ------------------------------------------------------------
-- A. Empat policy avatars, tiga di antaranya wajib TO authenticated:
--   SELECT policyname, cmd, roles::text, qual, with_check
--   FROM pg_policies
--   WHERE schemaname='storage' AND tablename='objects'
--     AND policyname LIKE 'avatars%'
--   ORDER BY cmd;
--
-- B. Bucket tidak berubah (tetap public, 5MB, 4 mime):
--   SELECT id, public, file_size_limit, allowed_mime_types
--   FROM storage.buckets WHERE id='avatars';

-- ============================================================
-- Dicatat ke tracker (026) — idempotent
-- ============================================================
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '051',
    'avatars_storage_policy_owner',
    'bucket avatars: kembalikan cek auth.role()=''authenticated'' yang hilang di 012 dan tambahkan kepemilikan folder (storage.foldername(name))[1] = auth.uid(); menutup penulisan anonim & overwrite avatar user lain lewat bucket public; SELECT tetap publik sebagai keputusan produk'
  )
ON CONFLICT (version) DO NOTHING;
