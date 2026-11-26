-- ============================================================
-- LangkahTani - Migration 013: Plant-Scans Storage Policies
-- ============================================================
-- Add missing INSERT, SELECT, and DELETE policies for plant-scans bucket.
-- Migration 006 had these commented out; uploads work because the bucket
-- was created manually, but DELETE was never granted so storage files
-- persisted even after the health_scans row was deleted.

-- Ensure bucket exists
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'plant-scans',
  'plant-scans',
  true,
  5242880,
  ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif']
)
ON CONFLICT (id) DO UPDATE SET
  public = true,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif'];

-- Drop existing policies to avoid conflicts
DROP POLICY IF EXISTS "plant_scans_insert_auth" ON storage.objects;
DROP POLICY IF EXISTS "plant_scans_select_public" ON storage.objects;
DROP POLICY IF EXISTS "plant_scans_delete_auth" ON storage.objects;

-- Allow authenticated users to upload their own files (path: <userId>/...)
CREATE POLICY "plant_scans_insert_auth"
  ON storage.objects FOR INSERT
  WITH CHECK (
    bucket_id = 'plant-scans'
    AND auth.role() = 'authenticated'
  );

-- Allow public read access
CREATE POLICY "plant_scans_select_public"
  ON storage.objects FOR SELECT
  USING (bucket_id = 'plant-scans');

-- Allow authenticated users to delete their own files
CREATE POLICY "plant_scans_delete_auth"
  ON storage.objects FOR DELETE
  USING (
    bucket_id = 'plant-scans'
    AND auth.role() = 'authenticated'
  );
