# Open Questions

> Terakhir diperbarui: 10 Desember 2026

Pertanyaan yang **memblokir atau membatasi** pekerjaan berikutnya. Setiap item
butuh keputusan/tindakan pemilik proyek, bukan sekadar perubahan kode.

---

## Q1 — Rotasi API key Gemini yang pernah terekspos (P0)

**Konteks:** dua key Gemini pernah tertulis sebagai plaintext di skrip uji lokal
sebelum repo diinisiasi. Key tersebut tidak pernah masuk Git (baseline memakai
dummy), tetapi sudah ada di disk dan berpotensi tersalin/terekam.

**Dibutuhkan:** rotasi/penghapusan key lama di Google AI Studio, lalu isi key
baru hanya di `backend/.env` (tidak dilacak).

**Dampak bila ditunda:** pemakaian kuota/biaya oleh pihak lain; failover AI
bisa memakai key yang sudah dicabut tanpa terlihat.

---

## Q2 — Remote Git dan izin push (SELESAI)

**Status:** selesai. Remote publik aktif: `ryanghosling56-lgtm/LangkahTani`.
`main` dilindungi (PR + 5 required check CI; force-push dan penghapusan branch
diblokir). CI `security-checks` berjalan pada push/PR ke `main`.

---

## Q3 — Daftar 8 temuan Security Remediation Run-2 (SELESAI)

**Status:** selesai. Kedelapan temuan sudah diperbaiki dan ter-merge ke `main`
via PR #2, lalu masuk rilis `v0.1.0-security-remediation` bersama Phase 0 (PR #3).
Jejak perubahan dapat ditelusuri lewat riwayat commit dan script uji terkait
(`test_security_fixes_run1.py`, `test_rate_limit_ip_security.py`,
`test_weather_cache_security.py`, `test_csp_report_security.py`,
`test_ci_tooling_pinned.py`, `test_crop_roadmaps_rls_security.py`).

---

## Q4 — Rantai `knowledge_id` pada tugas `learn_article` (P1)

**Konteks:** ID artikel tidak diteruskan dari roadmap ke `daily_tasks`, sehingga
tautan "Buka Artikel" tidak muncul.

**Dibutuhkan:** keputusan bentuk data — simpan `knowledge_id` di task, atau
resolve saat render — lalu migrasi/backfill untuk task lama.

---

## Q5 — 14 advisory dependency frontend (P2)

**Konteks:** `npm audit` melaporkan 14 advisory runtime; mayoritas rantai
build/dev dan `npm audit fix --force` menurunkan Nuxt (breaking).

**Dibutuhkan:** keputusan menerima risiko sampai upgrade mayor, atau jadwalkan
upgrade Nuxt bertahap dengan regression test.

---

## Q6 — Kapan CSP enforcement diaktifkan? (P2)

**Konteks:** saat ini `Content-Security-Policy-Report-Only`; belum memblokir.

**Dibutuhkan:** periode pengumpulan laporan, lalu keputusan memakai hash/nonce
untuk inline script Nuxt dan mengubah header menjadi enforcing.

**Risiko:** enforcement prematur memutus login Supabase/OAuth dan SSE chat.

---

## Q7 — HSTS di domain produksi (P2)

**Konteks:** Domain produksi `https://langkahtani.web.id` sudah aktif dengan TLS
(Cloudflare). HSTS sebelumnya ditunda karena dev berjalan di HTTP.

**Dibutuhkan:** keputusan mengaktifkan HSTS beserta `includeSubDomains`/`preload`
atau tidak, setelah memastikan seluruh subdomain (termasuk
`www.langkahtani.web.id` dan backend DOM Cloud) benar-benar melayani HTTPS.

**Risiko:** mengaktifkan `preload` sebelum semua subdomain siap dapat mengunci
origin ke HTTPS secara permanen di browser pengguna.

---

## Q8 — Status bucket `plant-scans` (P3)

**Konteks:** keputusan produk saat ini publik dengan policy kepemilikan path.

**Dibutuhkan:** konfirmasi apakah foto tanaman dianggap data sensitif. Jika ya,
pindah ke bucket privat + signed URL (perlu perubahan frontend dan migrasi).

---

## Q9 — Strategi otomasi test (P3)

**Konteks:** suite keamanan/credential masih berupa skrip standalone (`pytest`
tidak mengumpulkannya), dan empat skrip AI test tidak dilacak Git.

**Dibutuhkan:** keputusan apakah skrip dijadikan test pytest terstruktur
(dengan fixture/mock provider) atau tetap manual.

**Dampak:** regresi keamanan hanya terdeteksi bila dijalankan manual.

---

## Q10 — Pemisahan environment Supabase dev/produksi (P3)

**Konteks:** konfigurasi hanya berupa satu set `.env`; belum ada bukti pemisahan
project dev dan produksi. Deployment produksi (frontend Cloudflare Pages, backend
DOM Cloud) **sudah berjalan** dan memakai project Supabase yang sama
(`vsrjrrakzjfzftxwarfq`), sehingga preview deployment berbagi data produksi.

**Dibutuhkan:** keputusan jumlah project Supabase dan alur migrasi ke produksi
(mis. staging → produksi).
