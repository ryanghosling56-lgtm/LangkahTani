-- ============================================================
-- LangkahTani - Migration 034: Seed Artikel per Tanaman Existing
-- ============================================================
-- Melengkapi cakupan artikel tanaman EXISTING yang belum punya
-- artikel terkait (audit: 22/48 tanaman aktif belum ter-cover).
-- Pola PERSIS 027 & 033: 1 artikel spesifik per tanaman, konten
-- markdown ##/###, status published, plant_id ke copy kanonik
-- aktif, guard NOT EXISTS per judul (idempotent).
-- ============================================================

-- ============ 1. BAYAM HIJAU ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Bayam Hijau: Panen Pertama dalam 30 Hari',
    'Sayuran tercepat untuk pemula: semai langsung, siram rajin, dan panen petik daun agar tunas baru terus tumbuh.',
    '## Menanam Bayam Hijau
Bayam sayuran paling cepat panen dan paling ramah pemula.

### Semai Langsung
1. Tabur benih di permukaan media, tutup tipis 0,5 cm
2. Berkecambah 3-5 hari
3. Tidak perlu pindah tanam — bayam tidak suka dipindah

### Penjarangan
Saat semai tumbuh rapat, jarangkan menjadi 5-10 cm agar tiap tanaman cukup ruang. Bibit yang dicabut bisa langsung dimasak.

### Penyiraman
- Siram 2 kali sehari pagi dan sore
- Bayam haus: kekurangan air membuatnya cepat berbunga dan berserat

### Pupuk
Pupuk organik cair di usia 2 minggu cukup untuk mempercepat daun.

### Panen
30 hari: panen dengan 2 cara:
- **Cabut seluruhnya** untuk sekali panen massal
- **Petik pucuk dan daun luar** (sisakan tunas tengah) — tanaman tumbuh lagi dan bisa dipetik 2-3 kali',
    'penanaman',
    ARRAY['bayam', 'sayuran', 'pemula', 'cepat panen']::TEXT[],
    'penanaman',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'bayam hijau'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 2. JAHE ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Jahe: Panen Hijau, Tua, dan Jamu',
    'Bedakan waktu panen jahe hijau (3-4 bulan), jahe tua (8-10 bulan), dan jahe jamu — semuanya dari satu tanaman.',
    '## Menanam Jahe
Jahe tanaman sabar: tanam rimpang, rawat ringan, panen bertahap.

### Bibit Rimpang
- Pilih rimpang segar yang gemuk dan bertunas
- Potong 3-5 cm per ruas (minimal 1-2 tunas per potongan)
- Keringkan potongan 1 hari agar luka potongnya kering sebelum tanam

### Tanam dan Perawatan
- Tanam 5-10 cm, tunas ke atas, jarak 30 cm
- Siram sedang; jahe lebih tahan kurang air daripada genangan
- Pupuk organik awal dan susulan tiap 2 bulan
- Jahe butuh 8-10 bulan sampai daun menguning dan rebah = tanda panen tua

### Tiga Jenis Panen dari Satu Tanaman
1. **Jahe hijau (3-4 bulan)**: gali sebagian rimpang muda — untuk minuman segar, tidak pedas tajam
2. **Jahe tua (8-10 bulan)**: rimpang penuh, pedas kuat, kulitnya kering — untuk jamu dan bumbu
3. **Jahe emprit/jamu**: biarkan lebih lama lagi untuk kandungan minyak atsiri maksimal

Gali dengan cangkul dari sisi, jangan langsung ke tengah agar rimpang tidak terluka.',
    'penanaman',
    ARRAY['jahe', 'rempah', 'rimpang', 'jamu']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'jahe'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 3. JAMUR MERANG ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Budidaya Jamur Merang dari Jerami: Panen 3 Minggu',
    'Cara tradisional menanam jamur merang: susun jerami jadi bedeng, rendam, dan panen kelompok pertama dalam 2-3 minggu.',
    '## Budidaya Jamur Merang
Jamur merang tumbuh dari jerami — tanpa pot, tanpa media tanah.

### Bahan dan Persiapan
- Jerami kering bersih (belum terlalu hancur), sekitar 10 kg per bedeng kecil
- Rendam jerami dalam air 1-2 jam sampai basah merata lalu tiriskan
- Bisa ditambah bibit (spawn) untuk hasil lebih pasti, atau andalkan spora alami

### Susun Bedeng
1. Susun jerami jadi lapisan setebal 15-20 cm, panjang sesuai lahan
2. Taburi bibit merata di tepi tiap lapisan, tumpuk 3-4 lapis
3. Bentuk seperti gundukan lebar 40-50 cm, padat tapi berventilasi
4. Tutup dengan plastik hitam atau karung untuk menjaga kelembaban dan kegelapan

