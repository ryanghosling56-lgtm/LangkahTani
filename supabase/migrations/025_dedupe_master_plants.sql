-- ============================================================
-- LangkahTani - Migration 025: Dedupe master_plants & plant_tasks
-- ============================================================
-- MASALAH:
--   Seed tanaman (003/011/014) pernah dijalankan berulang sehingga
--   master_plants berisi 84 baris untuk 28 tanaman (3 copy per nama,
--   SEMUA is_active = true). plant_tasks (017) juga menempel per copy:
--   1000 baris template, 8 tanaman punya versi konten berbeda.
--
--   Dampak: picker Tambah Tanaman menampilkan 3x lipat, cek anti-dobel
--   user bisa lolos (beda id, sama nama), Buku Panduan bisa dobel.
--
-- CATATAN TEKNIS:
--   Ditulis sebagai statement-statement MANDIRI (CTE di-inline, tanpa
--   temp table) karena Supabase SQL Editor menjalankan tiap statement
--   dalam transaksi terpisah — temp table ON COMMIT DROP akan hilang
--   sebelum statement berikutnya jalan (error 42P01).
--
-- STRATEGI (non-destruktif, idempotent — aman dijalankan ulang):
--   1. Kanonik per nama = copy dengan plant_tasks aktif TERLENGKAP
--      (tie-break: paling tua, lalu id terkecil).
--   2. Repoint user_crops -> kanonik dengan pengaman unique index 022:
--      per (user, tanaman kanonik) hanya SATU pemenang yang direpoint.
--   3. Repoint knowledge_articles.plant_id -> kanonik.
--   4. Nonaktifkan plant_tasks pada copy non-kanonik (is_active=false).
--   5. Nonaktifkan copy non-kanonik (is_active=false, TIDAK dihapus).
--   6. Guard: unique partial index 1 nama aktif saja — seed yang
--      dijalankan ulang akan DITOLAK, bukan menduplikasi diam-diam.
--      (dibuat terakhir: jika step 5 belum bersih, ini gagal = tanda
--      jalankan ulang migrasi)
-- ============================================================

-- =====================
-- STEP 2: Repoint user_crops ke copy kanonik (aman terhadap index 022)
--   Per (user_id, tanaman kanonik) pilih SATU pemenang:
--   growing > planned > paused > lainnya, lalu yang tertua.
--   Pemenang batal jika tanaman kanonik sudah punya baris aktif milik
--   user yang sama. Baris yang tidak direpoint tetap valid (FK ke copy
--   non-aktif tetap sah) — terverifikasi data nyata: 0 kasus.
-- =====================
WITH ranked AS (
  SELECT
    p.id,
    lower(trim(p.name)) AS name_key,
    COALESCE(tc.active_tasks, 0) AS active_tasks,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(p.name))
      ORDER BY COALESCE(tc.active_tasks, 0) DESC,
               p.created_at ASC,
               p.id ASC
    ) AS rn
  FROM master_plants p
  LEFT JOIN (
    SELECT plant_id, count(*) AS active_tasks
    FROM plant_tasks
    WHERE is_active = true
    GROUP BY plant_id
  ) tc ON tc.plant_id = p.id
),
canon AS (
  SELECT id AS canon_id, name_key FROM ranked WHERE rn = 1
),
cand AS (
  SELECT
    uc.id AS crop_id,
    uc.user_id,
    uc.status,
    uc.planted_at,
    c.canon_id,
    ROW_NUMBER() OVER (
      PARTITION BY uc.user_id, c.canon_id
      ORDER BY
        CASE uc.status
          WHEN 'growing' THEN 0
          WHEN 'planned' THEN 1
          WHEN 'paused'  THEN 2
          ELSE 3
        END,
        uc.planted_at ASC NULLS LAST,
        uc.id ASC
    ) AS rn
  FROM user_crops uc
  JOIN master_plants p ON p.id = uc.plant_id
  JOIN canon c ON c.name_key = lower(trim(p.name))
  WHERE uc.plant_id <> c.canon_id
),
winner AS (
  SELECT c.crop_id, c.canon_id
  FROM cand c
  WHERE c.rn = 1
    AND NOT EXISTS (
      SELECT 1
      FROM user_crops t
      WHERE t.user_id = c.user_id
        AND t.plant_id = c.canon_id
        AND t.status IN ('planned', 'growing', 'paused')
    )
)
UPDATE user_crops uc
SET plant_id = w.canon_id
FROM winner w
WHERE uc.id = w.crop_id;

