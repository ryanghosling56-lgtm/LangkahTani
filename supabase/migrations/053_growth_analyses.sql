-- ============================================================
-- LangkahTani - Migration 053: Analisis Tanaman (AI) pada Detail Progress
-- ============================================================
-- FITUR BARU (ADDITIVE - tidak mengubah tabel/kolom existing):
--   growth_analyses : riwayat hasil Analisis Tanaman berbasis AI Vision
--                     per tanaman (user_crops). Satu foto = satu analisis =
--                     satu baris riwayat TERPISAH dari growth_logs
--                     (pengukuran AKTUAL user tidak pernah tertimpa AI).
--
-- PRINSIP DATA:
--   - Kolom ringkasan (overall_condition, confidence, headline, dll.) adalah
--     proyeksi flat dari JSON `result` untuk list/UI yang cepat.
--   - `result` JSONB adalah SATU sumber detail (ditemukan visual, dugaan
--     hama/penyakit, dugaan fase, rekomendasi, keterbatasan).
--   - Estimasi fase dari AI hanyalah "phase_estimate" -> tidak pernah
--     mengubah plant_phase_status / fase aktif tanpa konfirmasi user
--     (yang dilakukan lewat endpoint /phase yang sudah ada).
--   - Foto disimpan di bucket 'plant-scans' (folder milik user, kebijakan
--     tulis migrasi 046) sebagai PATH/URL - TIDAK ada BLOB/base64.
--
-- IDEMPOTENT: aman dijalankan berulang.
-- CARA PASANG: Supabase SQL Editor (DDL tidak bisa lewat PostgREST).
-- ============================================================

-- =====================
-- 1. growth_analyses
-- =====================
CREATE TABLE IF NOT EXISTS growth_analyses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Kepemilikan & relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  user_crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,

  -- Foto yang dianalisis (bucket 'plant-scans', dalam folder uid pemilik)
  photo_url TEXT NOT NULL,

  -- Proyeksi ringkasan (dari `result`, disimpan saat insert backend)
  headline TEXT,
  overall_condition TEXT CHECK (
    overall_condition IS NULL OR overall_condition IN
    ('healthy', 'mild_issue', 'moderate_issue', 'severe_issue', 'uncertain')
  ),
  confidence INTEGER CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 100),
  photo_quality TEXT CHECK (
    photo_quality IS NULL OR photo_quality IN ('good', 'acceptable', 'poor')
  ),
  needs_better_photo BOOLEAN NOT NULL DEFAULT FALSE,
  phase_estimate_name TEXT,
  plant_detected_name TEXT,

  -- Detail lengkap (satuhu dengan prompt AI; normalized oleh backend)
  result JSONB NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(result) = 'object'),

  -- Meta model
  model_used TEXT,
  analysis_duration_ms INTEGER CHECK (analysis_duration_ms IS NULL OR analysis_duration_ms >= 0),

  -- Status tinjauan user: hasil tersimpan otomatis (draft), lalu
  -- dikonfirmasi user setelah diperiksa. Hanya hasil terkonfirmasi
  -- yang boleh dipakai UI sebagai dasar aksi (mis. konfirmasi fase).
  is_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  confirmed_at TIMESTAMPTZ,
  user_note TEXT,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_growth_analyses_crop_created
  ON growth_analyses(user_crop_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_growth_analyses_user_created
  ON growth_analyses(user_id, created_at DESC);

DROP TRIGGER IF EXISTS update_growth_analyses_updated_at ON growth_analyses;
CREATE TRIGGER update_growth_analyses_updated_at
  BEFORE UPDATE ON growth_analyses
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- =====================
-- 2. RLS (pola identik growth_logs/harvest_records)
-- =====================
-- User hanya boleh barisnya sendiri; backend (service_role) bebas penuh
-- karena sudah memfilter ownership di service layer.
ALTER TABLE growth_analyses ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "growth_analyses_select_own" ON growth_analyses;
CREATE POLICY "growth_analyses_select_own"
  ON growth_analyses FOR SELECT
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "growth_analyses_admin_all" ON growth_analyses;
CREATE POLICY "growth_analyses_admin_all"
  ON growth_analyses FOR ALL
  USING (auth.role() = 'service_role');

-- Catatan storage: TIDAK ada perubahan kebijakan Storage di migrasi ini.
-- Foto Analisis Tanaman disimpan di bucket 'plant-scans' folder `uid/...`
-- yang kebijakan tulisnya SUDAH ketat (migrasi 046): hanya pemilik uid yang
-- boleh menulis - >= jadi tidak ada foto pribadi yang dibuat publik baru.

-- ============================================================
-- Dicatat ke tracker (026) - idempotent
-- ============================================================
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '053',
    'growth_analyses',
    'Analisis Tanaman berbasis AI Vision pada Detail Progress: growth_analyses (riwayat analisis per foto: kondisi visual, dugaan hama/penyakit, dugaan fase, rekomendasi, keterbatasan + status konfirmasi user) - terpisah dari growth_logs, estimasi fase AI tidak pernah mengubah fase aktif tanpa konfirmasi user, foto via bucket plant-scans milik user'
  )
ON CONFLICT (version) DO NOTHING;
