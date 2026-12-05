-- ============================================================
-- LangkahTani - Migration 042: Credential Registry Source (env = utama)
-- ============================================================
-- ADDITIVE / BACKWARD-COMPATIBLE — tidak ada data dihapus, tidak ada
-- kolom/tabel existing yang diubah maknanya.
--
-- Konsep:
--   * API key di .env (GEMINI_API_KEY / GROQ_API_KEY) TETAP credential
--     utama/bawaan. Backend BOOTSTRAP mereka ke ai_credentials sebagai
--     baris source='environment' — admin TIDAK perlu memasukkan ulang.
--   * Baris environment TIDAK menyimpan nilai key di database (kolom
--     api_key_encrypted kosong) — hanya NAMA env var (api_key_env).
--     Nilai key tetap dibaca dari .env saat runtime, jadi rotasi .env
--     langsung efektif tanpa update DB.
--   * Credential tambahan dari Admin = source='admin' (backup/failover,
--     api_key_encrypted terenkripsi Fernet seperti sebelumnya).
--   * env_fingerprint = hash stabil (slug:varname) sebagai identifier
--     deduplikat bootstrap — TIDAK memuat materi key.
-- ============================================================

ALTER TABLE ai_credentials
  ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'admin';

ALTER TABLE ai_credentials
  ADD COLUMN IF NOT EXISTS api_key_env TEXT NOT NULL DEFAULT '';

ALTER TABLE ai_credentials
  ADD COLUMN IF NOT EXISTS env_fingerprint TEXT NOT NULL DEFAULT '';

-- Anti-duplikat bootstrap di level DB: satu var env per provider.
CREATE UNIQUE INDEX IF NOT EXISTS uq_ai_credentials_env_ref
  ON ai_credentials(provider_id, api_key_env)
  WHERE source = 'environment' AND api_key_env <> '';

-- Bootstrap mengisi baris environment saat startup backend / tombol
-- "Sinkron .env" di Admin. Tidak ada backfill SQL di sini (backend yang
-- mengisi agar aturan dedup + nama + priority konsisten dengan kode).

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '042',
    'credential_registry_source',
    'Menambah kolom source, api_key_env, env_fingerprint dan unique index env pada ai_credentials'
  )
ON CONFLICT (version) DO NOTHING;
