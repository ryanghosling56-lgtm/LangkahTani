# LangkahTani

Platform pemandu bertani berbasis AI untuk petani pemula dan urban farmer.

> **Untuk agent/AI dan kontributor:** baca **`AGENTS.md`** di root repository sebelum
> melakukan perubahan apa pun. Dokumen itu berisi aturan permanen: branch model
> (`main` + `feat/*`/`fix/*`/`chore/*`), PR + required CI checks, deployment
> frontend (Cloudflare Pages) dan backend (Render Free), serta aturan migrasi
> dan RLS Supabase.

## Branch & Deployment (ringkas)

| Item | Nilai |
|---|---|
| Branch utama | `main` (dilindungi; PR + 5 required check wajib) |
| Branch kerja | `feat/<nama>`, `fix/<nama>`, `chore/<nama>` — dibuat dari `main` |
| Frontend produksi | `https://langkahtani.web.id` — Cloudflare Pages, production branch `main` |
| Backend produksi | `https://langkahtani-api.onrender.com` — Render Free, auto-deploy dari `main` |
| CI | `.github/workflows/security.yml` — validasi saja, **tanpa** job deploy |

Alur singkat: buat branch dari `main` → commit → jalankan verifikasi lokal → push →
buka PR ke `main` → tunggu 5 required check hijau → review diff → merge → verifikasi
deployment.

## Struktur Proyek

```
Langkahtani-dev/
├── frontend/          # Nuxt 3 + Vue 3 + TypeScript + Tailwind CSS
│   ├── app.vue
│   ├── nuxt.config.ts
│   ├── tailwind.config.ts
│   ├── assets/        # Global CSS, images
│   ├── components/    # Reusable UI components
│   │   └── ui/        # Button, Card, Input, Badge, IconButton
│   ├── composables/   # Vue composables
│   ├── layouts/       # Nuxt layouts
│   ├── pages/         # Route pages
│   ├── plugins/       # Nuxt plugins
│   ├── types/         # TypeScript definitions
│   └── public/        # Static assets
│
├── backend/           # Python FastAPI
│   ├── app/
│   │   ├── main.py    # FastAPI entry point
│   │   ├── routers/   # API route handlers
│   │   ├── models/    # Database models
│   │   ├── schemas/   # Pydantic schemas
│   │   └── services/  # Business logic
│   └── requirements.txt
│
└── package.json       # Root scripts
```

## Quick Start

### Frontend (Nuxt 3)

```bash
cd frontend
npm install
npm run dev
```

### Backend (FastAPI)

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
# Auto-reload saat edit app/*.py — via launcher uvicorn_dev.py yang mem-patch
# bug reload Windows uvicorn (#2943: CTRL_C_EVENT tak sampai ke child spawn,
# join() tanpa timeout -> macet setelah reload pertama). Perilaku & argumen
# sama persis dengan `uvicorn` biasa.
# --host 0.0.0.0 = API bisa diakses dari perangkat lain di jaringan yang sama
# (HP/laptop lewat IP mesin ini). Tanpa --host uvicorn hanya listen 127.0.0.1,
# sehingga halaman yang dibuka via IP LAN gagal fetch ("Failed to fetch").
# Hapus --host bila backend cukup diakses dari komputer ini saja.
python -X utf8 scripts/uvicorn_dev.py app.main:app --reload --host 0.0.0.0 --port 8000
```

### Run Both

```bash
npm run dev:frontend
npm run dev:backend
```

## Tech Stack

- **Frontend:** Nuxt 3, Vue 3, TypeScript, Tailwind CSS, Lucide Icons
- **Backend:** Python FastAPI, Pydantic v2
- **Database:** Supabase (PostgreSQL + PostGIS)
- **AI:** Gemini 1.5 Flash API
- **Weather:** Open-Meteo API

## Security & Baseline Status (Tindak Lanjut Tahap 25)

Perbaikan keamanan diterapkan dalam beberapa batch yang dipisahkan commit — tidak ada perubahan
fitur bisnis yang dicampur. Lihat laporan lengkap di repo (opsional, disiapkan sebagai artifact
terpisah) untuk detail verifikasi per check.

**Status baseline saat ini: stabil untuk pengujian lanjutan / mendekati production, dengan
beberapa tugas yang masih memerlukan keputusan/akses milik pemilik proyek** (lihat bagian
"Tindakan yang memerlukan pemilik proyek" pada laporan final).

### Yang sudah diverifikasi berjalan (hiper-aman untuk dijadikan dasar lanjutan):

- Backend: `pip-audit -r backend/requirements.txt` → **No known vulnerabilities found** (tanpa
  `--ignore-vuln`), setelah `fastapi 0.115.0 → 0.143.0` dan `starlette 0.38.6 → 1.7.0` (starlette
  dipin eksplisit di `backend/requirements.txt`).
- Frontend dependency audit tetap **14 advisories runtime** (rantai build/dev; mayoritas tanpa fix
  kompatibel; `npm audit fix --force` justru menurunkan Nuxt jadi breaking — jadi tidak dipakai).
- CI: workflow `security-checks` aktif di push/PR ke `main`/`master` dengan permission `contents: read`,
  dan **tanpa** pengecualian `--ignore-vuln` untuk pip-audit backend.
- Autentikasi & otorisasi: token Supabase diverifikasi (JWKS lokal + fallback GoTrue), `user_id` selalu
  dari token (bukan body), admin endpoint cek role, admin role & super_admin dipisahkan.
- RLS: hampir semua tabel relevan memiliki RLS aktif; ownership dipaksakan di storage (plant-scans) dan
  di route yang memegang data privat.
- Rate limiting dua lapis (master switch `RATE_LIMIT_ENABLED`; gunakan di production), middleware header
  keamanan (nosniff, Referrer-Policy), dan secret redaction di log.
- Chat AI / SSE / upload gambar: alur tetap berjalan setelah verifikasi keamanan & regresi.
- Credential registry E2E (`test_credential_registry_e2e.py`, 26 check): **stabil 26/26 pada 5x
  pengulangan berurutan** setelah perbaikan flaky [10-live] — test kini memeriksa status cooldown
  live credential (via `list_masked`) lalu menyempit assertion: sehat → "Gemini Utama" wajib terpilih;
  cooldown → wajib TIDAK muncul (bukti filter failover T6 bekerja). Sebelumnya test gagal saat
  credential sedang cooldown kuota (TTL 120s) akibat suite AI berat sebelumnya — padahal sistem
  berperilaku benar (false positive).

### Yang SAYA tidak lakukan dalam tindak lanjut ini:

- Tidak ada rotasi kredensial yang saya lakukan secara langsung — rotasi key (mis. key yang pernah
  terekspos) harus dilakukan oleh pemilik akun di dashboard penyedia masing-masing.
- Tidak ada perubahan deployment production, tidak ada push, dan tidak ada konfigurasi environment
  secret yang disuntikkan ke repo.
- Tidak ada pengecualian/pengabaian vulnerability yang saya tambahkan untuk “membuat CI hijau”.

### Security header yang diterapkan (verifikasi live):

- **Backend (semua respons API, termasuk jalur 413)**: `X-Request-ID`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`, dan `Permissions-Policy` yang mematikan semua fitur
  browser berisiko (`camera, microphone, geolocation, payment, usb, magnetometer, gyroscope, accelerometer = ()`).
