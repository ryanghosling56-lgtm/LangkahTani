-- ============================================================
-- LangkahTani - Migration 054: App Feedback / Rating (Tahap 31)
-- ============================================================
-- FITUR BARU (ADDITIVE — tidak mengubah/menghapus apapun):
--   1. app_feedback          : rating bintang 1-5 + komentar yang
--                              dikirim user (SATU baris per user —
--                              anti pengiriman ganda via UNIQUE).
--   2. user_feedback_state   : state mekanisme popup per user
--                              (cooldown 30 hari, tunda "Nanti saja",
--                              ambang aktivitas, jumlah prompt).
--
-- Hubungan dengan existing:
--   - Semua tulis dilakukan BACKEND (service-role) setelah token
--     diverifikasi GoTrue — klien tidak bisa menulis langsung.
--   - source menyimpan sumber trigger (task_completed,
--     ai_analysis_saved, first_plant_added, onboarding_completed,
--     activity_threshold, manual) untuk analisis kualitas feedback.
--
-- IDEMPOTENT: aman dijalankan berulang.
-- ============================================================

-- =====================
-- 1. Tabel app_feedback
-- =====================
CREATE TABLE IF NOT EXISTS app_feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,

  -- Rating bintang 1-5 (wajib)
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),

  -- Kategori masukan (dikirim frontend, tervalidasi di backend)
  category TEXT NOT NULL DEFAULT 'umum'
    CHECK (category IN ('umum', 'pujian', 'saran', 'keluhan', 'bug')),

  -- Komentar opsional
  comment TEXT,

  -- Sumber trigger saat popup muncul
  source TEXT NOT NULL DEFAULT 'manual'
    CHECK (source IN ('task_completed', 'ai_analysis_saved',
                      'first_plant_added', 'onboarding_completed',
                      'activity_threshold', 'manual')),

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  -- Anti pengiriman ganda: satu user satu kali menilai aplikasi
  CONSTRAINT uq_app_feedback_user UNIQUE (user_id)
);

CREATE INDEX IF NOT EXISTS idx_app_feedback_created
  ON app_feedback(created_at DESC);

-- =====================
-- 2. Tabel user_feedback_state
-- =====================
CREATE TABLE IF NOT EXISTS user_feedback_state (
  user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,

  -- Jumlah event keberhasilan tercatat (ambang aktivitas)
  event_count INTEGER NOT NULL DEFAULT 0,

  -- Berapa kali popup prompt ditampilkan
  prompt_count INTEGER NOT NULL DEFAULT 0,

  -- Waktu terakhir popup ditampilkan (dasar cooldown 30 hari)
  last_prompt_at TIMESTAMPTZ,

  -- "Nanti saja" -> tunda permintaan berikutnya sampai waktu ini
  deferred_until TIMESTAMPTZ,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- updated_at otomatis (pola yang sama dengan migrasi 001)
DROP TRIGGER IF EXISTS update_user_feedback_state_updated_at ON user_feedback_state;
CREATE TRIGGER update_user_feedback_state_updated_at
  BEFORE UPDATE ON user_feedback_state
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 3. RLS
-- =====================
ALTER TABLE app_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_feedback_state ENABLE ROW LEVEL SECURITY;

-- app_feedback: user hanya BACA miliknya; tulis hanya service_role
-- (backend) agar rating tidak bisa dipalsukan/diduplikasi dari klien.
DROP POLICY IF EXISTS "app_feedback_select_own" ON app_feedback;
CREATE POLICY "app_feedback_select_own"
  ON app_feedback FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "app_feedback_admin_all" ON app_feedback;
CREATE POLICY "app_feedback_admin_all"
  ON app_feedback FOR ALL
  USING (auth.role() = 'service_role');

-- user_feedback_state: user hanya BACA state miliknya; tulis hanya
-- service_role (cooldown/tunda dihitung server, bukan klien).
DROP POLICY IF EXISTS "user_feedback_state_select_own" ON user_feedback_state;
CREATE POLICY "user_feedback_state_select_own"
  ON user_feedback_state FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "user_feedback_state_admin_all" ON user_feedback_state;
CREATE POLICY "user_feedback_state_admin_all"
  ON user_feedback_state FOR ALL
  USING (auth.role() = 'service_role');

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '054',
    'app_feedback',
    'Tabel app_feedback dan user_feedback_state untuk ulasan aplikasi pengguna dan pelacakan cooldown prompt'
  )
ON CONFLICT (version) DO NOTHING;
