-- ============================================================
-- LangkahTani - Migration 038: AI Chat Conversations
-- ============================================================
-- Fitur ADDITIVE untuk Chat AI terpadu (chat teks + analisis foto
-- dalam satu conversation). Fitur existing TIDAK disentuh:
--   - health_scans tetap dipakai Scan AI lama (halaman /dashboard/ai)
--   - tabel ini khusus riwayat Chat AI baru (/dashboard/chat)
--
-- Struktur:
--   ai_conversations : 1 percakapan (judul, tipe, preview)
--   ai_messages      : pesan di dalam percakapan
--
-- message_type: text | image | image_analysis | system
-- type conversation: chat | image_analysis
--
-- RLS: user hanya melihat/menghapus miliknya sendiri. Backend memakai
-- service-role + filter user_id eksplisit (pola yang sama dengan
-- harvest_records), jadi ownership tetap divalidasi di backend.
-- ============================================================

-- =====================
-- Tabel conversations
-- =====================
CREATE TABLE IF NOT EXISTS ai_conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,

  -- Judul ringkas (dari pesan pertama / diagnosis analisis)
  title TEXT NOT NULL DEFAULT 'Chat baru',

  -- chat = percakapan teks; image_analysis = mulai dari analisis foto
  type TEXT NOT NULL DEFAULT 'chat',

  -- Denormalisasi ringan untuk list riwayat (menghindari N+1 di panel)
  message_count INTEGER NOT NULL DEFAULT 0,
  last_message_preview TEXT,
  last_image_url TEXT,

  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- =====================
-- Tabel messages
-- =====================
CREATE TABLE IF NOT EXISTS ai_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  conversation_id UUID NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,

  -- user | assistant
  role TEXT NOT NULL,

  content TEXT NOT NULL DEFAULT '',
  image_url TEXT,                                  -- foto yang dianalisis / dilampirkan user

  -- text | image | image_analysis | system
  message_type TEXT NOT NULL DEFAULT 'text',

  -- Metadata provider (gemini/groq) untuk transparansi
  provider TEXT,
  model TEXT,

  -- Struktur kaya: analysis (issues/rekomendasi), knowledge_sources, dll
  metadata JSONB,

  created_at TIMESTAMPTZ DEFAULT now()
);

-- =====================
-- Index
-- =====================
CREATE INDEX IF NOT EXISTS idx_ai_conversations_user
  ON ai_conversations(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_messages_conversation
  ON ai_messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_ai_messages_user
  ON ai_messages(user_id, created_at DESC);

-- =====================
-- RLS
-- =====================
ALTER TABLE ai_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_messages ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ai_conversations_select_own ON ai_conversations;
CREATE POLICY ai_conversations_select_own ON ai_conversations
  FOR SELECT TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_conversations_insert_own ON ai_conversations;
CREATE POLICY ai_conversations_insert_own ON ai_conversations
  FOR INSERT TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_conversations_delete_own ON ai_conversations;
CREATE POLICY ai_conversations_delete_own ON ai_conversations
  FOR DELETE TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_messages_select_own ON ai_messages;
CREATE POLICY ai_messages_select_own ON ai_messages
  FOR SELECT TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_messages_insert_own ON ai_messages;
CREATE POLICY ai_messages_insert_own ON ai_messages
  FOR INSERT TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS ai_messages_delete_own ON ai_messages;
CREATE POLICY ai_messages_delete_own ON ai_messages
  FOR DELETE TO authenticated
  USING (auth.uid() = user_id);

-- Tidak ada policy UPDATE: isi pesan bersifat historis (pola sama dengan
-- article_reads) — percakapan tidak bisa diubah isinya dari klien.

-- =====================
-- Catat tracker migrasi
-- =====================
INSERT INTO schema_migrations (version, name, notes)
VALUES ('038', '038_ai_chat_conversations', 'ai_conversations + ai_messages (Chat AI terpadu, RLS user-only)')
ON CONFLICT (version) DO NOTHING;
