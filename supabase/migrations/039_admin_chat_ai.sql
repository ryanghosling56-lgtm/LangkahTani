-- ============================================================
-- LangkahTani - Migration 039: Admin Kelola Chat AI
-- ============================================================
-- Fitur ADDITIVE untuk modul Admin > Chat AI (5 sub-modul:
-- Overview, Percakapan, Model & Provider, Knowledge & Prompt,
-- Penggunaan & Limit). Fitur existing TIDAK disentuh:
--   - ai_conversations / ai_messages (038) tetap utuh
--   - Chat AI user tetap jalan walau tabel ini kosong
--     (backend fallback ke konfigurasi env — non-breaking)
--
-- Tabel:
--   ai_providers      : daftar provider (gemini/groq/dll) + NAMA env var
--                       key (BUKAN nilai key-nya — key tetap hanya di .env)
--   ai_models         : model per provider + capability (text/image/stream)
--   ai_admin_settings : 1 baris singleton — prompt & knowledge source
--                       toggles & limit dinamis (NULL = pakai default kode)
--   ai_usage_events   : log ringan per request (untuk Overview & Usage)
--
-- RLS: hanya admin (public.is_admin()) yang boleh akses via klien;
-- backend memakai service-role + endpoint terlindungi get_admin_user.
-- ============================================================

-- =====================
-- 1. ai_providers
-- =====================
CREATE TABLE IF NOT EXISTS ai_providers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- slug unik: 'gemini' | 'groq' | ... (dipakai backend utk routing)
  slug TEXT NOT NULL UNIQUE,

  name TEXT NOT NULL,

  -- NAMA environment variable yang menyimpan API key (mis. GEMINI_API_KEY).
  -- Nilai key TIDAK PERNAH disimpan di database.
  api_key_env TEXT NOT NULL DEFAULT '',

  is_active BOOLEAN NOT NULL DEFAULT true,

  -- Kecil = prioritas lebih tinggi saat beberapa provider setara
  priority INTEGER NOT NULL DEFAULT 100,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================
-- 2. ai_models
-- =====================
CREATE TABLE IF NOT EXISTS ai_models (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  provider_id UUID NOT NULL REFERENCES ai_providers(id) ON DELETE CASCADE,

  -- Nama model persis seperti di API provider (mis. gemini-3.6-flash)
  name TEXT NOT NULL,
  label TEXT NOT NULL DEFAULT '',

  -- Capability
  supports_text BOOLEAN NOT NULL DEFAULT true,
  supports_image BOOLEAN NOT NULL DEFAULT false,
  supports_streaming BOOLEAN NOT NULL DEFAULT true,

  is_active BOOLEAN NOT NULL DEFAULT true,
  priority INTEGER NOT NULL DEFAULT 100,   -- kecil = dicoba lebih dulu

  notes TEXT,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  UNIQUE (provider_id, name)
);

CREATE INDEX IF NOT EXISTS idx_ai_models_provider
  ON ai_models(provider_id, is_active, priority);

-- =====================
-- 3. ai_admin_settings (singleton)
-- =====================
CREATE TABLE IF NOT EXISTS ai_admin_settings (
  -- Selalu tepat 1 baris (id = 1)
  id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),

  -- NULL = pakai default yang di-hardcode di backend (providers.py)
  system_prompt TEXT,
  image_analysis_prompt TEXT,

  -- Toggle sumber knowledge yang boleh dipakai AI (knowledge-first)
  knowledge_sources JSONB NOT NULL DEFAULT '{
    "plant_guide": true,
    "articles": true,
    "plant_data": true,
    "plant_tasks": true
  }',

  -- Limit dinamis (NULL key = pakai default env)
  limits JSONB NOT NULL DEFAULT '{
    "rpm": 10,
    "daily": 100,
    "image_daily": 20
  }',

  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO ai_admin_settings (id) VALUES (1)
  ON CONFLICT (id) DO NOTHING;

-- =====================
-- 4. ai_usage_events
-- =====================
CREATE TABLE IF NOT EXISTS ai_usage_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  conversation_id UUID REFERENCES ai_conversations(id) ON DELETE SET NULL,

  provider TEXT,
  model TEXT,

  -- chat | image_analysis
  request_type TEXT NOT NULL DEFAULT 'chat',

  -- success | error | rate_limited
  status TEXT NOT NULL DEFAULT 'success',

  input_tokens INTEGER,
  output_tokens INTEGER,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_created
  ON ai_usage_events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_usage_provider
  ON ai_usage_events(provider, model, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_usage_user
  ON ai_usage_events(user_id, created_at DESC);

-- =====================
-- RLS (admin-only via klien; backend service-role bypass)
-- =====================
ALTER TABLE ai_providers ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_models ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_admin_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_usage_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ai_providers_admin_all ON ai_providers;
CREATE POLICY ai_providers_admin_all ON ai_providers
  FOR ALL TO authenticated
  USING (public.is_admin())
  WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS ai_models_admin_all ON ai_models;
CREATE POLICY ai_models_admin_all ON ai_models
  FOR ALL TO authenticated
  USING (public.is_admin())
  WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS ai_settings_admin_all ON ai_admin_settings;
CREATE POLICY ai_settings_admin_all ON ai_admin_settings
  FOR ALL TO authenticated
  USING (public.is_admin())
  WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS ai_usage_admin_read ON ai_usage_events;
CREATE POLICY ai_usage_admin_read ON ai_usage_events
  FOR SELECT TO authenticated
  USING (public.is_admin());

-- =====================
-- updated_at trigger (pola migrations existing)
-- =====================
DROP TRIGGER IF EXISTS trg_ai_providers_updated ON ai_providers;
CREATE TRIGGER trg_ai_providers_updated
  BEFORE UPDATE ON ai_providers
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_ai_models_updated ON ai_models;
CREATE TRIGGER trg_ai_models_updated
  BEFORE UPDATE ON ai_models
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_ai_settings_updated ON ai_admin_settings;
CREATE TRIGGER trg_ai_settings_updated
  BEFORE UPDATE ON ai_admin_settings
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Catat ke tracker (idempotent)
INSERT INTO schema_migrations (version, name, notes) VALUES
  (
    '039',
    'admin_chat_ai',
    'Tabel ai_providers, ai_models, ai_admin_settings, dan ai_usage_events untuk Admin > Chat AI'
  )
ON CONFLICT (version) DO NOTHING;
