-- ============================================================
-- LangkahTani - Migration 032: Seed Plant Tasks - 20 Tanaman Baru
-- ============================================================
-- Template tugas (plant_tasks) untuk 20 tanaman baru dari migrasi
-- 031, mengikuti PERSIS pola migrasi 017 + 018:
--   - 15 tugas dasar per tanaman (3 tugas x 5 tahapan)
--   - 2 tugas spesifik per tanaman (sort_order 4)
--   - Alat & tips per tugas (kolom tools/tips, pola 018)
--
-- IDEMPOTENT: guard NOT EXISTS per plant_id + per judul — dijalankan
-- ulang TIDAK akan menduplikasi. Tanaman existing tidak tersentuh
-- (semua INSERT difilter ke 20 nama; backfill difilter plant_id).
--
-- Manfaat: 20 tanaman ini generate roadmap dari template DB
-- (cepat, tanpa kuota Gemini) via roadmap_template service.
-- ============================================================

-- =====================
-- 1. TUGAS DASAR (15 per tanaman: 3 x 5 tahapan) — pola 017
-- =====================

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan media tanam untuk ' || p.name,
  'Campur tanah, kompos, dan sekam dengan perbandingan 2:1:1. Pastikan media gembur dan bebas hama.', 30, 1,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan media tanam untuk ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan benih atau bibit ' || p.name,
  'Pilih benih berkualitas atau bibit sehat. Siapkan sebelum hari tanam.', 20, 2,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan benih atau bibit ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan alat dan lokasi tanam',
  'Siapkan sekop kecil, gembor, sarung tangan, dan lokasi dengan sinar matahari yang cukup.', 15, 3,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan alat dan lokasi tanam'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'penanaman', 'Tanam benih atau bibit ' || p.name,
  'Buat lubang tanam sesuai ukuran, tanam benih/bibit, tutup tipis dengan tanah, lalu siram perlahan.', 30, 1,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Tanam benih atau bibit ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'penanaman', 'Siram awal setelah tanam',
  'Siram secukupnya agar media tanam lembab, jangan sampai tergenang air.', 10, 2,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siram awal setelah tanam'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'penanaman', 'Catat tanggal tanam',
  'Catat tanggal tanam untuk memantau umur dan jadwal perawatan ' || p.name || '.', 5, 3,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Catat tanggal tanam'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Amati pertumbuhan ' || p.name,
  'Periksa pertumbuhan setiap 2-3 hari. Catat tinggi tanaman dan jumlah daun.', 10, 1,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Amati pertumbuhan ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Siram secara teratur',
  'Siram 1-2 kali sehari (pagi dan sore) sesuai kelembaban media tanam.', 10, 2,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siram secara teratur'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Pemupukan pertama',
  'Beri pupuk organik atau NPK dosis ringan pada usia 2-3 minggu setelah tanam.', 20, 3,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pemupukan pertama'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Penyiangan gulma',
  'Cabut gulma di sekitar tanaman agar tidak berebut unsur hara.', 15, 1,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Penyiangan gulma'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Periksa hama dan penyakit',
  'Periksa bagian bawah daun dan batang. Tangani segera jika ada tanda hama atau penyakit.', 15, 2,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Periksa hama dan penyakit'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Pemupukan susulan',
  'Beri pupuk susulan setiap 2-3 minggu sesuai kebutuhan ' || p.name || '.', 20, 3,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pemupukan susulan'
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Cek kesiapan panen ' || p.name,
  'Periksa tanda kematangan sesuai usia panen. Idealnya panen dilakukan di pagi hari.', 10, 1,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Cek kesiapan panen ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Panen ' || p.name,
  'Petik atau potong hasil panen dengan hati-hati menggunakan alat yang bersih.', 30, 2,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Panen ' || p.name
  );

INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Sortir dan simpan hasil panen',
  'Pisahkan hasil yang berkualitas dan yang cacat. Simpan di tempat sejuk dan kering.', 15, 3,
  ARRAY[]::TEXT[], ARRAY[]::TEXT[]
FROM master_plants p
WHERE p.is_active = true AND p.name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint')
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Sortir dan simpan hasil panen'
  );

-- =====================
-- 2. TUGAS SPESIFIK per tanaman — pola tugas populer 017
-- =====================

