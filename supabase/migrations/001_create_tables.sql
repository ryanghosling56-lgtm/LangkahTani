-- ============================================================
-- LangkahTani - Migration 001: Create Tables
-- ============================================================
-- Run this in Supabase SQL Editor or via CLI:
--   supabase db push
--   or paste in Dashboard > SQL Editor

-- =====================
-- 1. master_plants
-- =====================
-- Tabel referensi tanaman yang tersedia di platform.
-- Digunakan untuk rekomendasi tanaman saat onboarding.

CREATE TABLE IF NOT EXISTS master_plants (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  
  -- Identitas tanaman
  name TEXT NOT NULL,
  scientific_name TEXT,
  category TEXT NOT NULL,              -- sayuran, buah, rempah, bunga, dll
  
  -- Kriteria onboarding
  media_tanam TEXT[] NOT NULL DEFAULT '{}',  -- pot/polybag, tanah_direct, hidroponik
  estimated_budget_min NUMERIC NOT NULL DEFAULT 0,
  estimated_budget_max NUMERIC NOT NULL DEFAULT 0,
  luas_lahan_min NUMERIC NOT NULL DEFAULT 0,   -- dalam m2
  luas_lahan_max NUMERIC NOT NULL DEFAULT 0,
  
  -- Info tambahan
  difficulty TEXT DEFAULT 'sedang',    -- mudah, sedang, sulit
  growth_duration_days INTEGER,        -- estimasi hari hingga panen
  description TEXT,
  care_tips TEXT,
  image_url TEXT,
  
  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index untuk filter cepat
CREATE INDEX IF NOT EXISTS idx_master_plants_category ON master_plants(category);
CREATE INDEX IF NOT EXISTS idx_master_plants_media ON master_plants USING GIN(media_tanam);
CREATE INDEX IF NOT EXISTS idx_master_plants_difficulty ON master_plants(difficulty);

-- =====================
-- 2. user_crops
-- =====================
-- Tabel tanaman yang dipilih/pitanam oleh user.
-- Data disimpan saat user menyelesaikan onboarding.

CREATE TABLE IF NOT EXISTS user_crops (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  
  -- Relasi
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  plant_id UUID NOT NULL REFERENCES master_plants(id) ON DELETE RESTRICT,
  
  -- Data onboarding
  media_tanam TEXT NOT NULL,           -- pot/polybag, tanah_direct, hidroponik
  luas_lahan NUMERIC NOT NULL,         -- dalam m2
  budget NUMERIC NOT NULL,             -- estimasi budget dalam RIBU
  
  -- Lokasi (opsional)
  latitude NUMERIC,
  longitude NUMERIC,
  location_name TEXT,
  
  -- Status tanaman
  status TEXT DEFAULT 'planned',       -- planned, growing, harvested, failed
  planted_at TIMESTAMPTZ,
  
  -- Timestamps
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index untuk query user-specific
CREATE INDEX IF NOT EXISTS idx_user_crops_user ON user_crops(user_id);
CREATE INDEX IF NOT EXISTS idx_user_crops_status ON user_crops(status);
CREATE INDEX IF NOT EXISTS idx_user_crops_plant ON user_crops(plant_id);

-- =====================
-- 3. Auto-update updated_at
-- =====================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_master_plants_updated_at
  BEFORE UPDATE ON master_plants
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_crops_updated_at
  BEFORE UPDATE ON user_crops
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();
