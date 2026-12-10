-- ============================================================
-- LangkahTani - Migration 055: App Feedback Publication Status
-- ============================================================
-- Menambah kolom status publikasi ke tabel app_feedback.
-- Migration ini ADDITIVE: tidak menghapus atau mengubah kolom yang ada.

-- =====================
-- 1. Add status and user_approved columns
-- =====================
-- Migrasi menambahkan kolom baru untuk melacak status publikasi ulasan.
-- Status bisa: pending (menunggu review), approved (disetujui admin),
-- published (sudah tampil di landing page), hidden (disembunyikan),
-- rejected (ditolak).

-- Menambahkan kolom status ENUM jika belum ada (PostgreSQL)
DO $$
BEGIN
    -- Cek apakah enum sudah ada, jika belum buat
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'feedback_status_enum') THEN
        CREATE TYPE feedback_status_enum AS ENUM('pending', 'approved', 'published', 'hidden', 'rejected');
    END IF;
END
$$;

-- Menambahkan kolom status ke app_feedback (untuk row yang sudah ada, default 'pending')
ALTER TABLE app_feedback ADD COLUMN IF NOT EXISTS status feedback_status_enum NOT NULL DEFAULT 'pending';

-- Menambahkan kolom user_approved untuk mencatat persetujuan pengguna
ALTER TABLE app_feedback ADD COLUMN IF NOT EXISTS user_approved boolean NOT NULL DEFAULT false;

-- Menambahkan kolom published_at untuk mencatat waktu publikasi
ALTER TABLE app_feedback ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ;

-- Buat index untuk performa query berdasarkan status
CREATE INDEX IF NOT EXISTS idx_app_feedback_status ON app_feedback(status, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_app_feedback_published ON app_feedback(published_at DESC) WHERE status = 'published';

-- =====================
-- 2. Update RLS policies if needed
-- =====================
-- Polis RLS sudah ada di migrasi 054, kolom baru tidak memerlukan perubahan policy
-- karena hanya admin (service_role) yang bisa menulis status.

-- =====================
-- 3. Catatan: Migrasi ini idempotent
-- =====================
-- Aman dijalankan berulang kali. Kolom baru hanya akan ditambahkan jika belum ada.

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '055',
    'add_feedback_publication_status',
    'Menambah enum feedback_status_enum dan kolom status, user_approved, published_at pada app_feedback'
  )
ON CONFLICT (version) DO NOTHING;