### Perawatan
- Suhu ideal 30-35 derajat (hangat, jamur merang penyuka panas)
- Siram ringan tiap hari agar lembab tapi tidak basah menumpuk
- Bedeng di tempat teduh

### Panen
10-14 hari: pucuk (button) muncul berkelompok. Petik sebelum payung terbuka (masih bundar telur) — itu yang paling mahal. Satu bedeng bisa dipanen 2-3 kali gelombang.',
    'penanaman',
    ARRAY['jamur merang', 'jamur', 'jerami', 'bedeng']::TEXT[],
    'penanaman',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'jamur merang'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 4. JAMUR TIRAM ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Jamur Tiram dari Baglog: Panduan Rumahan',
    'Praktis dengan baglog siap pakai: rak sederhana, penyiraman kabut, suhu sejuk, dan panen gotron pertama dalam sebulan.',
    '## Menanam Jamur Tiram
Cara paling praktis: beli baglog (media tanam siap pakai) — tanpa campur-campur sendiri.

### Persiapan
- Beli baglog jamur tiram putih/abu yang sudah berumur (miselium penuh, putih menyeluruh)
- Siapkan tempat lembap, teduh, berventilasi: kamar mandi kosong, gudang, atau rak ber-kelambu
- Buka mulut baglog (lepas ring dan tutupnya)

### Perawatan Harian
1. Susun baglog berdiri di rak atau lantai bersih, jarak 10-15 cm
2. Siram/kabutkan air ke lantai dan dinding (BUKAN langsung ke mulut baglog) 2-3 kali sehari
3. Jaga kelembaban 70-80%: kalau bibit mengering dan retak, kelembaban kurang
4. Ventilasi tetap jalan — jamur butuh oksigen; ruang pengap membuat bibir jamur panjang kuning

### Panen (Gotron)
25-30 hari: kepala jamur memuncak dari mulut baglog.
- Panen berkelompok (satuan gotron) dengan memutar tangan, jangan ditarik
- Panen sebelum tepi payung melengkung naik dan mengering
- Setelah panen, tutup lubang dengan lakban 5-7 hari lalu buka lagi — gelombang berikutnya tumbuh

Satu baglog bisa produktif 3-5 gelombang panen.',
    'penanaman',
    ARRAY['jamur tiram', 'jamur', 'baglog', 'gotron']::TEXT[],
    'panen',
    6,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'jamur tiram'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 5. JERUK KESTURI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Jeruk Kesturi di Pot agar Cepat Berbuah',
    'Jeruk pot favorit: perawatan pohon kecil, pemupukan bulanan, dan trik merangsang bunga agar berbuah di halaman sempit.',
    '## Menanam Jeruk Kesturi
Jeruk kesturi pohon buah pot paling populer: kecil, cepat berbuah, dan tahan di pot.

### Bibit dan Pot
- Bibit okulasi/enten berbuah 1-2 tahun setelah tanam
- Pot minimal 40-50 cm dengan lubang drainase banyak
- Media: tanah + kompos + sekam (2:1:1)

### Perawatan Rutin
- Sinar matahari penuh minimal 6 jam — jeruk kurang matahari = tidak berbunga
- Siram saat permukaan media kering; jeruk tahan kering ringan tapi benci becek
- Pupuk NPK seimbang sekali sebulan; tambah pupuk kandang tiap 3 bulan

### Merangsang Berbunga
1. Biarkan media agak kering 1-2 minggu (stres air ringan)
2. Lalu siram hangat-hangat dan beri pupuk tinggi fosfor
3. Bunga muncul dari percabangan dewasa — jangan pangkas terlalu sering cabang produktif

### Hama Waspada
Kutu daun dan lalat buah: semprot air bawang putih rutin, dan bungkus buah yang mulai besar.

### Panen
8-12 bulan: buah kuning-hijau kekuningan, aroma mengilap saat dipijit ringan. Petik dengan gunting menyisakan tangkai.',
    'perawatan',
    ARRAY['jeruk kesturi', 'buah', 'pot', 'pohon kecil']::TEXT[],
    'generatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'jeruk kesturi'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 6. KACANG PANJANG ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Kacang Panjang: Panen Harian dalam 50 Hari',
    'Kacang panjang cepat dan produktif: turangga, panen tiap 2 hari saat polong panjang lentur, dan aturan panen rutin.',
    '## Menanam Kacang Panjang
Kacang panjang sayuran paling hemat: sekali tanam, panen hampir tiap hari selama sebulan lebih.

### Tanam dan Turangga
- Semai benih langsung, 2-3 benih per lubang, kedalaman 2 cm
- Pasang turangga 2-2,5 meter — kacang panjang memanjat tinggi
- Arahkan sulur saat muda; setelah mencengkeram turangga dia naik sendiri

