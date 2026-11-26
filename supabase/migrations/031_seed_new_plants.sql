-- ============================================================
-- LangkahTani - Migration 031: Seed 20 Tanaman Baru
-- ============================================================
-- Menambah 20 tanaman baru ke master_plants mengikuti PERSIS
-- pola seed 003 (12 kolom, INSERT ... SELECT VALUES dengan
-- WHERE NOT EXISTS per nama = idempotent, aman dijalankan ulang).
--
-- ATURAN KEAMANAN:
--   - INSERT only. Tidak UPDATE/DELETE record existing.
--   - Tidak ALTER/DROP TABLE. Tidak mengubah schema.
--   - Duplikat nama otomatis dilewati (WHERE NOT EXISTS +
--     unique index 025 uniq_master_plants_active_name).
--   - Tag musik/elevasi diisi HANYA untuk baris yang tag-nya
--     masih kosong '{}' (guard = '{}'), jadi tanaman existing
--     yang kebetulan senama tidak akan tersentuh.
--
-- Kategori mengikuti yang sudah ada di DB:
--   sayuran, buah, rempah, bunga, jamur
-- Media tanam enum: pot_polybag, tanah_direct, hidroponik
-- Budget dalam RIBU Rupiah, Luas dalam m2.
-- ============================================================

INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

-- =====================
-- SAYURAN
-- =====================

-- Pakcoy
('Pakcoy', 'Brassica chinensis', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct', 'hidroponik'],
 10, 40, 0.5, 5, 'mudah', 45,
 'Sayuran hijau khas masakan Asia, cepat panen dan cocok untuk pemula.',
 'Siram teratur, hindari genangan di daun. Panen 40-50 hari saat daun roset penuh.'),

-- Brokoli
('Brokoli', 'Brassica oleracea var. italica', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 20, 80, 1, 10, 'sedang', 90,
 'Sayuran kaya nutrisi, kepala bunganya dimakan sebagai sayur sehat.',
 'Butuh cuaca sejuk dan sinar matahari cukup. Panen saat kepala masih padat sebelum kuncup mekar.'),

-- Kol / Kubis
('Kol', 'Brassica oleracea var. capitata', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 60, 1, 10, 'sedang', 85,
 'Sayuran berkepala bulat dengan daun rapat, bahan dasar capcay dan sayur campur.',
 'Tanah gembur dan lembab, beri pupuk nitrogen. Panen saat kepala padat dan berat.'),

-- Buncis
('Buncis', 'Phaseolus vulgaris', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 50, 0.5, 10, 'mudah', 60,
 'Kacang polong hijau yang dipanen saat muda, kaya protein dan serat.',
 'Sediakan ajir atau turangga untuk merambat. Panen saat polong masih renyah dan penuh.'),

-- Pare
('Pare', 'Momordica charantia', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 60, 1, 10, 'mudah', 70,
 'Buah pahit yang populer untuk lodeh dan tumisan, mudah tumbuh di iklim tropis.',
 'Rambatkan pada ajir agar buah bersih. Siram teratur. Panen saat buah hijau muda.'),

-- Labu Siam
('Labu Siam', 'Sechium edule', 'sayuran',
 ARRAY['tanah_direct'],
 20, 70, 2, 15, 'mudah', 120,
 'Sayuran rambat khas daerah sejuk, sering dimasak lodeh, tumis, dan cah.',
 'Butuh ruang rambat luas dan tanah lembab. Panen saat buah masih muda mengilap.'),

-- =====================
-- BUAH
-- =====================

-- Mangga
('Mangga', 'Mangifera indica', 'buah',
 ARRAY['tanah_direct'],
 50, 250, 4, 25, 'sedang', 1095,
 'Buah raja tropis yang manis dan harum, favorit semua kalangan.',
 'Butuh lahan luas dan sinar matahari penuh. Panen pertama 3-4 tahun dari bibit okulasi.'),

-- Alpukat
('Alpukat', 'Persea americana', 'buah',
 ARRAY['tanah_direct'],
 60, 300, 4, 25, 'sedang', 1460,
 'Buah lembut kaya lemak sehat, cocok untuk jus, salad, dan dekorasi kue.',
 'Pohon besar, butuh lahan luas dan air teratur. Panen pertama 4-5 tahun dari bibit okulasi.'),

-- Nanas
('Nanas', 'Ananas comosus', 'buah',
 ARRAY['pot_polybag', 'tanah_direct'],
 25, 100, 1, 10, 'mudah', 540,
 'Buah tropis manis-asam, bisa ditanam dari mahkota buahnya sendiri.',
 'Tanam dari mahkota atau slip. Tahan kering, hindari genangan. Panen 18-24 bulan saat aromanya harum.'),

-- Jambu Biji
('Jambu Biji', 'Psidium guajava', 'buah',
 ARRAY['pot_polybag', 'tanah_direct'],
 30, 120, 2, 15, 'mudah', 365,
 'Buah rakyat kaya vitamin C, mudah tumbuh di berbagai kondisi lahan.',
 'Pemeliharaan mudah, cukup pemangkasan rutin. Panen saat kulit hijau kekuningan.'),

-- Melon
('Melon', 'Cucumis melo', 'buah',
 ARRAY['pot_polybag', 'tanah_direct', 'hidroponik'],
 30, 120, 1, 10, 'sedang', 90,
 'Buah manis segar dengan kulit bermesh, cocok untuk greenhouse dan pot.',
 'Butuh air teratur dan cuaca panas. Panen saat mesh jelas terbentuk dan aromanya wangi.'),

