-- ============================================================
-- LangkahTani - Migration 056: Crop Roadmaps Ownership Hardening (Finding #7)
-- ============================================================
-- TUJUAN:
--   Mencegah cross-tenant write pada tabel crop_roadmaps.
--   Pada migrasi 004, policy `crop_roadmaps_insert_own` hanya mengecek:
--     WITH CHECK (auth.uid() = user_id)
--   tanpa memvalidasi kepemilikan crop_id di user_crops.
--   Akibatnya, User A yang memiliki crop UUID User B dapat meng-insert
--   atau meng-update roadmap yang mengaitkan user_id miliknya dengan
--   crop_id milik User B.
--
-- PERUBAHAN:
--   1. Ganti policy INSERT `crop_roadmaps_insert_own` dengan validasi:
--      auth.uid() = user_id DAN crop_id merupakan crop milik auth.uid().
--   2. Ganti policy UPDATE `crop_roadmaps_update_own` dengan validasi serupa
--      pada WITH CHECK agar crop_id tidak dapat dialihkan ke crop milik user lain.
--   3. Policy SELECT, DELETE, dan service_role admin tetap aman dan tidak berubah.
--
-- ROLLBACK:
--   DROP POLICY IF EXISTS "crop_roadmaps_insert_own" ON crop_roadmaps;
--   CREATE POLICY "crop_roadmaps_insert_own" ON crop_roadmaps FOR INSERT
--     WITH CHECK (auth.uid() = user_id);
--   DROP POLICY IF EXISTS "crop_roadmaps_update_own" ON crop_roadmaps;
--   CREATE POLICY "crop_roadmaps_update_own" ON crop_roadmaps FOR UPDATE
--     USING (auth.uid() = user_id);
-- ============================================================

-- 1. Hardened INSERT policy: User hanya bisa membuat roadmap untuk crop miliknya sendiri
DROP POLICY IF EXISTS "crop_roadmaps_insert_own" ON crop_roadmaps;
CREATE POLICY "crop_roadmaps_insert_own"
  ON crop_roadmaps
  FOR INSERT
  WITH CHECK (
    auth.uid() = user_id
    AND EXISTS (
      SELECT 1 FROM user_crops c
      WHERE c.id = crop_id
        AND c.user_id = auth.uid()
    )
  );

-- 2. Hardened UPDATE policy: User hanya bisa mengubah roadmap miliknya untuk crop miliknya sendiri
DROP POLICY IF EXISTS "crop_roadmaps_update_own" ON crop_roadmaps;
CREATE POLICY "crop_roadmaps_update_own"
  ON crop_roadmaps
  FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (
    auth.uid() = user_id
    AND EXISTS (
      SELECT 1 FROM user_crops c
      WHERE c.id = crop_id
        AND c.user_id = auth.uid()
    )
  );

-- 3. Catat migrasi ke tracker schema_migrations (idempotent)
INSERT INTO schema_migrations (version, name, executed_by, notes)
VALUES (
  '056',
  '056_crop_roadmaps_ownership',
  'sql-editor',
  'Finding #7: Enforce crop ownership on crop_roadmaps INSERT and UPDATE via user_crops check'
)
ON CONFLICT (version) DO NOTHING;
