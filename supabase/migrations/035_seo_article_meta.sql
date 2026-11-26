-- ============================================================
-- LangkahTani - Migration 035: Perbaikan SEO Meta Artikel
-- ============================================================
-- Audit SEO (18/09/2026): tags 68/68 sudah tepat; temuan hanya 2:
--   1. 9 summary (meta description) artikel seed 008 terlalu pendek
--      (< 70 karakter) - lemah/terpotong di hasil pencarian.
--      Diperpanjang menjadi 70-160 karakter, gaya sama.
--   2. Semua artikel belum punya image_url -> og:image ditangani
--      di frontend (fallback logo LangkahTani), BUKAN di sini
--      (prinsip: jangan mengarang URL gambar yang tidak ada).
--
-- IDEMPOTENT: tiap UPDATE punya guard length(summary) < 70, jadi
-- setelah dijalankan sekali, dijalankan ulang = 0 baris berubah.
-- Tidak ada INSERT/DELETE; hanya memperpanjang summary yang pendek.
-- ============================================================

-- 1. Cara Memangkas Tanaman dengan Benar
UPDATE knowledge_articles
SET summary = 'Teknik pruning yang benar untuk menjaga kesehatan tanaman, membentuk kanopi rapi, dan meningkatkan hasil panen.',
    updated_at = now()
WHERE title = 'Cara Memangkas Tanaman dengan Benar'
  AND length(summary) < 70;

-- 2. Memahami Kebutuhan Cahaya Tanaman
UPDATE knowledge_articles
SET summary = 'Panduan kebutuhan sinar matahari untuk berbagai jenis tanaman: dari full sun sampai shade, beserta tanda kekurangan cahaya.',
    updated_at = now()
WHERE title = 'Memahami Kebutuhan Cahaya Tanaman'
  AND length(summary) < 70;

-- 3. Mengenali dan Mengatasi Ulat pada Tanaman
UPDATE knowledge_articles
SET summary = 'Jenis-jenis ulat hama tanaman dan cara pengendaliannya secara organik: dari pemetikan manual sampai pestisida nabati.',
    updated_at = now()
WHERE title = 'Mengenali dan Mengatasi Ulat pada Tanaman'
  AND length(summary) < 70;

-- 4. Panduan Pemupukan Dasar untuk Tanaman
UPDATE knowledge_articles
SET summary = 'Memahami jenis pupuk, dosis yang aman, dan waktu pemupukan yang tepat agar tanaman sehat dan panen maksimal.',
    updated_at = now()
WHERE title = 'Panduan Pemupukan Dasar untuk Tanaman'
  AND length(summary) < 70;

-- 5. Tips Berkebun di Pot untuk Pemula
UPDATE knowledge_articles
SET summary = 'Panduan lengkap berkebun di pot bagi pemula dengan lahan terbatas: memilih pot, media, dan perawatan rutinnya.',
    updated_at = now()
WHERE title = 'Tips Berkebun di Pot untuk Pemula'
  AND length(summary) < 70;

-- 6. FAQ: Pertanyaan Umum tentang Berkebun
UPDATE knowledge_articles
SET summary = 'Jawaban atas pertanyaan yang paling sering ditanyakan petani pemula: penyiraman, pupuk, hama, dan media tanam.',
    updated_at = now()
WHERE title = 'FAQ: Pertanyaan Umum tentang Berkebun'
  AND length(summary) < 70;

-- 7. Memahami Fase Vegetatif Tanaman
UPDATE knowledge_articles
SET summary = 'Panduan lengkap fase vegetatif: pertumbuhan daun, batang, dan akar beserta perawatan yang dibutuhkan di tahap ini.',
    updated_at = now()
WHERE title = 'Memahami Fase Vegetatif Tanaman'
  AND length(summary) < 70;

-- 8. Memahami Fase Generatif Tanaman
UPDATE knowledge_articles
SET summary = 'Panduan fase generatif tanaman: proses pembungaan dan pembuahan serta perawatan agar bunga tidak rontok.',
    updated_at = now()
WHERE title = 'Memahami Fase Generatif Tanaman'
  AND length(summary) < 70;

-- 9. Mengatasi Stres pada Tanaman
UPDATE knowledge_articles
SET summary = 'Mengenali dan mengatasi stres tanaman akibat air, suhu, dan cahaya sebelum berdampak ke pertumbuhan dan panen.',
    updated_at = now()
WHERE title = 'Mengatasi Stres pada Tanaman'
  AND length(summary) < 70;

-- =====================
-- Catat ke tracker (idempotent)
-- =====================
INSERT INTO schema_migrations (version, name, executed_by, notes) VALUES
  (
    '035',
    'seo_article_meta',
    'sql-editor',
    'Perpanjang 9 summary artikel seed 008 yang pendek (<70 kar) menjadi 70-160 karakter untuk meta description SEO. Guard length: idempotent, summary yang sudah baik tidak tersentuh.'
  )
ON CONFLICT (version) DO NOTHING;
