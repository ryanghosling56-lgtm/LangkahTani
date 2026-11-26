-- ============================================================
-- LangkahTani - Migration 014: Add Username to user_profiles
-- ============================================================
-- Add a 'username' field for the short display name shown in the
-- Dashboard header (e.g. "Royyan"), distinct from full_name.

ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS username TEXT;

-- Backfill username from full_name for existing users
UPDATE user_profiles
SET username = COALESCE(full_name, '')
WHERE username IS NULL;
