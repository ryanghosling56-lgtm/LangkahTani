/**
 * [Akses LAN] Koreksi base URL backend HANYA di browser.
 *
 * Masalah yang diperbaiki: `runtimeConfig.public.backendUrl` default-nya
 * "http://localhost:8000". Angka itu benar HANYA di komputer server. Saat
 * halaman dibuka dari perangkat lain lewat IP LAN (HP / laptop lain),
 * "localhost" menunjuk perangkat ITU sendiri -> koneksi ditolak dan
 * `forgot-password` (serta panggilan API lain) gagal dengan pesan:
 *   [POST] "http://localhost:8000/...": <no response> Failed to fetch
 *
 * Strategi:
 *   1. BACKEND_URL di .env = sumber kebenaran (produksi / port khusus) ->
 *      plugin langsung keluar, tidak ada perubahan.
 *   2. Tanpa BACKEND_URL, pakai HOST YANG SAMA dengan halaman + port 8000:
 *      - http://localhost:3000        -> http://localhost:8000
 *      - http://10.9.210.249:3000     -> http://10.9.210.249:8000
 *      - https://langkahtani.com      -> https://langkahtani.com:8000
 *      Selama frontend & backend dijalankan di mesin yang sama, host selalu
 *      benar untuk semua perangkat yang bisa membuka halaman.
 *
 * File *.client.ts = hanya dijalankan di browser; fetch SSR (di mesin yang
 * sama dengan backend) tetap memakai localhost:8000 seperti biasa.
 */
export default defineNuxtPlugin(() => {
  const config = useRuntimeConfig()

  // Explicit BACKEND_URL menang — jangan ditimpa.
  if (String(config.public.backendUrl || '').trim()) return

  if (typeof window === 'undefined' || !window.location?.hostname) return

  config.public.backendUrl = `${window.location.protocol}//${window.location.hostname}:8000`
})