-- Pakcoy
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Rendam benih pakcoy sebelum semai',
  'Rendam benih dalam air hangat 15-30 menit, lalu tiriskan sebelum disemai.', 10, 4,
  ARRAY['Air hangat', 'Wadah']::TEXT[],
  ARRAY['Rendam benih 15-30 menit agar perkecambahan lebih cepat dan seragam.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pakcoy' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Rendam benih pakcoy sebelum semai'
  );

-- Pakcoy
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Panen pakcoy satu periode',
  'Panen seluruh tanaman sekaligus saat usia 40-50 hari dengan memotong pangkal batang.', 20, 4,
  ARRAY['Pisau tajam', 'Keranjang']::TEXT[],
  ARRAY['Potong pangkal batang saat pagi agar daun tetap segar.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pakcoy' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Panen pakcoy satu periode'
  );

-- Brokoli
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Pupuk susulan saat pembentukan kepala',
  'Beri pupuk kaya nitrogen saat tanaman mulai membentuk kepala agar besar dan padat.', 20, 4,
  ARRAY['Pupuk nitrogen', 'Sendok takar']::TEXT[],
  ARRAY['Beri pupuk saat kepala mulai terbentuk untuk hasil maksimal.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Brokoli' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pupuk susulan saat pembentukan kepala'
  );

-- Brokoli
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong kepala brokoli dengan tangkai',
  'Potong kepala beserta 10-15 cm tangkai saat kuncup masih rapat sebelum mekar.', 20, 4,
  ARRAY['Pisau tajam', 'Keranjang']::TEXT[],
  ARRAY['Panen saat kuncup masih rapat sebelum bunga kuning mekar.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Brokoli' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong kepala brokoli dengan tangkai'
  );

-- Kol
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Ikat daun kol saat kepala terbentuk',
  'Ikat daun bagian luar ke atas kepala kol agar kepala putih dan lembut.', 10, 4,
  ARRAY['Tali rafia']::TEXT[],
  ARRAY['Ikat dengan longgar agar daun tidak rusak tapi kepala tetap tertutup.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Kol' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Ikat daun kol saat kepala terbentuk'
  );

-- Kol
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong kepala kol dengan pisau tajam',
  'Potong kepala bersama beberapa daun pelindung saat kepala padat dan keras.', 20, 4,
  ARRAY['Pisau tajam', 'Keranjang']::TEXT[],
  ARRAY['Sisakan daun pelindung agar kepala tidak cepat layu.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Kol' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong kepala kol dengan pisau tajam'
  );

-- Buncis
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Arahkan sulur buncis ke turangga',
  'Bantu sulur memanjat turangga agar tidak saling kusut dan mudah dipanen.', 15, 4,
  ARRAY['Turangga atau ajir']::TEXT[],
  ARRAY['Arahkan sulur saat masih lentur; jangan dipaksa karena bisa patah.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Buncis' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Arahkan sulur buncis ke turangga'
  );

-- Buncis
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik polong buncis muda',
  'Petik polong saat masih muda dan renyah agar tanaman terus berbunga baru.', 20, 4,
  ARRAY['Keranjang']::TEXT[],
  ARRAY['Petik dengan memegang tangkai agar cabang tidak patah.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Buncis' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik polong buncis muda'
  );

-- Pare
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Rendam benih pare sebelum tanam',
  'Rendam benih dalam air hangat semalam untuk melunakkan kulit bijinya yang keras.', 10, 4,
  ARRAY['Air hangat', 'Wadah']::TEXT[],
  ARRAY['Rendam semalam (8-12 jam) untuk memecah dormansi benih.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pare' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Rendam benih pare sebelum tanam'
  );

-- Pare
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Bentuk cabang utama pare',
  'Biarkan satu batang utama dan pangkas cabang bawah agar sirkulasi udara lancar.', 15, 4,
  ARRAY['Gunting tanaman']::TEXT[],
  ARRAY['Pangkas di pagi hari dengan alat bersih agar luka cepat kering.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pare' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Bentuk cabang utama pare'
  );

-- Labu Siam
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Pilih buah labu siam sebagai bibit',
  'Pilih buah tua yang sehat dan bertunas, biarkan bertunas sebelum ditanam.', 15, 4,
  ARRAY['Buah tua sehat']::TEXT[],
  ARRAY['Letakkan buah di tempat teduh sampai tunas muncul sebelum ditanam.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Labu Siam' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pilih buah labu siam sebagai bibit'
  );

-- Labu Siam
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik labu siam muda',
  'Petik saat buah masih muda mengilap agar renyah; jangan biarkan terlalu tua.', 20, 4,
  ARRAY['Gunting panen', 'Sarung tangan']::TEXT[],
  ARRAY['Gunakan sarung tangan karena permukaan buah berbulu kasar.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Labu Siam' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik labu siam muda'
  );

