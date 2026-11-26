-- ============================================================
-- LangkahTani - Migration 018: Per-Task Data (Alat, Tips, Artikel)
-- ============================================================
-- Memperbaiki sumber data "Alat yang Dibutuhkan" dan "Tips" agar
-- tersimpan PER TUGAS, bukan per fase (yang menyebabkan semua tugas
-- dalam satu fase menampilkan alat/tips yang sama).
--
-- 1. plant_tasks (template admin):
--    - task_type      : 'manual' (tindakan) atau 'learn_article' (pelajari artikel)
--    - knowledge_id   : artikel pengetahuan terkait (jika learn_article)
--    - tools          : daftar alat khusus tugas ini
--    - tips           : daftar tips khusus tugas ini
--
-- 2. daily_tasks (tugas user):
--    - task_type, knowledge_id, tools, tips — salinan per-tugas saat
--      tugas dibuat dari roadmap, sehingga data melekat pada ID tugas.
-- ============================================================

-- =====================
-- 1. plant_tasks
-- =====================
ALTER TABLE plant_tasks
  ADD COLUMN IF NOT EXISTS task_type TEXT NOT NULL DEFAULT 'manual',
  ADD COLUMN IF NOT EXISTS knowledge_id UUID REFERENCES knowledge_articles(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS tools TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS tips TEXT[] NOT NULL DEFAULT '{}';

CREATE INDEX IF NOT EXISTS idx_plant_tasks_knowledge ON plant_tasks(knowledge_id);
CREATE INDEX IF NOT EXISTS idx_plant_tasks_type ON plant_tasks(task_type);

-- =====================
-- 2. daily_tasks
-- =====================
ALTER TABLE daily_tasks
  ADD COLUMN IF NOT EXISTS task_type TEXT NOT NULL DEFAULT 'manual',
  ADD COLUMN IF NOT EXISTS knowledge_id UUID REFERENCES knowledge_articles(id) ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS tools TEXT[] NOT NULL DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS tips TEXT[] NOT NULL DEFAULT '{}';

CREATE INDEX IF NOT EXISTS idx_daily_tasks_knowledge ON daily_tasks(knowledge_id);
CREATE INDEX IF NOT EXISTS idx_daily_tasks_type ON daily_tasks(task_type);

-- =====================
-- 3. Backfill alat & tips khusus untuk tugas hasil seed 017
--    (hanya mengisi tugas yang belum punya data — tidak menimpa)
-- =====================

-- Tahap Persiapan
UPDATE plant_tasks SET
  tools = ARRAY['Wadah/pot atau polybag', 'Tanah subur', 'Kompos', 'Sekam bakar'],
  tips = ARRAY['Campur tanah, kompos, dan sekam dengan perbandingan 2:1:1 agar media gembur dan kaya nutrisi.']
WHERE phase = 'persiapan' AND title LIKE 'Siapkan media tanam untuk %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Benih atau bibit berkualitas'],
  tips = ARRAY['Pilih benih yang bebas hama dan berdaun hijau segar, siapkan sebelum hari tanam.']
WHERE phase = 'persiapan' AND title LIKE 'Siapkan benih atau bibit %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Sekop kecil', 'Gembor atau sprayer', 'Sarung tangan'],
  tips = ARRAY['Bersihkan semua alat sebelum dipakai dan pilih lokasi dengan sinar matahari yang cukup.']
WHERE phase = 'persiapan' AND title = 'Siapkan alat dan lokasi tanam' AND tools = '{}' AND tips = '{}';

-- Tahap Penanaman
UPDATE plant_tasks SET
  tools = ARRAY['Bibit atau benih', 'Sekop kecil'],
  tips = ARRAY['Buat lubang sesuai ukuran dan pastikan kedalaman tanam tidak terlalu dalam.']
WHERE phase = 'penanaman' AND title LIKE 'Tanam benih atau bibit %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gembor atau selang air'],
  tips = ARRAY['Siram perlahan sampai media lembab, jangan sampai tergenang air.']
WHERE phase = 'penanaman' AND title = 'Siram awal setelah tanam' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Buku catatan', 'Pulpen'],
  tips = ARRAY['Catat tanggal tanam agar mudah memantau umur dan jadwal perawatan selanjutnya.']
WHERE phase = 'penanaman' AND title LIKE 'Catat tanggal tanam%' AND tools = '{}' AND tips = '{}';

-- Tahap Pertumbuhan
UPDATE plant_tasks SET
  tools = ARRAY['Penggaris', 'Buku catatan'],
  tips = ARRAY['Periksa pertumbuhan setiap 2-3 hari dan catat tinggi tanaman serta jumlah daun.']
WHERE phase = 'pertumbuhan' AND title LIKE 'Amati pertumbuhan %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gembor atau selang air'],
  tips = ARRAY['Siram 1-2 kali sehari di pagi atau sore hari sesuai kelembaban media tanam.']
