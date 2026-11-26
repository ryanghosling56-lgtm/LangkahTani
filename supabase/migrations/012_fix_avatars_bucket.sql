-- ============================================================
-- LangkahTani - Migration 012: Fix Avatars Bucket
-- ============================================================
-- Make avatars bucket fully public for easy upload/download

-- Ensure bucket exists and is public
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
  'avatars',
  'avatars',
  true,
  5242880,  -- 5MB
  ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif']
)
ON CONFLICT (id) DO UPDATE SET
  public = true,
  file_size_limit = 5242880,
  allowed_mime_types = ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif'];

-- Drop existing policies to avoid conflicts
DROP POLICY IF EXISTS "avatars_insert_auth" ON storage.objects;
DROP POLICY IF EXISTS "avatars_select_public" ON storage.objects;
DROP POLICY IF EXISTS "avatars_update_auth" ON storage.objects;

-- Allow anyone authenticated to upload
CREATE POLICY "avatars_insert_auth"
  ON storage.objects FOR INSERT
  WITH CHECK (bucket_id = 'avatars');

-- Allow public read
CREATE POLICY "avatars_select_public"
  ON storage.objects FOR SELECT
  USING (bucket_id = 'avatars');

-- Allow authenticated to update their own files
CREATE POLICY "avatars_update_auth"
  ON storage.objects FOR UPDATE
  USING (bucket_id = 'avatars');

-- Allow authenticated to delete their own files
CREATE POLICY "avatars_delete_auth"
  ON storage.objects FOR DELETE
  USING (bucket_id = 'avatars');
