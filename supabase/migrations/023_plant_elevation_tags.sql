-- =====================
-- 023: Pencocokan tanaman berdasarkan ketinggian tempat (elevasi)
-- =====================
-- Klasifikasi dataran Indonesia:
--   dataran_rendah : < 300 mdpl (hangat, tropis)
--   dataran_sedang : 300 - 700 mdpl (sejuk)
--   dataran_tinggi : > 700 mdpl (dingin, cocok sayuran dataran tinggi)
-- Satu tanaman boleh punya beberapa tag (adaptif di beberapa dataran).
-- Elevasi user didapat dari respons Open-Meteo Forecast API (field "elevation").

ALTER TABLE master_plants
  ADD COLUMN IF NOT EXISTS elevation_tags TEXT[] NOT NULL DEFAULT '{}';

-- =====================
-- Dataran rendah (< 300 mdpl) - hangat/tropis, banyak air
-- =====================
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah'] WHERE name IN (
  'Kangkung',            -- sayuran air tropis
  'Bayam Hijau',
  'Mentimun',
  'Kacang Panjang',
  'Semangka',            -- butuh cuaca panas
  'Pisang Cavendish',
  'Pepaya',              -- sensitif dingin
  'Jamur Merang',        -- butuh suhu hangat
  'Serai',
  'Kemangi',
  'Kelor',
  'Melati',
  'Lidah Buaya'
);

-- =====================
-- Dataran sedang (300-700 mdpl) - sejuk, paling luas di Jawa
-- =====================
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah', 'dataran_sedang'] WHERE name IN (
  'Cabai Rawit',         -- adaptif
  'Tomat',               -- adaptif, lebih baik hindari dataran terlalu rendah/panas
  'Terong Ungu',
  'Jahe',
  'Kunyit',
  'Lengkuas',
  'Daun Jeruk Purut',
  'Jeruk Kesturi'
);

-- =====================
-- Dataran tinggi (> 700 mdpl) - dingin
-- =====================
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah', 'dataran_sedang', 'dataran_tinggi'] WHERE name IN (
  'Sawi Hijau',          -- sangat adaptif
  'Wortel'               -- khas dataran tinggi (dieng, dll)
);

-- Khusus tanaman yang BENAR-BENAR butuh dingin: hanya dataran tinggi/sedang
UPDATE master_plants SET elevation_tags = ARRAY['dataran_sedang', 'dataran_tinggi'] WHERE name IN (
  'Strawberry',          -- klasik dataran tinggi
  'Selada Air'
);

UPDATE master_plants SET elevation_tags = ARRAY['dataran_tinggi', 'dataran_sedang'] WHERE name IN (
  'Mawar Merah',         -- mawar lebih suka sejuk
  'Lavender'             -- lavender butuh sejuk
);

-- Jamur Tiram: toleran luas (16-30C), semua dataran
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah', 'dataran_sedang', 'dataran_tinggi']
  WHERE name = 'Jamur Tiram';

COMMENT ON COLUMN master_plants.elevation_tags IS
  'Kesesuaian ketinggian: dataran_rendah (<300 mdpl), dataran_sedang (300-700 mdpl), dataran_tinggi (>700 mdpl)';
