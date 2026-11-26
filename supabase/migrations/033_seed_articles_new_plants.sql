-- ============================================================
-- LangkahTani - Migration 033: Seed Artikel per Tanaman (20 Baru)
-- ============================================================
-- Melanjutkan pola migrasi 027: artikel spesifik per tanaman
-- (bukan generik) untuk mengisi bagian "Artikel Terkait" di
-- Buku Panduan Tanaman. Target: 20 tanaman baru dari migrasi 031
-- yang belum punya artikel (0/20 ter-cover sebelumnya).
--
-- Pola PERSIS 027:
--   - kolom: title, summary, content, category, tags, related_phase,
--     read_time_minutes, difficulty, is_featured=false,
--     status=published, plant_id (JOIN master_plants kanonik aktif)
--   - guard NOT EXISTS per judul (idempotent)
--   - konten markdown ## / ### sesuai gaya artikel existing
--
-- Kategori valid: penanaman, perawatan, hama_penyakit, pemupukan,
-- panen, tips. plant_id diambil dari copy aktif (is_active=true).
-- ============================================================

-- ============ 1. PAKCOY ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Pakcoy dari Benih sampai Panen 45 Hari',
    'Panduan lengkap pakcoy untuk pemula: semai benih, jarak tanam, penyiraman, hingga panen sekaligus saat roset penuh.',
    '## Menanam Pakcoy
Pakcoy sayuran cepat panen yang cocok untuk pemula dan hidroponik.

### Semai Benih
1. Rendam benih 15-30 menit dalam air hangat
2. Semai di tray atau langsung di media, kedalaman 0,5 cm
3. Berkecambah 3-5 hari; pindah tanam saat punya 2-4 daun sejati

### Jarak Tanam
- Polybag: 1 tanaman per polybag ukuran sedang
- Petak: jarak 15-20 cm agar roset lebar

### Penyiraman
- Siram pagi dan sore, hindari genangan
- Pakcoy berakar dangkal: media harus tetap lembab

### Hama yang Sering Menyerang
Ulat krop dan kutu daun. Periksa lipatan daun muda; gunakan pestisida organik bawang putih saat serangan ringan.

### Panen
Panen sekaligus (cutting) saat usia 40-50 hari dengan memotong pangkal batang. Untuk hasil lanjutan, panen daun luar secara bertahap.',
    'penanaman',
    ARRAY['pakcoy', 'sayuran', 'semai', 'hydroponik', 'pemula']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'pakcoy'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 2. BROKOLI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Rahasia Brokoli Berkepala Padat di Iklim Tropis',
    'Kunci sukses brokoli di dataran sedang-tinggi: pemilihan benih, tahap pembentukan kepala, dan waktu panen sebelum kuncup mekar.',
    '## Menanam Brokoli
Brokoli butuh cuaca sejuk; paling berhasil di dataran tinggi atau sedang.

### Persiapan Semai
- Semai benih di tray 4-6 minggu sebelum tanam
- Pindah tanam saat tinggi 10-15 cm dengan 4-6 daun sejati

### Perawatan Kunci
- Pupuk nitrogen cukup di awal untuk pertumbuhan daun
- Saat kepala mulai terbentuk, tambah pupuk susulan agar kepala padat
- Jaga kelembaban konsisten; stres air membuat kepala kecil

### Masalah Umum
Kepala longgar dan berbunga kuning cepat terjadi jika cuaca terlalu panas atau panen terlambat. Tanam tepat musim dan panen tepat waktu.

### Panen
Potong kepala beserta 10-15 cm tangkai saat kuncup masih rapat. Setelah kepala utama dipotong, tunas samping bisa dipanen lanjutan.',
    'perawatan',
    ARRAY['brokoli', 'sayuran', 'dataran tinggi', 'brassica']::TEXT[],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'brokoli'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 3. KOL ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Ikat Daun Kol: Trik Agar Kepala Putih dan Padat',
    'Teknik ikat daun (blanching) saat kepala kol terbentuk, plus jadwal pemupukan dan tanda panen yang tepat.',
    '## Merawat Kol