### Perawatan
- Siram teratur, apalagi saat berbunga dan berpolong
- Sebagai kacang-kacangan mengikat nitrogen sendiri: pupuk nitrogen minim, cukup organik awal
- Hama ulat daun: periksa rutin, semprot larutan bawang putih saat ringan

### Kunci Panen Rutin
- Panen pertama 45-50 hari
- **Petik tiap 2 hari** — polong siap saat panjang 40-50 cm, masih lentur, bijinya belum mengembang
- Polong yang telat membesar membuat biji keras dan memberi sinyal ke tanaman untuk berhenti berbunga

Dengan panen rutin, satu tanaman produktif 1-2 bulan. Petik pagi hari saat polong paling segar.',
    'penanaman',
    ARRAY['kacang panjang', 'sayuran', 'turangga', 'panen rutin']::TEXT[],
    'vegetatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kacang panjang'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 7. KEMANGI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Kemangi di Pot: Lalapan Segar Tiap Hari',
    'Kemangi cepat dan murah: semai, pincang pucuk agar lebat, dan panen daun muda rutin untuk lalapan seumur hidup.',
    '## Menanam Kemangi
Kemangi herbal lalapan favorit — sekali tanam di pot, daun segar tersedia terus.

### Semai
1. Tabur benih di permukaan pot, tutup sangat tipis
2. Berkecambah 4-7 hari
3. Jarang jadi 1-2 tanaman per pot sedang

### Pincang Pucuk (Kunci Lebat)
Saat tinggi 15-20 cm, cubit pucuk muda di atas sepasang daun. Dua tunas samping akan tumbuh — ulangi tiap kembali tinggi. Satu batang tunggal berubah jadi rumpun lebar berpuluh cabang.

### Perawatan
- Siram pagi hari; kemangi tidak suka daun basah malam
- Sinar matahari cukup untuk aroma maksimal — kemangi teduh aromanya lemah
- Buang kuncup bunga segera: setelah berbunga daunnya pahit dan tanaman selesai

### Panen
25-30 hari pertama, lalu rutin: petik pucuk muda dan daun muda, jangan cabut tanamannya. Panen rutin = makin lebat.

### Peremajaan
Setelah 3-4 bulan biasanya melemah — semai ulang bibit baru di pot lain agar pasokan tidak terputus.',
    'tips',
    ARRAY['kemangi', 'rempah', 'lalapan', 'pot']::TEXT[],
    'vegetatif',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kemangi'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 8. KUNYIT ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Kunyit: Rimpang Kuning untuk Jamu dan Bumbu',
    'Panduan kunyit: bibit rimpang bertunas, 7-8 bulan panen, dan cara mengolah rimpang segar tanpa cepat busuk.',
    '## Menanam Kunyit
Kunyit rempah serbaguna: jamu, bumbu, dan pewarna alami dapur.

### Bibit
- Pakai rimpang induk segar yang bertunas (beli di pasar pilih yang sudah muncul tunas kecil)
- Bisa juga dari tunas muda anakan

### Tanam
- Tanam 5-7 cm, tunas ke atas, jarak 30 cm atau 1-2 rimpang per polybag besar
- Media gembur dan kaya bahan organik — rimpang mengembang lebih gemuk di tanah gembur
- Siram sedang; kunyit butuh air lebih dari jahe tapi tetap tidak tahan genangan

### Perawatan
- Pupuk organik tiap 2 bulan
- Daun kunyit lebar menjulang, cukup tahan gulma setelah menutup tanah
- Waspada rhizome rot di musim hujan: drainase wajib baik

### Panen
7-8 bulan: daun mulai mengering dan rebah. Gali seluruh rumpun, pisahkan rimpang ibu dan anakan.

### Pengolahan
- Cuci, kupas tipis kulitnya
- Segar untuk jamu kunyit asam: parut atau blender, peras
- Awet: kukus sebentar lalu keringkan dijemur — jadi simplisan untuk stok berbulan-bulan
- Selembar tips: sarung tangan saat mengupas, kunyit mewarnai tangan berhari-hari',
    'penanaman',
    ARRAY['kunyit', 'rempah', 'jamu', 'rimpang']::TEXT[],
    'panen',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'kunyit'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 9. LAVENDER ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Lavender di Iklim Tropis: Tantangan dan Solusi',
    'Lavender penyuka sejuk-kering: pilih varietas yang cocok, media berdrainase sempurna, dan kebiasaan menyiram yang benar.',
    '## Menanam Lavender
Lavender bunga mediterania: penyuka sejuk dan kering. Bisa tumbuh di tropis dengan penyesuaian tepat.

### Pilih Varietas dan Lokasi
- Dataran tinggi sejuk (700 mdpl+) paling ideal
- Di dataran rendah: pilih varietas toleran panas, taruh di tempat paling sejuk dan cerah, hindari hujan kena langsung (naungan plastik bila perlu)

