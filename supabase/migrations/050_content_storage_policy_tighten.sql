-- ============================================================
-- LangkahTani - Migration 050: perketat policy storage bucket 'content'
-- ============================================================
-- TUJUAN (Priority 1 dari audit run-1:
--         supabase/migrations/016_admin_cms.sql:content_storage_policies_authenticated_only)
--
--   Policy storage.objects untuk bucket 'content' (016:207-221) hanya
--   mengecek `bucket_id = 'content' AND auth.role() = 'authenticated'`
--   pada INSERT/UPDATE/DELETE — tanpa is_admin() dan tanpa ownership.
--   Akibatnya setiap user login bisa menghapus/menimpa gambar artikel
--   & plant milik Admin CMS, sekaligus foto panen milik user lain,
--   karena bucket tersebut dipublik-read (content_select_public).
--   Ironinya, migrasi yang sama mengunci TABEL CMS dengan is_admin()
--   (016:163-190) — storage-nya saja yang terlewat, persis seperti
--   yang sudah pernah terjadi di plant-scans lalu diperbaiki di 046.
--
-- KONVENSI PATH (harus jujur dengan kode client, bukan asumsi):
--   useHarvest.ts:231 -> harvests/{userId}-{timestamp}.{ext}   (user biasa)
--   useAdmin.ts:337   -> articles/{uid}-{ts}.{ext}             (admin CMS)
--                        plants/{uid}-{ts}.{ext}               (admin CMS)
--   Jadi uid berdiri sebagai PREFIX NAMA FILE di dalam folder bersama,
--   bukan sebagai segmen path pertama. Pola (storage.foldername(name))[1]
--   = auth.uid() dari migrasi 046 TIDAK bisa disalin mentah ke sini.
--
-- ATURAN BARU:
--   SELECT  -> tetap publik (bucket public = keputusan produk, 013/046)
--   INSERT/UPDATE/DELETE:
--     * folder articles/ & plants/  -> hanya public.is_admin()
--     * folder harvests/            -> hanya pemilik berkas
--                                       (nama berkas diawali "<uid>-")
--     * folder lain / prefix bukan  -> ditolak
--   service_role (backend CMS) tidak terkena: bypass RLS.
--
-- CARA PASANG:
--   1. Uji di project Supabase STAGING lebih dulu.
--   2. Pastikan 3 alur normal tetap bisa dipakai:
--      a) user biasa mengunggah + menghapus foto panennya,
--      b) admin mengunggah + menghapus gambar artikel/plant,
--      c) backend tetap bisa menulis lewat service-role key.
--   3. Lalu terapkan lewat dashboard > SQL Editor (paste file ini).
--   4. Jalankan query di bagian [VERIFIKASI].
--
-- ROLLBACK:
--   DROP POLICY IF EXISTS "content_insert_auth"  ON storage.objects;
--   DROP POLICY IF EXISTS "content_update_auth"  ON storage.objects;
--   DROP POLICY IF EXISTS "content_delete_auth"  ON storage.objects;
--   CREATE POLICY "content_insert_auth" ON storage.objects FOR INSERT
--     WITH CHECK (bucket_id = 'content' AND auth.role() = 'authenticated');
--   CREATE POLICY "content_update_auth" ON storage.objects FOR UPDATE
--     USING (bucket_id = 'content' AND auth.role() = 'authenticated');
--   CREATE POLICY "content_delete_auth" ON storage.objects FOR DELETE
--     USING (bucket_id = 'content' AND auth.role() = 'authenticated');
--   DROP FUNCTION IF EXISTS public.is_owned_content_object(text);
-- ============================================================

-- ============================================================
-- Helper: apakah objek 'content' milik user yang sedang login?
--   - folder WAJIB harvests/ (artikel & plant milik Admin CMS)
--   - nama berkas WAJIB diawali "<uid milik pemanggil>-"
--   memakai starts_with (bukan LIKE) supaya tidak ada wildcard uid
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
    AND (storage.foldername(object_name))[1] = 'harvests'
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

-- ============================================================
-- Policy baru: CMS (admin) ATAU berkas panen milik sendiri
-- ============================================================
DROP POLICY IF EXISTS "content_insert_auth" ON storage.objects;
CREATE POLICY "content_insert_auth"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'content'
    AND (
      public.is_admin()
      OR public.is_owned_content_object(name)
    )
  );

DROP POLICY IF EXISTS "content_update_auth" ON storage.objects;
CREATE POLICY "content_update_auth"
  ON storage.objects FOR UPDATE
  TO authenticated
  USING (
    bucket_id = 'content'
    AND (
      public.is_admin()
      OR public.is_owned_content_object(name)
    )
  )
  WITH CHECK (
    bucket_id = 'content'
    AND (
      public.is_admin()
      OR public.is_owned_content_object(name)
    )
  );

DROP POLICY IF EXISTS "content_delete_auth" ON storage.objects;
CREATE POLICY "content_delete_auth"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'content'
    AND (
      public.is_admin()
      OR public.is_owned_content_object(name)
    )
  );

-- ============================================================
-- [VERIFIKASI] — jalankan setelah migrasi (SQL Editor)
-- ============================================================
-- A. Policy bucket 'content' yang berlaku sekarang:
--   SELECT policyname, cmd, roles::text, qual, with_check
--   FROM pg_policies
--   WHERE schemaname='storage' AND tablename='objects'
--     AND policyname LIKE 'content%'
--   ORDER BY cmd;
--   -- content_select_public tetap ada & tidak berubah (SELECT publik).
--   -- 3 policy tulis harus memuat is_admin() DAN is_owned_content_object(name).
--
-- B. Bucket tetap publik seperti sebelumnya (tidak berubah):
--   SELECT id, public, file_size_limit FROM storage.buckets WHERE id='content';
--
-- C. Apakah ada objek 'content' di luar konvensi baru (akan menjadi
--    tidak bisa dihapus lewat client; admin masih bisa via is_admin()):
--   SELECT split_part(name,'/',1) AS folder,
--          count(*),
--          count(*) FILTER (WHERE split_part(name,'/',2) !~ '^[0-9a-f-]{36}-')
--            AS nama_dengan_prefix_aneh
--   FROM storage.objects
--   WHERE bucket_id = 'content'
--   GROUP BY 1 ORDER BY 1;
--
-- D. Uji negatif (opsional, akun uji coba USER BIASA):
--   hapus berkas admin  : storage.from('content').remove(['articles/<uid-admin>-<ts>.jpg'])
--   -> diharapkan DITOLAK (new row violates row-level security policy)
--   hapus milik user lain: storage.from('content').remove(['harvests/<uid-lain>-<ts>.jpg'])
--   -> diharapkan DITOLAK
--
-- E. Uji positif:
--   user biasa upload ke harvests/<uid-nya>-<ts>.jpg lalu hapus -> HARUS berhasil
--   admin upload ke articles/<uid>-<ts>.jpg lalu hapus          -> HARUS berhasil
--
-- ============================================================
-- Dicatat ke tracker (026) — idempotent
-- ============================================================
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '050',
    'content_storage_policy_tighten',
    'bucket content: INSERT/UPDATE/DELETE kini butuh is_admin() (folder articles/ & plants/) ATAU kepemilikan berkas (folder harvests/ dengan awalan nama berkas <uid>-); menutup privilege escalation storage non-admin yang tidak tertangkap policy tabel 016'
  )
ON CONFLICT (version) DO NOTHING;