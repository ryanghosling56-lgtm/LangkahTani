-- ============================================================
-- LangkahTani - Migration 027: Seed Artikel per Tanaman (plant_id)
-- ============================================================
-- LATAR BELAKANG (audit cakupan 16/09/2026):
--   Kolom knowledge_articles.plant_id 100% kosong (0/28 tanaman)
--   sehingga bagian "Artikel Terkait" di Buku Panduan tidak pernah
--   tampil. Migrasi ini mengisi 6 artikel spesifik per tanaman.
--
-- TARGET: 6 tanaman yang PALING SERING ditanam user (data user_crops):
--   Cabai Rawit, Tomat, Terong Ungu, Kelor, Daun Jeruk Purut, Kangkung.
--   Konten ditulis spesifik per tanaman, bukan artikel generik.
--
-- IDEMPOTENT: WHERE NOT EXISTS per judul - aman dijalankan ulang.
-- Dukung migrasi 025: plant_id diambil dari copy kanonik (is_active).
-- ============================================================

-- ============ 1. CABAI RAWIT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Cabai Rawit: Kendali Kutu Daun dan Ulat Secara Organik',
    'Perawatan spesifik cabai rawit: penyiraman tepat, pengendalian kutu daun dan ulat dengan bahan dapur, serta penopangan saat berbuah.',
    '## Perawatan Cabai Rawit
Cabai rawit butuh perawatan rutin agar terus produktif sampai panen berulang.

### Penyiraman
- Siram 1-2 kali sehari, pagi dan sore
- Siram ke akar, hindari membasahi daun menjelang malam
- Media tanam lembab tapi tidak tergenang; cabai tidak tahan akar basah

### Pengendalian Kutu Daun dan Ulat
1. Periksa bagian bawah daun setiap 2-3 hari; itu tempat kutu daun berkumpul
2. Semprot larutan bawang putih (2 siung haluskan, rendam 1 liter air semalaman, saring) setiap 5-7 hari saat serangan ringan
3. Bila serangan berat, gunakan pestisida organik nabati sesuai dosis kemasan
4. Cabut dan buang daun yang terserang berat; jangan masukkan ke kompos

### Penopangan (Ajir)
- Pasang ajir saat tanaman mencapai 30 cm
- Ikat batang dengan tali lebar atau strip kain agar tidak melukai batang
- Wajib terpasang sebelum musim berbuah karena beban buah cukup berat

### Pemupukan Pendukung
- NPK seimbang dosis ringan setiap 2 minggu
- Tambah pupuk tinggi kalium saat berbunga dan berbuah agar bunga tidak rontok

### Tanda Tanaman Sehat
Daun hijau tua, bunga bermunculan, buah menggantung merata. Daun keriting adalah tanda serangan kutu; segera periksa.',
    'hama_penyakit',
    ARRAY['cabai', 'cabai rawit', 'kutu daun', 'ulat', 'pestisida organik'],
    'generatif',
    7,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'cabai rawit'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 2. TOMAT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Pemupukan Tomat agar Buah Lebat, Manis, dan Tidak Busuk Ujung',
    'Jadwal pemupukan tomat dari muda sampai panen: NPK seimbang, kalsium untuk mencegah busuk ujung buah, dan kapan harus berhenti memupuk.',
    '## Pemupukan Tomat
Tomat rakus nutrisi. Jadwal yang tepat menentukan jumlah buah dan rasa manisnya.

### Jadwal Pemupukan
1. Usia 2-3 minggu setelah tanam: pupuk organik atau NPK seimbang dosis ringan
2. Saat berbunga: NPK tinggi fosfor untuk merangsang bunga
3. Saat berbuah: NPK tinggi kalium untuk kualitas dan rasa buah
4. 2 minggu sebelum panen besar: hentikan pupuk, cukup air

### Kalsium: Kunci Mencegah Busuk Ujung Buah
Ujung buah cokelat dan busuk (blossom end rot) adalah tanda kekurangan kalsium, bukan penyakit.
- Berikan kalsium nitrat, atau cangkang telur halus yang direndam semalaman
- Penyiraman yang konsisten membantu serapan kalsium

