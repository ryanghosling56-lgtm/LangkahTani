-- ============================================================
-- LangkahTani - Migration 010: Add DELETE policy for health_scans
-- ============================================================

-- Allow users to delete their own scan history
CREATE POLICY "health_scans_delete_own"
  ON health_scans FOR DELETE
  USING (auth.uid() = user_id);
