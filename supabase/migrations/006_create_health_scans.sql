-- ============================================================
-- LangkahTani - Migration 006: Create health_scans Table
-- ============================================================
-- Tabel untuk menyimpan hasil analisis kesehatan tanaman menggunakan AI Vision.

CREATE TABLE IF NOT EXISTS health_scans (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  crop_id UUID REFERENCES user_crops(id) ON DELETE SET NULL,

  -- Foto
  image_url TEXT NOT NULL,              -- URL foto di Supabase Storage

  -- Hasil analisis AI
  diagnosis TEXT NOT NULL,              -- Diagnosis utama (misal: "Kurang nitrogen")
  confidence NUMERIC(5,2) DEFAULT 0,    -- Confidence score 0-100
  plant_health TEXT DEFAULT 'unknown',  -- healthy, mild_issue, moderate_issue, severe_issue, unknown

  -- Detail hasil
  detected_issues JSONB DEFAULT '[]',   -- [{issue, severity, description}]
  recommendations JSONB DEFAULT '[]',   -- [{action, priority, description}]
  raw_response JSONB,                   -- Raw response dari Gemini

  -- Metadata
  model_used TEXT DEFAULT 'gemini-1.5-flash',
  scan_duration_ms INTEGER,

  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_health_scans_user ON health_scans(user_id);
CREATE INDEX IF NOT EXISTS idx_health_scans_crop ON health_scans(crop_id);
CREATE INDEX IF NOT EXISTS idx_health_scans_created ON health_scans(created_at DESC);

-- =====================
-- RLS Policies
-- =====================
ALTER TABLE health_scans ENABLE ROW LEVEL SECURITY;

CREATE POLICY "health_scans_select_own"
  ON health_scans FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "health_scans_insert_own"
  ON health_scans FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "health_scans_admin_all"
  ON health_scans FOR ALL
  USING (auth.role() = 'service_role');

-- =====================
-- Storage Bucket Policy (run separately if needed)
-- =====================
-- INSERT into storage.buckets (id, name, public) VALUES ('plant-scans', 'plant-scans', true)
-- ON CONFLICT (id) DO NOTHING;

-- Storage RLS policies for plant-scans bucket
-- CREATE POLICY "plant_scans_insert_auth"
--   ON storage.objects FOR INSERT
--   WITH CHECK (bucket_id = 'plant-scans' AND auth.role() = 'authenticated');

-- CREATE POLICY "plant_scans_select_public"
--   ON storage.objects FOR SELECT
--   USING (bucket_id = 'plant-scans');
