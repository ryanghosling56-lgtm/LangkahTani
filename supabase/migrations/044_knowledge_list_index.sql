-- ============================================================
-- LangkahTani - Migration 044: Index Query List Knowledge (Tahap 18)
-- ============================================================
-- AUDIT (Tahap 18 — Database & RLS Optimization):
--   Query list artikel yang dijalankan DI SETIAP muat halaman
--   Pengetahuan (frontend useKnowledge.fetchArticles + admin list):
--
--     SELECT ... FROM knowledge_articles
--     WHERE status = 'published'
--     ORDER BY is_featured DESC, created_at DESC;
--
--   Saat ini index yang ada: category, plant_id, related_phase,
--   GIN(tags), partial is_featured, GIN full-text (007) —
--   TIDAK ADA index yang mencakup kombinasi filter `status` +
--   sorting `created_at`. Saat tabel masih kecil (~68 baris) dampaknya
--   kecil, tetapi ini satu-satunya query list populer tanpa index
--   dan tabel konten akan terus tumbuh.
--
-- SIFAT (mengikuti pola migrasi 030_composite_indexes):
--   * ADDITIVE: hanya CREATE INDEX IF NOT EXISTS — tanpa perubahan
--     kolom/tabel/RLS/policy -> tidak bisa merusak fitur existing.
--   * IDEMPOTENT: aman dijalankan berulang di SQL Editor.
--   * Tabel masih kecil (ratusan baris) -> CREATE INDEX biasa cukup,
--     tidak perlu CONCURRENTLY.
--
-- CATATAN RLS (diaudit, TIDAK diubah di Tahap 18):
--   knowledge_articles_select_auth: TO authenticated USING (true) —
--   read-only untuk user login pada tabel konten publik-app; write
--   hanya admin/service_role. Tidak ada policy longgar untuk data
--   private user (private tables semua auth.uid() = user_id).
--
-- Cara eksekusi: jalankan isi file ini di Supabase SQL Editor
-- (pola project — lihat backend/scripts/check_migrations.py).
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_knowledge_articles_status_created
  ON knowledge_articles (status, created_at DESC);

-- Catat ke tracker (idempotent).
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '044',
    '044_knowledge_list_index',
    'sql-editor',
    'Index komposit knowledge_articles(status, created_at DESC) utk query list published (Tahap 18 audit)'
  )
ON CONFLICT (version) DO NOTHING;
