-- ============================================================
-- LangkahTani - Migration 003: Seed Data - Tanaman Indonesia
-- ============================================================
-- Data tanaman untuk rekomendasi onboarding.
-- Budget dalam RIBU Rupiah, Luas dalam m2.
--
-- IDEMPOTENT: tiap blok INSERT memakai WHERE NOT EXISTS per nama —
-- dijalankan ulang TIDAK akan menduplikasi. (Audit 025: file ini
-- dulunya INSERT telanjang dan pernah dijalankan 3x sehingga
-- master_plants berisi 84 baris untuk 28 tanaman.)

-- =====================
-- SAYURAN
-- =====================

INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

-- Bayam
-- Harga bibit: Rp3.000 - Rp15.000 (perkiraan harga bibit sayuran)
('Bayam Hijau', 'Amaranthus viiridis', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 3, 15, 0.5, 10, 'mudah', 30,
 'Sayuran hijau kaya zat besi, tumbuh cepat dan mudah dirawat.',
 'Siram 2x sehari. Panen bisa dipetik daunnya saat usia 3-4 minggu.'),

-- Kangkung
-- Harga bibit: Rp3.000 - Rp10.000 (perkiraan harga bibit kangkung)
('Kangkung', 'Ipomoea aquatica', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 3, 10, 0.5, 15, 'mudah', 25,
 'Sayuran air yang sangat mudah tumbuh di iklim tropis.',
 'Siram teratur, cocok untuk pemula. Panen 25-30 hari setelah tanam.'),

-- Cabai Rawit
-- Harga bibit: Rp10.000 - Rp30.000 (perkiraan harga bibit cabai)
('Cabai Rawit', 'Capsicum frutescens', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 10, 30, 1, 20, 'sedang', 90,
 'Cabai kecil dengan rasa pedas, cocok untuk sambal dan masakan.',
 'Butuh sinar matahari penuh. Siram saat tanah kering. Pupuk tiap 2 minggu.'),

-- Tomat
-- Harga bibit: Rp15.000 - Rp50.000 (perkiraan harga bibit tomat)
('Tomat', 'Solanum lycopersicum', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 50, 2, 20, 'sedang', 75,
 'Buah serbaguna untuk salad, saus, dan masakan sehari-hari.',
 'Butuh penyangga (ajir). Siram di akar, hindari daun basah malam hari.'),

-- Terong
-- Harga bibit: Rp15.000 - Rp50.000 (perkiraan harga bibit terong)
('Terong Ungu', 'Solanum melongena', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 50, 2, 20, 'sedang', 80,
 'Sayuran ungu yang populer di masakan Indonesia.',
 'Pupuk NPK tiap 2 minggu. Panen saat kulit mengkilap.'),

-- Sawi
-- Harga bibit: Rp5.000 - Rp20.000 (perkiraan harga bibit sawi)
('Sawi Hijau', 'Brassica rapa', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct', 'hidroponik'],
 5, 20, 0.5, 5, 'mudah', 35,
 'Sayuran hijau cepat panen, cocok untuk hidroponik pemula.',
 'Tahan panas tapi lebih suka suju hangat. Panen 30-40 hari.'),

-- Selada
-- Harga bibit: Rp5.000 - Rp15.000 (perkiraan harga bibit selada air)
('Selada Air', 'Nasturtium officinale', 'sayuran',
 ARRAY['pot_polybag', 'hidroponik'],
 5, 15, 0.5, 5, 'mudah', 20,
 'Sayuran hijau segar untuk salad, tumbuh di air.',
 'Tanam di wadah berair. Ganti air setiap 3 hari. Panen 2-3 minggu.'),

-- Wortel
-- Harga bibit: Rp8.000 - Rp25.000 (perkiraan harga bibit wortel)
('Wortel', 'Daucus carota', 'sayuran',
 ARRAY['tanah_direct'],
 8, 25, 1, 10, 'sedang', 70,
 'Akar manis kaya beta-karoten, cocok untuk jus dan masakan.',
 'Tanah harus gembur. Tanam dari biji, panen 2-3 bulan.'),

-- Mentimun
-- Harga bibit: Rp10.000 - Rp30.000 (perkiraan harga bibit mentimun)
('Mentimun', 'Cucumis sativus', 'sayuran',
 ARRAY['pot_polybag', 'tanah_direct'],
 10, 30, 2, 15, 'mudah', 50,
 'Buah segar tinggi air, cocok untuk rujak dan lalapan.',
 'Siram teratur, butuh banyak air. Panen saat buah masih muda.'),