Kol (kubis) butuh waktu 85-100 hari dan perawatan telaten agar berkepala padat.

### Tahap Pembentukan Kepala
Setelah 50-60 hari, daun muda mulai melipat membentuk kepala.

### Ikat Daun (Blanching)
1. Ikat daun bagian luar ke atas kepala dengan tali rafia longgar
2. Tujuannya melindungi kepala dari matahari agar putih, lembut, dan manis
3. Lakukan saat kepala sebesar kepalan tangan

### Pemupukan
- Nitrogen tinggi di awal pertumbuhan
- Kurangi nitrogen dan tambah kalium saat kepala mulai terbentuk

### Hama
Ulat grayak dan kutu daun; periksa bagian bawah daun rutin.

### Panen
Potong kepala dengan pisau tajam saat padat dan keras. Sisakan daun pelindung agar tidak cepat layu.',
    'perawatan',
    ARRAY['kol', 'kubis', 'blanching', 'sayuran']::TEXT[],
    'vegetatif',
    5,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kol'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 4. BUNCIS ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Buncis dengan Turangga agar Panen Melimpah',
    'Panduan buncis: menyulam sulur ke turangga, pemupukan yang tidak berlebihan, dan petik polong muda agar terus berbunga.',
    '## Menanam Buncis
Buncis polong adalah kacang-kacangan cepat panen yang memanjat.

### Turangga Wajib
- Pasang turangga atau ajir sebelum tanam atau saat tanaman muda
- Arahkan sulur ke turangga saat masih lentur; jangan dipaksa karena bisa patah
- Tanaman merambat rapi: sirkulasi baik, polong bersih, mudah dipanen

### Penyiraman & Pupuk
- Siram teratur; buncis tidak tahan kering saat berbunga
- Sebagai kacang-kacangan, buncis mengikat nitrogen sendiri: pupuk nitrogen jangan berlebihan, cukup pupuk organik awal dan kalium saat berbunga

### Panen
Petik polong saat muda dan renyah (sekitar 60 hari), sebelum biji menonjol. Petik rutin 2-3 hari sekali agar tanaman terus berbunga — polong tua membuat tanaman berhenti produktif.',
    'penanaman',
    ARRAY['buncis', 'kacang', 'turangga', 'sayuran']::TEXT[],
    'vegetatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'buncis'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 5. PARE ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Pare Pahit agar Berbuah Melimpah',
    'Perawatan pare: pecah dormansi benih, bentuk cabang utama, penyerbukan bunga jantan-betina, dan panen buah muda.',
    '## Merawat Pare
Pare mudah tumbuh di iklim tropis dan tahan kemarau.

### Memecah Dormansi Benih
Kulit benih pare keras: rendam dalam air hangat semalaman (8-12 jam), atau gores tipis kulitnya sebelum semai.

### Pembentukan Cabang
- Biarkan satu batang utama tumbuh
- Pangkas cabang di bagian bawah 30-40 cm batang agar sirkulasi lancar dan buah tidak menyentuh tanah
- Rambatkan di ajir atau tali

### Bunga Jantan dan Betina
Pare punya bunga jantan dan betina terpisah. Bunga betina punya buah mini di pangkalnya. Penyerbukan dibantu lebah; di halaman sempit bantu goyangkan bunga pagi hari.

### Panen
Petik buah hijau muda (70 hari) sebelum menguning — pare tua jadi terlalu pahit dan berbiji keras. Petik rutin merangsang bunga baru.',
    'perawatan',
    ARRAY['pare', 'pare pahit', 'sayuran', 'penyerbukan']::TEXT[],
    'generatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'pare'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 6. LABU SIAM ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Labu Siam dari Buah Bertunas',
    'Cara unik menanam labu siam: memilih buah bertunas sebagai bibit, ruang rambat luas, dan panen buah muda.',
    '## Menanam Labu Siam
Labu siam ditanam dari buahnya sendiri, bukan benih — unik dan mudah.

### Bibit dari Buah
1. Pilih buah tua sehat yang sudah keluar tunas di pangkalnya
2. Letakkan di tempat teduh sampai tunas tumbuh 10-15 cm
3. Tanam seluruh buah setengah terbenam, posisi tunas ke atas

