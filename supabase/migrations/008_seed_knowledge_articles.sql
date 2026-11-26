-- ============================================================
-- LangkahTani - Migration 008: Seed Knowledge Articles
-- ============================================================
-- Minimal 20 artikel pengetahuan untuk knowledge base.
-- NOTE: plant_id diisi NULL untuk artikel umum. 
-- Update plant_id sesuai UUID tanaman di tabel master_plants.
--
-- IDEMPOTENT: memakai INSERT ... SELECT ... WHERE NOT EXISTS per judul —
-- dijalankan ulang TIDAK akan menduplikasi. (Audit 025: dulunya
-- INSERT telanjang, berbahaya jika dijalankan berulang.)

INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured)
SELECT v.* FROM (VALUES

-- =====================
-- PENANAMAN (Planting)
-- =====================
(
  'Cara Menyiapkan Media Tanam yang Baik',
  'Panduan lengkap menyiapkan media tanam untuk tanaman dalam pot, polybag, atau lahan.',
  '## Persiapan Media Tanam

Media tanam yang baik adalah kunci keberhasilan budidaya tanaman. Berikut panduan lengkapnya:

### 1. Pilih Jenis Media Tanam
- **Tanah humus**: Kaya nutrisi, cocok untuk hampir semua tanaman
- **Campuran sekam + kompos**: Ringan, drainase baik, cocok untuk pot
- **Media hidroponik**: Tanah, cocok untuk sistem tanpa tanah

### 2. Komposisi Ideal
- 40% tanah humus
- 30% kompos/pupuk kandang
- 20% sekam bakar
- 10% pasir (untuk drainase)

### 3. Sterilisasi Media
- Jemur media di bawah sinar matahari selama 2-3 hari
- Atau semprot dengan air panas (60-70 derajat Celsius)
- Tujuan: membunuh patogen dan telur serangga

### 4. Penambahan Pupuk Dasar
- Tambahkan pupuk NPK (15-15-15) sekitar 5-10 gram per liter media
- Aduk rata dan diamkan 3-5 hari sebelum digunakan

### 5. Cek pH Media
- pH ideal: 6.0-7.0 (sedikit asam hingga netral)
- Jika terlalu asam: tambahkan dolomit
- Jika terlalu basa: tambahkan硫磺 atau kompos',
  'penanaman',
  ARRAY['media tanam', 'persiapan', 'pemula', 'pot', 'polybag'],
  'persiapan',
  5,
  'pemula',
  TRUE
),

(
  'Teknik Penanaman Benih yang Benar',
  'Cara menanam benih dengan benar agar tumbuh subur dan tidak mudah mati.',
  '## Teknik Penanaman Benih

### 1. Pilih Benih Berkualitas
- Beli dari toko terpercaya
- Cek tanggal kedaluwarsa
- Pilih varietas yang sesuai dengan kondisi lokal

### 2. Perendaman Benih
- Rendam benih dalam air hangat (40 derajat Celsius) selama 6-12 jam
- Tujuan: mempercepat perkecambahan
- Buang benih yang mengapung (tidak viable)

### 3. Penyemaian
- Siapkan tray semai atau wadah kecil
- Isi dengan media tanam yang sudah disiapkan
- Buat lubang kecil 0.5-1 cm
- Masukkan 1-2 benih per lubang
- Tutup tipis dengan media tanam

### 4. Perawatan Setelah Penyemaian
- Siram dengan sprayer (jangan disiram deras)
- Letakkan di tempat teduh
- Jaga kelembapan tetap tinggi
- Berikan cahaya tidak langsung

### 5. Pindah Tanam
- Pindah tanam saat tanaman memiliki 3-4 daun sejati
- Biasanya 2-3 minggu setelah penyemaian
- Siram sebelum dan sesudah pindah tanam',
  'penanaman',
  ARRAY['benih', 'semai', 'pindah tanam', 'pemula'],
  'penanaman',
  6,
  'pemula',
  TRUE
),

-- =====================
-- PERAWATAN (Care)
-- =====================
(
  'Panduan Penyiraman Tanaman yang Benar',
  'Frekuensi dan teknik penyiraman yang tepat untuk berbagai jenis tanaman.',
  '## Penyiraman Tanaman

Penyiraman yang benar sangat penting untuk kesehatan tanaman.

### Kapan Menyiram?
- **Pagi hari (06:00-09:00)**: Waktu terbaik, air tidak cepat menguap
- **Sore hari (16:00-18:00)**: Jika pagi tidak sempat
- **Hindari**: Menyiram saat matahari terik (siang hari)

### Seberapa Sering?
- **Tanah terbuka**: 1-2 kali sehari (tergantung cuaca)
- **Pot/polybag**: 1-2 kali sehari, cek kelembapan dulu
- **Hidroponik**: Sesuai sistem (drip, NFT, DWC)

### Teknik Penyiraman
1. **Siram ke akar**, bukan ke daun
2. **Siram perlahan** agar air meresap
3. **Pastikan air keluar** dari lubang drainase (pot)
4. **Jangan biarkan genangan** di pangkal batang

### Tanda Tanaman Kekurangan Air
- Daun layu dan menggulung
- Tanah retak dan kering
- Daun menguning dari bawah

### Tanda Tanaman Kelebihan Air
- Daun menguning dan berair
- Akar busuk (bau tidak sedap)
- Jamur putih di permukaan tanah

### Tips
- Gunakan spray untuk tanaman muda
- Pengatur air otomatis membantu saat liburan
- Mulsa menjaga kelembapan tanah lebih lama',
  'perawatan',
  ARRAY['penyiraman', 'irigasi', 'kelembapan', 'pemula'],
  'vegetatif',
  4,
  'pemula',
  TRUE
),

(
  'Cara Memangkas Tanaman dengan Benar',
  'Teknik pruning untuk menjaga kesehatan dan meningkatkan hasil panen.',
  '## Memangkas Tanaman (Pruning)

Pemangkasan membantu tanaman tumbuh lebih sehat dan produktif.

### Kapan Memangkas?
- **Pagi hari**: Setelah embun mengering
- **Saat tanaman aktif tumbuh**: Bukan saat dormansi
- **Hindari**: Memangkas saat tanaman sedang berbunga/buah

### Jenis Pemangkasan
1. **Pemangkasan daun**: Hapus daun kuning/matian
2. **Pemangkasan cabang**: Atur bentuk dan sirkulasi udara
3. **Pemangkasan pucuk**: Memicu percabangan baru
4. **Pemangkasan buah**: Kurangi buah agar ukuran lebih besar

### Alat yang Dibutuhkan
- Gunting pangkas tajam dan bersih
- Pisau kecil untuk cabang besar
- Alcohol untuk mensterilkan alat

### Teknik Dasar
1. Potong 45 derajat di atas mata tunas
2. Buang cabang yang tumbuh ke dalam
3. Hapuswater sprout (tunas air) di batang utama
4. Jangan buang lebih dari 30% daun dalam sekali pangkas

### Manfaat
- Meningkatkan sirkulasi udara
- Mengurangi risiko penyakit
- Membentuk tanaman lebih kuat
- Meningkatkan kualitas buah',
  'perawatan',
  ARRAY['pemangkasan', 'pruning', 'pemangkasan daun', 'menengah'],
  'vegetatif',
  7,
  'menengah',
  FALSE
),

(
  'Memahami Kebutuhan Cahaya Tanaman',
  'Panduan kebutuhan sinar matahari untuk berbagai jenis tanaman.',
  '## Kebutuhan Cahaya Tanaman

Cahaya adalah sumber energi utama bagi tanaman melalui proses fotosintesis.

### Kategori Kebutuhan Cahaya
1. **Full Sun (6+ jam)**: Cabai, tomat, terong, mentimun
2. **Partial Sun (4-6 jam)**: Selada, bayam, kangkung
3. **Shade (2-4 jam)**: Tanaman hias dalam ruangan

### Cara Cek
- Amati area tanam dari pagi sampai sore
- Hitung jam matahari langsung mengenai tanaman
- Perhatikan arah hadap area (timur = matahari pagi)

### Dampak Kurang Cahaya
- Tanaman tumbuh memanjang (etiolasi)
- Daun pucat dan tipis
- Produksi buah berkurang

### Dampak Kelebihan Cahaya
- Daun gosong/hangus
- Tanah cepat kering
- Tanaman stress

### Solusi
- Gunakan naungan parsial (paranet 50-70%)
- Pindahkan pot sesuai kebutuhan
- Pelindung UV untuk tanaman sensitif',
  'perawatan',
  ARRAY['cahaya', 'matahari', 'fotosintesis', 'naungan', 'pemula'],
  NULL,
  4,
  'pemula',
  FALSE
),

-- =====================
-- HAMA & PENYAKIT (Pests & Diseases)
-- =====================
(
  'Mengenali dan Mengatasi Kutu Daun',
  'Panduan lengkap mengenali gejala serangan kutu daun dan cara penanganannya.',
  '## Kutu Daun (Aphids)

Kutu daun adalah hama kecil yang sangat umum menyerang tanaman.

### Gejala Serangan
- Daun menggulung dan lengket
- Mucullus (cairan lengkap) di daun
- Daun menguning dan rontok
- Pertumbuhan tanaman terhambat

### Identifikasi
- Ukuran 1-3 mm
- Warna: hijau, hitam, atau coklat
- Berkoloni di bagian bawah daun dan pucuk

### Cara Penanganan
1. **Semprot air keras**: Hapus kutu dengan semprotan air
2. **Sabun insektisida**: Larutan sabun cair 1:10 dengan air
3. **Minyak neem**: Semprotkan larutan minyak neem 2-3 ml/liter
4. **Predator alami**: Sembilangan, kepik, lacewings

### Pencegahan
- Periksa tanaman secara rutin
- Jaga kebersihan area tanam
- Tanam companion planting (marigold, basil)
- Hindari pemupukan nitrogen berlebihan

### Pencegahan Organik
- Tanam bawang putih di sekitar tanaman
- Semprot ekstrak bawang merah
- Gunakan nematoda entomopatogen',
  'hama_penyakit',
  ARRAY['kutu daun', 'aphids', 'hama', 'organik', 'semprot'],
  NULL,
  6,
  'pemula',
  TRUE
),

(
  'Mengatasi Busuk Akar pada Tanaman',
  'Penyebab, gejala, dan solusi busuk akar (root rot) yang sering menyerang tanaman.',
  '## Busuk Akar (Root Rot)

Busuk akar disebabkan oleh jamur yang menyerang sistem akar.

### Penyebab
- Penyiraman berlebihan
- Drainase buruk
- Media tanam terlalu padat
- Suhu rendah dan lembap

### Gejala
- Tanaman layu meski tanah basah
- Daun menguning dan rontok
- Batang menjadi lunak di pangkal
- Akar berwarna coklat/hitam dan berbau busuk

### Penanganan
1. **Cabut tanaman** dari media
2. **Buang akar busuk** dengan gunting bersih
3. **Rendam akar** dalam larutan fungisida (trichoderma)
4. **Ganti media tanam** dengan yang baru
5. **Tanam kembali** dengan drainase lebih baik

### Pencegahan
- Siram hanya saat tanah mulai kering
- Pastikan pot punya lubang drainase
- Gunakan media tanam yang porous
- Berikan trichoderma ke media tanam',
  'hama_penyakit',
  ARRAY['busuk akar', 'root rot', 'jamur', 'penyakit', 'drainase'],
  NULL,
  5,
  'menengah',
  FALSE
),

(
  'Mengenali dan Mengatasi Ulat pada Tanaman',
  'Jenis-jenis ulat hama dan cara pengendaliannya secara organik.',
  '## Ulat Hama Tanaman

Ulat adalah salah satu hama paling merusak pada tanaman sayuran.

### Jenis Ulat Umum
1. **Ulat grayak**: Makan daun secara masif, aktif malam hari
2. **Ulat daun**: Makan dari tepi daun
3. **Ulat tongkol**: Menyerang bagian dalam tanaman

### Gejala
- Daun berlubang-lubang
- Sisa kotoran ulat (frass) di daun
- Tanaman terlihat "habis" dimakan

### Pengendalian Organik
1. **Bacillus thuringiensis (Bt)**: Semprotkan larutan Bt
2. **Ekstrak neem**: 3-5 ml/liter air
3. **Perangkap cahaya**: Pasang lampu UV + wadah air
4. **Manual**: Pindahkan ulat dengan tangan (pakai sarung)

### Pencegahan
- Tanam pagar fisik (insect net)
- Gunakan predator alami (tawon, burung)
- Tanam marigold sebagai penarik predator
- Rutin periksa bagian bawah daun',
  'hama_penyakit',
  ARRAY['ulat', 'hama daun', 'Bt', 'organik', 'pengendalian'],
  NULL,
  5,
  'pemula',
  TRUE
),

(
  'Mengatasi Jamur dan Lumut pada Tanaman',
  'Panduan mengenali dan mengatasi berbagai jenis jamur yang menyerang tanaman.',
  '## Jamur dan Lumut pada Tanaman

### Jenis Jamur Umum
1. **Powdery Mildew**: Bercak putih seperti tepung di daun
2. **Downy Mildew**: Bercak kuning di atas, abu-abu di bawah daun
3. **Botrytis (Gray Mold)**: Busuk berwarna abu-abu pada bunga/buah

### Gejala Umum
- Bercak tidak warna pada daun
- Rambut halus (micelium) di permukaan
- Busuk pada buah dan batang
- Daun menguning dan rontok

### Penanganan
1. **Buang bagian terinfeksi** dan buang dari area
2. **Semprot fungisida alami**: Larutan baking soda (1 sdt/liter)
3. **Minyak neem**: Efektif untuk manyerang jamur
4. **Tingkatkan sirkulasi udara**

### Pencegahan
- Jangan siram daun
- Jaga jarak antar tanaman
- Berikan sirkulasi udara yang baik
- Gunakan mulsa untuk mencegah percikan air dari tanah',
  'hama_penyakit',
  ARRAY['jamur', 'lumut', 'powdery mildew', 'penyakit daun'],
  NULL,
  6,
  'menengah',
  FALSE
),

-- =====================
-- PEMUPUKAN (Fertilizing)
-- =====================
(
  'Panduan Pemupukan Dasar untuk Tanaman',
  'Memahami jenis pupuk, dosis, dan waktu pemupukan yang tepat.',
  '## Pemupukan Dasar

Pemupukan yang tepat meningkatkan pertumbuhan dan hasil panen.

### Jenis Pupuk Utama
1. **Nitrogen (N)**: Untuk pertumbuhan daun dan batang
2. **Fosfor (P)**: Untuk akar dan pembuahan
3. **Kalium (K)**: Untuk kualitas buah dan ketahanan

### Pupuk NPK
- **NPK 16-16-16**: Umum, cocok untuk semua fase
- **NPK 15-5-20**: Fase berbuah/bunga
- **NPK 25-7-7**: Fase vegetatif (daun)

### Dosis Umum
- **Tanaman muda**: 2-3 gram per liter tanah
- **Tanaman dewasa**: 5-10 gram per liter tanah
- **Tanaman berbuah**: 10-15 gram per liter tanah

### Cara Aplikasi
1. **Tabur**: Sebar merata di sekitar pangkal
2. **Kocor**: Larutkan dalam air, siram ke akar
3. **Spray**: Untuk pupuk daun (dosis 1/2 dari pupuk tanah)

### Waktu Pemupukan
- **Pagi atau sore hari**
- **Hindari**: Saat matahari terik
- **Frekuensi**: 2-4 minggu sekali

### Tips
- Selalu siram sebelum memberi pupuk
- Jangan beri pupuk saat tanaman stress
- Gunakan pupuk organik untuk jangka panjang',
  'pemupukan',
  ARRAY['pupuk', 'NPK', 'nutrisi', 'pemupukan dasar', 'pemula'],
  NULL,
  6,
  'pemula',
  TRUE
),

(
  'Membuat Pupuk Kompos dari Sampah Organik',
  'Cara membuat pupuk kompos sederhana dari sisa dapur dan limbah organik.',
  '## Membuat Pupuk Kompos

Kompos adalah pupuk organik terbaik untuk tanaman.

### Bahan yang Dibutuhkan
- **Coklat (Carbon)**: Daun kering, sekam, karton
- **Hijau (Nitrogen)**: Sisa dapur, rumput hijau, kotoran hewan

### Perbandingan Ideal
- 3 bagian coklat : 1 bagian hijau
- Atau secara visual: 70% coklat, 30% hijau

### Cara Membuat
1. **Siapkan wadah**: Drum bekas, kotak kayu, atau karung
2. **Lapisan bawah**: Daun kering/sekam (10 cm)
3. **Tambahkan hijau**: Sisa dapur (5 cm)
4. **Tambahkan EM4**: 1 tutup botol per lapisan
5. **Ulangi** lapisan hingga penuh
6. **Siram** sedikit agar lembap (tidak basah)
7. **Tutup** dan aduk setiap 1-2 minggu

### Waktu Jadi
- **Metode panas**: 2-3 bulan
- **Metode dingin**: 3-6 bulan

### Tanda Kompos Jadi
- Warna coklat gelap
- Tekstur remah seperti tanah
- Tidak berbau busuk (bau tanah)
- Tidak bisa dikenali bahan asalnya

### Penggunaan
- Campurkan 20-30% kompos ke media tanam
- Taburkan di permukaan sebagai mulsa
- Larutkan untuk pupuk cair',
  'pemupukan',
  ARRAY['kompos', 'pupuk organik', 'daur ulang', 'limbah organik'],
  NULL,
  8,
  'menengah',
  FALSE
),

-- =====================
-- PANEN (Harvest)
-- =====================
(
  'Cara Memanen Sayuran pada Waktu yang Tepat',
  'Panduan menentukan waktu panen yang optimal untuk berbagai jenis sayuran.',
  '## Waktu Panen yang Tepat

Memilih waktu panen yang tepat mempengaruhi rasa dan kualitas hasil.

### Tanda Tanaman Siap Panen
- **Cabai**: Berubah dari hijau ke merah, tekstur keras
- **Tomat**: Warna merah merata, sedikit lunak saat ditekan
- **Selada**: Daun sudah membentuk kepala, belum berbunga
- **Bayam**: Daun cukup besar, sebelum bunga muncul

### Teknik Memanen
1. **Gunakan gunting tajam**: Hindari merusak tanaman
2. **Pagi hari**: Setelah embun mengering
3. **Jangan panen saat hujan**: Risiko pembusukan

### Penyimpanan Pasca Panen
- **Cabai**: Simpan di suhu ruang, jangan cuci dulu
- **Tomat**: Simpan di suhu ruang, hindari kulkas
- **Sayuran hijau**: Cuci, keringkan, simpan di kulkas

### Tips
- Panen bertahap untuk konsumsi harian
- Biarkan beberapa buah matang di pohon untuk benih
- Komposasikan sisa tanaman yang tidak terpakai',
  'panen',
  ARRAY['panen', 'waktu panen', 'teknik panen', 'penyimpanan'],
  'panen',
  5,
  'pemula',
  TRUE
),

-- =====================
-- TIPS & FAQ
-- =====================
(
  'Tips Berkebun di Pot untuk Pemula',
  'Panduan lengkap berkebun di pot bagi pemula dengan lahan terbatas.',
  '## Berkebun di Pot

Berkebun di pot cocok untuk yang memiliki lahan terbatas.

### Memilih Pot
- **Ukuran minimal**: 20-30 cm diameter
- **Bahan**: Tanah liat (porous), plastik (murah), fiber (ringan)
- **Pastikan**: Ada lubang drainase di bawah

### Tanaman Cocok untuk Pot
1. **Cabai**: Pot 30 cm, 1 tanaman
2. **Tomat cherry**: Pot 40 cm, 1 tanaman
3. **Selada**: Pot 20 cm, 3-5 tanaman
4. **Herbs (kemangi, seledri)**: Pot 15 cm, 1-2 tanaman

### Media Tanam untuk Pot
- 40% tanah humus
- 30% kompos
- 20% sekam bakar
- 10% pasir

### Perawatan Harian
- Siram 1-2 kali sehari
- Pupuk NPK 2 minggu sekali
- Pindah tempat sesuai kebutuhan cahaya
- Periksa hama secara rutin

### Tips Sukses
- Jangan terlalu banyak tanaman dalam satu pot
- Gunakan nampan di bawah pot untuk tampung air
- Rotasi posisi pot setiap minggu',
  'tips',
  ARRAY['pot', 'berkebun', 'pemula', 'urban farming', 'lahan terbatas'],
  NULL,
  5,
  'pemula',
  TRUE
),

(
  'Mengenal Jenis-jenis Media Tanam',
  'Perbandingan berbagai media tanam dan mana yang cocok untuk tanaman Anda.',
  '## Jenis Media Tanam

### 1. Tanah Humus
- Kaya nutrisi alami
- Cocok untuk berbagai tanaman
- Harga: terjangkau
- Kekurangan: berat, bisa padat

### 2. Sekam Bakar
- Ringan dan porous
- Drainase sangat baik
- Cocok untuk campuran media
- Kekurangan: nutrisi rendah

### 3. Kompos
- Kaya mikroorganisme
- Meningkatkan struktur tanah
- Cocok sebagai pupuk dasar
- Kekurangan: butuh waktu jadi

### 4. Perlite
- Sangat ringan
- Menjaga kelembapan
- Cocok untuk tanaman dalam ruangan
- Kekurangan: nutrisi nol

### 5. Cocopeat
- Dari sabut kelapa
- Menjaga kelembapan sangat baik
- Ramah lingkungan
- Kekurangan: bisa terlalu basah

### Rekomendasi Campuran
- **Pot umum**: Tanah 40% + Kompos 30% + Sekam 20% + Pasir 10%
- **Sukulensi**: Tanah 30% + Perlite 30% + Cocopeat 20% + Kompos 20%
- **Hidroponik**: Rockwool, clay pebbles, atau campuran khusus',
  'tips',
  ARRAY['media tanam', 'sekam', 'kompos', 'perlit', 'cocopeat'],
  NULL,
  6,
  'pemula',
  FALSE
),

(
  'FAQ: Pertanyaan Umum tentang Berkebun',
  'Jawaban atas pertanyaan yang sering ditanyakan oleh petani pemula.',
  '## FAQ Berkebun

### Q: Berapa kali sehari harus menyiram tanaman?
**A**: Tergantung jenis tanaman dan cuaca. Umumnya 1-2 kali sehari. Cek kelembapan tanah dengan jari - jika kering hingga 2 cm, saatnya menyiram.

### Q: Kenapa daun tanaman menguning?
**A**: Bisa karena: penyiraman berlebihan, kekurangan nutrisi, kurang cahaya, atau serangan hama. Periksa kondisi tanah dan akar terlebih dahulu.

### Q: Apa pupuk terbaik untuk tanaman?
**A**: Pupuk NPK 15-15-16 untuk umum. Tambahkan pupuk organik (kompos) secara berkala untuk kesehatan jangka panjang tanah.

### Q: Kapan waktu terbaik menanam?
**A**: Awal musim hujan (Oktober-Desember) untuk tanaman outdoor. Indoor bisa kapan saja.

### Q: Bagaimana mengatasi tanaman layu?
**A**: Periksa: 1) Tanah basah tapi layu = akar busuk, 2) Tanah kering = kekurangan air, 3) Layu siang hari tapi pulih = normal.

