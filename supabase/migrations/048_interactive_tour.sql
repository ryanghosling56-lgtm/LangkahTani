-- ============================================================
-- LangkahTani - Migration 048: State Tur Panduan Interaktif
-- ============================================================
-- Fitur ADDITIVE: tabel "Tur Panduan Interaktif" — tepat SATU baris
-- per user (PK user_id) yang menyimpan progres & status tur dashboard:
--   - started_at   : tur pernah dibuka (auto maupun dari Pengaturan)
--   - last_step    : progres langkah terakhir (0..N-1) — persisten,
--                    dipakai untuk melanjutkan tur yang terputus
--   - completed_at : tur selesai (menekan "Selesai" di langkah terakhir)
--   - skipped_at   : user menekan "Lewati" -> tur TIDAK muncul kembali
--                    pada navigasi berikutnya (tetap bisa dijalankan ulang
--                    lewat menu Pengaturan)
--
-- PENTING (desain sesuai spesifikasi Tur Panduan):
--   - Tur hanya tampil SEKALI per user (sekali completed_at/skipped_at
--     terisi, auto-open tidak akan terjadi lagi).
--   - Persistensi lintas perangkat -> tabel di Supabase + RLS per-user,
--     konsisten dengan pola migrasi 037/046/047.
--   - Bila migrasi ini BELUM dijalankan, frontend otomatis mode
--     degradasi (localStorage) tanpa error console yang merusak UX.
--
-- TIDAK ada perubahan destruktif: tabel baru murni, schema existing
-- tidak disentuh.

-- =====================
-- 1. Tabel interactive_tour_progress
-- =====================
CREATE TABLE IF NOT EXISTS interactive_tour_progress (
  user_id      UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,

  -- Progres langkah terakhir (0-based); 0 = belum mulai
  last_step    INTEGER NOT NULL DEFAULT 0
    CHECK (last_step >= 0),

  -- Siklus tur (semua nullable: belum pernah dibuka = NULL)
  started_at   TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  skipped_at   TIMESTAMPTZ,

  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE interactive_tour_progress IS
  'State Tur Panduan Interaktif dashboard: 1 baris/user — progres langkah + status selesai/lewati. Auto-open hanya saat completed_at & skipped_at masih NULL.';

-- Auto-update updated_at (fungsi update_updated_at_column dibuat di migrasi 001)
DROP TRIGGER IF EXISTS update_interactive_tour_progress_updated_at ON interactive_tour_progress;
CREATE TRIGGER update_interactive_tour_progress_updated_at
  BEFORE UPDATE ON interactive_tour_progress
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 2. RLS (otorisasi per-user; konsisten pola migrasi 037/046/047)
-- =====================
ALTER TABLE interactive_tour_progress ENABLE ROW LEVEL SECURITY;

-- Hanya pemilik baris yang boleh MEMBACA status tur-nya
DROP POLICY IF EXISTS "tour_progress_select_own" ON interactive_tour_progress;
CREATE POLICY "tour_progress_select_own"
  ON interactive_tour_progress FOR SELECT
  USING (auth.uid() = user_id);

-- Insert hanya untuk diri sendiri (user_id wajib = auth.uid())
DROP POLICY IF EXISTS "tour_progress_insert_own" ON interactive_tour_progress;
CREATE POLICY "tour_progress_insert_own"
  ON interactive_tour_progress FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- Update hanya baris sendiri, dan tetap hanya milik sendiri sesudah update
DROP POLICY IF EXISTS "tour_progress_update_own" ON interactive_tour_progress;
CREATE POLICY "tour_progress_update_own"
  ON interactive_tour_progress FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Sengaja TIDAK ada policy DELETE: status tur adalah riwayat milik sistem
-- (sudah pernah lewat/selesai tidak boleh "dihapus" agar tidak nyasar
-- muncul berulang; jalankan ulang hanya lewat aksi Pengaturan).

-- Backend service_role (konsisten dengan pola migrasi 037/047)
DROP POLICY IF EXISTS "tour_progress_service_all" ON interactive_tour_progress;
CREATE POLICY "tour_progress_service_all"
  ON interactive_tour_progress FOR ALL
  USING (auth.role() = 'service_role')
  WITH CHECK (auth.role() = 'service_role');

-- =====================
-- 3. Catat di tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, notes)
VALUES ('048', '048_interactive_tour',
        'T27: interactive_tour_progress (progres + status tur panduan dashboard) + RLS per-user')
ON CONFLICT (version) DO NOTHING;