### Dosis Aman
- Polybag: 2-3 gram NPK per tanaman per pemberian; tabur di tepi polybag lalu siram
- Tanah langsung: sesuai dosis kemasan; jangan menumpuk pupuk di pangkal batang

### Kesalahan Umum
- Memupuk saat tanah kering: akar bisa terbakar; siram dulu sebelum memupuk
- Kelebihan nitrogen: daun lebat tapi buah sedikit; jika daun hijau gemuk namun tidak berbunga, kurangi nitrogen',
    'pemupukan',
    ARRAY['tomat', 'pupuk', 'npk', 'kalsium', 'buah'],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'tomat'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 3. TERONG UNGU ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Terong Ungu: Panen Berkelanjutan dengan Pemangkasan Tepat',
    'Rahasia terong produktif: pemangkasan tunas air, penopangan buah berat, dan penentuan waktu panen berdasar kilau kulit.',
    '## Perawatan Terong Ungu
Terong yang dirawat baik bisa berbuah berulang selama berbulan-bulan.

### Pemangkasan Tunas Air
Tunas air tumbuh di ketiak daun dan menyedot nutrisi.
- Periksa ketiak daun setiap minggu; potong tunas air muda dengan gunting bersih
- Sisakan 2-3 cabang utama produktif
- Buang juga daun tua menguning di bagian bawah tanaman

### Penopangan
Buah terong cukup berat; cabang mudah patah.
- Pasang ajir saat tanaman 30-40 cm
- Ikat cabang yang berbuah, bukan batangnya

### Waktu Panen yang Tepat
Panen berdasarkan kilau kulit, bukan ukuran:
- Kulit mengkilap dan kenyal = siap panen
- Kulit kusam dan keras = terlalu matang, biji sudah keras dan rasa pahit
- Panen rutin merangsang bunga baru; jangan biarkan buah terlalu tua di tanaman

### Perawatan Rutin
- Siram 1-2 kali sehari ke akar
- NPK seimbang tiap 2 minggu; tambah kalium saat berbuah
- Waspadai kutu daun dan pengorok daun; semprot air sabun tipis bila perlu',
    'perawatan',
    ARRAY['terong', 'terong ungu', 'pemangkasan', 'tunas air', 'panen'],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'terong ungu'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 4. KELOR ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam dan Merawat Kelor: Superfood yang Nyaris Tak Bisa Mati',
    'Panduan kelor: cara menanam dari stek atau biji, teknik memanen daun agar tumbuh rimbun, dan pemangkasan tahunan.',
    '## Menanam dan Merawat Kelor
Kelor tumbuh hampir di mana saja, tapi perawatan yang tepat membuat daunnya melimpah.

### Menanam
Dua cara, sama mudahnya:
1. Dari stek: potong cabang keras sepanjang 1-1,5 meter, tanam sepertiga bagian bawah ke tanah lembab, siram tiap hari sampai tunas muncul (1-2 minggu)
2. Dari biji: rendam biji semalaman, tanam 1-2 cm dalam, kecambah 5-12 hari

### Pemangkasan: Kunci Daun Melimpah
Kelor yang tidak dipangkas tumbuh tinggi tapi jarang daunnya.
- Pangkas pucuk saat pohon mencapai 1-1,5 meter agar bercabang rendah
- Cabang yang dipangkas akan mengeluarkan 2-4 cabang baru
- Pangkas rutin setiap 2-3 bulan; jangan biarkan lebih dari 2,5 meter

### Panen Daun
- Petik daun muda beserta tangkainya
- Panen maksimal sepertiga tajuk per kali agar fotosintesis tetap jalan
- Paling segar dipanen pagi hari

### Perawatan Minim
- Siram saat kemarau panjang saja; kelor tahan kering
- Pupuk organik 2-3 bulan sekali bila ingin daun lebat
- Hampir bebas hama; kadang rayap daun, cukup semprot air bersih',
    'penanaman',
    ARRAY['kelor', 'moringa', 'stek', 'pemangkasan', 'superfood'],
    'vegetatif',
    6,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kelor'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 5. DAUN JERUK PURUT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Jeruk Purut agar Daun Terus Melimpah Sepanjang Tahun',
    'Perawatan jeruk purut untuk produksi daun: penyiraman, pemupukan daun aromatik, pengendalian kutu loncat, dan panen yang benar.',
    '## Merawat Jeruk Purut
