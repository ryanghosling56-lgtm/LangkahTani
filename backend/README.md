 # LangkahTani Backend

FastAPI backend untuk platform pemandu bertani berbasis AI.

## Tech Stack

- **FastAPI** - Async Python web framework
- **Pydantic v2** - Data validation
- **Open-Meteo** - Weather API (free)
- **Gemini 1.5 Flash** - AI roadmap generation
- **Supabase** - Database & auth

## Setup

### 1. Install Dependencies

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

pip install -r requirements.txt
```

### 2. Setup Environment Variables

```bash
cp .env.example .env
```

Edit `.env` and fill in:

```env
GEMINI_API_KEY=your_gemini_api_key
SUPABASE_URL=https://your_project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
```

### 3. Run Server

```bash
# Auto-reload saat edit app/*.py — via launcher uvicorn_dev.py yang mem-patch
# bug reload Windows uvicorn (#2943: CTRL_C_EVENT tak sampai ke child spawn,
# join() tanpa timeout -> macet setelah reload pertama). Perilaku & argumen
# sama persis dengan `uvicorn` biasa.
python -X utf8 scripts/uvicorn_dev.py app.main:app --host 0.0.0.0 --port 8000
```

Server will be running at:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API Endpoints

### Health Check

```
GET /
GET /health
```

### Weather

```
GET /api/v1/weather?latitude=-6.2088&longitude=106.8456
```

Response:
```json
{
  "success": true,
  "data": {
    "location": "-6.2088, 106.8456",
    "latitude": -6.2088,
    "longitude": 106.8456,
    "avg_temperature": 28.5,
    "total_precipitation": 45.2,
    "rainy_days": 4,
    "weather_condition": "berhujan",
    "daily": [...]
  }
}
```

### Roadmap Generation

```
POST /api/v1/roadmap/generate
```

Request body:
```json
{
  "user_id": "uuid-user",
  "crop_id": "uuid-crop",
  "plant_id": "uuid-plant",
  "plant_name": "Bayam Hijau",
  "media_tanam": "pot_polybag",
  "luas_lahan": 2,
  "budget": 50,  // 50 = Rp50.000 (perkiraan harga bibit sayuran)  "latitude": -6.2088,
  "longitude": 106.8456,
  "difficulty": "mudah",
  "growth_duration_days": 30
}
```

Response:
```json
{
  "success": true,
  "data": {
    "plant_name": "Bayam Hijau",
    "total_duration_days": 30,
    "phases": [
      {
        "phase": 1,
        "name": "Persiapan",
        "start_day": 1,
        "end_day": 3,
        "duration_days": 3,
        "tasks": ["Siapkan polybag", "Siapkan media tanam"],
        "tips": ["Gunakan tanah gembur"],
        "tools": ["Polybag", "Tanah", "Pupuk kandang"]
      }
    ],
    "summary": "Roadmap perawatan Bayam Hijau...",
    "weather_note": "Cuaca berhujan, kurangi penyiraman",
    "estimated_harvest": "25-30 hari setelah tanam"
  },
  "roadmap_id": "uuid-roadmap"
}
```

## Project Structure

```
backend/
  app/
    __init__.py
    main.py              # FastAPI app & routers
    config.py            # Environment variables
    schemas/
      __init__.py
      weather.py         # Weather request/response models
      roadmap.py         # Roadmap request/response models
    services/
      __init__.py
      weather.py         # Open-Meteo API client
      roadmap.py         # Gemini 1.5 Flash integration
      supabase.py        # Supabase database operations
    routers/
      __init__.py
      weather.py         # /api/v1/weather endpoints
      roadmap.py         # /api/v1/roadmap endpoints
    models/
      __init__.py
  requirements.txt
  .env.example
  README.md
