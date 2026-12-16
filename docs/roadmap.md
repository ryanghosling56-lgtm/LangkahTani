# Roadmap

> Terakhir diperbarui: 16 Desember 2026

## Status saat ini

Baseline aplikasi sudah berjalan end-to-end: autentikasi, onboarding, roadmap
tanam, tugas harian, pengetahuan, diagnosis foto, chat AI dengan failover,
panen/pertumbuhan, admin CMS, feedback/rating, dan lapisan keamanan
(rate limit, RLS, CSP report-only, audit dependency backend bersih).

Repo Git aktif di remote publik `ryanghosling56-lgtm/LangkahTani` dengan branch
`main` sebagai satu-satunya branch permanen. `main` dilindungi (PR + 5 required
check CI, force-push dan penghapusan branch diblokir). Tag rilis terbaru:
`v0.1.0-security-remediation`.

**Baseline pra-remediasi:** tag `baseline/pre-security-remediation` (commit
`1346529`) berisi fitur Review & Rating yang sudah berjalan beserta perbaikan
masalah harian. Belum ada satu pun perubahan untuk 8 temuan security audit —
perubahan setelah baseline hanya dokumentasi dan berhenti melacak 4 skrip AI
test lokal.

## Selesai (berdasarkan kode & migrasi)

| Area | Bukti |
|---|---|
| Fondasi data & RLS | migrasi `001`–`013`, `026` |
| Roadmap, tugas, siklus tanam | `004`, `005`, `017`–`019`, `021`, `022` |
| CMS admin & pengetahuan | `016`, `027`, `035`, `044` |
| Chat AI, credential registry, monitoring | `038`–`045`, `backend/app/services/ai/` |
| Storage ownership | `046`, `050`, `051` |
| Growth log & analisis fase | `052`, `053` |
| Feedback & rating (Tahap 27) | `054`, `055` |
| Keamanan T21–T25 | rate limit, verifikasi JWT, header keamanan, CSP report-only, CI `pip-audit` |
| Migrasi backend ke Render Free | `render.yaml` + env Render; backend `https://langkahtani-api.onrender.com`; DOM Cloud & workflow `domcloud.yml` dihapus |

## Sedang berjalan

1. **Security Remediation Run-2** — 8 temuan terkonfirmasi, **selesai** dan sudah
   ter-merge ke `main` (PR #2) serta masuk rilis `v0.1.0-security-remediation`
   bersama Phase 0 (PR #3).
2. **Housekeeping Git** — selesai. Remote aktif, branch lama
   (`security/remediation-run-2`, `security/remediation-phase-0`,
   `chore/ci-baseline-fixes`) sudah dihapus setelah integrasi terverifikasi.
   Tag `backup/pre-integration-phase-0` disimpan sebagai referensi.
3. **Workflow permanen** — aturan kerja agent dan workflow Git permanen
   didokumentasikan di `AGENTS.md` (root repo).

## Berikutnya (prioritas)

| Prioritas | Item | Alasan |
|---|---|---|
| P0 | Rotasi 2 API key Gemini yang pernah tertulis di skrip lokal | Key pernah ada plaintext di disk; rotasi hanya bisa dilakukan pemilik akun |
| P1 | Perbaiki `GET /api/v1/feedback/published` (500 di produksi) | Sudah 200 di Render; fix degradasi anggun menunggu merge branch `fix/feedback-published-degradation` |
| P1 | Set `BACKEND_URL`/`SITE_URL` di Cloudflare Pages lalu redeploy | Terverifikasi: CSP & bundle produksi memakai `langkahtani-api.onrender.com` |
| P1 | Verifikasi migrasi `057` sudah diterapkan di Supabase produksi | File ada di Git ≠ sudah diterapkan; jalankan `check_migrations.py` |
| P1 | Perbaiki rantai `knowledge_id` tugas `learn_article` | Tautan "Buka Artikel" tidak muncul karena ID tidak diteruskan roadmap → `daily_tasks` |
| P2 | Uji CSP enforcement (hash/nonce untuk inline Nuxt) | Saat ini Report-Only; perlu data laporan stabil dulu |
| P2 | Tinjau advisory dependency frontend | Mayoritas rantai build/dev, tanpa fix kompatibel |
| P2 | Aktifkan HSTS | Domain produksi + TLS sudah aktif (`langkahtani.web.id`) |
| P2 | Verifikasi `www.langkahtani.web.id` | Belum terverifikasi (NXDOMAIN saat audit terakhir) |
| P3 | Otomasi test (pytest mengumpulkan suite saat ini tidak berjalan) | 44 skrip uji masih standalone dan tidak dijalankan CI |
| P3 | Evaluasi bucket `plant-scans` privat + signed URL | Keputusan produk saat ini: publik dengan policy kepemilikan |

## Di luar cakupan saat ini

- Aplikasi mobile native.
- Monetisasi / licensing server.

## Deployment (kondisi aktual)

- **Frontend:** Cloudflare Pages, production branch `main`, domain
  `https://langkahtani.web.id` (fallback `https://langkahtani.pages.dev`).
  Merge ke `main` langsung men-deploy produksi.
- **Backend:** Render Free (`langkahtani-api`, region `singapore`),
  `https://langkahtani-api.onrender.com`, auto-deploy dari `main`. Blueprint ada di
  `render.yaml`; nilai secret hanya di dashboard Render. Free instance tidur setelah
  15 menit idle (cold start ~1 menit) dan dibatasi 750 instance hours/bulan.
- **Konfigurasi frontend tidak ada di repo** (tidak ada `wrangler.toml`,
  `_redirects`, atau `Dockerfile`). Pengaturan Cloudflare Pages berada di dashboard dan
  **tidak** dapat diverifikasi dari Git.
- **Tidak ada job deploy di CI.** `.github/workflows/security.yml` hanya berisi
  validasi (SAST, dependency audit, type check, secret scan, compile smoke).