Untuk dapur, yang dipanen daunnya. Fokus perawatan: daun rimbun, aromatik, dan sehat.

### Penyiraman
- Siram saat permukaan tanah mulai kering; jeruk tidak suka tergenang
- Di polybag, periksa tiap hari saat musim panas
- Daun menguning melintang di tulang daun = tanda kekurangan unsur hara mikro (seng/besi); beri pupuk mikro

### Pemupukan untuk Produksi Daun
- Pupuk kandang atau kompos tiap 1-2 bulan sebagai dasar
- NPK seimbang dosis ringan tiap 2 minggu di musim tumbuh
- Hindari pupuk terlalu tinggi nitrogen berlebihan; daun lebat tapi mudah serangan hama

### Musuh Utama: Kutu Loncat Jeruk
Daun keriting dan menggulung sering disebabkan kutu loncat (dan bisa membawa penyakit CVC).
- Periksa pucuk muda tiap minggu
- Semprot air sabun tipis atau minyak nimba pada pucuk yang terserang
- Pangkas pucuk yang terserang berat dan buang jauh dari kebun

### Panen Daun
- Petik daun yang sudah tua penuh (warna hijau pekat) agar aroma maksimal
- Petik beberapa daun dari tiap ranting, bukan seluruh ranting
- Panen rutin justru merangsang tunas baru',
    'perawatan',
    ARRAY['jeruk purut', 'daun jeruk', 'kutu loncat', 'aromatik', 'rempah'],
    'vegetatif',
    6,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'daun jeruk purut'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 6. KANGKUNG ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Kangkung Panen Ulang: Teknik Sisakan Pangkal agar Tumbuh 3-4 Kali',
    'Rahasia panen kangkung berulang tanpa menanam ulang: teknik potong yang benar, penyiraman, dan pemupukan cepat untuk panen berikutnya.',
    '## Kangkung Panen Ulang
Kangkung bisa dipanen 3-4 kali dari satu tanaman kalau teknik panennya benar.

### Teknik Panen yang Benar
- Potong di atas ruas ketiga dari pangkal, sisakan 2-3 ruas dengan mata tunas
- Jangan cabut seluruh tanaman kalau ingin panen ulang
- Gunakan gunting atau pisau tajam; tarik-tarik merusak tunas sisa

### Perawatan Antar Panen
1. Siram langsung setelah panen; kangkung haus dan tumbuh super cepat
2. Beri pupuk nitrogen ringan (larutan pupuk kandang cair atau sedikit urea) 3-4 hari setelah panen
3. Panen berikutnya siap 15-20 hari kemudian

### Agar Tidak Pahit dan Berserabut
- Jangan biarkan terlalu tua; panen sebelum berbunga
- Kangkung yang kekurangan air jadi berserabut dan pahit; jaga media tetap lembab
- Setelah 3-4 kali panen, kualitas menurun; tanam siklus baru dari biji

### Musuh Kecil: Kutu Daun dan Ulat
- Bilas semprotan air pagi hari untuk koloni kecil
- Ulat tawon ambil manual; jarang perlu pestisida untuk kangkung rumahan',
    'perawatan',
    ARRAY['kangkung', 'panen ulang', 'sayuran cepat', 'pemula'],
    'panen',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kangkung'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- =====================
-- CATAT DIRI di schema_migrations (tracker 026)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  ('027', 'seed_articles_per_plant', 'sql-editor', '6 artikel spesifik: cabai rawit, tomat, terong, kelor, jeruk purut, kangkung (plant_id -> kanonik)')
ON CONFLICT (version) DO NOTHING;

-- =====================
-- VERIFIKASI SETELAH JALAN
-- =====================
-- Semua tanaman yang kini punya artikel (harus 6 baris):
--   SELECT p.name, count(k.id) AS artikel
--   FROM master_plants p
--   JOIN knowledge_articles k ON k.plant_id = p.id AND k.status = 'published'
--   WHERE p.is_active
--   GROUP BY p.name ORDER BY p.name;