```

## Database Tables

### crop_roadmaps

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to auth.users |
| crop_id | UUID | FK to user_crops |
| roadmap_data | JSONB | Roadmap data from Gemini |
| status | TEXT | active/completed/archived |
| created_at | TIMESTAMPTZ | Creation timestamp |
| updated_at | TIMESTAMPTZ | Last update timestamp |

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| DEBUG | Debug mode | No |
| CORS_ORIGINS | Allowed origins (daftar, dipisah koma). Origin loopback + jaringan privat (`localhost`, `127.0.0.1`, `10.x/172.16-31.x/192.168.x`, port bebas) selalu diizinkan otomatis agar akses dev lewat IP LAN tidak gagal CORS; origin publik wajib tercantum di sini | No |
| GEMINI_API_KEY | Google Gemini API key | Yes |
| GEMINI_MODEL | Gemini model name | No |
| SUPABASE_URL | Supabase project URL | Yes |
| SUPABASE_SERVICE_ROLE_KEY | Supabase service role key | Yes |

## Rate Limiting & Abuse Protection (Tahap 23)

Rate limiting memakai **sliding window in-memory** (`app/services/rate_limit.py`) +
konfigurasi terpusat di `app/config.py` (semua env-overridable, lihat `.env.example`
bagian *1b*). Tidak ada Redis — lihat **Keterbatasan** di bawah.

### Kelompok endpoint & kategori risiko

| Risiko | Endpoint | Batas (default) | Identitas bucket |
|--------|----------|-----------------|------------------|
| Critical | `/auth/forgot-password` | IP 3/5m + email 3/15m | IP + email target |
| Critical | `/auth/verify-otp`, `/auth/reset-password` | IP 8/5m + email 10/15m | IP + email target |
| Critical | `/admin/users` (+ resend/verify OTP) | IP 5/10m + email 3/jam (dll.) | IP + email target |
| High | `/ai/chat` (teks) | RPM dinamis Admin (env `AI_CHAT_RPM_LIMIT`, default 10/menit) + kuota harian (DB) | user_id dari token |
| High | `/ai/chat` (berisi foto) | batas terpisah `RATE_CHAT_IMAGE_PER_MINUTE` (6/menit) | user_id dari token |
| High | `/health/scan` (Gemini Vision) | IP 6/5m **+** user 6/5m | IP + user_id token |
| High | `/roadmap/generate` | IP 6/5m **+** user 6/5m | IP + user_id token |
| High | `/admin/**` (semua route) | IP 240/menit + akun admin 180/menit | IP + user_id token |
| High | `/admin/ai/providers/{id}/test` (panggil AI beneran) | 10/menit per admin | user_id token |
| Medium | `POST /harvests`, `POST /achievements/evaluate` | IP 30/5m **+** user 30/5m | IP + user_id token |
| Medium | `/auth/exists` | IP 10/5m | IP |
| Low | `GET /weather` | 20/menit | IP |
| Semua | `POST/PUT/PATCH/DELETE /api/v1/*` | umum 600/menit per IP + 900/menit per token | IP + hash Bearer token |

### Identitas (§3)

- Bucket **tidak** hanya IP: endpoint yang terautentikasi memakai `user_id` yang
diangkat **dari token yang sudah diverifikasi** (JWKS lokal/GoTrue) — field
`user_id` di body / header buatan klien tidak pernah dipakai (diuji skenario L).
- Endpoint anonim tetap terbatas per IP; lapis IP selalu diperiksa **lebih dulu**
  sehingga pesan 429 pada lingkungan satu-IP (dev/test) identik dengan perilaku lama.
- Middleware umum memakai **hash sha256 token** (token tidak pernah disimpan/di-log).
- Di belakang reverse proxy IP diambil dari `X-Forwarded-For`. Bila backend diekspos
  langsung ke internet, set `RATE_TRUST_PROXY_HEADERS=false` agar header itu tak bisa
  dipalsukan (lapis email/user tetap menahan abuse akun).

### HTTP 429 (§8)

Response memakai envelope yang sama dengan error handler lain:
`{"success": false, "error": "Error", "detail": "<pesan ramah> + detik tunggu"}`
dengan header **`Retry-After`** (diteruskan utuh sampai ke browser — middleware 429
berada DI DALAM CORS, jadi header CORS tetap utuh). Frontend Nuxt membaca
`Retry-After` lewat `useRetryCountdown` (countdown OTP/admin/scan) dan menampilkan
`detail` dari backend di Chat AI; **tanpa automatic retry**.

### Perlindungan khusus

- **Chat AI (§4)**: RPM per-user + kuota harian (query `ai_messages`) + batas terpisah
  untuk chat berisi foto. Cek rate dijalankan **setelah validasi body**, sehingga
  request yang gagal validasi (format gambar salah, >8MB) **tidak** menghabiskan
  kuota AI dan tidak memanggil provider.
- **Upload/analisis gambar (§5)**: upload file berjalan langsung ke Supabase Storage
  dari browser (dilindungi validasi T20 + bucket policy) — tidak ada endpoint upload
  di backend. “Upload-like” di backend = `/health/scan` (unduh maks 10MB dari storage
  project) dan `/ai/chat` (base64 maks 8MB), ditambah guard body global 16MB di
  middleware (`413`). Rate limit tidak menggantikan validasi T20.
- **AI provider (§6)**: retry terbatas (max 2 percobaan kandidat pertama, 1 untuk
  sisanya, dedup kandidat), timeout per attempt (`AI_PROVIDER_TIMEOUT`), budget total
  request (`AI_GATEWAY_MAX_SECONDS`), dan circuit breaker kuota (lihat
  `services/ai/gateway/gateway.py`, `services/ai/circuit_breaker.py`).
- **Admin (§7)**: autentikasi + cek role (`admin`/`super_admin`) + dua lapis rate limit
  yang menempel di `get_admin_user`, jadi berlaku untuk semua route admin.
- **Pagination/search (§10)**: `limit`/`offset` diclamp (chat 100/500, admin 100,
  harvest 200, `RATE_MAX_PAGE_LIMIT`) dan `search` dipotong `RATE_MAX_SEARCH_CHARS`.

### Logging (§12)

Setiap 429 dicatat satu baris: `[RateLimit] 429 scope=... method=... path=...
ip=<ter-anonimkan> subject=... retry_after=...`. Tidak pernah mencatat API key,
Bearer token, isi image, atau data privat user.

### Keterbatasan (§13)

Store **in-memory per proses** — benar untuk deployment single-instance saat ini dan
sengaja tanpa Redis. BUKAN distributed limiter: bila kelak berjalan multi-instance/pod,
pindahkan store ke Redis (cukup ganti kelas limiter; API-nya hanya `check`/`clear`).
Bucket dibersihkan otomatis tiap 300 detik (aman dari memory leak). Master switch:
`RATE_LIMIT_ENABLED=false` (jangan di produksi).

### Uji (§14)

- `scripts/test_rate_limit_t23.py` — skenario A–J & L (21 pemeriksaan), nol panggilan
  provider AI, nol email OTP.
- `scripts/test_double_submit_t23.py` — skenario K (frontend): 429 tampil ramah,
  tanpa auto-retry, double submit hanya 1 request.
- Regresi: `test_api_security_t21` (25/25), `test_forgot_password_e2e` (14/14),
  `test_circuit_breaker` (13/13), `test_ai_gateway` (58/58),
  `test_credential_registry_e2e` (26/26), `test_admin_ai_credentials` (38/38),
  `test_ai_credentials` (44/44), `test_chat_ai_e2e` (26/26),
  `test_chat_persistence_t17` (21/21), `test_chat_ui_checklist` (16/16),
  `test_rls_security_t18` (15/15), `test_image_upload_security_t20` (52/52),
  `test_harvest_e2e` (22/22), `test_knowledge_ui_t18` (8/8),
  `test_onboarding_gate` (36/36), `test_chat_scan_fab` (17/17).


## Logging & Monitoring (Tahap 24)

Semua logging terpusat di `app/services/observability.py` — modul **satu-satunya**
pintu logging terstruktur. Perubahan ini additive: 90 `print()` existing tetap
ada (tidak ada log yang dihapus), modul logging standar Python ditambahkan di
atasnya (sebelumnya project tidak memakai `logging` sama sekali).

### Struktur logging

- Logger induk `langkahtani` + anak per area: `app` (request), `auth`, `ai`,
  `stream`, `upload`, `ratelimit`. `propagate=False` di induk (tanpa duplikasi).
- Formatter: **JSON satu baris** (`LOG_FORMAT=json`) berisi `ts, level, event,
  logger, request_id, user_id` + field khusus; `text` untuk development.
- Semua baris melewati **RedactionFilter** yang menyensor JWT/Bearer/apikey/
  password/OTP/blob base64 panjang sebelum ditulis (jaring pengaman terakhir).
- Handler: stdout secara default (aman untuk disk); `LOG_FILE` beralih ke
  `RotatingFileHandler` (5 MB x 5 backup = ±30 MB maksimum) — lihat `.env.example` 1c.

### Request ID flow (§3)

`Nuxt -> FastAPI (RequestGuardMiddleware membuat uuid hex, mengirim
x-request-id) -> ContextVar observability -> AI Gateway / DB / stream -> Provider`.
Auth handler mengikat `user_id` ke context sehingga log request otomatis
memuat user tanpa mengubah tanda tangan fungsi lama. Request id hanya untuk
korrelasi log — tidak pernah membuka akses data user. Frontend menampilkan
kode referensi singkat `ref: xxxxxxxx` pada pesan error chat (T24 §17) supaya
user bisa melaporkannya dan dev bisa mencocokkannya dengan log server.

### Level & kategori error

- DEBUG: `request_start` (dev saja).
- INFO: `request_end` normal, `stream_start`, `ai_request` sukses.
- WARNING: `request_end` lambat / 401 / 403 / 413 / 429, `auth_failure`,
  `upload_rejected`, `ai_slow`, `stream_end` cancelled/error, 429 rate limit.
- ERROR: `unhandled_error` (5xx tak tertangani), `http_error` 5xx.
- Kategori: `VALIDATION_ERROR, AUTH_ERROR, AUTHORIZATION_ERROR, NOT_FOUND,
  UPLOAD_ERROR, RATE_LIMITED, DATABASE_ERROR, AI_PROVIDER_ERROR, AI_TIMEOUT,
  AI_RATE_LIMIT, DEPENDENCY_UNAVAILABLE, INTERNAL_ERROR` (fungsi
  `category_for_status/exception/ai_error`).

### Monitoring per area

- **API**: middleware `RequestLoggingMiddleware` (ASGI murni, aman untuk SSE)
  mencatat `request_end` (method/path/status/durasi/kategori/user_id) + counter
  `api.requests`, `api.status.{2,4,5}xx`, `api.rate_limited`, `api.slow_requests`.
- **AI Gateway (§6/§7)**: SATU event `ai_request` per request berisi provider
  aktif, model, tipe/mode, durasi, token input/output, status, kategori error,
  dan `fallback=true` + alasan bila provider akhir ≠ provider rencana; plus
  `stream_start`/`stream_end` (status completed | cancelled | error, durasi,
  first-token, provider, tripped) — tanpa log per token/chunk.
- **Database (§8)**: error tak tertangani diklasifikasi `DATABASE_ERROR`
  (deteksi kata kunci Postgrest/postgres/connection) tanpa SQL mentah, path
  file, atau stack trace di response (stack trace hanya di server log).
- **Storage/Upload (§9)**: `upload_rejected` (alasan: base64 rusak, terlalu
  kecil/besar, signature mismatch, foreign URL/path, body >16MB) + counter
  `storage.rejected`. Konten/base64 gambar tidak pernah dicatat.
- **Rate limit (§10)**: baris `[RateLimit] 429 ts=... scope=... path=...
  status=429 category=... ip=<ter-anonimkan> subject=... retry_after=...`;
  metrik menghitung SEMUA hit (`security.rate_limited[.scope]`) sedangkan baris
  log diredam per bucket (1/60 detik) agar tidak spam — redaman ikut ter-reset
  saat `limiter.clear()`.
- **Auth/Security (§11)**: `auth_failure` (token ditolak — alasan saja, tanpa
  isi token) + metrik `security.token_rejected`, `security.auth_failure`,
  `security.forbidden`. *Catatan: login/OAuth berjalan langsung ke Supabase
  dari browser, sehingga keberhasilan login tidak tercatat di backend.*

### Health check, slow request, metrik, retensi

- `GET /health` = liveness murni: `{status, version}` — tanpa secret, tanpa
  dependency check berat, tanpa memanggil AI provider (diuji di
  `test_logging_t24.py`).
- Slow request (§14) memakai threshold dari baseline pengukuran: biasa
  `LOG_SLOW_MS=2000`, endpoint AI `LOG_CRITICAL_SLOW_MS=10000`, stream chat
  `AI_SLOW_MS=30000` (latency AI memang tinggi) → WARNING + flag `slow=critical`.
- `GET /api/v1/admin/metrics` (admin only) mengembalikan snapshot metrik
  in-memory proses: request/error/slow, AI per provider/model + token +
  fallback, upload ditolak, rate limit, auth failure — **data nyata dari event
  logging**, bukan statistik palsu; reset saat proses restart (bukan distributed).
- Retensi (§15): default stdout (biarkan runtime yang merotasi); `LOG_FILE`
  memakai rotasi bawaan Python sehingga disk tidak pernah penuh.

### Konfigurasi development vs produksi (§21)

`DEBUG=true` (dev) menaikkan level default ke DEBUG dan memakai format teks
bila diinginkan; produksi memakai `LOG_LEVEL=INFO`, `LOG_FORMAT=json`, dan
secret filtering selalu aktif (filter berjalan di semua kondisi).

### Uji (§23)

`scripts/test_logging_t24.py` — **22/22 PASS** (skenario A–M + §16 health +
§19 metrics): request normal, validasi, 401/403, kegagalan DB tanpa kebocoran,
klasifikasi AI timeout/429, fallback tercatat, upload ditolak, 429 + anti-spam,
SSE selesai/dibatalkan, slow request, dan bukti bahwa token/password/api key
tidak pernah muncul di log mana pun.

Regresi (semua PASS): `test_rate_limit_t23` 21/21 · `test_api_security_t21`
25/25 · `test_forgot_password_e2e` 14/14 · `test_circuit_breaker` 13/13 ·
`test_ai_gateway` 58/58 · `test_chat_ai_e2e` 26/26 ·
`test_admin_ai_credentials` 38/38 · `test_credential_registry_e2e` 26/26 ·
`test_ai_credentials` 44/44 · `test_chat_persistence_t17` 21/21 ·
`test_harvest_e2e` 22/22 · `test_rls_security_t18` 15/15 ·
`test_image_upload_security_t20` 52/52 · `test_onboarding_gate` 36/36 ·
`test_knowledge_ui_t18` 8/8 · `test_chat_scan_fab` 17/17 ·
`test_double_submit_t23` 7/7 · `vue-tsc --noEmit` 0 error.

## Security & Code Quality Audit (Tahap 25)

Audit menyeluruh keamanan + kualitas kode (frontend Nuxt & backend FastAPI),
dependency scanning, SAST, SQL injection testing, dan regresi.

### Temuan utama & perbaikan yang DITERAPKAN

1. **XSS di renderer konten** (`frontend/utils/renderContent.ts`):
   `renderContent()` menyuntik teks mentah ke `v-html` (4 sink: chat AI,
   2 halaman pengetahuan, pratinjau editor admin). Kini semua teks di-escape
   (`& < > " '`) SEBELUM markdown diproses — payload `<img onerror>` /
   `<script>` dirender sebagai teks. Format markdown-lite tidak mengenali
   tag HTML, jadi tidak ada fitur yang berubah (dibuktikan uji node G1/G2).
2. **Endpoint role admin TIDAK PERNAH bekerja** (`admin.py update_user_role`):
   `asyncio.to_thread(async def ...)` menghasilkan koreutin yang tak pernah
   di-await — endpoint selalu 200 tapi role tidak pernah berubah (fitur
   promosi/demosi via CMS selama ini no-op). Diperbaiki menjadi fungsi sync;
   kini diuji fungsional (test T25 §J: PATCH → 200 DAN perubahan terlihat di DB,
   target tak ada → 404, id bukan UUID → 422, role tak diizinkan → 400).
3. **Input bukan-UUID -> HTTP 500** di harvest (GET/PUT/DELETE `{id}`, filter
   `?crop=`), roadmap `template/{plant_id}`, dan admin `conversations/{id}`.
   Semua kini divalidasi di router → 422 (respon tetap tanpa detail DB).
4. **Pencarian admin percakapan rusak (Cloudflare 1101)**: pola `ilike`
   `"%kata%"` dikirim mentah oleh postgrest-py 0.17.2 (URL tidak valid) sehingga
   pencarian kata BIASA selalu 500. Diganti pola PostgREST `"*kata*"`
   (+buang `%` dari input) — teruji 200 untuk kata biasa, SQLi, dan 500 karakter.
5. **API key hardcoded** di `cek_model_gemini.py` (root) — dihapus, kini dibaca
   dari env `GEMINI_API_KEY`/`backend/.env`. **Rekomendasi: rotasi key tersebut**
   (nilai = GEMINI_API_KEY_2; pernah tampil di log sesi audit).
6. **OTP lemah**: `random.randint` → `secrets.randbelow` (CSPRNG, bandit B311).
7. **Security header**: backend menambah `Referrer-Policy` (bersama nosniff
   yang sudah ada); frontend menambah `X-Content-Type-Options: nosniff`,
   `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy` via `routeRules` Nitro —
   terverifikasi di build produksi (`/` dan `/auth/callback` tetap 200).
   Sengaja TIDAK menambahkan CSP/HSTS (risiko mengganggu alur OAuth/SSE/SVG
   inline) — lihat daftar pra-produksi di bawah.
8. **Code quality**: 13 temuan import/variabel/f-string mati dihapus
   (F401/F811/F841/F541) — `ruff --select F,E9` kini **0 temuan**. Sisa
   temuan ruff (gaya: B008, S110, BLE001, I001) sengaja TIDAK di-refactor
   massal.
### Dependency scan

- **pip-audit**: dari 30 advisories / 3 paket → **0 vulnerability (tanpa ignore)**:
  `python-dotenv 1.0.1 → 1.2.2`, `PyJWT 2.13.0 → 2.15.0` (patch), lalu
  **`fastapi 0.115.0 → 0.143.0` + `starlette 0.38.6 → 1.7.0`** (starlette dipin
  eksplisit di requirements.txt) menutup 14 advisories PYSEC-2026-161/1941/
  1943/2280/2281/248/249. Regresi 19 suite dijalankan SETELAH upgrade —
  semua hijau (lihat §Pengujian).
- **npm audit**: 21 → **20** (perbaikan non-breaking `source-map-js 1.2.2`).
  Sisa: rantai toolchain build/dev (nuxt CLI, simple-git, nitropack,
  postcss/tailwind — mayoritas tanpa fix kompatibel; `npm audit fix --force`
  justru MENURUNKAN nuxt ke 3.7.4 → jangan dipakai). Tidak ada jalur runtime
  browser: bundle produksi tidak memuat paket dev-server.
- **Bandit**: 0 High/Medium; 39 Low = 36 try-except-pass (disengaja: logging
  tak boleh merusak request) + 1 B311 (sudah diperbaiki).

### CI (`.github/workflows/security.yml`)

Workflow baru (push/PR ke main/master), **tanpa job deployment**:
- Blocking: ruff `F,E9` · bandit medium+ · pip-audit **tanpa ignore**
  (advisory baru langsung merah) · `vue-tsc --noEmit` · secret-scan (pola key
  + larangan `.env` ter-track) · `compileall`.
- Advisory (`continue-on-error`): ruff full rules, bandit low, npm audit.
- `permissions: contents: read` (minimum); actions dipin via tag versi.

### Pengujian T25

`scripts/test_security_t25.py` — **56/56 PASS**: header, 401/422, authz admin
(5 endpoint), kepemilikan lintas-user (harvest + percakapan, data utuh),
SQLi (search/filter/path/admin), validasi input & pagination, XSS renderer
(uji node), kebocoran secret .env di response publik, CORS (origin asing
tanpa ACAO), pencarian admin, dan fungsionalitas endpoint role (§J).

Regresi penuh setelah semua perbaikan: 18 suite lama + suite T25 (lihat
laporan Tahap 25) + `vue-tsc` 0 error + build produksi hijau.

Regresi ULANG setelah upgrade `fastapi 0.143.0` + `starlette 1.7.0`:
**19 suite semuanya hijau** — 17 langsung, dan 2 yang gagal sekali di
jalur berurutan (kondisi yang sama persis terjadi SEBELUM upgrade)
berhasil penuh saat diulang: `image_upload_t20` 52/52 (crash driver
Playwright/lingkungan) dan `credential_registry_e2e` 26/26 (check [10-live]
flaky — pola kandidat: cooldown credential setelah suite AI sebelumnya,
belum terkonfirmasi). `vue-tsc` tetap 0 error.