### Kunci Utama: Drainase Sempurna
Lavender paling sering mati karena akarnya busuk, bukan karena kurang air:
- Media: tanah + sekam bakar/pasir + sedikit kompos (2:1:1) — gembur, cepat kering
- Pot jauh lebih aman daripada tanah langsung di musim hujan

### Penyiraman
Aturan emas: **siram hanya saat media benar-benar kering**. Daun lavender abu-hijau tipis memang dirancang tahan kering. Siram ke media, hindari daun dan pangkal batang.

### Perawatan
- Pangkas ringan setelah berbunga untuk bentuk rapi — jangan memotong kayu tua
- Jangan beri pupuk nitrogen berlebih; bunga justru berkurang

### Panen Bunga
Potong tangkai bunga saat setengah kuncup terbuka pagi hari, keringkan terbalik di tempat gelap berventilasi untuk potpourri dan teh.',
    'perawatan',
    ARRAY['lavender', 'bunga', 'dataran tinggi', 'drainase']::TEXT[],
    'vegetatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'lavender'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 10. LENGKUAS ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Lengkuas: Bumbu Dasar yang Panen Berbulan-bulan',
    'Lengkuas perawatan paling santai: tanam rimpang, siram kalau ingat, dan gali sebagian saat butuh untuk masakan.',
    '## Menanam Lengkuas
Lengkuas bumbu wajib rendang dan sambal — dan termasuk rempah paling santai perawatannya.

### Bibit
- Rimpang lengkuas segar yang bertunas (ujung rimpang biasanya ada tunas kecil)
- Anakan dari rumpun induk juga bisa

### Tanam
- Tanam 5-10 cm, jarak 50-60 cm — lengkuas rumpunnya besar dan menjalar
- Polybag sangat besar atau tanah langsung
- Media biasa saja; lengkuas tumbuh hampir di mana saja selama tidak tergenang

### Perawatan
- Siram saat kering panjang; selain itu hampir tanpa perawatan
- Pupuk organik awal cukup; tinggi tanaman bisa mencapai 2 meter
- Daunnya besar, potong yang kering secara rutin

### Panen
12 bulan pertama, lalu kapan saja dibutuhkan: gali sisi rumpun dan potong sebagian rimpang — sisanya tumbuh lagi. Cara ini disebut panen selektif: satu rumpun bisa dipanen bertahun-tahun tanpa ditanam ulang.

Untuk bumbu, pilih rimpang muda kekenyangan; rimpang tua lebih aromatik untuk bahan dasar masakan.',
    'penanaman',
    ARRAY['lengkuas', 'rempah', 'rimpang', 'bumbu dasar']::TEXT[],
    'panen',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'lengkuas'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 11. LIDAH BUAYA ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Lidah Buaya: Sukulen yang Justru Mati Karena Sering Disiram',
    'Aturan menyiram lidah buaya (jarang!), media kering, dan cara panen gel daun tanpa merusak tanaman.',
    '## Merawat Lidah Buaya
Lidah buaya sukulen: penyebab mati nomor satu bukan kelalaian, tapi kelebihan perhatian (air).

### Media dan Pot
- Pot dengan lubang drainase besar; tanah kering + pasir (1:1) atau media kaktus
- Pot tanah/terakota lebih baik dari plastik: menyerap kelembaban berlebih

### Aturan Menyiram
**Siram hanya saat media kering total** — di iklim tropis biasanya 5-10 hari sekali, musim hujan bisa 2 minggu. Kalau ragu, jangan disiram dulu. Daun mengkerut tipis = tanda sudah layak disiram. Daun gemuk menguning dan lembek di pangkal = kebanyakan air, segera hentikan.

### Cahaya
- Sinar matahari cerah; lidah buaya teduh terus jadi pucat dan lemah
- Bisa pindah-pindah: matahari pagi paling ideal

### Perawatan
- Hampir tanpa pupuk; pupuk organik encer 2-3 bulan sekali cukup
- Pisahkan anakan yang muncul di sekitar induk untuk bibit baru

### Panen Gel
Potong daun terluar yang paling tebal dari pangkal, tiriskan getah kuningnya (aloe latex, bikin gatal) 10-15 menit, baru ambil gel beningnya untuk minuman dan perawatan kulit. Jangan potong lebih dari 1/3 daun sekaligus.',
    'perawatan',
    ARRAY['lidah buaya', 'aloevera', 'sukulen', 'bunga']::TEXT[],
    'vegetatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'lidah buaya'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 12. MAWAR MERAH ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Mawar Merah agar Rajin Berbunga',
    'Kunci mawar produktif: pemangkasan di mata tunas yang benar, pupuk tinggi fosfor, dan pencegahan penyakit bintik hitam.',
    '## Merawat Mawar Merah
Mawar rajin berbunga kalau pemangkasan dan pupuknya tepat.

