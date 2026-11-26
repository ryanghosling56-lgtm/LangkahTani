-- ============================================================
-- LangkahTani - Migration 015: Climate Tags for Plants
-- ============================================================
-- Menambahkan climate_tags ke master_plants untuk mencocokkan
-- tanaman dengan kondisi musim di lokasi pengguna.
--
-- Nilai yang dipakai:
--   'cocok_hujan'  -> tanaman yang cocok ditanam saat musim hujan
--   'tahan_kering' -> tanaman yang tahan / cocok saat musim kemarau
-- ============================================================

ALTER TABLE master_plants
  ADD COLUMN IF NOT EXISTS climate_tags TEXT[] NOT NULL DEFAULT '{}';

-- =====================
-- Tag tanaman
-- =====================

-- Cocok musim hujan (butuh banyak air / tumbuh baik saat hujan)
UPDATE master_plants SET climate_tags = ARRAY['cocok_hujan'] WHERE name IN (
  'Kangkung',
  'Bayam Hijau',
  'Sawi Hijau',
  'Selada Air',
  'Mentimun',
  'Kacang Panjang',
  'Wortel',
  'Pisang Cavendish',
  'Pepaya',
  'Jahe',
  'Kunyit',
  'Lengkuas',
  'Serai',
  'Kemangi',
  'Jamur Tiram',
  'Jamur Merang'
);

-- Tahan musim kemarau (butuh sinar matahari penuh / toleran kering)
UPDATE master_plants SET climate_tags = ARRAY['tahan_kering'] WHERE name IN (
  'Cabai Rawit',
  'Tomat',
  'Terong Ungu',
  'Semangka',
  'Jeruk Kesturi',
  'Daun Jeruk Purut',
  'Kelor',
  'Melati',
  'Mawar Merah',
  'Lavender',
  'Lidah Buaya'
);