# Architecture Decisions (ADR ringkas)

> Terakhir diperbarui: 26 November 2026

Format: keputusan yang **sudah** diambil di kode, alasannya, dan konsekuensinya.
Tambahkan entri baru di bawah, jangan menulis ulang sejarah.

---

## ADR-001 — Pisahkan frontend Nuxt dan backend FastAPI

**Status:** diterima

**Konteks:** butuh SEO untuk halaman pengetahuan, tetapi logika AI, verifikasi
token, rate limit, dan pemegang service role key tidak boleh ada di klien.

**Keputusan:** Nuxt 3 untuk UI + Supabase client; FastAPI untuk operasi
istimewa (`/api/v1/*`). Frontend memanggil backend dengan bearer token.

**Konsekuensi:** dua proses untuk dijalankan/di-deploy; CORS dan URL backend
harus dikonfigurasi; service role key hanya ada di backend.

---

## ADR-002 — `user_id` selalu dari token, verifikasi JWKS lokal

**Status:** diterima

**Konteks:** menerima `user_id` dari body memungkinkan IDOR.

**Keputusan:** endpoint privat memakai `Depends(bearer_scheme)` +
`verify_token_to_user_id` (`services/auth_verify.py`): verifikasi tanda tangan
JWKS Supabase secara lokal, fallback ke GoTrue bila JWKS tidak tersedia.
Role admin diperiksa terpisah dari klaim pengguna.

**Konsekuensi:** request privat wajib header `Authorization`; kegagalan
verifikasi = 401; klaim role tidak boleh dipercaya tanpa pengecekan server.

---

## ADR-003 — Credential AI disimpan di DB dengan failover

**Status:** diterima

**Konteks:** kuota provider habis/rate-limit membuat chat mati total bila hanya
satu key dari env.

**Keputusan:** tabel `ai_credentials` (migrasi `040`–`045`) menyimpan kredensial
terenkripsi (`AI_CREDENTIAL_SECRET`). Key env di-bootstrap sebagai `source=env`;
admin menambah key backup sebagai `source=admin`. Gateway memilih kandidat
berdasarkan prioritas, capability model, dan status cooldown; gagal → failover.
Total waktu dibatasi `AI_GATEWAY_MAX_SECONDS`.

**Konsekuensi:** key tidak pernah dikirim ke frontend; status cooldown harus
diperhitungkan saat menguji (lihat catatan flaky test di README); rotasi key
tetap tanggung jawab pemilik akun provider.

---

## ADR-004 — Pin `uvicorn==0.30.0` + launcher khusus Windows

**Status:** diterima

**Konteks:** `BaseReload.restart()` di uvicorn memanggil `join()` tanpa timeout
dan `CTRL_C_EVENT` tidak sampai ke child spawn di Windows (uvicorn #2943,
ditutup "not planned"), sehingga `--reload` macet setelah reload pertama.

**Keputusan:** pin 0.30.0 dan jalankan `backend/scripts/uvicorn_dev.py` yang
mem-patch restart/shutdown (SIGINT + timeout + kill paksa). Ada skrip
`check_uvicorn_reload_fix.py` untuk memutuskan kapan boleh upgrade.

**Konsekuensi:** jangan upgrade uvicorn tanpa menjalankan skrip pemeriksa;
dokumentasi dan `npm run dev:backend` memakai launcher, bukan `uvicorn` langsung.

---

## ADR-005 — Rate limit dua lapis dengan master switch

**Status:** diterima

**Keputusan:** `RateLimitMiddleware` (burst per IP untuk semua `/api/v1/*`) +
dependency per endpoint (per token/aksi, mis. scan, roadmap, OTP, chat gambar).
Semua angka punya default aman; `RATE_LIMIT_ENABLED` adalah master switch dan
`RATE_TRUST_PROXY_HEADERS` hanya dinyalakan di belakang reverse proxy.

**Konsekuensi:** di production aktifkan master switch; jika backend diekspos
langsung, header `X-Forwarded-For` tidak boleh dipercaya (anti spoofing).

---

## ADR-006 — CSP Report-Only, HSTS ditunda

**Status:** diterima

**Konteks:** inline script/style Nuxt, login Supabase/OAuth, dan SSE membuat
enforcement ketat berisiko memutus fitur.

**Keputusan:** kirim `Content-Security-Policy-Report-Only` dari `routeRules`;
laporan masuk ke `/api/v1/security/csp-report` (tanpa auth, tanpa penyimpanan,
hanya ringkasan tersanitasi). HSTS belum diaktifkan karena dev masih HTTP.

**Konsekuensi:** belum ada proteksi XSS aktif dari CSP; setelah laporan stabil,
uji enforcement dengan hash/nonce, lalu aktifkan HSTS saat domain produksi + TLS siap.

---

## ADR-007 — Bucket `plant-scans` publik dengan policy kepemilikan

**Status:** diterima (keputusan produk)

**Konteks:** foto tanaman perlu ditampilkan cepat; bucket privat butuh signed URL.

**Keputusan:** bucket publik, tetapi policy INSERT/DELETE membatasi path per
pemilik (migrasi `046`, diperketat `050`/`051`).

**Konsekuensi:** siapa pun yang mengetahui URL dapat membaca foto; jika konten
dianggap sensitif, migrasi ke bucket privat + signed URL.

---

## ADR-008 — Skrip uji AI dengan credential lokal tidak dilacak

**Status:** diterima

**Konteks:** empat skrip uji (`test_ai_credentials.py`,
`test_ai_credential_registry.py`, `test_ai_t6_t13.py`,
`test_credential_registry_e2e.py`) pernah memuat key hardcoded.

**Keputusan:** key diganti dummy pada baseline, lalu file di-`git rm --cached`
dan dimasukkan `backend/.gitignore`. File tetap ada di disk.

**Konsekuensi:** skrip tidak ikut clone baru; key asli tidak pernah masuk Git,
tetapi dua key yang pernah tertulis di disk tetap harus dirotasi.