### Pemangkasan yang Benar
- Potong batang 0,5-1 cm di atas mata tunas (benjolan kecil di ketiak daun) yang menghadap keluar
- Sudut potong miring 45 derajat, air tidak menggenang di lukanya
- Buang cabang kering, tipis, dan yang tumbuh ke dalam
- Mawar berbunga di tunas baru: makin rajin dipangkas, makin rajin berbunga

### Pemupukan
- Pupuk tinggi fosfor (P) untuk bunga: NPK formula bunga atau pupuk kandang + TSP
- Nitrogen berlebih = daun lebat tapi bunga sedikit
- Beri pupuk ringan tiap 2 minggu saat musim berbunga

### Penyakit Bintik Hitam
Musuh utama mawar di tropis: daun berbintik hitam lalu rontok.
- Siram ke media, jangan sampai daun basah sore/malam
- Buang daun yang terserang, jangan sampai jatuh ke media
- Semprot fungisida alami (ekstrak daun mimba) saat musim hujan

### Panen Bunga
Potong bunga saat kuncup setengah membuka pagi hari dengan gunting bersih — vasenya lebih awet dan tanaman cepat kuncup lagi.',
    'perawatan',
    ARRAY['mawar', 'bunga', 'pemangkasan', 'bintik hitam']::TEXT[],
    'generatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'mawar merah'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 13. MELATI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Melati: Bunga Wangi untuk Pagar dan Nganten',
    'Melati Air ganda: perawatan ringan, pangkas agar rumpun rapat, dan merangsang bunga malam harum di musim kemarau.',
    '## Menanam Melati
Melati bunga wangi khas Indonesia — pagar hidup sekaligus bunga potong.

### Tanam
- Bibit stek cabang setengah kayu atau anakan
- Tanah langsung untuk pagar (jarak 30-40 cm) atau pot besar
- Sinar matahari penuh: melati teduh tumbuh daun tapi sedikit bunga

### Perawatan Ringan
- Siram saat kering; melati cukup tahan kemarau
- Pupuk organik tiap 2 bulan; tinggi fosfor saat musim bunga

### Pangkas agar Rapat dan Rajin Berbunga
1. Pangkas rumpun muda tinggi 20-30 cm untuk mendorong cabang bawah
2. Pagar: pangkas merata tiap selesai gelombang bunga
3. Bunga melati muncul di tunas baru — tanpa pangkasan rumpun jadi kayu tua jarang bunga

### Merangsang Bunga
Musim kemarau dengan sedikit stres air justru memicu bunga melimpah. Kurangi siram sedikit di awal kemarau, lalu rawat normal — kuncup bermunculan saat musim transisi.

### Panen
Petik kuncup yang belum mekar penuh di pagi hari (untuk bunga hias/minyak) atau bunga terbuka sore hari (wangi paling kuat). Melati harum paling pekat malam hari karena pengaruh suhu.',
    'tips',
    ARRAY['melati', 'bunga', 'wangi', 'pagar hidup']::TEXT[],
    'generatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'melati'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 14. MENTIMUN ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Mentimun: Panen Segar dalam 50 Hari',
    'Mentimun cepat dan haus: ajir, penyiraman ganda, panen muda untuk rujak, dan cegah buah pahit dengan kelembaban konsisten.',
    '## Menanam Mentimun
Mentimun sayuran cepat panen yang sangat haus — kuncinya di air.

### Tanam dan Ajir
- Semai benih langsung, kedalaman 1-2 cm
- Pasang ajir sejak awal atau rambatkan di pagar — mentimun cepat merambat
- Panen buah yang menggantung tetap bersih dibanding di tanah

### Penyiraman (Faktor Penentu)
- Siram 2 kali sehari pagi-sore, lebih saat kemarau
- Mentimun 95% air: kelembaban yang tidak konsisten membuat buah **pahit dan bengkok**
- Mulsa jerami menjaga kelembaban sekaligus menjaga buah tetap bersih

### Pupuk
- Organik awal, susulan NPK ringan saat mulai berbunga
- Jangan nitrogen berlebih setelah berbuah: daun lebat, buah sedikit

### Panen
50 hari: petik saat buah hijau segar dan masih muda (15-20 cm) — mentimun muda paling renyah untuk rujak dan lalapan. Buah yang dibiarkan besar-kuning menghentikan produksi bunga baru. Petik rutin 2-3 hari sekali dengan gunting agar ranting tidak rusak.',
    'penanaman',
    ARRAY['mentimun', 'sayuran', 'lalapan', 'cepat panen']::TEXT[],
    'vegetatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'mentimun'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 15. PEPAYA ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Pepaya: Trik 3 Bibit per Lubang untuk Pasti Berbuah',
    'Rahasia petani pepaya: tanam 3 bibit per lubang (jantan-betina), pilih yang betina, dan panen rimbun dalam 6 bulan.',
    '## Menanam Pepaya
