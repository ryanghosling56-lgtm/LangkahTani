# Setup & Menjalankan Proyek

> Terakhir diperbarui: 10 Desember 2026

> **Aturan kerja & workflow Git:** lihat `AGENTS.md` di root repository. Dokumen itu
> adalah instruksi utama untuk branch model, PR + required CI checks, deployment
> frontend/backend, dan aturan database. Dokumen ini hanya membahas setup lokal.

## Prasyarat

| Komponen | Versi yang diasumsikan |
|---|---|
| Node.js | 20+ (Nuxt 3.21) |
| npm | 10+ |
| Python | 3.11+ |
| Supabase | Project aktif (Postgres + Storage + Auth) |
| Git | 2.30+ |

Repo memakai npm workspaces (`package.json` root berisi `frontend` dan `backend`).

## 1. Clone dan dependency

```bash
git clone https://github.com/ryanghosling56-lgtm/LangkahTani.git Langkahtani-dev
cd Langkahtani-dev
npm install                      # frontend + workspace root
python -m venv backend/venv
source backend/venv/bin/activate # Windows: backend/venv/Scripts/activate
pip install -r backend/requirements.txt
```

## 2. Environment

Salin template, **jangan** commit `.env` asli:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Isi minimal:

**`backend/.env`**

| Variabel | Catatan |
|---|---|
| `SUPABASE_URL` | URL project Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | Hanya backend; jangan pernah ke frontend |
| `AI_CREDENTIAL_SECRET` | Opsional; dasar enkripsi key AI di DB |
| `GEMINI_API_KEY` | Kredensial utama Chat AI |
| `GROQ_API_KEY` | Opsional, fallback teks |
| `RESEND_API_KEY`, `RESEND_FROM_EMAIL` | OTP & email transaksional |
| `CORS_ORIGINS` | Origin frontend, mis. `http://localhost:3000` |
| `RATE_LIMIT_ENABLED` | Aktifkan di production |

**`frontend/.env`** — `NUXT_PUBLIC_SUPABASE_URL`, `NUXT_PUBLIC_SUPABASE_KEY`
(anon key), `NUXT_PUBLIC_BACKEND_URL` (mis. `http://localhost:8000`).

Semua variabel backend yang tersedia beserta komentarnya ada di
`backend/.env.example`. `.env` sudah di-ignore di root, `backend/.gitignore`,
dan `frontend/.gitignore`.

## 3. Database

Terapkan migrasi `supabase/migrations/001`–`057` **berurutan** ke project
Supabase (SQL Editor atau Supabase CLI). Migrasi `026` membuat tabel pelacak
`schema_migrations`; jangan lewati nomor.

Untuk memeriksa migrasi mana yang belum diterapkan, jalankan:

```bash
python backend/scripts/check_migrations.py
```

Script ini membandingkan file di `supabase/migrations/` dengan catatan di
`schema_migrations` dan melaporkan migrasi PENDING. **Adanya file migrasi di Git
tidak berarti migrasi sudah diterapkan ke database.**

Pastikan bucket Storage `avatars` dan `plant-scans` ada sesuai migrasi
`012`, `013`, `046`, `050`, `051`.

## 4. Menjalankan

```bash
# dari root repo
npm run dev:backend    # FastAPI :8000 (auto-reload via launcher)
npm run dev:frontend   # Nuxt :3000
```

Backend memakai `scripts/uvicorn_dev.py` (bukan `uvicorn` langsung) untuk
menghindari bug reload Windows pada uvicorn 0.30.0. Lihat `decision.md`.

## 5. Verifikasi

```bash
curl http://localhost:8000/api/v1/health
# dokumentasi API interaktif
# http://localhost:8000/docs

cd frontend && npx vue-tsc --noEmit     # type check
python -m pip_audit -r backend/requirements.txt
```

Uji manual keamanan/credential (butuh server hidup dan key valid) ada di
`backend/scripts/test_security_t25.py` dan
`backend/scripts/test_credential_registry_e2e.py`. Empat skrip AI test yang
dulu memuat key hardcoded sengaja **tidak dilacak** Git (lihat `.gitignore`).

## Troubleshooting

| Gejala | Penyebab umum |
|---|---|
| `Failed to fetch` saat buka via IP LAN | Backend hanya listen `127.0.0.1`; jalankan dengan `--host 0.0.0.0` |
| Reload backend macet setelah edit pertama | Menjalankan `uvicorn` langsung di Windows; pakai `scripts/uvicorn_dev.py` |
| CORS error | `CORS_ORIGINS` tidak memuat origin frontend |
| 401 di endpoint privat | Token Supabase kedaluwarsa / `SUPABASE_URL` beda project |
| Chat AI gagal semua | Semua credential cooldown atau `GEMINI_API_KEY` tidak valid |
| Migrasi gagal | Diterapkan tidak berurutan atau RLS/policy sudah ada |
