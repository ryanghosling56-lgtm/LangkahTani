-- ============================================================
-- LangkahTani - Migration 007: Create knowledge_articles Table
-- ============================================================
-- Knowledge base untuk panduan bertani, terhubung dengan tanaman.

CREATE TABLE IF NOT EXISTS knowledge_articles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  -- Konten
  title TEXT NOT NULL,
  summary TEXT NOT NULL,
  content TEXT NOT NULL,
  image_url TEXT,

  -- Klasifikasi
  category TEXT NOT NULL,          -- penanaman, perawatan, hama_penyakit, pemupukan, panen, tips
  tags TEXT[] DEFAULT '{}',

  -- Relasi ke tanaman (nullable - artikel umum tidak terikat tanaman tertentu)
  plant_id UUID REFERENCES master_plants(id) ON DELETE SET NULL,

  -- Fase pertumbuhan terkait (nullable)
  related_phase TEXT,              -- persiapan, penanaman, vegetatif, generatif, panen

  -- Metadata
  read_time_minutes INTEGER DEFAULT 5,
  difficulty TEXT DEFAULT 'pemula', -- pemula, menengah, lanjut
  is_featured BOOLEAN DEFAULT FALSE,

  -- RAG preparation: embedding vector placeholder
  -- embedding VECTOR(1536),  -- uncomment when pgvector is installed

  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index untuk search & filter
CREATE INDEX IF NOT EXISTS idx_knowledge_category ON knowledge_articles(category);
CREATE INDEX IF NOT EXISTS idx_knowledge_plant ON knowledge_articles(plant_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_phase ON knowledge_articles(related_phase);
CREATE INDEX IF NOT EXISTS idx_knowledge_tags ON knowledge_articles USING GIN(tags);
CREATE INDEX IF NOT EXISTS idx_knowledge_featured ON knowledge_articles(is_featured) WHERE is_featured = TRUE;

-- Full-text search index
CREATE INDEX IF NOT EXISTS idx_knowledge_search ON knowledge_articles
  USING GIN(to_tsvector('indonesian', title || ' ' || summary || ' ' || content));

-- =====================
-- RLS Policies
-- =====================
ALTER TABLE knowledge_articles ENABLE ROW LEVEL SECURITY;

-- Semua user yang login bisa baca knowledge
CREATE POLICY "knowledge_articles_select_auth"
  ON knowledge_articles
  FOR SELECT
  TO authenticated
  USING (true);

-- Service role bisa insert/update/delete
CREATE POLICY "knowledge_articles_admin_all"
  ON knowledge_articles
  FOR ALL
  USING (auth.role() = 'service_role');

-- =====================
-- Auto-update updated_at
-- =====================
CREATE TRIGGER update_knowledge_articles_updated_at
  BEFORE UPDATE ON knowledge_articles
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();