Pepaya pohon buah tercepat panen dan punya trik unik soal jenis kelamin bunga.

### Trik 3 Bibit per Lubang
Pepaya punya tanaman jantan (hanya bunga, tidak berbuah), betina, dan sempurna. Saat semai belum ketahuan jenisnya:
1. Tanam 3 bibit per lubang
2. Saat mulai berbunga (2-3 bulan), lihat bunganya
3. Ambil yang betina/sempurna (bunga dekat batang, ada bakal buah), cabut sisanya

### Tanam
- Lubang 40x40 cm, campur pupuk kandang
- Jarak 2-2,5 meter; pepaya tidak suka dipindah — semai langsung atau pindah sangat hati-hati
- Tanah gembur berdrainase baik: pepaya paling sering mati karena genangan

### Perawatan
- Siram teratur tapi tidak menggenang
- Pupuk organik tiap bulan agar buah besar dan manis
- Lindungi buah dari lalat buah dengan bungkus kertas

### Panen
6 bulan: buah hijau kekuningan dengan garis-garis kuning memanjang. Petik dengan memutar. Pepaya menghijau-hijauan (kuning setelah dipetik) cocok untuk dikirim; yang hampir kuning penuh untuk konsumsi langsung.',
    'penanaman',
    ARRAY['pepaya', 'buah', 'cepat panen', 'jantan betina']::TEXT[],
    'penanaman',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'pepaya'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 16. PISANG CAVENDISH ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Merawat Pisang Cavendish: Kelola Anakan agar Tandan Besar',
    'Pilih 1-2 anakan terbaik per rumpun, jaga telinga dengan kantong, dan tanda tandan siap potong.',
    '## Merawat Pisang Cavendish
Pisang berkembang dengan anakan — kuncinya mengelola rumpun, bukan membiarkan semua tumbuh.

### Kelola Anakan
Setiap rumpun induk mengeluarkan banyak anakan. Semua dibiarkan = rumpun sesak, tandan kecil semua:
1. Pilih 1-2 anakan paling kuat (sapihi) per rumpun sebagai penerus
2. Pangkas anakan lain dari pangkal dengan cangkul bersih
3. Induk yang sudah berbuah akan mati setelah panen — anakan penerus melanjutkan siklus

### Perawatan
- Siram deras saat kemarau; pisang haus berat (daun lebar = penguapan besar)
- Pupuk kandang atau kompos tiap 2-3 bulan di sekitar rumpun
- Pasang penyangga saat tandan muncul agar batang tidak patah

### Kantong Tandan
Bungkus tandan muda dengan kantong plastik berlubang: melindungi dari burung, serangga, dan lecet — buah jadi mulus seragam (standar pisang Cavendish komersial).

### Panen
8-10 bulan: tandan penuh, buah sudutnya membulat. Potong seluruh tandan dengan parang — buah matang lanjut di gantung ruang sejuk. Pohon induk dibersihkan, anakan terpilih lanjut siklus berikutnya.',
    'perawatan',
    ARRAY['pisang', 'cavendish', 'buah', 'anakan']::TEXT[],
    'generatif',
    5,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'pisang cavendish'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 17. SAWI HIJAU ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Sawi Hijau: Cepat Panen dan Ramah Hidroponik',
    'Sawi 35 hari untuk pemula: semai tray, pindah tanam, dan kuncinya panen sebelum berbunga agar daun tidak pahit.',
    '## Menanam Sawi Hijau
Sawi hijau sayuran cepat 30-40 hari, ramah hidroponik dan tahan di dataran mana pun.

### Semai di Tray
1. Tabur benih di tray semai, tutup tipis
2. Berkecambah 2-3 hari
3. Pindah tanam saat 7-10 hari (2 daun sejati) — jangan telat, sawi cepat memanjang di tray

### Tanam
- Jarak 15-20 cm; hidroponik sistem rakit apung sangat cocok
- Tanah/media lembab konsisten

### Perawatan
- Siram pagi-sore; sawi haus seperti bayam
- Pupuk nitrogen ringan untuk daun lebar hijau
- Ulat dan kutu daun hama utama: periksa lipatan daun, semprot bawang putih rutin

### Kunci Rasa: Panen Sebelum Berbunga
Sawi yang mulai menjulang batang bunga (bolting) daunnya pahit dan keras. Pemicunya: cuaca panas, kekurangan air, atau umur lewat. Panen sebelum muncul tanda itu.

