# AGENTS.md — Aturan Permanen Agent LangkahTani

> **Status:** BERLAKU PERMANEN untuk seluruh pekerjaan berikutnya.
> **Cakupan:** fitur baru, bugfix, security remediation, maintenance, dependency update, dan deployment.
> **Terakhir diperbarui:** 16 Desember 2026 — migrasi backend ke Render Free.

Dokumen ini adalah **instruksi utama** untuk setiap agent yang bekerja pada repository
LangkahTani. Jika ada instruksi lain (README, docs/*, komentar kode, pesan task) yang
bertentangan dengan dokumen ini, **dokumen ini yang menang** — kecuali instruksi tersebut
lebih baru dan lebih spesifik, yang harus dilaporkan sebagai konflik (lihat §13).

---

## 1. Fakta Repository (jangan diasumsikan — ini kondisi terverifikasi)

| Item | Nilai aktual |
|---|---|
| Repository | `ryanghosling56-lgtm/LangkahTani` (public) |
| Branch utama | `main` — **satu-satunya branch permanen** |
| Tag rilis | `v0.1.0-security-remediation` (annotated, → `5b2aa2c`) |
| Tag backup | `backup/pre-integration-phase-0` (→ `3e67850`) |
| Tag baseline | `baseline/pre-security-remediation` (→ `1346529`) |
| Frontend produksi | `https://langkahtani.web.id` (Cloudflare Pages, **production branch = `main`**) |
| Fallback frontend | `https://langkahtani.pages.dev` |
| Backend produksi | `https://langkahtani-api.onrender.com` (Render Free, region `singapore`) |
| Database | Supabase project `vsrjrrakzjfzftxwarfq` |
| Migrasi | `supabase/migrations/001`–`057` (57 file), tracker `schema_migrations` (migrasi `026`) |
| Python runtime | `3.13.5` (`backend/runtime.txt`); CI memakai `3.13`; Render dipin lewat env `PYTHON_VERSION` |
| Node runtime | CI memakai `22`; **tidak ada `.nvmrc`/`engines`** (lihat §12) |
| Workflow CI | `.github/workflows/security.yml` — **satu-satunya workflow** |
| Config hosting di repo | `render.yaml` (blueprint backend Render). Frontend tetap di dashboard — tidak ada `wrangler.toml`, `_redirects`, `Dockerfile` |

### 1.1 Konsekuensi penting dari letak config hosting

Konfigurasi **Cloudflare Pages** (frontend) berada **di dashboard**, bukan di Git.
Konfigurasi **Render** (backend) ada di `render.yaml`, tetapi **nilai environment
variable** (termasuk semua secret) hanya ada di dashboard Render. Artinya:

- Branch **tidak** memicu deploy ke environment tertentu secara otomatis, kecuali
  Cloudflare Pages yang memang dikonfigurasi production branch = `main` dan Render
  yang Auto-Deploy-nya aktif untuk branch `main`.
- **Tidak ada job deploy di CI.** `.github/workflows/security.yml` hanya validasi.
- Setiap klaim tentang deployment harus diverifikasi ke dashboard/host, bukan disimpulkan
  dari nama branch.

---

## 2. Branch Model

```
main                    ← STABLE / PRODUCTION / single source of truth (dilindungi)
 ├── feat/<nama-fitur>  ← fitur baru          (umur pendek, hapus setelah merge)
 ├── fix/<nama-bug>     ← perbaikan bug       (umur pendek, hapus setelah merge)
 └── chore/<nama>       ← tooling/CI/docs     (umur pendek, hapus setelah merge)
```

### 2.1 Aturan branch

- **`main` adalah satu-satunya branch permanen.** Jangan membuat branch
  `develop`, `staging`, `deployment`, atau `release/*` permanen tanpa keputusan eksplisit
  pemilik proyek — struktur itu tidak punya fungsi di repo ini karena tidak ada config
  hosting per-environment di Git.
- Branch kerja **selalu dibuat dari `main` yang sudah di-update**, bukan dari branch lain.
- Satu branch = satu tujuan. Jangan mencampur fitur + refactor + fix di satu branch.
- Nama branch: huruf kecil, tanda hubung, deskriptif. Contoh: `feat/kalender-tanam`,
  `fix/upload-storage-owner`, `chore/pin-ci-actions`.
- Branch yang sudah di-merge **wajib dihapus** (lokal dan remote).

### 2.2 Larangan pada `main`

`main` dilindungi (ruleset aktif). **Jangan pernah:**

- `git push` langsung ke `main` (harus lewat PR).
- `git push --force` / `--force-with-lease` ke `main`.
- `git reset --hard` pada `main` yang sudah di-push.
- Menghapus branch `main`.
- Merge PR dengan status check merah atau belum selesai.

Jika terpaksa memperbaiki kesalahan di `main`, gunakan **`git revert`** lewat PR baru —
bukan reset, bukan force-push.

---

## 3. Workflow Development (wajib diikuti)

```bash
# 1. Sinkronkan main
git checkout main
git pull --ff-only origin main

# 2. Buat branch dari main
git checkout -b feat/nama-fitur

# 3. Implementasi + commit bertahap (commit kecil, pesan jelas)
git add <file-spesifik>          # JANGAN `git add -A` / `git add .`
git commit -m "feat(scope): deskripsi"

# 4. Jalankan verifikasi lokal (lihat §5)
# 5. Push
git push -u origin feat/nama-fitur

# 6. Buka PR ke main, tunggu SEMUA required check hijau, review diff
# 7. Merge PR (merge commit / squash sesuai kebutuhan; jangan hapus jejak audit)
# 8. Hapus branch (lokal + remote)
# 9. Verifikasi deployment (lihat §6 dan §7)
```

### 3.1 Format commit

`<type>(<scope>): <deskripsi>` — type: `feat`, `fix`, `chore`, `docs`, `refactor`,
`test`, `perf`, `security`. Scope = area (mis. `auth`, `ci`, `storage`, `ai`).

### 3.2 Review diff sebelum merge (wajib)

Sebelum merge, periksa **isi diff**, bukan hanya status hijau:

```bash
git diff --stat main...HEAD
git diff --diff-filter=D --name-only main...HEAD   # harus kosong, atau dijelaskan
git diff --diff-filter=R -M --name-status main...HEAD
git diff main...HEAD -- frontend/ package.json package-lock.json .github/
```

Jika ada file terhapus yang tidak direncanakan, **hentikan** dan laporkan.

---

## 4. CI — Gate Wajib

Workflow: `.github/workflows/security.yml` (`security-checks`).
Trigger: `push` ke `main`/`master`, dan `pull_request` yang menargetkan `main`/`master`.

> **Penting:** CI **tidak** berjalan untuk push ke branch fitur. Validasi hanya terjadi
> saat PR dibuka/di-update terhadap `main`. Karena itu, **selalu buat PR** — jangan
> mengandalkan push ke branch untuk validasi.

### 4.1 Required checks (BLOCKING — merge diblokir jika merah)

Nama check harus persis seperti ini (dipakai branch protection):

1. `Backend SAST (ruff + bandit)`
2. `Dependency audit (pip-audit + npm audit)`
3. `Frontend type check (vue-tsc)`
4. `Secret scan (ter-track & .env)`
5. `Backend compile smoke`

### 4.2 Advisory (tidak memblokir, tapi wajib dibaca)

- `Ruff — full rules` (gaya/idiom; temuan lama sengaja tidak di-refactor massal)
- `Bandit — low` (temuan `try/except/pass` sengaja untuk observability)
- `npm audit` (advisory rantai build/dev; **jangan** `npm audit fix --force`)

### 4.3 Larangan terkait CI

- **Jangan** menonaktifkan, menghapus, atau melemahkan job/step/check.
- **Jangan** menambah `continue-on-error`, `--ignore-vuln`, `# noqa`, `# nosec`,
  atau `--skip` hanya untuk membuat CI hijau.
- **Jangan** bypass branch protection (admin bypass / `enforce_admins`).
- Jika CI merah: **perbaiki akar masalah** di branch, bukan gate-nya.
- Jika gate memang salah dan harus diubah: lakukan di PR terpisah dengan alasan tertulis,
  dan jangan lakukan bersamaan dengan perubahan yang sedang divalidasi gate tersebut.

### 4.4 Known limitation (jangan dianggap aman)

- Step `secret-scan` bersifat **fail-open** terhadap error: hanya `rc == 0` yang
  menggagalkan job; `rc >= 2` (grep error) lolos diam-diam. Jangan mengandalkan
  scanner ini sebagai satu-satunya pertahanan secret.
- `npm audit` tidak memblokir; advisory yang ada **belum** terselesaikan.
- CI **tidak** menjalankan `nuxt build` — hanya `vue-tsc`. Build bisa gagal di
  Cloudflare meski CI hijau. Untuk perubahan frontend yang berisiko, jalankan
  `npm run build` secara lokal.
- CI **tidak** menjalankan script test backend (lihat §8.2).

---

## 5. Verifikasi Lokal Sebelum Push (wajib)

Jalankan yang relevan dengan perubahan:

```bash
# Backend
python -m ruff check backend/app --select F,E9
python -m bandit -r backend/app -ll -ii -q
python -m pip_audit -r backend/requirements.txt
python -m compileall -q backend/app

# Frontend
cd frontend && npx vue-tsc --noEmit
cd frontend && npm run build        # wajib untuk perubahan yang menyentuh build/runtime

# Secret & hygiene
git status --porcelain              # tidak boleh ada .env / file tak dikenal
git ls-files | findstr /I ".env"    # harus kosong
```

Standar bukti: **jangan** mengklaim "test lulus" tanpa benar-benar menjalankannya.
Jika tidak dijalankan, tulis eksplisit "tidak dijalankan".

---

## 6. Deployment Frontend (Cloudflare Pages)

- **Production branch = `main`.** Merge/push ke `main` → Cloudflare otomatis build & deploy
  ke `https://langkahtani.web.id`.
- **Tidak ada gate CI di sisi Cloudflare.** Deploy berjalan paralel dengan GitHub Actions.
  Konsekuensinya: **merge = rilis**. Pastikan CI hijau **sebelum** merge.
- Branch selain `main` menghasilkan **preview deployment**, bukan produksi.
- Runtime config (`SUPABASE_URL`, `BACKEND_URL`, `SITE_URL`) **di-bake saat build** dari
  environment variable Cloudflare — bukan dibaca saat runtime. Mengubah nilai di dashboard
  **wajib disertai redeploy** agar berlaku.
- `frontend/plugins/backend-url.client.ts` melakukan early-return bila `BACKEND_URL` di-set;
  karena itu nilai `BACKEND_URL` di dashboard menentukan ke mana frontend memanggil API.
- **Jangan** mengubah konfigurasi Cloudflare (env var, domain, build command) sebagai bagian
  dari task kode biasa. Perubahan tersebut harus merupakan task tersendiri yang disetujui,
  dan hasilnya diverifikasi setelah redeploy.

---

## 7. Deployment Backend (Render Free — otomatis dari `main`)

Backend berjalan sebagai Render Web Service (`langkahtani-api`, plan `free`,
region `singapore`, rootDir `backend`). Render default-nya **auto-deploy** setiap push
ke `main` (`Auto-Deploy: On Commit` di dashboard) — verifikasi status ini di dashboard
karena service dibuat manual. Bila aktif, **merge ke `main` = rilis backend**; pastikan
semua required check hijau sebelum merge.

### 7.1 Prasyarat sebelum merge ke `main`

1. Perubahan sudah di branch fitur dan lolos CI.
2. Frontend/backend compatibility diperiksa (kontrak API, nama field, status code).
3. Perubahan migrasi DB **sudah** diterapkan lebih dulu bila kode bergantung padanya
   (lihat §8).
4. Build lokal lolos: `pip install -r backend/requirements.txt` dan app bisa boot.

### 7.2 Batasan Render Free yang wajib diingat

- **Spin-down setelah 15 menit tanpa traffic.** Request berikutnya memicu cold start
  (~1 menit) dan browser melihat halaman loading Render (HTTP 503 dengan
  `Retry-After: 5`). `/health` yang membalas 200 **belum** bukti app siap — selalu cek
  `Content-Type: application/json`.
- **750 instance hours/bulan per workspace.** Service yang menyala 24/7 memakai
  ~720–744 jam; jika kuota habis, Render menangguhkan semua Free service sampai awal
  bulan berikutnya.
- **Filesystem ephemeral.** File yang ditulis ke disk hilang saat redeploy, restart,
  atau spin-down. Semua data persisten harus di Supabase.
- **SMTP diblokir** (port 25/465/587). Email harus lewat API HTTPS (Resend).
- **Tidak ada SSH/shell** ke instance.
- **Service-initiated traffic threshold**: Render dapat menangguhkan Free service yang
  memicu volume traffic keluar sangat tinggi (akses DB eksternal, API eksternal).
- **Python wajib `3.13.5`** lewat env `PYTHON_VERSION` (default Render 3.14.x tidak
  punya wheel `pydantic-core==2.23.2`).

### 7.3 Environment produksi backend (jangan diubah tanpa alasan kuat)

- `PYTHON_VERSION=3.13.5` (wajib; build gagal di 3.14)
- `FORWARDED_ALLOW_IPS=*` — Render meneruskan request lewat load balancer; tanpa ini
  semua pengguna berbagi satu kuota rate limit per-IP.
- `RATE_TRUST_PROXY_HEADERS=false` — app tidak mem-parse XFF sendiri (uvicorn sudah
  menulis IP asli ke `scope["client"]`).
- `RATE_LIMIT_ENABLED=true`
- `DEBUG=false`, `LOG_FORMAT=json`, `LOG_LEVEL=INFO`
- **`AI_CREDENTIAL_SECRET` SENGAJA TIDAK DI-SET.** Kunci Fernet diturunkan dari
  `AI_CREDENTIAL_SECRET or SUPABASE_SERVICE_ROLE_KEY` (`services/ai/credentials.py`);
  mengisi nilai acak baru membuat semua API key AI yang tersimpan admin tidak bisa
  didekripsi.
- **`SUPABASE_SERVICE_ROLE_KEY` harus byte-identik** dengan nilai lama (dasar turunan
  kunci Fernet di atas).
- `SUPABASE_URL` harus persis `https://vsrjrrakzjfzftxwarfq.supabase.co` (40 karakter,
  tanpa spasi/kutip). Nilai salah hostname → `ConnectError: Name or service not known`
  → Supabase mati **dan** `auth_verify` gagal → semua endpoint ber-token 401.
- `.env` **tidak pernah** masuk Git (sudah di-ignore di root, `backend/`, `frontend/`).

### 7.4 Verifikasi setelah deploy

```bash
curl https://langkahtani-api.onrender.com/health
# harapan: {"status":"healthy","version":"0.1.0"} + Content-Type: application/json

curl https://langkahtani-api.onrender.com/openapi.json   # cek route yang diharapkan ada
curl https://langkahtani-api.onrender.com/api/v1/feedback/published   # harapan: 200
```

Lalu uji alur kritis end-to-end (auth, CRUD, upload storage, chat SSE) — bukan hanya `/health`.

---

## 8. Database & Supabase (paling berisiko — baca sebelum menyentuh)

### 8.1 Aturan migrasi

- Migrasi **append-only & berurutan**. Nomor berikutnya adalah `058`. Jangan pernah
  mengubah atau menghapus migrasi yang sudah ada.
- Setiap migrasi baru **wajib** mencatat dirinya ke tracker:

  ```sql
  INSERT INTO schema_migrations (version, name, notes) VALUES
    ('058', 'nama_migrasi', 'deskripsi')
  ON CONFLICT (version) DO NOTHING;
  ```

- Migrasi harus **idempotent** bila memungkinkan (`IF NOT EXISTS`, `CREATE OR REPLACE`,
  `DO $$ ... $$`, `ON CONFLICT DO NOTHING`).
- **Forward-only.** Jangan `DROP` tabel/kolom/fungsi yang dipakai produksi. Perbaikan
  fungsi dilakukan dengan `CREATE OR REPLACE FUNCTION`.
- **File migrasi ada di Git ≠ migrasi sudah diterapkan.** Jangan pernah menyimpulkan status
  database dari isi repository. Verifikasi dengan:

  ```bash
  python backend/scripts/check_migrations.py    # bandingkan file vs schema_migrations
  ```

- **Jangan** menerapkan migrasi ke Supabase produksi tanpa persetujuan eksplisit dan tanpa
  backup/verifikasi.

### 8.2 RLS & ownership

- RLS harus tetap **aktif** pada semua tabel yang menyimpan data pengguna.
- Kepemilikan data ditegakkan di **dua lapis**: policy RLS **dan** pengecekan di backend.
- Pola storage ownership: path `<folder>/<uid>-<filename>`; validasi memakai
  `storage.filename()` (bukan `(storage.foldername())[2]` — lihat migrasi `057`).
- `SECURITY DEFINER` hanya bila benar-benar perlu; selalu set `search_path` eksplisit
  dan `REVOKE` dari `PUBLIC`.
- Endpoint admin wajib memeriksa role di backend (`admin` / `super_admin`), tidak cukup
  menyembunyikan UI.
- **Jangan** mempercayai `user_id` dari body request — selalu ambil dari token terverifikasi.

### 8.3 Larangan database

- Jangan mengubah skema Supabase produksi di luar migrasi.
- Jangan membuat tabel/kolom baru bila sudah ada padanan (cek `001`–`057` dulu) —
  ini mencegah duplikasi skema.
- Jangan mematikan RLS untuk "mempercepat" perbaikan.
- Jangan menjalankan `DROP`, `TRUNCATE`, atau `DELETE` massal pada data produksi.
- Jangan menganggap satu project Supabase sudah memisahkan dev/produksi (belum ada
  pemisahan terverifikasi).

---

## 9. Security (non-negotiable)

- **Jangan pernah** menulis secret (API key, service role key, token, password) ke file
  yang di-track Git, ke log, ke output test, atau ke pesan commit/PR.
- Secret hanya di `.env` (tidak di-track) atau environment dashboard hosting.
- **Jangan** mencetak nilai secret ke terminal/log saat melakukan audit atau debugging.
  Tampilkan panjang/keberadaan saja, bukan isinya.
- `SUPABASE_SERVICE_ROLE_KEY` hanya untuk backend. **Jangan** pernah ke frontend.
- Setiap endpoint baru wajib: verifikasi token, rate limit, validasi input, dan otorisasi
  kepemilikan sumber daya.
- CSP saat ini **Report-Only**. Jangan mengubahnya menjadi enforcing tanpa data laporan
  yang stabil — risiko memutus login Supabase/OAuth dan SSE chat.
- Jangan menambahkan dependency baru tanpa memeriksa `pip-audit` / `npm audit`.

---

## 10. Aturan Anti-Regresi (jangan merusak yang sudah jalan)

Sebelum mengubah apa pun, pahami dulu implementasi yang ada. **Jangan** menulis ulang
dari nol sesuatu yang sudah ada.

- **Jangan menghapus atau menimpa fitur/implementasi yang berjalan** tanpa analisis tertulis
  dan persetujuan.
- **Jangan membuat duplikasi** route API, service, atau tabel. Cek dulu:
  ```bash
  git grep -n "<nama-fungsi-atau-route>" -- backend/ frontend/
  ```
- **Jangan** memindahkan endpoint tanpa memeriksa semua pemanggil di frontend.
- **Jangan** mengubah bentuk response (nama field, tipe, status code) tanpa memperbarui
  frontend pada PR yang sama.
- **Jangan** melakukan refactor massal yang tidak diminta dalam satu PR.
- Jika menemukan bug di luar cakupan task: **laporkan**, jangan perbaiki diam-diam.

### 10.1 Endpoint & pemetaan yang mudah salah

- Router feedback (`/api/v1/feedback/*`) dan router admin (`/api/v1/admin/feedback*`)
  berada di file berbeda (`routers/feedback.py` vs `routers/admin.py`). Perubahan pada satu
  sisi harus memeriksa sisi lain.
- Perubahan `backend/app/routers/*.py` harus dicek terhadap `backend/app/main.py`
  (`include_router`) dan `frontend/` (pemanggil `$fetch`).

---

## 11. Testing

### 11.1 Kondisi aktual (jangan diasumsikan lebih baik dari kenyataan)

- `pytest` **tidak** dikonfigurasi sebagai test suite; tidak ada `pytest` di
  `backend/requirements.txt`.
- Ada **44 script** di `backend/scripts/test_*.py` — standalone, banyak yang membutuhkan
  server hidup / jaringan / kredensial valid.
- CI **tidak** menjalankan script tersebut.
- `frontend/package.json` **tidak** punya script `lint`, `typecheck`, atau `test`.

### 11.2 Kewajiban

- Untuk perubahan backend: jalankan minimal `ruff` (F,E9), `bandit -ll -ii`, `compileall`,
  dan script test relevan yang **tidak** membutuhkan jaringan/DB produksi.
- Untuk perubahan frontend: `vue-tsc --noEmit` dan `npm run build`.
- Untuk perubahan DB/RLS: verifikasi policy dengan query terkontrol, bukan hanya membaca SQL.
- Untuk perubahan keamanan: jalankan script security yang relevan
  (`test_security_t25.py`, `test_rate_limit_ip_security.py`, `test_weather_cache_security.py`,
  `test_csp_report_security.py`, `test_ci_tooling_pinned.py`).
- Laporkan hasil apa adanya: berapa lulus, berapa gagal, mana yang tidak dijalankan.

---

## 12. Konsistensi Toolchain

- Python: `3.13.5` (`backend/runtime.txt`). **Jangan** naik ke 3.15+ tanpa verifikasi build
  `pydantic-core` (Rust).
- `uvicorn` dipin `0.30.0` **sengaja** (bug reload Windows). Jangan upgrade tanpa menjalankan
  `python scripts/check_uvicorn_reload_fix.py` dan mendapat exit 0.
- Node: CI memakai `22`, lokal bisa berbeda (mis. 26). Nuxt 3.21 mensyaratkan
  `^20.19.0 || >=22.12.0`. Jika menambah `.nvmrc`/`engines`, samakan dengan CI.
- `package-lock.json` adalah lockfile tunggal (npm workspaces root). Jangan menghapus,
  memangkas, atau meregenerasi sebagian — CI memakai `npm ci`.
- Dependency yang di-pin (`fastapi==0.143.0`, `starlette==1.7.0`, dll.) dipin untuk alasan
  keamanan. Jangan menurunkan versi.

---

## 13. Dokumentasi

- Dokumentasi harus mencerminkan **kondisi aktual repository dan hosting**, bukan rencana.
- Jika sebuah perubahan membuat dokumentasi usang (branch, platform, jumlah migrasi,
  versi, status deployment), **perbarui dokumentasi di PR yang sama**.
- Jangan mendokumentasikan sesuatu yang belum diverifikasi sebagai fakta. Bedakan jelas
  antara "terverifikasi" dan "diasumsikan".
- Jangan membuat file instruksi agent duplikat. **`AGENTS.md` (root) adalah satu-satunya
  sumber aturan agent.** File seperti `docs/*` boleh berisi konteks proyek, tetapi tidak
  boleh mendefinisikan ulang aturan kerja.
- Tanggal "Terakhir diperbarui" pada dokumen harus diubah bila isinya diubah.

---

## 14. Rollback

| Situasi | Tindakan |
|---|---|
| Kode di `main` bermasalah | `git revert <sha>` di branch baru → PR → merge. **Bukan** reset/force-push. |
| Frontend produksi rusak | Cloudflare Pages → Deployments → pilih deployment sehat → **Rollback** |
| Backend produksi rusak | Render Dashboard → service `langkahtani-api` → **Rollbacks** (hanya 2 deploy terakhir) atau `git revert <sha>` lewat PR. Jangan ubah env var kecuali perlu. |
| Migrasi bermasalah | Forward-only: buat migrasi perbaikan baru (`058+`). Jangan `DROP`. |
| Tag rilis salah | Buat tag baru; jangan pindahkan tag yang sudah di-push. |

---

## 15. Pre-flight Checklist (sebelum menyatakan task selesai)

- [ ] Pekerjaan dilakukan di branch `feat/*` / `fix/*` / `chore/*`, bukan di `main`.
- [ ] Branch dibuat dari `main` terbaru.
- [ ] Tidak ada `.env`, secret, atau file tak dikenal di `git status`.
- [ ] Diff diperiksa: tidak ada file terhapus yang tidak direncanakan.
- [ ] Tidak ada duplikasi route/tabel/fungsi.
- [ ] Verifikasi lokal dijalankan dan hasilnya dilaporkan apa adanya.
- [ ] PR dibuat; **semua 5 required check hijau**.
- [ ] Dokumentasi diperbarui bila perilaku/branch/platform berubah.
- [ ] Tidak ada force-push, reset hard, atau bypass CI.
- [ ] Konfigurasi hosting/DB **tidak** diubah kecuali itu memang task-nya.

---

## 16. Risiko Terbuka (jangan dianggap sudah selesai)

Item berikut **belum** terselesaikan dan harus dilaporkan bila relevan dengan task:

1. **`GET /api/v1/feedback/published` mengembalikan 500** bila Supabase gagal
   (pre-existing, memengaruhi testimoni landing page). Di backend Render saat ini
   endpoint membalas 200; perbaikan degradasi anggun ada di branch
   `fix/feedback-published-degradation` (belum di-merge).
2. **Cloudflare Pages `BACKEND_URL`** sudah terverifikasi menunjuk
   `https://langkahtani-api.onrender.com` (CSP produksi & bundle memuat host ini).
3. **Status migrasi `057` di Supabase produksi belum terverifikasi** (RLS menutup
   `schema_migrations` dari anon). Jalankan `check_migrations.py` dengan service role.
4. **`www.langkahtani.web.id`** belum terverifikasi (NXDOMAIN saat audit terakhir).
5. **CI tidak menjalankan `nuxt build`** dan tidak menjalankan script test backend.
6. **`secret-scan` fail-open** terhadap error grep.
7. **`npm audit`** masih melaporkan advisory (mayoritas rantai build/dev).
8. **Tidak ada pemisahan environment Supabase** dev vs produksi.
9. **CSP masih Report-Only**, belum enforcing.
10. **Tidak ada `CODEOWNERS` / PR template** di repository.
11. **Render Free cold start** — service tidur setelah 15 menit idle (~1 menit bangun).
    Belum ada mekanisme keep-alive; pertimbangkan cron ping eksternal bila perlu.
12. **supabase-py 2.9.0 menolak key format baru (`sb_publishable_…`/`sb_secret_…`)** —
    backend masih memakai legacy key (`eyJ…`, pensiun awal 2027). Perlu PR terpisah
    untuk upgrade supabase-py ≥ 2.18.1 sebelum migrasi key.

---

## 17. Ringkasan Satu Paragraf

`main` adalah satu-satunya branch permanen, production frontend, dan sumber kebenaran —
selalu dilindungi PR + 5 required check. Semua pekerjaan dimulai dari branch
`feat/*`, `fix/*`, atau `chore/*` yang dibuat dari `main` terbaru, divalidasi lokal,
di-push, lalu masuk lewat PR dengan diff yang diperiksa. Frontend ter-deploy otomatis ke
Cloudflare Pages saat merge ke `main`; backend ter-deploy otomatis ke Render Free saat
merge ke `main`. Database hanya berubah lewat migrasi append-only yang idempotent
dan tercatat di `schema_migrations`, dengan RLS dan ownership tetap ditegakkan. Jangan
pernah bypass CI, force-push, reset hard, menghapus fitur tanpa analisis, menduplikasi API
atau tabel, atau mengubah produksi tanpa validasi.
