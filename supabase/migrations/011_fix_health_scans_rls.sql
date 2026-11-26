-- ============================================================
-- LangkahTani - Migration 011: Fix health_scans RLS
-- ============================================================

-- Drop existing policies
DROP POLICY IF EXISTS "health_scans_select_own" ON health_scans;
DROP POLICY IF EXISTS "health_scans_insert_own" ON health_scans;
DROP POLICY IF EXISTS "health_scans_admin_all" ON health_scans;
DROP POLICY IF EXISTS "health_scans_delete_own" ON health_scans;

-- Allow users to read their own scans
CREATE POLICY "health_scans_select_own"
  ON health_scans FOR SELECT
  USING (auth.uid() = user_id);

-- Allow users to insert their own scans
CREATE POLICY "health_scans_insert_own"
  ON health_scans FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- Allow backend (service_role) to do everything
CREATE POLICY "health_scans_service_role_all"
  ON health_scans FOR ALL
  USING (auth.role() = 'service_role');

-- Allow authenticated users to delete their own scans
CREATE POLICY "health_scans_delete_own"
  ON health_scans FOR DELETE
  USING (auth.uid() = user_id);
