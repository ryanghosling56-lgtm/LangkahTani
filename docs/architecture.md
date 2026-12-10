# Arsitektur Sistem

> Terakhir diperbarui: 10 Desember 2026

## Gambaran besar

```
Browser
  │  Nuxt 3 (SSR/CSR, route rules keamanan)
  ├──────────────► Supabase
  │                 ├─ Auth (email/OTP, OAuth callback)
  │                 ├─ PostgreSQL + PostGIS + RLS (55 migrasi)
  │                 └─ Storage (avatars, plant-scans, konten)
  │
  └──────────────► FastAPI /api/v1
                    ├─ Auth guard (verifikasi JWT, JWKS lokal + fallback GoTrue)
                    ├─ Roadmap, tugas, panen, pertumbuhan
                    ├─ Health scan (vision) & Chat AI (SSE)
                    ├─ AI Gateway: credential registry, failover, cooldown
                    ├─ Cuaca (Open-Meteo)
                    ├─ Admin CMS & admin AI
                    ├─ Feedback/rating
                    └─ Email transaksional (Resend)
```

Frontend dan backend **tidak** berbagi sesi server-side: frontend memegang sesi
Supabase, backend memverifikasi bearer token pada setiap request privat dan
mengambil `user_id` dari token (bukan dari body).

## Frontend (`frontend/`)

- **Nuxt 3 + Vue 3 + TypeScript + Tailwind CSS**, modul: `@nuxtjs/tailwindcss`,
  `@nuxtjs/google-fonts`, `@nuxtjs/supabase`, `@nuxt/image`.
- **Routing berbasis file** di `pages/`; area utama: publik/knowledge, `auth/`,
  `onboarding/`, `dashboard/`, `admin/`, `dukungan/`.
- **Layout**: `default`, `auth`, `dashboard`, `admin`, `onboarding`.
- **Route middleware**: `middleware/auth.ts` (wajib login), `middleware/admin.ts`
  (role admin/super_admin).
- **State & I/O** lewat composables (`useAuth`, `useDashboard`, `useKnowledge`,
  `useChatAI`, `useHarvest`, `usePlantGrowth`, `useAdminAI`, dll.) — bukan store global.
- **Keamanan di `nuxt.config.ts`**: `routeRules` memasang `nosniff`,
  `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, dan
  `Content-Security-Policy-Report-Only` yang melaporkan ke
  `POST /api/v1/security/csp-report`.

## Backend (`backend/app/`)

Entry point `main.py` menyusun pipeline:

1. `RequestGuardMiddleware` (ASGI murni) — `X-Request-ID`, batas body 16 MB,
   header `nosniff`; aman untuk respons SSE.
2. CORS — origin dari `CORS_ORIGINS`.
3. `RateLimitMiddleware` — dua lapis: burst per IP dan kuota per token/aksi.
4. Router `/api/v1/...`.
5. Exception handler terpusat + observability (log terstruktur, metrik, redaksi secret).

| Router | Prefix | Tanggung jawab |
|---|---|---|
| `auth.py` | `/api/v1/auth` | cek email, OTP, reset password |
| `roadmap.py` | `/api/v1/roadmap` | generate roadmap, tugas harian, evaluasi |
| `health.py` | `/api/v1/health` | scan kesehatan tanaman (vision), riwayat |
| `harvest.py` | `/api/v1` | catatan panen, achievement |
| `growth.py` | `/api/v1` | log pertumbuhan & analisis fase |
| `chat.py` | `/api/v1/ai` | chat teks/gambar, SSE |
| `openai_compat.py` | (kompatibilitas) | endpoint bergaya OpenAI |
| `admin.py` | `/api/v1/admin` | CMS tanaman/tugas/artikel/pengguna/pengumuman |
| `admin_ai.py` | `/api/v1/admin/ai` | credential registry, test provider, monitoring |
| `weather.py` | `/api/v1/weather` | proxy Open-Meteo |
| `feedback.py` | `/api/v1` | feedback & rating |
| `security.py` | `/api/v1/security` | laporan CSP |

Service layer memisahkan logika: `services/ai/` (gateway, provider, credential
registry), `auth_verify.py`, `gotrue.py`, `supabase.py`, `roadmap.py`,
`harvest.py`, `growth.py`, `health.py`, `weather.py`, `email.py`,
`rate_limit.py`, `observability.py`.

## AI Gateway

- Kredensial disimpan di tabel `ai_credentials` (migrasi `040`–`045`), terenkripsi
  dengan `AI_CREDENTIAL_SECRET` (fallback ke service role key) dan **tidak pernah**
  dikirim ke frontend.
- Key dari env (`GEMINI_API_KEY`, `GROQ_API_KEY`, dst.) di-bootstrap saat startup
  sebagai `source=env`; kredensial tambahan dikelola admin sebagai `source=admin`.
- Pemilihan kandidat mempertimbangkan prioritas, status cooldown/rate-limit, dan
  capability model; kegagalan memicu failover ke kandidat berikutnya.
- Budget total request dibatasi `AI_GATEWAY_MAX_SECONDS`; respons streaming tidak
  diputus di tengah jalan.

## Data & migrasi (`supabase/`)

- 57 migrasi SQL bernomor `001`–`057`, diterapkan berurutan. Tabel pelacak
  `schema_migrations` dibuat oleh migrasi `026`; setiap migrasi baru wajib mencatat
  dirinya ke tracker tersebut (idempotent, `ON CONFLICT (version) DO NOTHING`).
- Domain tabel: tanaman & roadmap (`001`, `004`, `017`, `019`), tugas harian
  (`005`, `018`), scan kesehatan (`006`), pengetahuan (`007`, `027`, `035`),
  profil & kebun (`009`, `014`, `024`), admin/CMS (`016`), pencapaian & panen
  (`036`), bacaan artikel (`037`), chat AI & credential (`038`–`045`), storage
  (`046`, `050`, `051`), growth (`052`, `053`), feedback (`054`, `055`),
  ownership roadmap (`056`), perbaikan fungsi `is_owned_content_object` (`057`).
- **RLS aktif** di tabel relevan; kepemilikan baris dipaksa lewat policy, bukan
  hanya filter di aplikasi. Storage punya policy kepemilikan per path.

## Alur request tipikal (chat AI)

```
Browser → Nuxt page → useChatAI → POST /api/v1/ai/chat (Bearer JWT)
  → RequestGuard → CORS → RateLimit → auth_verify (JWKS)
  → chat router → AI Gateway → kandidat credential (admin → env)
  → provider (Gemini/Groq/OpenRouter) → SSE stream → browser
```

## Keputusan arsitektur

Lihat [`decision.md`](./decision.md) untuk alasan di balik pilihan utama.