-- Mangga
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Pangkas cabang dan kanopi mangga',
  'Pangkas cabang kering dan rapat kanopi agar sinar masuk dan buah lebih banyak.', 30, 4,
  ARRAY['Gergaji kecil', 'Gunting pangkas']::TEXT[],
  ARRAY['Bersihkan alat sebelum dipakai agar bebas penyakit.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Mangga' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pangkas cabang dan kanopi mangga'
  );

-- Mangga
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik mangga dengan tangkai',
  'Petik dengan tangkai 5 cm dalam posisi terbalik agar getah tidak merusak buah.', 30, 4,
  ARRAY['Gunting panjang bertangkai', 'Keranjang']::TEXT[],
  ARRAY['Panen di pagi hari; buah matang lanjut setelah dipetik.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Mangga' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik mangga dengan tangkai'
  );

-- Alpukat
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Periksa dan rawat batang alpukat',
  'Periksa batang dari penyakit jamur dan beri perawatan agar pohon sehat.', 20, 4,
  ARRAY['Kuas', 'Fungisida']::TEXT[],
  ARRAY['Olesi bagian batang yang terserang jamur dengan fungisida.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Alpukat' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Periksa dan rawat batang alpukat'
  );

-- Alpukat
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik alpukat dengan gunting panjang',
  'Petik beserta tangkai saat buah cukup umur; alpukat matang lanjut setelah dipetik.', 30, 4,
  ARRAY['Gunting panjang', 'Keranjang']::TEXT[],
  ARRAY['Sisakan tangkai 2-3 cm agar buah lebih awet.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Alpukat' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik alpukat dengan gunting panjang'
  );

-- Nanas
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan mahkota nanas sebagai bibit',
  'Putar dan lepas mahkota buah, kupas pangkalnya, lalu keringkan 1-2 hari sebelum tanam.', 20, 4,
  ARRAY['Pisau']::TEXT[],
  ARRAY['Keringkan mahkota 1-2 hari agar pangkalnya tidak busuk saat ditanam.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Nanas' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan mahkota nanas sebagai bibit'
  );

-- Nanas
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik nanas saat aromanya harum',
  'Panen saat kulit kuning keemasan dan aromanya wangi dengan memutar buah.', 20, 4,
  ARRAY['Sarung tangan']::TEXT[],
  ARRAY['Putar buah dengan tangan bersarung agar tidak tertusuk duri.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Nanas' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik nanas saat aromanya harum'
  );

-- Jambu Biji
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Bungkus buah jambu biji',
  'Bungkus buah muda dengan plastik atau kertas agar bebas hama dan hasilnya mulus.', 25, 4,
  ARRAY['Plastik pembungkus', 'Staples']::TEXT[],
  ARRAY['Bungkus saat buah masih muda sebesar kelereng untuk hasil optimal.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Jambu Biji' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Bungkus buah jambu biji'
  );

-- Jambu Biji
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Petik jambu biji matang',
  'Petik saat kulit hijau kekuningan dengan gunting, sisakan tangkai 1-2 cm.', 20, 4,
  ARRAY['Gunting panen', 'Keranjang']::TEXT[],
  ARRAY['Petik di pagi hari; buah dengan tangkai lebih awet.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Jambu Biji' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Petik jambu biji matang'
  );

-- Melon
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Seleksi buah melon terbaik',
  'Pilih satu buah terbaik per tanaman dan pangkas sisanya agar nutrisi fokus.', 15, 4,
  ARRAY['Gunting tanaman']::TEXT[],
  ARRAY['Pilih buah berbentuk bulat sempurna di posisi paling kuat.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Melon' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Seleksi buah melon terbaik'
  );

-- Melon
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Panen melon saat mesh matang',
  'Panen saat retakan mesh penuh dan tangkai mudah lepas, idealnya pagi hari.', 20, 4,
  ARRAY['Gunting', 'Keranjang']::TEXT[],
  ARRAY['Panen saat retakan mesh penuh; jangan ditarik paksa.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Melon' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Panen melon saat mesh matang'
  );

-- Nangka
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Rawat pohon nangka muda',
  'Siram dan beri pupuk rutin saat pohon muda; jaga jarak tanam dari bangunan.', 25, 4,
  ARRAY['Gembor', 'Pupuk organik']::TEXT[],
  ARRAY['Siram rutin saat kemarau; beri mulsa di sekitar batang.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Nangka' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Rawat pohon nangka muda'
  );

