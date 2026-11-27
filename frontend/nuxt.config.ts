// https://nuxt.com/docs/api/configuration/nuxt-config
import { fileURLToPath } from 'node:url'

// Akar project ini (frontend/) dan akar repo (monorepo npm workspaces).
// PENTING: dependency di-hoist ke <repo>/node_modules, sedangkan Vite 8 hanya
// mengizinkan akses /@fs/ di dalam project root -> modul Nuxt DevTools
// (node_modules/@nuxt/devtools/dist/runtime/plugins/view/client.js) dibalas
// 403 Forbidden sehingga panel DevTools gagal load. Kedua path diizinkan
// agar Vite boleh menyajikan modul dari node_modules root repo.
// Hanya berlaku untuk dev server; build produksi tidak terpengaruh.
const projectDir = fileURLToPath(new URL('.', import.meta.url))
const repoDir = fileURLToPath(new URL('..', import.meta.url))

// [T25 lanjutan] CSP Report-Only: baseline INKLUSIF yang mencerminkan
// kebutuhan nyata app hari ini — TIDAK memblokir apa pun (semua pelanggaran
// hanya dilaporkan ke backend untuk tuning). report-uri menunjuk ke endpoint
// /api/v1/security/csp-report di backend (URL absolut karena halaman disajikan
// Nitro, bukan backend). Saat laporan stabil & noise minim, langkah berikutnya
// adalah menguji enforcement (rename header -> Content-Security-Policy)
// dengan hash/nonce untuk inline script Nuxt.
const backendUrlForCsp = (process.env.BACKEND_URL || 'http://localhost:8000').replace(/\/$/, '')

// Domain remote yang boleh dioptimasi IPX (<NuxtImg>): host Supabase Storage
// tempat foto dokumentasi pertumbuhan/panen disimpan. Aman bila env kosong.
const imageRemoteDomains: string[] = (() => {
  const domains: string[] = []
  try {
    if (process.env.SUPABASE_URL) domains.push(new URL(process.env.SUPABASE_URL).hostname)
  } catch {
    /* URL tidak valid -> lewati, gambar remote cukup diizinkan lewat config */
  }
  return domains
})()
const cspReportOnly = [
  "default-src 'self'",
  // Nuxt/Vite: inline module script + eval (dev) — di Report-Only ini hanya
  // jadi data pengukuran berapa banyak inline/eval yang dipakai.
  "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
  // Inline style Nuxt (Tailwind utility) + Google Fonts CSS.
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' data: https://fonts.gstatic.com",
  // Foto tanaman (Supabase Storage plant-scans, public bucket), data: URL
  // untuk placeholder, leaflet marker inline.
  "img-src 'self' data: blob: https://*.supabase.co https://*.supabase.in",
  "media-src 'self' blob:",
  // Backend API (chat SSE, health scan, roadmap), Supabase (REST/Auth/
  // Realtime WebSocket), Open-Meteo (cuaca), tile OpenStreetMap (peta).
  "connect-src 'self' " + backendUrlForCsp +
    " https://*.supabase.co wss://*.supabase.co https://*.supabase.in wss://*.supabase.in" +
    " https://api.open-meteo.com https://*.openstreetmap.org",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
  // Laporan dikirim via report-uri (report-uri didukung luas; Reporting API
  // butuh endpoint same-origin — tidak dipakai agar lintas-origin dev OK).
  `report-uri ${backendUrlForCsp}/api/v1/security/csp-report`,
].join('; ')