-- Kacang Panjang
-- Harga bibit: Rp8.000 - Rp20.000 (perkiraan harga bibit kacang panjang)
('Kacang Panjang', 'Vigna unguiculata subsp. sesquipedalis', 'sayuran',
 ARRAY['tanah_direct'],
 8, 20, 2, 20, 'mudah', 60,
 'Kacang panjang merambat, cocok untuk lahan terbatas.',
 'Tanam di dekat ajir/tiang. Panen saat kacang masih muda dan lentur.'),
)
) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);


-- =====================
-- BUAH-BUAHAN
-- =====================

INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

-- Strawberry
-- Harga bibit: Rp20.000 - Rp80.000 (perkiraan harga bibit strawberry)
('Strawberry', 'Fragaria x ananassa', 'buah',
 ARRAY['pot_polybag'],
 20, 80, 0.5, 5, 'sedang', 60,
 'Buah manis premium, cocok ditanam di pot atau polybag.',
 'Butuh sinar matahari 6-8 jam. Siram tanah lembab. Panen 2-3 bulan.'),

-- Jeruk
-- Harga bibit: Rp25.000 - Rp100.000 (perkiraan harga bibit jeruk)
('Jeruk Kesturi', 'Citrus microcarpa', 'buah',
 ARRAY['pot_polybag', 'tanah_direct'],
 25, 100, 2, 15, 'sedang', 365,
 'Jeruk kecil yang asam, cocok untuk minum segar atau bumbu masakan.',
 'Butuh sinar matahari penuh. Pupuk NPK tiap bulan. Panen 8-12 bulan.'),

-- Pisang
-- Harga bibit: Rp15.000 - Rp50.000 (perkiraan harga bibit pisang)
('Pisang Cavendish', 'Musa acuminata', 'buah',
 ARRAY['tanah_direct'],
 15, 50, 3, 30, 'sedang', 300,
 'Buah tropis favorit, tumbuh tinggi dan berbuah melimpah.',
 'Butuh lahan cukup. Siram teratur. Panen saat kulit kuning.'),

-- Pepaya
-- Harga bibit: Rp10.000 - Rp30.000 (perkiraan harga bibit pepaya)
('Pepaya', 'Carica papaya', 'buah',
 ARRAY['tanah_direct'],
 10, 30, 2, 20, 'mudah', 180,
 'Buah cepat panen, kaya vitamin C dan enzim papain.',
 'Tanam di tempat teduh separuh. Siram teratur. Panen 4-6 bulan.'),

-- Semangka
-- Harga bibit: Rp15.000 - Rp40.000 (perkiraan harga bibit semangka)
('Semangka', 'Citrullus lanatus', 'buah',
 ARRAY['tanah_direct'],
 15, 40, 5, 30, 'sedang', 85,
 'Buah segar tinggi air, cocok untuk cuaca panas.',
 'Butuh lahan luas karena merambat. Panen saat suara ketukan padat.'),
)
) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);


-- =====================
-- REMPAH & HERBAL
-- =====================

INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

-- Jahe
-- Harga bibit: Rp15.000 - Rp40.000 (perkiraan harga bibit jahe)
('Jahe', 'Zingiber officinale', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 40, 1, 10, 'mudah', 270,
 'Rempah serbaguna untuk jamu, masakan, dan minuman hangat.',
 'Tanam rimpang di tanah gembur. Panen 8-10 bulan saat daun menguning.'),

-- Kunyit
-- Harga bibit: Rp10.000 - Rp30.000 (perkiraan harga bibit kunyit)
('Kunyit', 'Curcuma longa', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 10, 30, 1, 10, 'mudah', 240,
 'Rempah kuning untuk bumbu masakan dan jamu tradisional.',
 'Sama seperti jahe. Panen 7-8 bulan. Bisa dipanen daunnya juga.'),

-- Lengkuas
-- Harga bibit: Rp15.000 - Rp35.000 (perkiraan harga bibit lengkuas)
('Lengkuas', 'Alpinia galanga', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 15, 35, 1, 10, 'mudah', 270,
 'Rempah aromatik untuk masakan Thailand dan Indonesia.',
 'Tanam rimpang di tanah lembab. Tahan teduh.'),

-- Daun Jeruk
-- Harga bibit: Rp20.000 - Rp60.000 (perkiraan harga bibit daun jeruk)
('Daun Jeruk Purut', 'Citrus hystrix', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 20, 60, 1, 5, 'sedang', 180,
 'Daun aromatik untuk masakan, soto, dan kari.',
 'Butuh sinar matahari. Siram saat tanah kering. Panen daun saat sudah tua.'),