-- Nangka
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong nangka matang dari batang',
  'Potong tangkai buah dengan pisau panjang; olesi luka getah dengan minyak.', 30, 4,
  ARRAY['Pisau panjang', 'Minyak kelapa']::TEXT[],
  ARRAY['Olesi luka getah dengan minyak agar mudah dibersihkan.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Nangka' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong nangka matang dari batang'
  );

-- Bawang Merah
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Pilih umbi bawang merah sebagai bibit',
  'Pilih umbi sedang yang sehat dan padat sebagai bibit unggul.', 15, 4,
  ARRAY['Umbi bibit']::TEXT[],
  ARRAY['Simpan bibit di tempat sejuk dan kering sebelum tanam.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Bawang Merah' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pilih umbi bawang merah sebagai bibit'
  );

-- Bawang Merah
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Jemur bawang merah setelah panen',
  'Jemur hasil panen 5-7 hari hingga daun kering sebelum disimpan.', 20, 4,
  ARRAY['Rak penjemuran']::TEXT[],
  ARRAY['Jemur sambil dibalik agar kering merata dan tidak busuk.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Bawang Merah' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Jemur bawang merah setelah panen'
  );

-- Bawang Putih
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Pecahkan siung bawang putih untuk bibit',
  'Pecahkan umbi menjadi siung, pilih siung besar dan sehat untuk ditanam.', 15, 4,
  ARRAY['Umbi bawang putih']::TEXT[],
  ARRAY['Pilih siung terbesar; siung kecil menghasilkan umbi kecil.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Bawang Putih' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pecahkan siung bawang putih untuk bibit'
  );

-- Bawang Putih
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Ikat dan jemur bawang putih',
  'Ikat mengelompok dan jemur di tempat kering berventilasi sampai kulitnya kering.', 25, 4,
  ARRAY['Tali', 'Rak penjemuran']::TEXT[],
  ARRAY['Jemur di tempat berventilasi, hindari hujan langsung.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Bawang Putih' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Ikat dan jemur bawang putih'
  );

-- Daun Bawang
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'pertumbuhan', 'Naikkan tanah di pangkal daun bawang',
  'Tinggikan tanah di sekitar pangkal agar batang putih panjang (blanching).', 15, 4,
  ARRAY['Cangkul kecil']::TEXT[],
  ARRAY['Naikkan tanah secara bertahap setiap 2-3 minggu.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Daun Bawang' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Naikkan tanah di pangkal daun bawang'
  );

-- Daun Bawang
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong daun bawang dari atas',
  'Potong daun sesuai kebutuhan; sisakan 5 cm pangkal agar tumbuh kembali.', 10, 4,
  ARRAY['Gunting', 'Keranjang']::TEXT[],
  ARRAY['Sisakan pangkal 5 cm agar tanaman tumbuh kembali.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Daun Bawang' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong daun bawang dari atas'
  );

-- Seledri
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Semai benih seledri di tray',
  'Semai benih kecil di permukaan media tray, jangan ditutup tanah terlalu tebal.', 20, 4,
  ARRAY['Tray semai', 'Media semai']::TEXT[],
  ARRAY['Benih seledri butuh cahaya untuk berkecambah; jangan ditutup tebal.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Seledri' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Semai benih seledri di tray'
  );

-- Seledri
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong tangkai seledri dari luar',
  'Potong tangkai bagian luar sesuai kebutuhan; biarkan pusar tumbuh lagi.', 10, 4,
  ARRAY['Gunting', 'Keranjang']::TEXT[],
  ARRAY['Potong dari luar ke dalam agar tanaman terus produktif.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Seledri' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong tangkai seledri dari luar'
  );

-- Kencur
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan rimpang kencur untuk bibit',
  'Pilih rimpang segar bertunas, potong 2-3 ruas, keringkan permukaannya sebelum tanam.', 15, 4,
  ARRAY['Pisau bersih', 'Rimpang kencur']::TEXT[],
  ARRAY['Keringkan potongan rimpang sebelum tanam agar tidak busuk.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Kencur' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan rimpang kencur untuk bibit'
  );

-- Kencur
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Gali rimpang kencur',
  'Gali rimpang saat usia 6-8 bulan; cuci dan keringkan sebelum disimpan.', 25, 4,
  ARRAY['Cangkul kecil']::TEXT[],
  ARRAY['Gali hati-hati agar rimpang tidak terluka dan awet.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Kencur' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Gali rimpang kencur'
  );

