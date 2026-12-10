-- ============================================================
-- LangkahTani - Migration 040: AI Credentials (Tahap 4)
-- ============================================================
-- Registry CREDENTIAL terpusat untuk AI Gateway / Model Router.
-- Sebelumnya API key hanya hidup di backend .env (env vars). Migrasi ini
-- menambahkan tabel admin-managed untuk mengelola credential di dalam DB
-- dengan aturan KEAMANAN:
--   * Nilai API key DIENKRIPSI (Fernet, kunci derive dari
--     AI_CREDENTIAL_SECRET / SUPABASE_SERVICE_ROLE_KEY di backend) ->
--     database menyimpan api_key_encrypted, BUKAN key mentah.
--   * Key TIDAK PERNAH dikirim ke frontend, TIDAK PERNAH muncul di
--     response API (hanya masking "AIzaS…abcd"), TIDAK PERNAH masuk log.
--   * Backend (service-role) satu-satunya yang bisa dekripsi.
--
-- NON-BREAKING: jika tabel ini kosong / belum dijalankan, backend tetap
-- memakai API key env (.env) seperti sebelumnya (fallback identik pola
-- model_registry) — Chat AI tidak pernah rusak karena migrasi ini.
--
-- Fitur existing TIDAK disentuh: ai_providers / ai_models (039) utuh;
-- ai_credentials hanya menambah baris credential per provider.
-- ============================================================

CREATE TABLE IF NOT EXISTS ai_credentials (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Provider pemilik key (ON DELETE CASCADE: hapus provider = hapus keynya)
  provider_id UUID NOT NULL REFERENCES ai_providers(id) ON DELETE CASCADE,

  -- Nama/label credential agar admin mudah mengenali
  -- (mis. "Gemini utama", "Groq produksi")
  name TEXT NOT NULL,

  -- API key DIENKRIPSI (Fernet) — tidak pernah disimpan plain text.
  api_key_encrypted TEXT NOT NULL,

  -- Project ID provider bila diperlukan (mis. GCP project Gemini) — opsional
  project_id TEXT NOT NULL DEFAULT '',

  -- Status credential: aktif = kandidat dipakai gateway (urut priority)
  is_active BOOLEAN NOT NULL DEFAULT true,

  -- Kecil = diproyeksikan lebih dulu saat beberapa credential aktif
  priority INTEGER NOT NULL DEFAULT 100,

  -- Observabilitas (ditulis fire-and-forget oleh gateway saat stream)
  last_used_at TIMESTAMPTZ,
  last_error TEXT,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_credentials_provider
  ON ai_credentials(provider_id, is_active, priority);

-- =====================
-- RLS (admin-only via klien; backend service-role bypass)
-- =====================
ALTER TABLE ai_credentials ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ai_credentials_admin_all ON ai_credentials;
CREATE POLICY ai_credentials_admin_all ON ai_credentials
  FOR ALL TO authenticated
  USING (public.is_admin())
  WITH CHECK (public.is_admin());

-- =====================
-- updated_at trigger (pola migrasi existing)
-- =====================
DROP TRIGGER IF EXISTS trg_ai_credentials_updated ON ai_credentials;
CREATE TRIGGER trg_ai_credentials_updated
  BEFORE UPDATE ON ai_credentials
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '040',
    'ai_credentials',
    'Tabel ai_credentials terenkripsi Fernet untuk AI Gateway / Model Router'
  )
ON CONFLICT (version) DO NOTHING;