### Ruang Rambat
Tanaman rambat besar: beri ruang minimal 2-3 meter, atau arahkan memanjat pagernya. Satu tanaman bisa memproduksi puluhan buah.

### Perawatan
- Siram rutin saat kering; mulsa jerami menjaga kelembaban
- Pupuk organik di awal dan susulan saat mulai berbunga

### Panen
Petik buah muda mengilap (120 hari pertama panen) untuk olahan lodeh dan tumis. Buah tua untuk bibit berikutnya.',
    'penanaman',
    ARRAY['labu siam', 'chayote', 'sayuran', 'bibit buah']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'labu siam'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 7. MANGGA ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Mangga Okulasi agar Cepat Berbuah',
    'Bedakan mangga bibit (5-8 tahun) dan okulasi (3-4 tahun), perawatan pohon muda, dan teknik panen anti-getah.',
    '## Menanam Mangga
Mangga pohon besar jangka panjang — pilih bibit tepat dari awal.

### Pilih Bibit Okulasi
- Bibit semai (from seed): berbuah 5-8 tahun, kualitas tidak pasti
- Bibit okulasi: berbuah 3-4 tahun, sifat sama dengan induknya

### Tanam dan Perawatan Muda
- Lubang tanam 50x50x50 cm, campur tanah dengan pupuk kandang
- Jarak tanam antar pohon 8-10 meter
- Siram rutin saat pohon muda; mulsa di sekitar batang

### Perawatan Dewasa
- Pangkas kanopi agar sinar masuk dan panen mudah
- Pupuk NPK seimbang setelah panen untuk pemulihan
- Kembang mangga rentan embun tepung: gunakan fungisida saat musim hujan di awal kembang

### Panen
Mangga matang lanjut: petik dengan tangkai 5 cm di pagi hari, posisi terbalik agar getah tidak mengalir ke buah dan merusak kulitnya.',
    'penanaman',
    ARRAY['mangga', 'buah', 'okulasi', 'pohon buah']::TEXT[],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'mangga'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 8. ALPUKAT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Alpukat: dari Bibit ke Panen Pertama',
    'Panduan alpukat: pilih bibit okulasi, perawatan pohon muda, penyakit batang, dan tanda buah siap petik.',
    '## Menanam Alpukat
Alpukat pohon besar yang sabar — panen pertama 4-5 tahun dengan bibit okulasi.

### Bibit dan Tanam
- Pilih bibit okulasi dari sumber terpercaya (avokado Menteng, Mikado, dll)
- Tanam di tempat dengan drainase baik; alpukat benci akar tergenang
- Jarak tanam 8-10 meter dari pohon dan bangunan lain

### Perawatan Pohon Muda
- Siram rutin 2 tahun pertama; mulsa tebal menjaga akar
- Pupuk organik tiap 3 bulan
- Lindungi dari angin kencang saat muda

### Penyakit Batang
Pembusukan pangkal batang (phytophthora) karena tergenang: pastikan tanah selalu kering 3-5 cm di permukaan sebelum disiram kembali.

### Panen
Alpukat matang lanjut — tidak matang di pohon. Petik beserta tangkai saat buah cukup umur (kulit mulai kusam), biarkan matang 5-10 hari di suhu ruang.',
    'penanaman',
    ARRAY['alpukat', 'buah', 'pohon buah', 'bibit okulasi']::TEXT[],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'alpukat'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 9. NANAS ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Nanas dari Mahkota Buah',
    'Cara mudah menanam nanas: kupas dan keringkan mahkota, tanam, sabar 18-24 bulan, dan panen saat aromanya harum.',
    '## Menanam Nanas
Nanas bisa ditanam dari mahkota buah yang biasanya dibuang — gratis dan mudah.

### Siapkan Mahkota
1. Putar mahkota perlahan sampai lepas dari buah, atau potong dengan sedikit daging buah
2. Kupas 2-3 lapis daun bawah sampai muncul akar kecil
3. Keringkan 1-2 hari di tempat teduh agar pangkal tidak busuk

