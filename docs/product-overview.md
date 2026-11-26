# LangkahTani — Product Overview

> Terakhir diperbarui: 26 November 2026

## Masalah yang diselesaikan

Petani pemula dan urban farmer sering gagal di awal karena tidak tahu urutan
perawatan yang benar, tidak bisa mengenali masalah tanaman, dan tidak punya
panduan yang menyesuaikan kondisi lahan serta cuaca setempat. LangkahTani
menggabungkan rencana tanam bertahap, panduan pengetahuan, diagnosis foto
tanaman, dan pendampingan AI dalam satu alur.

## Pengguna

| Peran | Kebutuhan utama |
|---|---|
| Petani pemula / urban farmer | Rencana tanam harian yang jelas, panduan singkat, diagnosis masalah tanaman |
| Pengguna aktif | Memantau pertumbuhan, mencatat panen, berkonsultasi dengan AI |
| Admin | Mengelola tanaman, tugas, artikel, panduan, pengguna, pengumuman |
| Super admin | Semua akses admin + pengaturan sensitif (credential AI, role) |

## Alur inti

1. **Onboarding** — pengguna mengisi profil kebun (lokasi, lahan, pengalaman) dan memilih tanaman.
2. **Roadmap tanam** — sistem membuat tahapan tanam + tugas harian sesuai tanaman dan fase.
3. **Pendampingan harian** — dashboard menampilkan tugas, cuaca, pengingat, dan progres fase.
4. **Belajar** — artikel dan panduan per tanaman, termasuk tautan dari tugas `learn_article`.
5. **Diagnosis** — pengguna mengunggah foto tanaman; AI vision memberi analisis dan saran.
6. **Chat AI** — tanya jawab teks (dan foto) dengan fallback multi-provider.
7. **Panen & pertumbuhan** — catat panen, log pertumbuhan, analisis fase.
8. **Umpan balik** — rating/review dan feedback produk, sebagian dapat ditampilkan publik.

## Peta fitur ke kode

| Fitur | Frontend | Backend |
|---|---|---|
| Autentikasi (OTP, reset password) | `pages/auth/*`, `composables/useAuth.ts` | `routers/auth.py`, `services/gotrue.py`, `services/email.py` |
| Onboarding & profil | `pages/onboarding`, `pages/dashboard/settings` | `routers/admin.py`, tabel `user_profiles` |
| Roadmap & tugas harian | `pages/dashboard/tugas`, `pages/dashboard/tambah` | `routers/roadmap.py`, `services/roadmap*.py` |
| Pengetahuan | `pages/knowledge`, `pages/dashboard/knowledge` | konten di Supabase + `composables/useKnowledge.ts` |
| Diagnosis tanaman | `pages/dashboard/tugas`, `useHealthScan` | `routers/health.py`, `services/health.py` |
| Chat AI | `pages/dashboard/chat`, `pages/dashboard/ai` | `routers/chat.py`, `services/ai/*` |
| Cuaca | dashboard | `routers/weather.py`, Open-Meteo |
| Panen & pertumbuhan | `pages/dashboard/panen` | `routers/harvest.py`, `routers/growth.py` |
| Admin CMS | `pages/admin/*` | `routers/admin.py` |
| Admin Chat AI | `pages/admin/chat`, `pages/admin/settings` | `routers/admin_ai.py` |
| Umpan balik & rating | `composables/useRatingFeedback.ts` | `routers/feedback.py` |
| Halaman dukungan/legal | `pages/dukungan/*` | statis |

## Batasan produk saat ini

- Fokus iklim dan tanaman yang sudah tersedia di master data (migrasi `015`, `031`).
- Analisis AI bergantung pada kuota/ketersediaan provider pihak ketiga.
- Belum ada aplikasi mobile native; antarmuka web responsif. - Soon on December 2026
- Belum ada monetisasi atau licensing server di dalam repo ini.