-- Nangka
('Nangka', 'Artocarpus heterophyllus', 'buah',
 ARRAY['tanah_direct'],
 40, 200, 5, 30, 'sedang', 1460,
 'Buah besar aromatis, dimasak saat muda untuk gudeg atau dimakan saat matang.',
 'Pohon besar, butuh lahan luas jauh dari bangunan. Panen pertama 4-5 tahun dari bibit okulasi.'),

-- =====================
-- REMPAH & BUMBU DAPUR
-- =====================

-- Bawang Merah
('Bawang Merah', 'Allium ascalonicum', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 60, 0.5, 5, 'sedang', 90,
 'Bumbu dapur utama masakan Indonesia, mudah ditanam dari siung umbi.',
 'Tanah gembur dengan drainase baik, jangan tergenang. Panen saat daun rebah dan menguning.'),

-- Bawang Putih
('Bawang Putih', 'Allium sativum', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 20, 70, 0.5, 5, 'sedang', 120,
 'Bumbu dapur wajib, paling cocok ditanam di dataran tinggi yang sejuk.',
 'Butuh suhu sejuk dan matahari cukup. Panen saat 60% daun menguning.'),

-- Daun Bawang
('Daun Bawang', 'Allium fistulosum', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct', 'hidroponik'],
 10, 40, 0.25, 5, 'mudah', 60,
 'Bumbu tabur segar untuk sup, tumis, dan gorengan, cepat panen.',
 'Potong daunnya, umbi akan tumbuh lagi. Bisa dipanen berkali-kali dari satu tanaman.'),

-- Seledri
('Seledri', 'Apium graveolens', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct', 'hidroponik'],
 15, 50, 0.25, 5, 'sedang', 80,
 'Daun aromatik untuk garnish dan pelengkap sup, segar khas masakan.',
 'Tanah harus selalu lembab, tidak tahan kering. Panen daun sesuai kebutuhan dapur.'),

-- Kencur
('Kencur', 'Kaempferia galanga', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 60, 0.5, 5, 'mudah', 210,
 'Rimpang wajib jamu dan bumbu pecel, aromanya khas dan kuat.',
 'Tanam rimpang di tanah gembur. Panen 6-8 bulan saat rimpang cukup besar.'),

-- Temulawak
('Temulawak', 'Curcuma xanthorrhiza', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 60, 1, 10, 'mudah', 300,
 'Rimpang pahit bahan jamu kunyit asam dan obat tradisional.',
 'Sama seperti jahe, tanam rimpang di tanah gembur. Panen 8-12 bulan saat rimpang besar.'),

-- Pandan
('Pandan', 'Pandanus amaryllifolius', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 50, 0.25, 5, 'mudah', 180,
 'Daun wangi pelengkap masakan nasi, cendol, dan kue tradisional.',
 'Tanam di tempat lembab dan teduh separuh. Ambil daun muda sesuai kebutuhan.'),

-- Mint
('Mint', 'Mentha spicata', 'rempah',
 ARRAY['pot_polybag', 'hidroponik'],
 10, 40, 0.25, 2, 'mudah', 60,
 'Herbal segar untuk teh, mojito, dan garnish dessert, cepat tumbuh.',
 'Tanam di pot agar tidak menyebar liar. Siram teratur, panen pucuk daun muda.')

) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);

-- =====================
-- Tag musim (pola migrasi 015)
-- HANYA untuk baris yang climate_tags masih kosong '{}'
-- =====================

-- Cocok musim hujan (butuh banyak air / tumbuh baik saat hujan)
UPDATE master_plants SET climate_tags = ARRAY['cocok_hujan']
WHERE name IN (
  'Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Labu Siam',
  'Alpukat', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak',
  'Pandan', 'Mint'
) AND climate_tags = '{}';

-- Tahan / cocok musim kemarau
UPDATE master_plants SET climate_tags = ARRAY['tahan_kering']
WHERE name IN (
  'Bawang Merah', 'Bawang Putih', 'Pare', 'Mangga',
  'Nanas', 'Jambu Biji', 'Melon', 'Nangka'
) AND climate_tags = '{}';

-- =====================
-- Tag elevasi (pola migrasi 023)
-- HANYA untuk baris yang elevation_tags masih kosong '{}'
-- =====================

-- Sangat adaptif: rendah + sedang + tinggi
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah', 'dataran_sedang', 'dataran_tinggi']
WHERE name IN ('Pakcoy') AND elevation_tags = '{}';

-- Dataran rendah + sedang (hangat, tropis)
UPDATE master_plants SET elevation_tags = ARRAY['dataran_rendah', 'dataran_sedang']
WHERE name IN (
  'Bawang Merah', 'Pare', 'Mangga', 'Nanas', 'Jambu Biji',
  'Melon', 'Nangka', 'Kencur', 'Temulawak', 'Pandan'
) AND elevation_tags = '{}';

-- Dataran sedang + tinggi (sejuk, khas dataran tinggi)
UPDATE master_plants SET elevation_tags = ARRAY['dataran_sedang', 'dataran_tinggi']
WHERE name IN (
  'Bawang Putih', 'Brokoli', 'Kol', 'Buncis', 'Labu Siam',
  'Daun Bawang', 'Seledri', 'Alpukat', 'Mint'
) AND elevation_tags = '{}';

-- =====================
-- Catat ke tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '031',
    'seed_new_plants',
    'sql-editor',
    'Seed 20 tanaman baru (sayuran: pakcoy/brokoli/kol/buncis/pare/labu siam; buah: mangga/alpukat/nanas/jambu biji/melon/nangka; rempah: bawang merah/putih, daun bawang, seledri, kencur, temulawak, pandan, mint) + climate_tags & elevation_tags. INSERT-only idempotent.'
  )
ON CONFLICT (version) DO NOTHING;