### Tanam dan Perawatan
- Tanam di media gembur berdrainase baik; nanas tahan kering, bukan tahan genangan
- Sinar matahari penuh untuk buah manis
- Siram seminggu 1-2 kali; air menumpuk di pusat roset wajar, tapi media jangan becek
- Pupuk organik ringan tiap 2 bulan

### Percepat Berbunga
Rahasia petani: letakkan potongan apel di samping tanaman dan tutup 3-5 hari. Gas etilen dari apel merangsang kembang.

### Panen
18-24 bulan: petik saat kulit kuning keemasan dan aromanya wangi, dengan memutar buah dari batangnya.',
    'penanaman',
    ARRAY['nanas', 'buah', 'mahkota', 'regenerasi']::TEXT[],
    'penanaman',
    6,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'nanas'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 10. JAMBU BIJI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Jambu Biji agar Buah Besar dan Mulus',
    'Pemangkasan jambu biji, pembungkusan buah, pemupukan untuk buah besar, dan panen dengan tangkai.',
    '## Merawat Jambu Biji
Jambu biji pohon paling mudah, tapi perawatan tepat membuat buahnya jauh lebih besar dan mulus.

### Pemangkasan Rutin
- Pangkas cabang tumbuh ke dalam dan tunas air
- Bentuk kanopi terbuka agar sinar tembus ke semua buah
- Pohon yang rajin dipangkas berbuah di cabang baru

### Pembungkusan Buah
Kunci buah mulus tanpa lalat buah:
1. Bungkus saat buah sebesar kelereng
2. Gunakan plastik buah dengan alas kertas atau busa
3. Bungkus rapat tapi tidak menghimpit tangkai

### Pemupukan
Pupuk kandang matang tiap 3 bulan dan NPK tinggi kalium saat berbuah untuk rasa dan ukuran.

### Panen
Petik dengan gunting, sisakan tangkai 1-2 cm, saat kulit hijau mulai kekuningan. Jambu biji matang lanjut — petik sedikit lebih awal untuk jualan, matang penuh untuk konsumsi sendiri.',
    'perawatan',
    ARRAY['jambu biji', 'buah', 'pembungkusan', 'lalat buah']::TEXT[],
    'generatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'jambu biji'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 11. MELON ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Melon Manis di Pot dan Greenhouse',
    'Panduan melon: seleksi satu buah terbaik, jadwal air saat mendekati panen, dan tanda mesh matang.',
    '## Menanam Melon
Melon butuh cuaca panas dan perawatan presisi, tapi hasilnya sepadan.

### Tanam dan Tali
- Tanam di pot besar atau tanah dengan naungan greenhouse/sarung
- Rambatkan dengan tali vertikal; ikat buah dengan jaring khusus saat sebesar tenis

### Seleksi Buah (Kunci Manisnya)
Satu tanaman sebaiknya hanya menyisakan 1-2 buah terbaik. Pangkas buah sisanya saat sebesar telur — nutrisi terkonsentrasi, gula naik.

### Penyiraman
- Rutin saat tumbuh
- KURANGI air saat buah mendekati matang (10 hari terakhir): kandungan gula terkonsentrasi, rasa manis naik
- Terlalu banyak air di akhir = rasa melon jadi tawar

### Panen
90 hari: mesh (jala di kulit) penuh dan menonjol, tangkai retakan melingkar, aromanya wangi. Panen pagi hari dengan gunting.',
    'perawatan',
    ARRAY['melon', 'buah', 'greenhouse', 'gula']::TEXT[],
    'generatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'melon'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 12. NANGKA ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Nangka: Jarak Tanam dan Perawatan Pohon Besar',
    'Rencana jangka panjang menanam nangka: jarak tanam aman dari bangunan, perawatan pohon muda, dan panen buah besar.',
    '## Menanam Nangka
Nangka pohon sangat besar — rencanakan lokasinya dengan serius.

### Jarak Tanam Aman
- Minimal 5-8 meter dari bangunan dan pohon lain
- Akar nangka kuat dan buah tumbuh langsung di batang; jangan tanam terlalu dekat tembok
- Di lahan sempit, pertimbangkan varietas lokal kerdil atau tanam di kebun keluarga

