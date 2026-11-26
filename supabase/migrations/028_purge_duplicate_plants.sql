-- ============================================================
-- LangkahTani - Migration 028: Purge Data Duplikat Non-Aktif
-- ============================================================
-- LATAR BELAKANG:
--   Migrasi 025 menonaktifkan (is_active=false) 56 copy tanaman
--   duplikat dan 666 plant_tasks yang menempel padanya, sebagai
--   langkah non-destruktif. Migrasi ini MENGHAPUS PERMANEN sisanya
--   setelah 025 terbukti stabil.
--
-- PRA-SYARAT (diverifikasi 16/09/2026, semua terpenuhi):
--   - 025 sudah dijalankan (28 aktif / 56 non-aktif)
--   - 0 user_crops menunjuk copy non-aktif (sudah repoint 025)
--   - 0 knowledge_articles menunjuk copy non-aktif
--
-- KEAMANAN:
--   - FK user_crops.plant_id -> RESTRICT: kalau ada data user baru
--     yang menunjuk copy non-aktif, DELETE GAGAL keras (fail fast),
--     tidak ada data yang setengah terhapus.
--   - plant_tasks dihapus lebih dulu secara eksplisit agar jumlahnya
--     terlihat jelas di output, bukan sekadar cascade.
--   - Guard tambahan: hanya menghapus jika SETIAP nama masih punya
--     tepat satu copy aktif (kalau tidak, seluruh migrasi batal).
--
-- CATATAN: jalankan 027 (seed artikel) lebih dulu bila belum.
-- IDEMPOTENT: re-run = no-op.
-- ============================================================

-- =====================
-- GUARD: setiap nama harus punya tepat 1 copy aktif.
-- Kalau tidak (mis. 025 belum jalan), batalkan dengan error jelas.
-- =====================
DO $$
DECLARE
  bad_names INTEGER;
BEGIN
  SELECT count(*) INTO bad_names FROM (
    SELECT lower(trim(name)) AS nk
    FROM master_plants
    GROUP BY lower(trim(name))
    HAVING count(*) FILTER (WHERE is_active) <> 1
  ) x;
  IF bad_names > 0 THEN
    RAISE EXCEPTION 'GUARD GAGAL: % nama tanaman tidak punya tepat 1 copy aktif. Jalankan migrasi 025 lebih dulu.', bad_names;
  END IF;
END $$;

-- =====================
-- 1. Hapus plant_tasks yang menempel pada copy non-aktif
-- =====================
DELETE FROM plant_tasks
WHERE plant_id IN (SELECT id FROM master_plants WHERE NOT is_active);

-- =====================
-- 2. Hapus copy tanaman non-aktif
--    (RESTRICT dari user_crops akan menolak bila ternyata masih ada
--    data user yang menunjuk di sini — itu perilaku yang diinginkan)
-- =====================
DELETE FROM master_plants WHERE NOT is_active;

-- =====================
-- 3. Rapikan template yang duplikat di copy kanonik (kasus 8 tanaman
--    yang versi task-nya berbeda antar copy): gabungan fase+judul
--    yang sama harus unik per tanaman. Simpan versi terbaru.
-- =====================
DELETE FROM plant_tasks a
USING plant_tasks b
WHERE a.plant_id = b.plant_id
  AND lower(trim(a.phase)) = lower(trim(b.phase))
  AND lower(trim(a.title)) = lower(trim(b.title))
  AND a.is_active = true
  AND b.is_active = true
  AND a.created_at < b.created_at;   -- simpan yang terbaru

-- =====================
-- 4. Catat di tracker
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  ('028', 'purge_duplicate_plants', 'sql-editor', 'Hapus permanen 56 copy tanaman non-aktif + template task duplikatnya + dedupe task kembar di copy kanonik')
ON CONFLICT (version) DO NOTHING;

-- =====================
-- VERIFIKASI SETELAH JALAN
-- =====================
-- master_plants total   : harus 28 (semua aktif)
--   SELECT count(*), count(*) FILTER (WHERE is_active) FROM master_plants;
-- plant_tasks aktif     : harus sekitar 330-345 (setelah dedupe kembar)
--   SELECT count(*) FROM plant_tasks WHERE is_active;
-- Tidak ada nama ganda  : harus 0 baris
--   SELECT lower(trim(name)), count(*) FROM master_plants
--   GROUP BY 1 HAVING count(*) > 1;