### Panen
35-40 hari: petik seluruh tanaman dengan memotong pangkal, atau petik daun luar bertahap untuk panen berulang. Sering semai bertahap (tiap 2 minggu) agar panen tidak datang serentak.',
    'penanaman',
    ARRAY['sawi', 'sayuran', 'hidroponik', 'cepat panen']::TEXT[],
    'penanaman',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'sawi hijau'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 18. SELADA AIR ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Selada Air: Sayuran yang Tumbuh di Air',
    'Cara unik selada air: wadah berair, ganti air tiap 3 hari, dan panen 2-3 minggu — tanah hampir tidak perlu.',
    '## Menanam Selada Air
Selada air sayuran paling unik: tumbuh di air mengalir, bukan tanah.

### Cara Sederhana di Rumah
**Metode wadah air:**
1. Ambil potongan selada air segar berakar (belanjaan)
2. Taruh di wadah berisi air bersih, akarnya terendam
3. Ganti air tiap 2-3 hari agar tidak bau dan bebas bakteri
4. Letakkan di tempat terang, tidak perlu matahari langsung panas
5. Daun baru muncul dalam beberapa hari — panen terus

**Metode tanah + genangan ringan:** tanam di wadah tanah, jaga air selalu berdiri 1-2 cm di permukaan — meniru aliran sungai asalnya.

### Perawatan
- Air adalah segalanya: air keruh = akar busuk = tanaman mati
- Wadah bersih, air bersih, tempat terang
- Tidak butuh pupuk banyak; pupuk cair sangat encer sebulan sekali cukup

### Panen
20 hari: petik pucuk dan daun muda dengan gunting — tanaman tumbuh lagi dari pangkal. Selada air kaya zat besi dan cocok untuk salad, sup, dan pelengkap menu sehat harian.',
    'penanaman',
    ARRAY['selada air', 'sayuran', 'hidroponik', 'tanam air']::TEXT[],
    'penanaman',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'selada air'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 19. SEMANGKA ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Semangka: Seleksi Buah dan Tanda Kematangan',
    'Semangka butuh lahan luas dan panas: rambatkan tepat, pilih satu buah terbaik per tanaman, dan baca tanda ketukan padat.',
    '## Menanam Semangka
Semangka tanaman musim panas yang butuh ruang — tapi hasilnya memuaskan.

### Tanam dan Rambatan
- Semai benih di polybag kecil, pindah tanam saat 2-3 daun sejati
- Lahan luas: satu tanaman merambat 3-5 meter. Jarak tanam 2-3 meter antar lubang
- Media bersinar penuh matahari; semangka tidak produktif di teduh

### Perawatan Kunci
- Siram deras saat tumbuh dan berbunga; **kurangi saat buah membesar** agar manis terkonsentrasi
- Pupuk tinggi kalium saat berbuah untuk rasa
- Letakkan jerami/papan di bawah buah agar tidak busuk menyentuh tanah

### Seleksi Buah (Kunci Manis)
Tanaman bisa menyimpan 4-5 buah muda sekaligus, tapi pilih **1-2 buah terbaik** (bentuk paling bagus, posisi kuat di batang utama) dan pangkas sisanya — semua nutrisi fokus ke buah terpilih.

### Tanda Siap Panen (85 hari)
1. Ketukan: bunyi padat tok (bukan plok kosong)
2. Sulur dekat buah mengering cokelat
3. Bagian bawah buah yang menyentuh tanah berubah kuning
Panen pagi hari dengan pisau bersih, sisakan tangkai 5 cm.',
    'perawatan',
    ARRAY['semangka', 'buah', 'ketukan', 'manis']::TEXT[],
    'generatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'semangka'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 20. SERAI ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Serai: Bumbu dan Teh dari Batang Segar',
    'Serai sekali tanam panen bertahun-tahun: bibit batang belanjaan, panen batang muda, dan teh daun serai harum.',
    '## Menanam Serai
Serai rempah paling praktis: sekali tanam, rumpunnya panen bertahun-tahun.

### Bibit dari Batang Belanjaan
Rahasia paling terkenal: batang serai belanjaan yang segar bisa jadi bibit:
1. Pilih batang dengan pangkal masih utuh dan segar
2. Letakkan di gelas air (pangkal terendam 2-3 cm) di tempat terang
3. Akar dan tunas tumbuh dalam 1-2 minggu
4. Pindah ke pot/tanah saat akar 5-10 cm

### Tanam
- Matahari penuh; serai tumbuh paling harum di tempat panas
- Jarak 50 cm atau satu rumpun per pot besar
- Tidak pilih-pilih media, asal tidak tergenang

### Perawatan
- Siram saat kering; pupuk organik 2 bulan sekali
- Rumpun membesar dengan anakan sendiri — tanpa perawatan khusus
- Buang daun kering agar rapi