### Perawatan Pohon Muda
- Siram rutin 2 tahun pertama dan saat kemarau
- Pupuk organik tiap 3 bulan; mulsa tebal
- Pangkas cabang bawah agar mudah berjalan dan panen nanti

### Panen
Buah matang 4-5 tahun pertama. Untuk sayur (gudeg), petik buah muda dengan pisau panjang. Untuk buah matang: aromanya kuat, kilau kulit memudar, dan bunyi tabukan berongga. Olesi luka getah dengan minyak kelapa agar mudah dibersihkan.',
    'penanaman',
    ARRAY['nangka', 'buah', 'pohon besar', 'jarak tanam']::TEXT[],
    'vegetatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'nangka'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 13. BAWANG MERAH ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Bawang Merah dari Umbi Bibit di Polybag',
    'Panduan bawang merah rumahan: pilih umbi bibit, tanam siung, siram tepat, dan jemur hasil panen agar awet.',
    '## Menanam Bawang Merah
Bawang merah paling mudah ditanam dari umbi, bukan benih — cocok di polybag kecil.

### Bibit Umbi
- Pilih umbi kecil-sedang yang padat dan sehat (bukan yang lembek atau berjamur)
- Umbi bibit besar cenderung lebih banyak daun, kurang banyak siung

### Tanam
- Kupas sedikit kulit luar, tanam dengan ujung ke atas, tertanam 2/3 bagian
- Jarak 10-15 cm; di polybag cukup 3-5 umbi
- Media gembur berdrainase baik — bawang benci genangan

### Perawatan
- Siram pagi saja; daun yang basah sore hari mengundang jamur
- Pupuk organik ringan di usia 2 minggu

### Panen
90 hari: daun rebah dan menguning. Cabut seluruh rumpun, keringkan, lalu jemur 5-7 hari hingga daun kering rapuh sebelum disimpan — bawang yang dikeringkan baik bisa awet berbulan-bulan.',
    'penanaman',
    ARRAY['bawang merah', 'rempah', 'umbi', 'polybag']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'bawang merah'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 14. BAWANG PUTIH ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Bawang Putih di Dataran Tinggi',
    'Bawang putih butuh suhu sejuk: pemilihan siung, perlakuan dingin, dan tanda panen 60% daun menguning.',
    '## Menanam Bawang Putih
Bawang putih paling berhasil di dataran tinggi sejuk (700 mdpl ke atas).

### Bibit Siung
- Pecahkan umbi menjadi siung tepat sebelum tanam
- Pilih siung besar dan padat dari umbi terluar; siung kecil menghasilkan umbi kecil
- Jangan kupas kulit siungnya

### Tanam
- Tanam ujung ke atas, kedalaman 2-3 cm, jarak 10-15 cm
- Di dataran rendah, simpan siung di kulkas 1-2 minggu (perlakuan dingin) untuk meniru musim dingin — memicu pembentukan umbi

### Perawatan
- Siram sedang; bawang putih lebih tahan kering daripada basah
- Cabut gulma rajin; akarnya dangkal

### Panen
120 hari: saat 60% daun menguning dan rebah. Ikat mengelompok dan jemur di tempat berventilasi (bukan sinar matahari langsung) sampai kulitnya kering seperti kertas.',
    'penanaman',
    ARRAY['bawang putih', 'rempah', 'dataran tinggi', 'umbi']::TEXT[],
    'penanaman',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'bawang putih'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 15. DAUN BAWANG ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Daun Bawang yang Panen Berulang',
    'Teknik daun bawang: blanching dengan menaikkan tanah, panen potong dari atas, dan satu tanaman untuk berbulan-bulan.',
    '## Menanam Daun Bawang
Daun bawang tanaman paling ekonomis: sekali tanam, panen berulang berbulan-bulan.

### Tanam dari Sisa Warung
Rahasia pemula: pangkal daun bawang belanjaan dengan akar 3-5 cm bisa ditanam ulang. Tancapkan di media lembab, daun baru tumbuh dalam seminggu.

