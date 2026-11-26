-- ============================================================
-- LangkahTani - Migration 004: Create crop_roadmaps Table
-- ============================================================
-- Tabel untuk menyimpan roadmap perawatan tanaman yang di-generate oleh AI.

CREATE TABLE IF NOT EXISTS crop_roadmaps (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  
  -- Relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,
  
  -- Roadmap data (disimpan sebagai JSONB untuk fleksibilitas)
  roadmap_data JSONB NOT NULL,
  
  -- Status roadmap
  status TEXT DEFAULT 'active',       -- active, completed, archived
  
  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index untuk query cepat
CREATE INDEX IF NOT EXISTS idx_crop_roadmaps_user ON crop_roadmaps(user_id);
CREATE INDEX IF NOT EXISTS idx_crop_roadmaps_crop ON crop_roadmaps(crop_id);
CREATE INDEX IF NOT EXISTS idx_crop_roadmaps_status ON crop_roadmaps(status);

-- =====================
-- RLS Policies
-- =====================
ALTER TABLE crop_roadmaps ENABLE ROW LEVEL SECURITY;

-- User hanya bisa baca roadmap miliknya sendiri
CREATE POLICY "crop_roadmaps_select_own"
  ON crop_roadmaps
  FOR SELECT
  USING (auth.uid() = user_id);

-- User bisa insert roadmap baru untuk dirinya sendiri
CREATE POLICY "crop_roadmaps_insert_own"
  ON crop_roadmaps
  FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- User bisa update roadmap miliknya sendiri
CREATE POLICY "crop_roadmaps_update_own"
  ON crop_roadmaps
  FOR UPDATE
  USING (auth.uid() = user_id);

-- Admin bisa akses semua roadmap
CREATE POLICY "crop_roadmaps_admin_all"
  ON crop_roadmaps
  FOR ALL
  USING (auth.role() = 'service_role');

-- =====================
-- Auto-update updated_at
-- =====================
CREATE TRIGGER update_crop_roadmaps_updated_at
  BEFORE UPDATE ON crop_roadmaps
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();