### Panen
4-6 bulan pertama, lalu terus-menerus: potong batang muda dekat pangkal dengan pisau tajam (batang yang dipilih yang tebal dan padat). Ambil seperlunya — rumpun terus mengeluarkan anakan baru. Daunnya juga berguna: rebus untuk teh serai penenang alami.',
    'tips',
    ARRAY['serai', 'rempah', 'teh', 'batang']::TEXT[],
    'vegetatif',
    4,
    'pemula'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'serai'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 21. STRAWBERRY ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Strawberry di Dataran Tinggi: Pot, Mulsa, dan Sulur',
    'Strawberry premium untuk dataran sejuk: pot, mulsa jerami agar buah bersih, kelola sulur, dan panen merah penuh.',
    '## Menanam Strawberry
Strawberry berasal dari iklim sejuk — di Indonesia paling berhasil di dataran tinggi (800 mdpl+).

### Tanam di Pot
- Pot 20-25 cm, satu tanaman per pot (lebih mudah diatur daripada bedengan)
- Media gembur: tanah + kompos + sekam (1:1:1)
- Tempat cerah pagi, teduh siang menyengat

### Mulsa Wajib
Buah menggantung rendah dan menyentuh media → mudah busuk dan kena hama. Solusi: selimuti permukaan dengan jerami/mulsa plastik hitam sehingga buah tergeletak bersih di atasnya. Ini praktik wajib petani strawberry dataran tinggi.

### Perawatan
- Siram pagi saja ke media; daun basah sore mengundang jamur abu (botrytis)
- Pupuk tinggi kalium saat berbunga-berbuah untuk rasa manis
- Periksa buah rutin; buang buah busuk segera agar tidak menular

### Kelola Sulur
Strawberry mengirim sulur (stolon) menjalar yang membentuk tanaman baru:
- Pangkas sulur agar energi fokus ke buah, ATAU
- Manfaatkan: tempelkan ujung sulur ke pot kecil sampai berakar = bibit gratis

### Panen
60-90 hari: petik saat merah penuh dengan tangkai 1-2 cm, pagi hari. Panen 2-3 hari sekali selama musim berbuah.',
    'perawatan',
    ARRAY['strawberry', 'buah', 'dataran tinggi', 'mulsa']::TEXT[],
    'generatif',
    6,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'strawberry'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- ============ 22. WORTEL ============
INSERT INTO knowledge_articles (title, summary, content, category, tags, related_phase, read_time_minutes, difficulty, is_featured, status, plant_id)
SELECT
  v.title, v.summary, v.content, v.category, v.tags, v.related_phase,
  v.read_time, v.difficulty, false, 'published', p.id
FROM (VALUES
  (
    'Menanam Wortel: Kunci Bedengan Tinggi dan Tanah Gembur',
    'Wortel bengkok dan bercabang karena tanah padat: buat bedengan gembur, jarangkan benih, dan panen 70-90 hari.',
    '## Menanam Wortel
Wortel sayuran akar — bentuk akarnya ditentukan oleh tanahnya.

### Kunci Utama: Tanah Gembur Dalam
Akar wortel menembus 20-30 cm ke bawah. Tanah padat/berbatu = wortel bengkok, bercabang, dan pendek:
1. Buat bedengan tinggi dengan tanah diolah dalam dan gembur
2. Campur kompos matang; buang batu dan bongkahan
3. Jangan pakai pupuk kandang BELUM matang — menyebabkan akar bercabang

### Semai dan Penjarangan
- Tabur benih di alur dangkal, tutup sangat tipis
- Berkecambah lambat (10-14 hari): jaga permukaan selalu lembab
- **Penjarangan wajib**: jarangkan jadi 5-8 cm per tanaman. Tanaman berdesakan saling menekan akar dan bercabang

### Perawatan
- Siram teratur dan konsisten; siklus kering-basah membuat akar pecah
- Gulma dikendalikan hati-hati dengan tangan — mencangkul dekat akar merusak wortel

### Panen
70-90 hari: bahu akar muncul di permukaan dan berwarna jenuh. Tarik sambil diputar saat tanah lembab, atau gali sedikit dengan cangkul dari sisi. Wortel segera dipisahkan dari daunnya agar tidak menyusut.',
    'penanaman',
    ARRAY['wortel', 'sayuran', 'bedengan', 'dataran tinggi']::TEXT[],
    'penanaman',
    5,
    'menengah'
  )
) AS v(title, summary, content, category, tags, related_phase, read_time, difficulty)
JOIN master_plants p
  ON lower(trim(p.name)) = 'wortel'
 AND p.is_active = true
WHERE NOT EXISTS (
  SELECT 1 FROM knowledge_articles k WHERE k.title = v.title
);

-- =====================
-- Catat ke tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '034',
    'seed_articles_existing_plants',
    'sql-editor',
    'Seed artikel pengetahuan spesifik untuk 22 tanaman existing yang belum ter-cover (pola 027/033): 1 artikel per tanaman, status published, plant_id ke copy kanonik aktif. Idempotent.'
  )
ON CONFLICT (version) DO NOTHING;