export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },

  vite: {
    server: {
      fs: {
        allow: [projectDir, repoDir],
      },
    },
  },

  modules: [
    '@nuxtjs/tailwindcss',
    '@nuxtjs/google-fonts',
    '@nuxtjs/supabase',
    '@nuxt/image',
  ],

  // [T30] Optimasi gambar ilustrasi fase & foto dokumentasi pertumbuhan.
  // Provider IPX (bawaan) + sharp: konversi WebP on-the-fly, quality 80
  // (bukan diklaim otomatis AVIF - format menyesuaikan permintaan), dimensi
  // eksplisit lewat props width/height di <NuxtImg> supaya tidak ada layout
  // shift. Foto pengguna dari Supabase Storage diizinkan sebagai domain
  // remote; gambar lokal (public/) dilayani lewat /_ipx/ same-origin.
  image: {
    provider: 'ipx',
    format: ['webp'],
    quality: 80,
    domains: imageRemoteDomains,
    ipx: {
      // Cache hasil konversi agar tidak memproses ulang tiap render.
      maxAge: 60 * 60 * 24 * 7,
    },
  },

  components: [
    {
      path: '~/components',
      pathPrefix: false,
    },
  ],

  // [T22 §5/§15] Satu entry CSS saja: file main.css (berisi @tailwind +
  // kustom) dipakai BAIK sebagai `css:` maupun sebagai inject bawaan module
  // @nuxtjs/tailwindcss -> Tailwind di-compile DUA KALI dan dua-duanya
  // ter-inline ke HTML SSR (blok 75 KB + 79 KB, 1092 rule identik).
  // Dengan cssPath, module memakai file yang sama -> compile tunggal.
  tailwindcss: {
    cssPath: '~/assets/css/main.css',
  },

  googleFonts: {
    families: {
      // [T22 §14] Hanya weight yang benar-benar dipakai (400/500/600/700).
      // Weight 800 tidak ada satu pun pemakaiannya (font-extrabold = 0).
      'Plus Jakarta Sans': [400, 500, 600, 700],
      'Inter': [400, 500, 600, 700],
    },
    display: 'swap',
    preload: true,
  },

  runtimeConfig: {
    supabaseUrl: process.env.SUPABASE_URL,
    supabaseKey: process.env.SUPABASE_KEY,
    public: {
      supabaseUrl: process.env.SUPABASE_URL,
      supabaseKey: process.env.SUPABASE_KEY,
      // '' = tidak di-set -> plugin backend-url.client.ts mengisi dari host
      // halaman (localhost / IP LAN / domain) + port 8000, agar tetap benar
      // ketika dibuka dari perangkat lain. Isi BACKEND_URL di .env untuk
      // menimpanya (wajib untuk produksi / port backend yang berbeda).
      backendUrl: process.env.BACKEND_URL || '',
      // Base URL absolut untuk meta Open Graph (og:url, og:image).
      // Diambil dari SITE_URL yang sudah ada di .env.
      siteUrl: process.env.SITE_URL || 'https://langkahtani.com',
    },
  },

  supabase: {
    // Cookie sesi Supabase (dikelola oleh @supabase/ssr di browser & server).
    // CATATAN ARSITEKTUR KEAMANAN:
    // 1. `httpOnly`: HARUS false (default @supabase/ssr). Client browser membaca
    //    dan menulis cookie sesi via document.cookie (createBrowserClient). Jika
    //    diset true, JavaScript browser tidak dapat membaca session token, memutus
    //    login client-side, auth state listener, dan token refresh.
    // 2. `secure`: Aktif (true) di production (HTTPS di langkahtani.com) ATAU bila
    //    SITE_URL berawalan https://. Di development HTTP (localhost / IP LAN)
    //    dinonaktifkan (false) karena browser menolak cookie Secure dari origin non-HTTPS.
    // 3. `sameSite`: 'lax' — wajib agar callback OAuth Google (/auth/callback)
    //    dan navigasi top-level dapat mengirimkan cookie sesi tanpa terblokir.
    cookieOptions: {
      maxAge: 60 * 60 * 8,
      sameSite: 'lax',
      secure: process.env.NODE_ENV === 'production' || !!process.env.SITE_URL?.startsWith('https://'),
    },
    redirectOptions: {
      login: '/auth',
      callback: '/auth/callback',
      include: ['/dashboard', '/onboarding'],
      exclude: ['/', '/auth', '/auth/verify'],
      cookieRedirect: false,
    },
  },

  // [T25 §12] Security header untuk HALAMAN (diterapkan Nitro, kompatibel
  // dengan OAuth callback & Supabase — tidak ada CSP ketat agar alur login,
  // SSE chat, dan inline style Nuxt tidak terganggu):
  //   - nosniff            : cegah interpretasi MIME keliru
  //   - X-Frame-Options    : cegah clickjacking (SAMEORIGIN — app tidak
  //                          pernah di-embed di domain lain)
  //   - Referrer-Policy    : kirim origin saja ke cross-origin
  //   - Permissions-Policy : izin minimum — geolocation & camera=(self)
  //                          (dipakai onboarding/LocationMap & input capture
  //                          foto), sisanya nonaktif (mic, payment, USB, dll.)
  //   - CSP Report-Only    : baseline inklusif (lihat cspReportOnly() di atas)
  //                          — semua pelanggaran hanya DILAPORKAN, tidak ada
  //                          pemblokiran; endpoint: /api/v1/security/csp-report
  //   (HSTS sengaja TIDAK ditambahkan di sini — lihat laporan T25 §12:
  //    butuh HTTPS aktif di domain produksi dengan cakupan subdomain
  //    terverifikasi)
  routeRules: {
    '/**': {
      headers: {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'SAMEORIGIN',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'Permissions-Policy': 'geolocation=(self), camera=(self), microphone=(), payment=(), usb=(), magnetometer=(), gyroscope=(), accelerometer=()',
        'Content-Security-Policy-Report-Only': cspReportOnly,
      },
    },
  },

  app: {
    head: {
      title: 'LangkahTani - Pemandu Bertani Berbasis AI',
      htmlAttrs: {
        lang: 'id',
      },
      meta: [
        { charset: 'utf-8' },
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'Platform pemandu bertani berbasis AI untuk petani pemula dan urban farmer.' },
        { name: 'theme-color', content: '#1E4620' },
        // Open Graph default (halaman yang punya useSeoMeta sendiri akan menimpa)
        { property: 'og:site_name', content: 'LangkahTani' },
        { property: 'og:type', content: 'website' },
        { property: 'og:title', content: 'LangkahTani - Pemandu Bertani Berbasis AI' },
        { property: 'og:description', content: 'Platform pemandu bertani berbasis AI untuk petani pemula dan urban farmer.' },
        { property: 'og:image', content: '/images/og-default.png' },
        { name: 'twitter:card', content: 'summary_large_image' },
      ],
      link: [
        { rel: 'icon', type: 'image/png', sizes: '16x16', href: '/favicon-16x16.png' },
        { rel: 'icon', type: 'image/png', sizes: '32x32', href: '/favicon-32x32.png' },
        { rel: 'icon', type: 'image/png', sizes: '192x192', href: '/favicon.png' },
        { rel: 'shortcut icon', type: 'image/x-icon', href: '/favicon.ico' },
        { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' },
        // [T22 §4] Leaflet CSS TIDAK lagi global: hanya LocationMap yang
        // membutuhkan (JS-nya sudah lazy) — lihat components/dashboard/LocationMap.vue.
      ],
    },
  },
})