### Q: Berapa lama hingga panen?
**A**: Tergantung jenis: Selada 30-45 hari, Cabai 60-90 hari, Tomat 70-80 hari, Bayam 25-35 hari.

### Q: Bolehkah menanam berbagai jenis dalam satu pot?
**A**: Bisa, tapi pastikan kebutuhan air dan cahaya sama. Contoh: tomat + basil (companion planting).',
  'tips',
  ARRAY['faq', 'pertanyaan umum', 'pemula', 'tips'],
  NULL,
  6,
  'pemula',
  TRUE
),

-- =====================
-- FASE PERTUMBUHAN (Growth Phases)
-- =====================
(
  'Memahami Fase Vegetatif Tanaman',
  'Panduan lengkap tentang fase vegetatif dan perawatan yang dibutuhkan.',
  '## Fase Vegetatif

Fase vegetatif adalah masa pertumbuhan daun, batang, dan akar.

### Ciri-ciri Fase Vegetatif
- Pertumbuhan daun dan batang pesat
- Akar membesar dan menyebar
- Belum ada bunga atau buah
- Warna hijau segar

### Durasi
- Tergantung jenis tanaman
- Cabai: 30-45 hari
- Tomat: 25-40 hari
- Bayam: 15-25 hari

### Perawatan Fase Vegetatif
1. **Penyiraman**: Teratur, tanah lembap tapi tidak basah
2. **Pupuk**: Fokus nitrogen untuk pertumbuhan daun
3. **Cahaya**: Pastikan cukup sinar matahari
4. **Pemangkasan**: Buang tunas air jika terlalu rimbun

### Pemupukan
- Gunakan pupuk NPK 25-7-7 (tinggi nitrogen)
- Dosis: 5-10 gram per liter tanah
- Frekuensi: 2 minggu sekali

### Tanda Masalah
- Daun pucat: Kekurangan nitrogen
- Batang panjang tipis: Kurang cahaya
- Daun keriting: Serangan hama',
  'perawatan',
  ARRAY['vegetatif', 'fase tumbuh', 'pertumbuhan', 'daun'],
  'vegetatif',
  5,
  'pemula',
  FALSE
),