-- Temulawak
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Siapkan rimpang temulawak untuk bibit',
  'Pilih rimpang induk segar dan bertunas; potong dengan pisau bersih sebelum tanam.', 15, 4,
  ARRAY['Pisau bersih', 'Rimpang temulawak']::TEXT[],
  ARRAY['Pilih rimpang induk yang besar dan segar.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Temulawak' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Siapkan rimpang temulawak untuk bibit'
  );

-- Temulawak
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Gali rimpang temulawak tua',
  'Panen saat usia 8-12 bulan saat rimpang besar; gunakan cangkul dengan hati-hati.', 30, 4,
  ARRAY['Cangkul', 'Sarung tangan']::TEXT[],
  ARRAY['Panen sebelum musim hujan agar kualitas rimpang terbaik.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Temulawak' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Gali rimpang temulawak tua'
  );

-- Pandan
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Pisahkan anakan pandan untuk bibit',
  'Pisahkan anakan dari induk beserta akarnya untuk ditanam di pot baru.', 15, 4,
  ARRAY['Pisau', 'Pot']::TEXT[],
  ARRAY['Pastikan anakan punya akar sebelum dipisah dari induk.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pandan' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pisahkan anakan pandan untuk bibit'
  );

-- Pandan
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'panen', 'Potong daun pandan muda',
  'Potong daun bagian bawah sesuai kebutuhan; jangan habiskan semua daun.', 10, 4,
  ARRAY['Gunting']::TEXT[],
  ARRAY['Ambil dari daun bawah; jangan lebih dari sepertiga jumlah daun.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Pandan' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Potong daun pandan muda'
  );

-- Mint
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'persiapan', 'Buat stek mint di air',
  'Potong pucuk sehat sekitar 10 cm dan rendam ujungnya di air hingga berakar.', 15, 4,
  ARRAY['Gunting', 'Gelas air']::TEXT[],
  ARRAY['Ganti air setiap 2 hari; tanam setelah akar 3-5 cm.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Mint' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Buat stek mint di air'
  );

-- Mint
INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order, tools, tips)
SELECT p.id, 'perawatan', 'Pangkas pucuk mint secara rutin',
  'Cubit pucuk muda agar tanaman semakin lebat dan tidak cepat berbunga.', 10, 4,
  ARRAY['Gunting kecil']::TEXT[],
  ARRAY['Pangkas pucuk muda di atas pasangan daun agar tumbuh bercabang.']::TEXT[]
FROM master_plants p
WHERE p.name = 'Mint' AND p.is_active = true
  AND NOT EXISTS (
    SELECT 1 FROM plant_tasks pt
    WHERE pt.plant_id = p.id AND pt.is_active = true
      AND pt.title = 'Pangkas pucuk mint secara rutin'
  );

-- =====================
-- 3. BACKFILL alat & tips tugas dasar — pola 018
--    Hanya baris milik 20 tanaman yang masih kosong (tidak menimpa).
-- =====================

UPDATE plant_tasks pt SET
  tools = ARRAY['Wadah/pot atau polybag', 'Tanah subur', 'Kompos', 'Sekam bakar']::TEXT[],
  tips = ARRAY['Campur tanah, kompos, dan sekam dengan perbandingan 2:1:1 agar media gembur dan kaya nutrisi.']::TEXT[]
WHERE pt.phase = 'persiapan'
  AND pt.title LIKE 'Siapkan media tanam untuk %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Benih atau bibit berkualitas']::TEXT[],
  tips = ARRAY['Pilih benih yang bebas hama dan berdaun hijau segar, siapkan sebelum hari tanam.']::TEXT[]
WHERE pt.phase = 'persiapan'
  AND pt.title LIKE 'Siapkan benih atau bibit %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Sekop kecil', 'Gembor atau sprayer', 'Sarung tangan']::TEXT[],
  tips = ARRAY['Bersihkan semua alat sebelum dipakai dan pilih lokasi dengan sinar matahari yang cukup.']::TEXT[]
WHERE pt.phase = 'persiapan'
  AND pt.title = 'Siapkan alat dan lokasi tanam'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Bibit atau benih', 'Sekop kecil']::TEXT[],
  tips = ARRAY['Buat lubang sesuai ukuran dan pastikan kedalaman tanam tidak terlalu dalam.']::TEXT[]
