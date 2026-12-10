-- ============================================================
-- LangkahTani - Migration 041: Usage Monitoring Chat AI (TAHAP 13)
-- ============================================================
-- ADDITIVE / BACKWARD-COMPATIBLE — tidak ada tabel baru, tidak ada
-- data dihapus, tidak ada tabel fitur lain yang disentuh.
--
-- Reuse tabel ai_usage_events (migrasi 039) — audit schema menunjukkan
-- log usage Chat AI sudah ada, hanya kekurangan 2 kolom monitoring:
--   duration_ms : response time per request (ms)
--   error_code  : klasifikasi ringkas saat status='error'/'rate_limited'
--                 (rate_limit | invalid_credential | timeout |
--                  vision_unavailable | empty_response | ...)
--
-- Backend TETAP jalan sebelum migrasi ini dijalankan: code path
-- _log_usage() di routers/chat.py otomatis fallback insert tanpa
-- kedua kolom bila PostgREST menolak (backward compatible).
-- ============================================================

ALTER TABLE ai_usage_events
  ADD COLUMN IF NOT EXISTS duration_ms INTEGER;

ALTER TABLE ai_usage_events
  ADD COLUMN IF NOT EXISTS error_code TEXT;

-- Index kecil untuk filter error di Admin > Penggunaan & Limit
CREATE INDEX IF NOT EXISTS idx_ai_usage_error_code
  ON ai_usage_events(error_code, created_at DESC)
  WHERE error_code IS NOT NULL;

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '041',
    'ai_usage_monitoring',
    'Menambah kolom duration_ms dan error_code serta index error pada ai_usage_events'
  )
ON CONFLICT (version) DO NOTHING;