- **Frontend (routeRules `/**`)**: `nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`,
  `Permissions-Policy: geolocation=(self), camera=(self)` — izin hanya untuk origin sendiri karena app
  memakai lokasi lahan & input foto; sisanya dimatikan — dan **`Content-Security-Policy-Report-Only`**
  (baseline inklusif yang mencerminkan kebutuhan nyata: inline script/style Nuxt, fonts Google,
  Supabase, Open-Meteo, tile OpenStreetMap; `report-uri` menunjuk ke
  `POST /api/v1/security/csp-report` di backend).
- **Endpoint laporan CSP** (`/api/v1/security/csp-report`): tanpa auth (browser mengirim tanpa
  kredensial), tanpa penyimpanan — hanya ringkasan ter-sanitasi (URL dipotong query/fragment,
  maks 200 char; body maks 64KB) ke log terstruktur + metrik `security.csp_reports`.
  Mendukung dua format: `application/csp-report` (report-uri klasik) dan `application/reports+json`
  (Reporting API).

### Keputusan yang dievaluasi dan SENGAJA tidak diterapkan buta:

- **CSP enforcement (blokir)**: alur login Supabase/OAuth, inline script & style Nuxt, serta SSE chat
  membuat CSP enforcement ketat rawan memutus fitur. Yang diterapkan sekarang adalah **Report-Only**
  (tidak memblokir apa pun — semua pelanggaran hanya dilaporkan untuk tuning). Langkah berikutnya
  setelah laporan stabil & noise minim: uji enforcement dengan hash/nonce untuk inline script Nuxt.
- **HSTS**: hanya bermakna di atas HTTPS produksi. Mengaktifkannya sekarang (dev lokal masih HTTP)
  akan mengunci origin ke HTTPS prematur — tunda sampai domain produksi aktif dengan TLS.
- **Bucket Storage `plant-scans`**: keputusan produk = **publik** (migrasi 046 sudah menegakkan
  kepemilikan path pada policy INSERT/DELETE). Opsi hardening berikutnya bila konten dianggap sensitif:
  bucket privat + signed URL untuk akses baca.

### Contoh perintah verifikasi cepat (berjalan di lingkungan ini):

```bash
cd backend
python -m pip_audit -r requirements.txt      # backend: should be clean
cd ..
npm audit --omit=dev                          # frontend: review advisories
cd frontend
npx vue-tsc --noEmit                          # type check frontend
cd ../backend
# Security suite — dijalankan sebagai skrip standalone (pytest tidak mengumpulkan test-nya):
python -X utf8 scripts/test_security_t25.py  # expect: 56/56 PASS (butuh server hidup)
```
