-- ============================================================
-- LangkahTani - Migration 047: Status Panduan Awal (Tahap 26)
-- ============================================================
-- Fitur ADDITIVE: tabel "Panduan Awal Interaktif" — tepat SATU baris
-- per user (PK user_id) yang menyimpan siklus sambutan & status panduan:
--   - started_at       : user menekan "Mulai Panduan"
--   - dismissed_at     : user menekan "Nanti Saja" (sambutan tampil 1x)
--   - completed_at     : keempat langkah terpenuhi (auto) -> sambutan
--                        tidak pernah muncul lagi
--   - winback_state    : status card panduan di dashboard
--                        ('pending'|'dismissed'|'completed'|'resumed')
--   - step_status JSONB: penanda KUNJUNGAN langkah (event otomatis dari
--                        navigasi halaman, bukan centang manual)
--
-- PENTING (desain sesuai spesifikasi Tahap 26):
--   - Progres langkah TIDAK disimpan sebagai checkbox manual. Angka
--     progres dihitung di klien dari DATA AKTUAL pengguna
--     (user_profiles, user_crops, daily_tasks, article_reads) yang
--     DIGABUNG dengan event kunjungan di step_status.
--   - Persistensi lintas perangkat -> table di Supabase + RLS per-user.
--
-- TIDAK ada perubahan destruktif: tabel baru murni, schema existing
-- tidak disentuh.

-- =====================
-- 1. Tabel guide_onboarding_steps
-- =====================
CREATE TABLE IF NOT EXISTS guide_onboarding_steps (
  user_id               UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,

  -- Siklus sambutan (semua nullable: belum pernah berinteraksi = NULL)
  started_at            TIMESTAMPTZ,
  dismissed_at          TIMESTAMPTZ,
  completed_at          TIMESTAMPTZ,

  winback_state         TEXT NOT NULL DEFAULT 'pending'
    CHECK (winback_state IN ('pending', 'dismissed', 'completed', 'resumed')),

  -- Event kunjungan langkah '1'..'4' -> {"3": true}; bukan checkbox manual
  step_status           JSONB NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(step_status) = 'object'),

  first_dashboard_visit TIMESTAMPTZ,
  last_seen_at          TIMESTAMPTZ,
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE guide_onboarding_steps IS
  'Status Panduan Awal Interaktif (T26): 1 baris/user — siklus sambutan + event kunjungan langkah. Progres langkah dihitung dari data aktual, bukan kolom manual.';

-- Auto-update updated_at (fungsi update_updated_at_column dibuat di migrasi awal)
DROP TRIGGER IF EXISTS update_guide_onboarding_steps_updated_at ON guide_onboarding_steps;
CREATE TRIGGER update_guide_onboarding_steps_updated_at
  BEFORE UPDATE ON guide_onboarding_steps
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 2. RLS (otorisasi per-user; konsisten pola migrasi 037/046)
-- =====================
ALTER TABLE guide_onboarding_steps ENABLE ROW LEVEL SECURITY;

-- Hanya pemilik baris yang boleh MEMBACA statusnya
DROP POLICY IF EXISTS "guide_steps_select_own" ON guide_onboarding_steps;
CREATE POLICY "guide_steps_select_own"
  ON guide_onboarding_steps FOR SELECT
  USING (auth.uid() = user_id);

-- Insert hanya untuk diri sendiri (user_id wajib = auth.uid())
DROP POLICY IF EXISTS "guide_steps_insert_own" ON guide_onboarding_steps;
CREATE POLICY "guide_steps_insert_own"
  ON guide_onboarding_steps FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- Update hanya baris sendiri, dan tetap hanya milik sendiri sesudah update
DROP POLICY IF EXISTS "guide_steps_update_own" ON guide_onboarding_steps;
CREATE POLICY "guide_steps_update_own"
  ON guide_onboarding_steps FOR UPDATE
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Sengaja TIDAK ada policy DELETE: status panduan adalah riwayat milik
-- sistem (sambutan tidak boleh "dihapus" agar tidak muncul berulang).

-- Backend service_role (konsisten dengan pola migrasi 037)
DROP POLICY IF EXISTS "guide_steps_service_all" ON guide_onboarding_steps;
CREATE POLICY "guide_steps_service_all"
  ON guide_onboarding_steps FOR ALL
  USING (auth.role() = 'service_role')
  WITH CHECK (auth.role() = 'service_role');

-- =====================
-- 3. Catat di tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, notes)
VALUES ('047', '047_initial_guide',
        'T26: guide_onboarding_steps (sambutan + langkah panduan awal) + RLS per-user')
ON CONFLICT (version) DO NOTHING;