### Blanching (Batang Putih Panjang)
- Naikkan tanah ke pangkal tanaman setiap 2-3 minggu
- Bagian batang yang tertutup tanah jadi putih, lembut, dan manis — bagian paling mahal di pasar

### Perawatan
- Siram teratur; media lembab tapi tidak becek
- Pupuk nitrogen ringan untuk daun hijau tebal

### Panen
60 hari pertama, lalu panen rutin: potong daun dari atas sesuai kebutuhan, sisakan pangkal 5 cm dan akarnya — daun baru tumbuh lagi dalam 1-2 minggu. Satu rumpun bisa bertahan 3-4 bulan.',
    'tips',
    ARRAY['daun bawang', 'rempah', 'blanching', 'panen berulang']::TEXT[],
    'vegetatif',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'daun bawang'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 16. SELEDRI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Seledri: Sabar dengan Benih Kecil',
    'Tantangan dan trik semai seledri: benih butuh cahaya untuk berkecambah, kelembaban konstan, dan panen tangkai dari luar.',
    '## Menanam Seledri
Seledri butuh kesabaran di tahap semai, setelah itu perawatannya lurus.

### Semai Benih
Benih seledri sangat kecil dan butuh CAHAYA untuk berkecambah:
1. Taburkan di permukaan tray, JANGAN ditutup tanah (atau cukup taburan tipis sekali)
2. Tutup tray dengan plastik wrap untuk kelembaban
3. Berkecambah 2-3 minggu — sabar, ini tahap paling lama
4. Pindah tanam saat punya 3-4 daun sejati

### Perawatan
- Tanah harus SELALU lembab; seledri paling cepat stres saat kering
- Pupuk organik cair tiap 2 minggu
- Di iklim panas, beri naungan saring di siang hari

### Panen
80 hari: potong tangkai bagian luar dari pangkal sesuai kebutuhan dapur — tanaman di pusat terus tumbuh. Panen pagi hari saat tangkai paling segar dan renyah.',
    'penanaman',
    ARRAY['seledri', 'rempah', 'semai', 'herbal']::TEXT[],
    'persiapan',
    5,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'seledri'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 17. KENCUR ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Kencur: Rempah Jamu yang Perawatannya Ringan',
    'Panduan kencur: siapkan rimpang bertunas, tanam dangkal, panen 6-8 bulan untuk jamu dan bumbu pecel.',
    '## Menanam Kencur
Kencur rempah perawatan paling ringan — tanam, lalu tinggal panen.

### Bibit Rimpang
- Pilih rimpang segar yang bertunas (biasanya tunas muncul di ujung rimpang)
- Potong 2-3 ruas dengan pisau bersih; keringkan permukaan potongan 1 hari agar tidak busuk

### Tanam
- Tanam dangkal 3-5 cm, posisi tunas ke atas
- Jarak 20 cm atau 2-3 rimpang per polybag besar
- Media gembur; kencur tahan kering tapi tidak tahan genangan

### Perawatan
- Siram sedang; lebih baik kurang air daripada kebanyakan
- Pupuk organik awal cukup; kencur tidak rakus
- Daun kencang lebar dan rendah, hampir tidak butuh penyiangan setelah menutup tanah

### Panen
6-8 bulan: gali rimpang saat daun mulai mengering. Cuci, keringkan, dan simpan di tempat sejuk — kencur segar untuk jamu beras kencur dan bumbu pecel, kering untuk taburan masakan.',
    'penanaman',
    ARRAY['kencur', 'rempah', 'jamu', 'rimpang']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kencur'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 18. TEMULAWAK ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Temulawak: Rimpang Jamu Kuning Asam',
    'Panduan temulawak: bibit dari rimpang induk, panen 8-12 bulan, dan cara mengolah rimpang segar untuk jamu.',
    '## Menanam Temulawak
Temulawak tanaman jamu ikonik dengan rimpang besar kuning kecokelatan.

### Bibit Rimpang
- Pilih rimpang induk (ibu) yang besar dan segar dengan tunas hidup
- Potong dengan pisau bersih, olesi potongan dengan abu atau keringkan 1-2 hari

