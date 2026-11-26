-- ============================================================
-- LangkahTani - Migration 037: Pelacakan Baca Artikel
-- ============================================================
-- Fitur ADDITIVE untuk achievement "Rajin Belajar" (read_10,
-- condition_type 'articles_read', target 10 — di-seed di 036).
--
-- Desain anti-gaming (konsisten dgn evaluasi achievement Harvest):
--   - Satu artikel dihitung SEKALI per user (PK komposit) — buka
--     ulang artikel yang sama TIDAK menaikkan counter.
--   - Hanya artikel PUBLISHED yang dihitung (draft tidak).
--   - Counter 'articles_read' dihitung backend via COUNT tabel ini
--     — klien tidak pernah menulis angka, hanya baris log baca.
--
-- TIDAK ADA perubahan destruktif: tabel baru murni, schema existing
-- tidak disentuh sama sekali.

-- =====================
-- 1. Tabel article_reads
-- =====================
CREATE TABLE IF NOT EXISTS article_reads (
  user_id    UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  article_id UUID NOT NULL REFERENCES knowledge_articles(id) ON DELETE CASCADE,
  read_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

  -- Satu artikel dihitung sekali per user (idempotent by design)
  PRIMARY KEY (user_id, article_id)
);

-- Index untuk COUNT per user (evaluasi achievement) — PK sudah mencakup
-- (user_id, article_id); index ini untuk efisiensi query "tail" per user.
CREATE INDEX IF NOT EXISTS idx_article_reads_user
  ON article_reads (user_id, read_at DESC);

COMMENT ON TABLE article_reads IS
  'Log baca artikel per user (1 baris per user+artikel). Counter achievement "Rajin Belajar" = COUNT baris user tsb.';

-- =====================
-- 2. RLS
-- =====================
ALTER TABLE article_reads ENABLE ROW LEVEL SECURITY;

-- User boleh MELIHAT log baca miliknya sendiri saja
DROP POLICY IF EXISTS "article_reads_select_own" ON article_reads;
CREATE POLICY "article_reads_select_own"
  ON article_reads FOR SELECT
  USING (auth.uid() = user_id);

-- User hanya bisa MENAMBAH baris miliknya sendiri (dedupe via PK;
-- sengaja TIDAK ada policy UPDATE/DELETE -> log baca tidak bisa
-- dipalsukan/dikurangi dari klien)
DROP POLICY IF EXISTS "article_reads_insert_own" ON article_reads;
CREATE POLICY "article_reads_insert_own"
  ON article_reads FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- Backend service_role: butuh baca lintas user untuk evaluasi achievement
-- (pola sama dengan policy service_role di migrasi 036)
DROP POLICY IF EXISTS "article_reads_service_all" ON article_reads;
CREATE POLICY "article_reads_service_all"
  ON article_reads FOR ALL
  USING (auth.role() = 'service_role')
  WITH CHECK (auth.role() = 'service_role');

-- =====================
-- 3. Catat di tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, notes)
VALUES ('037', '037_article_reads',
        'article_reads (log baca per user+artikel, PK komposit) + RLS untuk achievement Rajin Belajar')
ON CONFLICT (version) DO NOTHING;