WHERE phase = 'pertumbuhan' AND title = 'Siram secara teratur' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Pupuk organik atau NPK', 'Sendok takar'],
  tips = ARRAY['Beri pupuk dosis ringan pada usia 2-3 minggu setelah tanam, hindari terkena batang langsung.']
WHERE phase = 'pertumbuhan' AND title = 'Pemupukan pertama' AND tools = '{}' AND tips = '{}';

-- Tahap Perawatan
UPDATE plant_tasks SET
  tools = ARRAY['Sarung tangan', 'Cangkul kecil'],
  tips = ARRAY['Cabut gulma beserta akarnya agar tidak tumbuh kembali dan tidak berebut unsur hara.']
WHERE phase = 'perawatan' AND title = 'Penyiangan gulma' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Kaca pembesar (opsional)'],
  tips = ARRAY['Periksa bagian bawah daun dan batang, tangani segera jika ada tanda hama atau penyakit.']
WHERE phase = 'perawatan' AND title = 'Periksa hama dan penyakit' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Pupuk susulan', 'Sendok takar'],
  tips = ARRAY['Beri pupuk susulan setiap 2-3 minggu sesuai kebutuhan tanaman.']
WHERE phase = 'perawatan' AND title = 'Pemupukan susulan' AND tools = '{}' AND tips = '{}';

-- Tahap Panen
UPDATE plant_tasks SET
  tools = ARRAY['Buku catatan'],
  tips = ARRAY['Periksa tanda kematangan sesuai usia panen, idealnya panen dilakukan di pagi hari.']
WHERE phase = 'panen' AND title LIKE 'Cek kesiapan panen %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gunting panen', 'Keranjang'],
  tips = ARRAY['Petik atau potong hasil panen dengan hati-hati menggunakan alat yang bersih dan tajam.']
WHERE phase = 'panen' AND title LIKE 'Panen %' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Wadah penampung', 'Timbangan'],
  tips = ARRAY['Pisahkan hasil yang cacat dan simpan di tempat sejuk serta kering.']
WHERE phase = 'panen' AND title LIKE 'Sortir dan simpan hasil panen%' AND tools = '{}' AND tips = '{}';

-- Tugas spesifik tanaman populer
UPDATE plant_tasks SET
  tools = ARRAY['Air hangat', 'Wadah'],
  tips = ARRAY['Rendam benih dalam air hangat selama 30 menit untuk mempercepat perkecambahan.']
WHERE title = 'Rendam benih bayam sebelum tanam' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gunting', 'Keranjang'],
  tips = ARRAY['Petik daun bagian luar saat tanaman berumur 3-4 minggu agar tunas baru terus tumbuh.']
WHERE title = 'Panen daun bayam bertahap' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gunting atau tangan', 'Keranjang'],
  tips = ARRAY['Cabut atau potong batang saat umur 25-30 hari, sisakan 2-3 cm dari pangkal agar tumbuh lagi.']
WHERE title = 'Panen kangkung' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Ajir atau bambu', 'Tali rafia'],
  tips = ARRAY['Ikat batang ke ajir dengan longgar agar tidak melukai batang saat berbuah.']
WHERE title = 'Pasang ajir dan ikat batang cabai' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Sprayer', 'Larutan bawang putih'],
  tips = ARRAY['Semprot pestisida organik di pagi atau sore hari jika ditemukan kutu daun atau ulat.']
WHERE title = 'Cegah kutu daun dan ulat' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Ajir atau bambu', 'Tali rafia'],
  tips = ARRAY['Pasang ajir dan ikat batang utama agar tanaman tomat tumbuh tegak.']
WHERE title = 'Pasang ajir untuk tanaman tomat' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gunting tanaman'],
  tips = ARRAY['Buang tunas air di ketiak daun agar nutrisi fokus ke buah.']
WHERE title = 'Pangkas tunas air' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Cangkul kecil'],
  tips = ARRAY['Pilih 1-2 anakan terbaik dan buang sisanya agar pertumbuhan fokus ke batang utama.']
WHERE title = 'Pelihara anakan pisang' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Gunting tanaman'],
  tips = ARRAY['Potong sulur yang tumbuh menjalar agar energi tanaman fokus ke buah.']
WHERE title = 'Pangkas sulur (stolon) strawberry' AND tools = '{}' AND tips = '{}';

UPDATE plant_tasks SET
  tools = ARRAY['Pisau bersih', 'Wadah'],
  tips = ARRAY['Pilih rimpang segar yang bertunas, potong 3-5 cm per ruas sebelum ditanam.']
WHERE title = 'Siapkan rimpang jahe untuk bibit' AND tools = '{}' AND tips = '{}';