(
  'Memahami Fase Generatif Tanaman',
  'Panduan lengkap tentang fase generatif (pembungaan dan pembuahan).',
  '## Fase Generatif

Fase generatif adalah masa tanaman berbunga dan berbuah.

### Ciri-ciri Fase Generatif
- Bunga mulai muncul
- Buah mulai terbentuk
- Pertumbuhan daun melambat
- Energi fokus ke produksi buah

### Durasi
- Cabai: 30-40 hari (setelah vegetatif)
- Tomat: 30-45 hari
- Mentimun: 25-35 hari

### Perawatan Fase Generatif
1. **Penyiraman**: Lebih teratur, jangan sampai kering
2. **Pupuk**: Fokus kalium dan fosfor
3. **Penopangan**: Pasang ajir untuk tanaman berat
4. **Pemangkasan**: Buang cabang tidak produktif

### Pemupukan
- Gunakan NPK 15-5-20 (tinggi kalium)
- Dosis: 10-15 gram per liter tanah
- Tambahkan pupuk kalsium (kalsium nitrat)

### Tips Meningkatkan Hasil
- Sinaran saat berbunga: goyang batang perlahan
- Hindari penyiraman berlebih saat berbunga
- Berikan support untuk buah berat',
  'perawatan',
  ARRAY['generatif', 'berbunga', 'berbuah', 'fase buah'],
  'generatif',
  5,
  'menengah',
  FALSE
),

