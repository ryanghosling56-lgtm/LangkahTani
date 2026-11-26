-- ============================================================
-- LangkahTani - Migration 030: Composite Indexes (Optimisasi Query)
-- ============================================================
-- TUJUAN:
--   Mempercepat query yang dijalankan paling sering oleh aplikasi:
--   1. Dashboard & notifikasi: daily_tasks per user yang belum selesai
--      WHERE user_id = ? AND crop_id IN (...) AND is_completed = false
--      AND skipped_by_weather = false
--   2. Kebun Saya / cek batas tanaman aktif:
--      user_crops WHERE user_id = ? AND status IN ('planned','growing',...)
--   3. Peta progres per tanaman:
--      daily_tasks WHERE crop_id = ? AND day_number = ?
--
-- SIFAT:
--   - ADDITIVE saja: hanya CREATE INDEX IF NOT EXISTS, tidak ada
--     perubahan kolom/tabel/RLS/policy -> tidak bisa merusak fitur.
--   - IDEMPOTENT: aman dijalankan ulang.
--   - Tabel masih kecil (ratusan baris) -> CREATE INDEX biasa cukup,
--     tidak perlu CONCURRENTLY.
--
-- Catat versi ini ke schema_migrations setelah dijalankan (lihat bawah).
-- ============================================================

-- 1. daily_tasks: filter utama dashboard/notifikasi (user + status selesai)
CREATE INDEX IF NOT EXISTS idx_daily_tasks_user_incomplete
  ON daily_tasks(user_id, is_completed)
  WHERE skipped_by_weather = FALSE;

-- 2. user_crops: tanaman milik user per status (kebun, limit 5 aktif, notifikasi)
CREATE INDEX IF NOT EXISTS idx_user_crops_user_status
  ON user_crops(user_id, status);

-- 3. daily_tasks: progres per tanaman per hari
CREATE INDEX IF NOT EXISTS idx_daily_tasks_crop_day
  ON daily_tasks(crop_id, day_number);

-- =====================
-- Catat ke tracker (idempotent). Ganti 'sql-editor' sesuai cara eksekusi;
-- notes berisi ringkasan isi migrasi.
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '030',
    'composite_indexes',
    'sql-editor',
    'Index komposit: daily_tasks(user_id,is_completed) partial skipped_by_weather, user_crops(user_id,status), daily_tasks(crop_id,day_number)'
  )
ON CONFLICT (version) DO NOTHING;
