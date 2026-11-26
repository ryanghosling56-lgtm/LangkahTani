# Panduan Extending

> Terakhir diperbarui: 26 November 2026

Pola yang dipakai repo ini. Ikuti urutannya agar tidak ada lapisan yang tertinggal.

## 1. Menambah endpoint backend

1. **Schema** — tambahkan model Pydantic di `backend/app/schemas/<domain>.py`.
2. **Service** — taruh logika & akses Supabase di `backend/app/services/<domain>.py`
   (jangan di router).
3. **Router** — buat/ubah file di `backend/app/routers/<domain>.py`:
   - ambil `user_id` dari token (pola `_require_user_id` + `bearer_scheme`),
   - tambahkan dependency rate limit yang sesuai (`check_*_limit`),
   - jangan pernah membaca `user_id` dari body.
4. **Registrasi** — daftarkan router di `backend/app/main.py`
   (`app.include_router(...)`); letakkan sebelum handler catch-all.
5. **Verifikasi** — `python -m compileall app` dan uji endpoint via `/docs`.

Aturan tambahan:
- Respons privat harus memfilter berdasarkan `user_id` token, bukan hanya mengandalkan UI.
- Operasi tulis berat (scan, roadmap, harvest) memakai rate limit per aksi.
- Jangan menambah header keamanan global tanpa memeriksa dampak ke SSE/CORS/OAuth.

## 2. Menambah tabel / kolom

1. Buat migrasi baru bernomor urut berikutnya, mis. `supabase/migrations/056_<nama>.sql`.
   Jangan mengubah migrasi lama yang sudah diterapkan.
2. `CREATE TABLE` + `ENABLE ROW LEVEL SECURITY` + policy SELECT/INSERT/UPDATE/DELETE.
3. Index untuk kolom filter yang sering dipakai (lihat `030_composite_indexes.sql`).
4. Jika menyentuh Storage, tambahkan policy per path dan uji dengan dua akun berbeda.
5. Terapkan berurutan; tabel `schema_migrations` (migrasi `026`) adalah pelacaknya.

## 3. Menambah halaman frontend

1. Buat file di `frontend/pages/...` (routing otomatis).
2. Pilih layout: `default`, `dashboard`, `admin`, `auth`, atau `onboarding`.
3. Lindungi route: `middleware/auth.ts` untuk pengguna login,
   `middleware/admin.ts` untuk admin.
4. Taruh pemanggilan API di composable baru `frontend/composables/use<Domain>.ts`
   (pola yang ada: `useAuth`, `useHarvest`, `useChatAI`). Jangan fetch langsung
   dari banyak komponen.
5. Gunakan komponen yang sudah ada di `frontend/components/ui/` sebelum membuat baru.
6. Verifikasi: `cd frontend && npx vue-tsc --noEmit`.

## 4. Menambah environment variable

1. Tambahkan field di `backend/app/config.py` (class `Settings`, `env_file=".env"`).
2. Tambahkan **nama** variabel + komentar ke `backend/.env.example` (tanpa nilai rahasia).
3. Jika dipakai frontend, pakai prefix `NUXT_PUBLIC_` dan hanya untuk nilai non-rahasia.
4. Perbarui `docs/setup.md` bila variabel wajib.

Jangan pernah menaruh key asli di `.env.example`, kode, tes, atau dokumentasi.

## 5. Menambah provider/model AI

1. Tambahkan kredensial provider lewat Admin → Chat AI (bukan hardcode).
2. Daftarkan provider di `backend/app/services/ai/providers.py` dan
   capability model di `model_registry.py`/`model_catalog.py`.
3. Pastikan gateway menangani error/rate-limit provider tersebut untuk failover.
4. Uji dengan `backend/scripts/test_credential_registry_e2e.py` (server hidup).

## 6. Checklist sebelum commit

- [ ] Tidak ada `.env`, key, token, atau file dump yang ikut ter-stage.
- [ ] Migrasi baru bernomor urut dan punya RLS.
- [ ] `python -m compileall backend/app` (atau modul terkait) lulus.
- [ ] `npx vue-tsc --noEmit` lulus untuk perubahan frontend.
- [ ] Perubahan fitur dan perubahan keamanan dipisah commit.
- [ ] Dokumentasi di `docs/` diperbarui bila perilaku/kontrak berubah.
