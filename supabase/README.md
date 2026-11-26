# LangkahTani - Database Setup

## Struktur Folder

```
supabase/
  migrations/
    001_create_tables.sql      -- Buat tabel master_plants & user_crops
    002_rls_policies.sql       -- Setup Row Level Security
    003_seed_plants.sql        -- Data 25 tanaman Indonesia
  README.md                    -- Dokumentasi ini
```

## Cara Setup

### Opsi 1: Via Supabase Dashboard (Recommended)

1. Buka **Supabase Dashboard** → Project `vsrjrrakzjfzftxwarfq`
2. Klik **SQL Editor** di sidebar
3. Jalankan setiap file secara berurutan:
   - Paste `001_create_tables.sql` → klik **Run**
   - Paste `002_rls_policies.sql` → klik **Run**
   - Paste `003_seed_plants.sql` → klik **Run**

### Opsi 2: Via Supabase CLI

```bash
# Install Supabase CLI
npm install -g supabase

# Login
supabase login

# Link ke project
supabase link --project-ref vsrjrrakzjfzftxwarfq

# Push migrations
supabase db push
```

## Verifikasi

### Cek Tabel

Buka **Supabase Dashboard → Table Editor** dan pastikan:

- `master_plants` ada dengan 25+ rows
- `user_crops` ada (kosong untuk sekarang)

### Cek RLS

Di **Table Editor → master_plants**:
- Klik tab **Policies** → harus ada 4 policies
- Tabel bisa dibaca tanpa login (public read)

Di **Table Editor → user_crops**:
- Klik tab **Policies** → harus ada 5 policies
- User hanya bisa akses data sendiri

### Cek Seed Data

Di **SQL Editor**, jalankan:

```sql
SELECT category, COUNT(*) as jumlah 
FROM master_plants 
GROUP BY category 
ORDER BY jumlah DESC;
```

Hasil yang diharapkan:

| category | jumlah |
|----------|--------|
| sayuran  | 10     |
| buah     | 5      |
| rempah   | 7      |
| bunga    | 5      |
| jamur    | 2      |

## Struktur Tabel

### master_plants

| Kolom | Tipe | Keterangan |
|-------|------|------------|
| id | UUID | Primary key |
| name | TEXT | Nama tanaman |
| scientific_name | TEXT | Nama latin (opsional) |
| category | TEXT | sayuran/buah/rempah/bunga/jamur |
| media_tanam | TEXT[] | Array: pot_polybag, tanah_direct, hidroponik |
| estimated_budget_min | NUMERIC | Budget minimum (ribu Rupiah) |
| estimated_budget_max | NUMERIC | Budget maksimum (ribu Rupiah) |
| luas_lahan_min | NUMERIC | Luas minimum (m2) |
| luas_lahan_max | NUMERIC | Luas maksimum (m2) |
| difficulty | TEXT | mudah/sedang/sulit |
| growth_duration_days | INTEGER | Estimasi hari hingga panen |
| description | TEXT | Deskripsi tanaman |
| care_tips | TEXT | Tips perawatan |
| image_url | TEXT | URL gambar (opsional) |
| created_at | TIMESTAMPTZ | Waktu pembuatan |
| updated_at | TIMESTAMPTZ | Waktu update |

### user_crops

| Kolom | Tipe | Keterangan |
|-------|------|------------|
| id | UUID | Primary key |
| user_id | UUID | FK ke auth.users |
| plant_id | UUID | FK ke master_plants |
| media_tanam | TEXT | Pilihan media tanam |
| luas_lahan | NUMERIC | Luas lahan (m2) |
| budget | NUMERIC | Budget (ribu Rupiah) |
| latitude | NUMERIC | Koordinat latitude |
| longitude | NUMERIC | Koordinat longitude |
| location_name | TEXT | Nama lokasi (reverse geocode) |
| status | TEXT | planned/growing/harvested/failed |
| planted_at | TIMESTAMPTZ | Waktu tanam |
| created_at | TIMESTAMPTZ | Waktu pembuatan |
| updated_at | TIMESTAMPTZ | Waktu update |

## Catatan Penting

1. **Budget dalam RIBU** - Misal: 50 = Rp 50.000
2. **Luas dalam m2** - Misal: 2 = 2 meter persegi
3. **media_tanam** di master_plants pakai array, di user_crops pakai string
4. **user_crops** otomatis dihapus jika user dihapus (ON DELETE CASCADE)
5. **master_plants** tidak bisa dihapus jika ada user_crops yang referensi (ON DELETE RESTRICT)