-- =====================
-- ARTIKEL TAMBAHAN
-- =====================
(
  'Mengenal Tanaman Companion Planting',
  'Panduan menanam berbagai jenis tanaman bersama untuk hasil yang lebih baik.',
  '## Companion Planting

Menanam berbagai jenis tanaman bersama untuk manfaat bersama.

### Manfaat
- Mengurangi hama secara alami
- Meningkatkan penyerbukan
- Memaksimalkan penggunaan lahan
- Menciptakan ekosistem seimbang

### Kombinasi Baik
1. **Tomat + Basil**: Basil mengusir kutu daun
2. **Cabai + Bawang**: Bawang mengusir hama
3. **Wortel + Daun bawang**: Saling melindungi
4. **Selada + Stroberi**: Selada sebagai peneduh

### Kombinasi Buruk
1. **Tomat + Kubis**: Berebut nutrisi
2. **Bawang + Kacang**: Hambat pertumbuhan
3. **Kentang + Tomat**: Rentan penyakit sama

### Tips
- Tanam bunga marigold di sekitar sayuran
- Sediakan space yang cukup antar tanaman
- Perhatikan kebutuhan air dan cahaya masing-masing',
  'tips',
  ARRAY['companion planting', 'tanaman pendamping', 'organik', 'eko-gardening'],
  NULL,
  5,
  'pemula',
  FALSE
),

