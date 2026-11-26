-- ============================================================
-- LangkahTani - Migration 017: Seed Plant Tasks
-- ============================================================
-- Mengisi plant_tasks dengan tugas template per tanaman.
-- Setiap tanaman mendapat 15 tugas dasar (3 tugas x 5 tahapan:
-- persiapan, penanaman, pertumbuhan, perawatan, panen),
-- ditambah beberapa tugas spesifik untuk tanaman populer.
--
-- GUARD: hanya mengisi jika plant_tasks MASIH KOSONG. Jika sudah ada
-- isi, seluruh seed dilewati (template baru dikelola via Admin CMS).
--
-- CATATAN AUDIT 025: duplikasi 3x lipat yang terjadi sebelumnya berakar
-- di master_plants (seed 003 dijalankan berulang tanpa guard → 84 baris
-- untuk 28 tanaman → 017 mengisi 15 task per copy). Sumber kini sudah
-- diperbaiki: 003 idempotent + guard unique nama aktif (migrasi 025).
-- ============================================================

DO $$
BEGIN
  IF (SELECT COUNT(*) FROM plant_tasks) = 0 THEN

    -- =====================
    -- TUGAS DASAR (semua tanaman)
    -- =====================

    -- Tahap 1: Persiapan
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'persiapan', 'Siapkan media tanam untuk ' || name,
      'Campur tanah, kompos, dan sekam dengan perbandingan 2:1:1. Pastikan media gembur dan bebas hama.',
      30, 1
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'persiapan', 'Siapkan benih atau bibit ' || name,
      'Pilih benih berkualitas atau bibit sehat. Siapkan sebelum hari tanam.',
      20, 2
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'persiapan', 'Siapkan alat dan lokasi tanam',
      'Siapkan sekop kecil, gembor, sarung tangan, dan lokasi dengan sinar matahari yang cukup.',
      15, 3
    FROM master_plants;

    -- Tahap 2: Penanaman
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'penanaman', 'Tanam benih atau bibit ' || name,
      'Buat lubang tanam sesuai ukuran, tanam benih/bibit, tutup tipis dengan tanah, lalu siram perlahan.',
      30, 1
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'penanaman', 'Siram awal setelah tanam',
      'Siram secukupnya agar media tanam lembab, jangan sampai tergenang air.',
      10, 2
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'penanaman', 'Catat tanggal tanam',
      'Catat tanggal tanam untuk memantau umur dan jadwal perawatan ' || name || '.',
      5, 3
    FROM master_plants;

    -- Tahap 3: Pertumbuhan
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'pertumbuhan', 'Amati pertumbuhan ' || name,
      'Periksa pertumbuhan setiap 2-3 hari. Catat tinggi tanaman dan jumlah daun.',
      10, 1
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'pertumbuhan', 'Siram secara teratur',
      'Siram 1-2 kali sehari (pagi dan sore) sesuai kelembaban media tanam.',
      10, 2
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'pertumbuhan', 'Pemupukan pertama',
      'Beri pupuk organik atau NPK dosis ringan pada usia 2-3 minggu setelah tanam.',
      20, 3
    FROM master_plants;

    -- Tahap 4: Perawatan
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Penyiangan gulma',
      'Cabut gulma di sekitar tanaman agar tidak berebut unsur hara.',
      15, 1
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Periksa hama dan penyakit',
      'Periksa bagian bawah daun dan batang. Tangani segera jika ada tanda hama atau penyakit.',
      15, 2
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Pemupukan susulan',
      'Beri pupuk susulan setiap 2-3 minggu sesuai kebutuhan ' || name || '.',
      20, 3
    FROM master_plants;

    -- Tahap 5: Panen
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'panen', 'Cek kesiapan panen ' || name,
      'Periksa tanda kematangan sesuai usia panen. Idealnya panen dilakukan di pagi hari.',
      10, 1
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'panen', 'Panen ' || name,
      'Petik atau potong hasil panen dengan hati-hati menggunakan alat yang bersih.',
      30, 2
    FROM master_plants;

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'panen', 'Sortir dan simpan hasil panen',
      'Pisahkan hasil yang berkualitas dan yang cacat. Simpan di tempat sejuk dan kering.',
      15, 3
    FROM master_plants;

    -- =====================
    -- TUGAS SPESIFIK (tanaman populer)
    -- =====================

    -- Bayam Hijau
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'persiapan', 'Rendam benih bayam sebelum tanam',
      'Rendam benih dalam air hangat selama 30 menit untuk mempercepat perkecambahan.',
      10, 4
    FROM master_plants WHERE name = 'Bayam Hijau';

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'panen', 'Panen daun bayam bertahap',
      'Petik daun bagian luar saat tanaman berumur 3-4 minggu, biarkan tunas baru terus tumbuh.',
      20, 4
    FROM master_plants WHERE name = 'Bayam Hijau';

    -- Kangkung
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'panen', 'Panen kangkung',
      'Cabut atau potong batang saat umur 25-30 hari, sisakan 2-3 cm dari pangkal agar tumbuh lagi.',
      20, 4
    FROM master_plants WHERE name = 'Kangkung';

    -- Cabai Rawit
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Pasang ajir dan ikat batang cabai',
      'Pasang ajir saat tanaman mulai tinggi dan ikat batang agar tidak roboh saat berbuah.',
      15, 4
    FROM master_plants WHERE name = 'Cabai Rawit';

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Cegah kutu daun dan ulat',
      'Semprot pestisida organik (larutan bawang putih) jika ditemukan kutu daun atau ulat.',
      15, 5
    FROM master_plants WHERE name = 'Cabai Rawit';

    -- Tomat
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'pertumbuhan', 'Pasang ajir untuk tanaman tomat',
      'Pasang ajir dan ikat batang utama agar tanaman tomat tumbuh tegak.',
      15, 4
    FROM master_plants WHERE name = 'Tomat';

    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Pangkas tunas air',
      'Buang tunas air yang tumbuh di ketiak daun agar nutrisi fokus ke buah.',
      10, 4
    FROM master_plants WHERE name = 'Tomat';

    -- Pisang Cavendish
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Pelihara anakan pisang',
      'Pilih 1-2 anakan terbaik, buang sisanya agar pertumbuhan fokus ke batang utama.',
      20, 4
    FROM master_plants WHERE name = 'Pisang Cavendish';

    -- Strawberry
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'perawatan', 'Pangkas sulur (stolon) strawberry',
      'Potong sulur yang tumbuh menjalar agar energi tanaman fokus ke buah.',
      10, 4
    FROM master_plants WHERE name = 'Strawberry';

    -- Jahe
    INSERT INTO plant_tasks (plant_id, phase, title, description, duration_minutes, sort_order)
    SELECT id, 'persiapan', 'Siapkan rimpang jahe untuk bibit',
      'Pilih rimpang segar yang bertunas, potong 3-5 cm per ruas sebelum ditanam.',
      15, 4
    FROM master_plants WHERE name = 'Jahe';

  END IF;
END $$;