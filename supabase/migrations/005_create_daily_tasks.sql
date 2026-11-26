-- ============================================================
-- LangkahTani - Migration 005: Create daily_tasks Table
-- ============================================================
-- Tabel untuk melacak status penyelesaian tugas harian.

CREATE TABLE IF NOT EXISTS daily_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  crop_id UUID NOT NULL REFERENCES user_crops(id) ON DELETE CASCADE,
  roadmap_id UUID REFERENCES crop_roadmaps(id) ON DELETE SET NULL,

  -- Task info
  day_number INTEGER NOT NULL,          -- Hari ke- dalam roadmap
  phase_number INTEGER NOT NULL,        -- Nomor fase
  task_index INTEGER NOT NULL,          -- Index tugas dalam fase (0-based)
  task_text TEXT NOT NULL,              -- Teks tugas

  -- Status
  is_completed BOOLEAN DEFAULT FALSE,
  completed_at TIMESTAMPTZ,

  -- Weather auto-disable
  skipped_by_weather BOOLEAN DEFAULT FALSE,
  skip_reason TEXT,

  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now(),

  -- Unique constraint: one row per task per day per crop
  UNIQUE (crop_id, day_number, task_index)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_daily_tasks_user ON daily_tasks(user_id);
CREATE INDEX IF NOT EXISTS idx_daily_tasks_crop ON daily_tasks(crop_id);
CREATE INDEX IF NOT EXISTS idx_daily_tasks_day ON daily_tasks(day_number);

-- =====================
-- RLS Policies
-- =====================
ALTER TABLE daily_tasks ENABLE ROW LEVEL SECURITY;

CREATE POLICY "daily_tasks_select_own"
  ON daily_tasks FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "daily_tasks_insert_own"
  ON daily_tasks FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "daily_tasks_update_own"
  ON daily_tasks FOR UPDATE
  USING (auth.uid() = user_id);

-- Admin
CREATE POLICY "daily_tasks_admin_all"
  ON daily_tasks FOR ALL
  USING (auth.role() = 'service_role');

-- Auto-update updated_at
CREATE TRIGGER update_daily_tasks_updated_at
  BEFORE UPDATE ON daily_tasks
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();