(
  'Mengatasi Stres pada Tanaman',
  'Mengenali dan mengatasi berbagai jenis stres yang menyerang tanaman.',
  '## Stres pada Tanaman

Tanaman bisa mengalami stres dari berbagai faktor.

### Jenis Stres
1. **Stres Air**: Kekurangan atau kelebihan air
2. **Stres Panas**: Suhu terlalu tinggi
3. **Stres Dingin**: Suhu terlalu rendah
4. **Stres Nutrisi**: Kekurangan atau kelebihan pupuk
5. **Stres Cahaya**: Kurang atau terlalu banyak sinar

### Tanda-tanda Stres
- Daun layu atau menggulung
- Warna daun berubah (kuning, ungu, coklat)
- Pertumbuhan melambat
- Gugur bunga atau buah muda

### Penanganan
1. **Identifikasi penyebab** stres
2. **Perbaiki kondisi** secara bertahap
3. **Berikan pupuk organik** untuk pemulihan
4. **Jangan tambah stres** dengan pemupukan berat

### Pencegahan
- Monitor kondisi tanaman setiap hari
- Siram dan pupuk secara teratur
- Lindungi dari cuaca ekstrem
- Jangan pindah tanaman terlalu sering',
  'tips',
  ARRAY['stres', 'tanaman', 'penanganan', 'perawatan'],
  NULL,
  5,
  'pemula',
  FALSE
),

