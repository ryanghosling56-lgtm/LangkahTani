# Open Questions

> Terakhir diperbarui: 26 November 2026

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

## Q2 — Remote Git dan izin push (P0)

**Konteks:** `git remote -v` kosong. Repo lokal punya `main` dan
`security/remediation-run-2`.

**Dibutuhkan:** alamat repository **private** dan konfirmasi push.

**Dampak bila ditunda:** tidak ada backup eksternal; kolaborasi/CI GitHub
(`.github/workflows/security.yml`) belum berjalan.

---

## Q3 — Daftar 8 temuan Security Remediation Run-2 (P0)

**Konteks:** disebut ada 8 confirmed findings, tetapi daftar detailnya belum
tersimpan sebagai dokumen di repo.

**Dibutuhkan:** daftar temuan + tingkat keparahan + bukti, agar perbaikan bisa
diverifikasi satu per satu.

**Dampak bila ditunda:** remediasi berisiko melebar atau mengulang audit yang sama.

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

## Q7 — Domain produksi, TLS, dan HSTS (P2)

**Konteks:** HSTS sengaja ditunda karena dev berjalan di HTTP.

**Dibutuhkan:** domain produksi + TLS aktif, lalu keputusan mengaktifkan HSTS
beserta `includeSubDomains`/`preload` atau tidak.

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
project dev dan produksi.

**Dibutuhkan:** keputusan jumlah project Supabase dan alur migrasi ke produksi
(mis. staging → produksi) sebelum deployment pertama.