-- =====================
-- STEP 3: Repoint knowledge_articles.plant_id -> kanonik
-- =====================
WITH ranked AS (
  SELECT
    p.id,
    lower(trim(p.name)) AS name_key,
    COALESCE(tc.active_tasks, 0) AS active_tasks,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(p.name))
      ORDER BY COALESCE(tc.active_tasks, 0) DESC,
               p.created_at ASC,
               p.id ASC
    ) AS rn
  FROM master_plants p
  LEFT JOIN (
    SELECT plant_id, count(*) AS active_tasks
    FROM plant_tasks
    WHERE is_active = true
    GROUP BY plant_id
  ) tc ON tc.plant_id = p.id
),
canon AS (
  SELECT id AS canon_id, name_key FROM ranked WHERE rn = 1
)
UPDATE knowledge_articles ka
SET plant_id = c.canon_id
FROM master_plants p
JOIN canon c ON c.name_key = lower(trim(p.name))
WHERE ka.plant_id = p.id
  AND ka.plant_id <> c.canon_id;

-- =====================
-- STEP 4: Nonaktifkan plant_tasks pada copy non-kanonik
--   (template pada copy kanonik tetap aktif)
-- =====================
WITH ranked AS (
  SELECT
    p.id,
    lower(trim(p.name)) AS name_key,
    COALESCE(tc.active_tasks, 0) AS active_tasks,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(p.name))
      ORDER BY COALESCE(tc.active_tasks, 0) DESC,
               p.created_at ASC,
               p.id ASC
    ) AS rn
  FROM master_plants p
  LEFT JOIN (
    SELECT plant_id, count(*) AS active_tasks
    FROM plant_tasks
    WHERE is_active = true
    GROUP BY plant_id
  ) tc ON tc.plant_id = p.id
),
canon AS (
  SELECT id AS canon_id, name_key FROM ranked WHERE rn = 1
)
UPDATE plant_tasks pt
SET is_active = false, updated_at = now()
FROM master_plants p
JOIN canon c ON c.name_key = lower(trim(p.name))
WHERE pt.plant_id = p.id
  AND p.id <> c.canon_id
  AND pt.is_active = true;

-- =====================
-- STEP 5: Nonaktifkan copy tanaman non-kanonik
-- =====================
WITH ranked AS (
  SELECT
    p.id,
    lower(trim(p.name)) AS name_key,
    COALESCE(tc.active_tasks, 0) AS active_tasks,
    ROW_NUMBER() OVER (
      PARTITION BY lower(trim(p.name))
      ORDER BY COALESCE(tc.active_tasks, 0) DESC,
               p.created_at ASC,
               p.id ASC
    ) AS rn
  FROM master_plants p
  LEFT JOIN (
    SELECT plant_id, count(*) AS active_tasks
    FROM plant_tasks
    WHERE is_active = true
    GROUP BY plant_id
  ) tc ON tc.plant_id = p.id
),
canon AS (
  SELECT id AS canon_id, name_key FROM ranked WHERE rn = 1
)
UPDATE master_plants p
SET is_active = false
FROM canon c
WHERE lower(trim(p.name)) = c.name_key
  AND p.id <> c.canon_id
  AND p.is_active = true;

-- =====================
-- STEP 6: Guard masa depan — satu nama aktif saja
--   Jalan SETELAH step 5; kalau masih ada duplikat aktif, statement ini
--   gagal = jalankan ulang seluruh migrasi (idempotent).
-- =====================
CREATE UNIQUE INDEX IF NOT EXISTS uniq_master_plants_active_name
  ON master_plants (lower(trim(name)))
  WHERE is_active = true;

COMMENT ON INDEX uniq_master_plants_active_name IS
  'Satu tanaman aktif per nama (dedupe seed 025). Seed duplikat akan ditolak, bukan disimpan diam-diam.';

-- =====================
-- VERIFIKASI SETELAH JALAN (jalankan terpisah / blok ini terakhir)
-- =====================
-- Jumlah tanaman aktif (harus = 28):
--   SELECT count(*) FROM master_plants WHERE is_active;
-- Semua tanaman aktif punya template (tidak boleh ada rows = 0):
--   SELECT p.name, count(pt.id) AS tasks
--   FROM master_plants p
--   LEFT JOIN plant_tasks pt ON pt.plant_id = p.id AND pt.is_active
--   WHERE p.is_active
--   GROUP BY p.name
--   HAVING count(pt.id) = 0;
-- Total template aktif (dari 847 -> sekitar 336):
--   SELECT count(*) FROM plant_tasks WHERE is_active;