(
  'Panduan Penggunaan Mulsa pada Tanaman',
  'Manfaat dan cara menggunakan mulsa untuk menjaga kesehatan tanah dan tanaman.',
  '## Mulsa Tanaman

Mulsa adalah lapisan penutup permukaan tanah.

### Manfaat Mulsa
1. Menjaga kelembapan tanah
2. Mengurangi pertumbuhan gulma
3. Mengatur suhu tanah
4. Mencegah erosi
5. Menambah nutrisi saat terurai

### Jenis Mulsa
1. **Mulsa organik**: Jerami, daun kering, sekam, kompos
2. **Mulsa anorganik**: Plastik hitam, karung, batu

### Cara Menggunakan
1. Siram tanah terlebih dahulu
2. Beri pupuk dasar
3. Taburkan mulsa setebal 5-10 cm
4. Jangan sentuh pangkal batang
5. Tambahkan lagi jika sudah tipis

### Tips
- Mulsa organik: tambah setiap 2-3 bulan
- Mulsa plastik: buat lubang untuk tanaman
- Hindari mulsa terlalu tekat (bisa busuk)',
  'perawatan',
  ARRAY['mulsa', 'tanah', 'kelembapan', 'gulma'],
  NULL,
  4,
  'pemula',
  FALSE
)
) AS v(title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured)
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);