### Tanam
- Tanam 5-7 cm, tunas ke atas; butuh ruang — rimpangnya mengembang besar
- Polybag besar (minimal 40 cm) atau petak
- Media gembur dan kaya bahan organik

### Perawatan
- Siram teratur saat muda; setelah dewasa cukup saat kering
- Pupuk organik tiap 2 bulan untuk rimpang gemuk
- Seperti jahe-kunyit, temulawak mati saat beku/tanah basah kembung di musim hujan — pastikan drainase

### Panen
8-12 bulan: gali sebelum musim hujan peak. Rimpang segar untuk jamu kunyit asam dan minuman kesehatan; bisa direbus, dikeringkan, atau dijadikan simplisan.',
    'penanaman',
    ARRAY['temulawak', 'rempah', 'jamu', 'rimpang']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'temulawak'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 19. PANDAN ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Pandan di Pot: Daun Wangi dari Halaman Sendiri',
    'Panduan pandan rumahan: pisahkan anakan, perawatan di tempat lembab, dan panen daun muda untuk masakan.',
    '## Menanam Pandan
Pandan tanaman hias sekaligus dapur — sekali tanam, daun wangi tersedia setiap hari.

### Bibit Anakan
- Pandan berkembang dengan anakan di sekeliling induk
- Pisahkan anakan yang sudah berakar dengan tangan atau pisau bersih
- Tanam anakan di pot terpisah

### Perawatan
- Suka tempat lembab dan teduh separuh; daun lebih hijau di bawah naungan ringan
- Siram rutin; jangan sampai media mengering
- Pupuk organik ringan tiap bulan
- Pot 25-30 cm cukup untuk satu rumpun kecil

### Perawatan Daun
Buang daun kering/keriting secara rutin agar rumpun rapi dan tidak jadi sarang hama.

### Panen
180 hari pertama, lalu rutin: potong daun bagian bawah/luar sesuai kebutuhan dapur, jangan lebih dari sepertiga jumlah daun agar rumpun tetap kuat. Daun muda aromanya paling wangi untuk nasi, cendol, dan kue.',
    'tips',
    ARRAY['pandan', 'rempah', 'pot', 'daun wangi']::TEXT[],
    'vegetatif',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'pandan'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 20. MINT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Mint: Stek di Air dan Pot Anti-Liar',
    'Panduan mint: stek pucuk di air, kenapa mint harus di pot terpisah, dan pangkas pucuk agar lebat.',
    '## Menanam Mint
Mint herbal paling mudah — stek di air saja sudah berakar.

### Stek di Air
1. Potong pucuk sehat sepanjang 10 cm, buang daun bawah
2. Rendam ujung batang di gelas air
3. Ganti air tiap 2 hari; akar tumbuh dalam seminggu
4. Pindah ke pot saat akar 3-5 cm

### WAJIB di Pot Terpisah
Mint perayap agresif lewat rimpang bawah tanah. Ditanam langsung di tanah, dia akan menyerbu seluruh kebun dan sulit dibasmi. Satu pot = satu mint; letakkan terpisah dari pot lain (rimpangnya bisa merayap ke pot tetangga lewat lubang drainase).

### Perawatan
- Suka lembab dan teduh separuh; sinar pagi cukup
- Pangkas pucuk rutin (cubit di atas pasangan daun) — makin sering dipangkas makin lebat

### Panen
60 hari pertama, lalu rutin: petik pucuk muda. Jangan biarkan berbunga — setelah berbunga daunnya pahit dan tanaman berhenti produktif. Untuk teh, mojito, dan garnish dessert.',
    'tips',
    ARRAY['mint', 'herbal', 'stek', 'pot']::TEXT[],
    'vegetatif',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'mint'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- =====================
-- Catat ke tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '033',
    'seed_articles_new_plants',
    'sql-editor',
    'Seed artikel pengetahuan spesifik untuk 20 tanaman baru dari migrasi 031 (pola 027): 1 artikel per tanaman, status published, plant_id ke copy kanonik aktif. Idempotent.'
  )
ON CONFLICT (version) DO NOTHING;