WHERE pt.phase = 'penanaman'
  AND pt.title LIKE 'Tanam benih atau bibit %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Gembor atau selang air']::TEXT[],
  tips = ARRAY['Siram perlahan sampai media lembab, jangan sampai tergenang air.']::TEXT[]
WHERE pt.phase = 'penanaman'
  AND pt.title = 'Siram awal setelah tanam'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Buku catatan', 'Pulpen']::TEXT[],
  tips = ARRAY['Catat tanggal tanam agar mudah memantau umur dan jadwal perawatan selanjutnya.']::TEXT[]
WHERE pt.phase = 'penanaman'
  AND pt.title = 'Catat tanggal tanam'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Penggaris', 'Buku catatan']::TEXT[],
  tips = ARRAY['Periksa pertumbuhan setiap 2-3 hari dan catat tinggi tanaman serta jumlah daun.']::TEXT[]
WHERE pt.phase = 'pertumbuhan'
  AND pt.title LIKE 'Amati pertumbuhan %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Gembor atau selang air']::TEXT[],
  tips = ARRAY['Siram 1-2 kali sehari di pagi atau sore hari sesuai kelembaban media tanam.']::TEXT[]
WHERE pt.phase = 'pertumbuhan'
  AND pt.title = 'Siram secara teratur'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Pupuk organik atau NPK', 'Sendok takar']::TEXT[],
  tips = ARRAY['Beri pupuk dosis ringan pada usia 2-3 minggu setelah tanam, hindari terkena batang langsung.']::TEXT[]
WHERE pt.phase = 'pertumbuhan'
  AND pt.title = 'Pemupukan pertama'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Sarung tangan', 'Cangkul kecil']::TEXT[],
  tips = ARRAY['Cabut gulma beserta akarnya agar tidak tumbuh kembali dan tidak berebut unsur hara.']::TEXT[]
WHERE pt.phase = 'perawatan'
  AND pt.title = 'Penyiangan gulma'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Kaca pembesar (opsional)']::TEXT[],
  tips = ARRAY['Periksa bagian bawah daun dan batang, tangani segera jika ada tanda hama atau penyakit.']::TEXT[]
WHERE pt.phase = 'perawatan'
  AND pt.title = 'Periksa hama dan penyakit'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Pupuk susulan', 'Sendok takar']::TEXT[],
  tips = ARRAY['Beri pupuk susulan setiap 2-3 minggu sesuai kebutuhan tanaman.']::TEXT[]
WHERE pt.phase = 'perawatan'
  AND pt.title = 'Pemupukan susulan'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Buku catatan']::TEXT[],
  tips = ARRAY['Periksa tanda kematangan sesuai usia panen, idealnya panen dilakukan di pagi hari.']::TEXT[]
WHERE pt.phase = 'panen'
  AND pt.title LIKE 'Cek kesiapan panen %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Gunting panen', 'Keranjang']::TEXT[],
  tips = ARRAY['Petik atau potong hasil panen dengan hati-hati menggunakan alat yang bersih dan tajam.']::TEXT[]
WHERE pt.phase = 'panen'
  AND pt.title LIKE 'Panen %'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

UPDATE plant_tasks pt SET
  tools = ARRAY['Wadah penampung', 'Timbangan']::TEXT[],
  tips = ARRAY['Pisahkan hasil yang cacat dan simpan di tempat sejuk serta kering.']::TEXT[]
WHERE pt.phase = 'panen'
  AND pt.title = 'Sortir dan simpan hasil panen'
  AND pt.tools = '{}' AND pt.tips = '{}'
  AND pt.plant_id IN (SELECT id FROM master_plants WHERE name IN ('Pakcoy', 'Brokoli', 'Kol', 'Buncis', 'Pare', 'Labu Siam', 'Mangga', 'Alpukat', 'Nanas', 'Jambu Biji', 'Melon', 'Nangka', 'Bawang Merah', 'Bawang Putih', 'Daun Bawang', 'Seledri', 'Kencur', 'Temulawak', 'Pandan', 'Mint') AND is_active);

-- =====================
-- 4. Catat ke tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '032',
    'seed_plant_tasks_new_plants',
    'sql-editor',
    'Seed plant_tasks 20 tanaman baru dari migrasi 031: 15 tugas dasar + 2 tugas spesifik per tanaman, lengkap alat & tips per tugas (pola 017+018). Idempotent.'
  )
ON CONFLICT (version) DO NOTHING;
