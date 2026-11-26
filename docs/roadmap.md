# Roadmap

> Terakhir diperbarui: 26 November 2026

## Status saat ini

Baseline aplikasi sudah berjalan end-to-end: autentikasi, onboarding, roadmap
tanam, tugas harian, pengetahuan, diagnosis foto, chat AI dengan failover,
panen/pertumbuhan, admin CMS, feedback/rating, dan lapisan keamanan
(rate limit, RLS, CSP report-only, audit dependency backend bersih).

Repo Git baru diinisiasi (branch `main`, 3 commit). Remote dan push belum
dilakukan.

**Baseline pra-remediasi:** tag `baseline/pre-security-remediation` (commit
`8c27745`) berisi fitur Review & Rating yang sudah berjalan beserta perbaikan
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

## Sedang berjalan

1. **Security Remediation Run-2** — 8 temuan terkonfirmasi, dikerjakan di branch
   `security/remediation-run-2` (belum dimulai; branch masih di commit baseline).
2. **Housekeeping Git** — repo lokal sudah aman (tanpa `.env`/secret terlacak),
   menunggu remote private untuk push.

## Berikutnya (prioritas)

| Prioritas | Item | Alasan |
|---|---|---|
| P0 | Rotasi 2 API key Gemini yang pernah tertulis di skrip lokal | Key pernah ada plaintext di disk; rotasi hanya bisa dilakukan pemilik akun |
| P0 | Selesaikan 8 temuan Security Remediation Run-2 | Sudah terkonfirmasi, belum diperbaiki |
| P1 | Perbaiki rantai `knowledge_id` tugas `learn_article` | Tautan "Buka Artikel" tidak muncul karena ID tidak diteruskan roadmap → `daily_tasks` |
| P1 | Push `main` + branch security ke remote private | Backup & kolaborasi; belum ada remote |
| P2 | Uji CSP enforcement (hash/nonce untuk inline Nuxt) | Saat ini Report-Only; perlu data laporan stabil dulu |
| P2 | Tinjau 14 advisory dependency frontend | Mayoritas rantai build/dev, tanpa fix kompatibel |
| P2 | Aktifkan HSTS | Butuh domain produksi dengan TLS |
| P3 | Otomasi test (pytest mengumpulkan suite saat ini tidak berjalan) | Skrip uji masih standalone |
| P3 | Evaluasi bucket `plant-scans` privat + signed URL | Keputusan produk saat ini: publik dengan policy kepemilikan |

## Di luar cakupan saat ini

- Aplikasi mobile native.
- Monetisasi / licensing server.
- Deployment produksi (belum ada konfigurasi hosting di repo).