-- Serai
-- Harga bibit: Rp5.000 - Rp15.000 (perkiraan harga bibit serai)
('Serai', 'Cymbopogon citratus', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 5, 15, 0.5, 5, 'mudah', 90,
 'Rumput aromatik untuk teh, soto, dan ayam bakar.',
 'Tumbuh cepat. Potong daun untuk dipakai, biarkan tumbuh lagi.'),

-- Kemangi
-- Harga bibit: Rp3.000 - Rp10.000 (perkiraan harga bibit kemangi)
('Kemangi', 'Ocimum basilicum', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 3, 10, 0.5, 3, 'mudah', 30,
 'Daun hijau harum untuk lalapan, sambal, dan masakan.',
 'Panen daun saat masih muda. Pangkas agar tumbuh rimbun.'),

-- Pohon Kelor
-- Harga bibit: Rp10.000 - Rp25.000 (perkiraan harga bibit pohon kelor)
('Kelor', 'Moringa oleifera', 'rempah',
 ARRAY['pot_polybag', 'tanah_direct'],
 10, 25, 1, 10, 'mudah', 60,
 'Superfood kaya nutrisi, daunnya bisa untuk sayur atau teh.',
 'Tumbuh cepat. Panen daun saat masih muda. Bisa dipotong dan tumbuh lagi.'
)
) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);


-- =====================
-- BUNGA & TANAMAN HIAS
-- =====================

INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

-- Melati
-- Harga bibit: Rp20.000 - Rp80.000 (perkiraan harga bibit melati)
('Melati', 'Jasminum sambac', 'bunga',
 ARRAY['pot_polybag', 'tanah_direct'],
 20, 80, 1, 5, 'sedang', 120,
 'Bunga harum nasional Indonesia, cocok untuk teh dan parfum.',
 'Butuh sinar matahari penuh. Siram teratur. Panen bunga saat mekar.'),

-- Mawar
-- Harga bibit: Rp30.000 - Rp100.000 (perkiraan harga bibit mawar)
('Mawar Merah', 'Rosa hybrida', 'bunga',
 ARRAY['pot_polybag'],
 30, 100, 0.5, 3, 'sulit', 90,
 'Bunga klasik untuk dekorasi dan hadiah.',
 'Butuh perawatan intensif. Pangkas bunga layu. Pupuk khusus mawar.'),

-- Lavender
-- Harga bibit: Rp25.000 - Rp80.000 (perkiraan harga bibit lavender)
('Lavender', 'Lavandula angustifolia', 'bunga',
 ARRAY['pot_polybag'],
 25, 80, 0.5, 3, 'sedang', 90,
 'Bunga ungu aromatik untuk relaksasi dan pengusir nyamuk.',
 'Butuh sinar matahari penuh. Tanah harus kering antara penyiraman.'),

-- Lidah Buaya
-- Harga bibit: Rp10.000 - Rp30.000 (perkiraan harga bibit lidah buaya)
('Lidah Buaya', 'Aloe vera', 'bunga',
 ARRAY['pot_polybag'],
 10, 30, 0.5, 3, 'mudah', 180,
 'Tanaman sukulen untuk kesehatan kulit, rambut, dan minuman.',
 'Siram jarang (1-2x seminggu). Suka sinar matahari. Tahan kering.')
)
) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);


-- =====================
-- Update kategori yang hilang
-- =====================
-- Jika ada tanaman yang kategorinya belum ada, tambahkan di sini:

-- Contoh: Jamur
INSERT INTO master_plants (name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
SELECT * FROM (VALUES

('Jamur Tiram', 'Pleurotus ostreatus', 'jamur',
 ARRAY['pot_polybag', 'tanah_direct'],
 30, 100, 1, 5, 'sedang', 14,
 'Jamur edible yang mudah ditumbuhkan di media baglog.',
 'Simpan di tempat teduh lembab. Semprot air 2x sehari. Panen 2 minggu.'),

('Jamur Merang', 'Volvariella volvacea', 'jamur',
 ARRAY['pot_polybag', 'tanah_direct'],
 20, 80, 1, 5, 'sedang', 12,
 'Jamur untuk sup dan tumis, tumbuh cepat di cuaca hangat.',
 'Butuh suhu hangat dan lembab. Panen saat still bulat, jangan dibuka.'
)
) AS v(name, scientific_name, category, media_tanam, estimated_budget_min, estimated_budget_max, luas_lahan_min, luas_lahan_max, difficulty, growth_duration_days, description, care_tips)
WHERE NOT EXISTS (
  SELECT 1 FROM master_plants m
  WHERE lower(trim(m.name)) = lower(trim(v.name))
);
