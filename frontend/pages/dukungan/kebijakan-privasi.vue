<script setup lang="ts">
/**
 * Kebijakan Privasi — Halaman Dukungan (DRAFT)
 * ============================================================
 * Disusun dari implementasi AKTUAL: autentikasi Supabase Auth (email +
 * verifikasi), lokasi kebun (koordinat dari Pengaturan), foto tanaman
 * (Supabase Storage bucket plant-scans), data tanaman & tugas
 * (PostgreSQL dengan RLS), percakapan Chat AI (diproses backend ke
 * penyedia AI yang dikonfigurasi), cuaca Open-Meteo (berbasis koordinat).
 * Bagian retensi/hak pengguna yang memerlukan keputusan pemilik DITANDAI.
 */
import { ArrowLeft, TriangleAlert, ShieldCheck } from '@lucide/vue'

definePageMeta({ layout: 'default' })

useHead({ title: 'Kebijakan Privasi - LangkahTani' })

const siteUrl = useRuntimeConfig().public.siteUrl as string
useSeoMeta({
  title: 'Kebijakan Privasi - LangkahTani',
  description:
    'Kebijakan privasi LangkahTani: data yang diproses, tujuannya, autentikasi email/Google, penyimpanan, dan layanan pihak ketiga.',
  ogTitle: 'Kebijakan Privasi - LangkahTani',
  ogUrl: siteUrl + '/dukungan/kebijakan-privasi',
})
useHead({
  title: 'Kebijakan Privasi - LangkahTani',
  link: [{ rel: 'canonical', href: siteUrl + '/dukungan/kebijakan-privasi' }],
})

interface Section {
  title: string
  paragraphs: string[]
  bullets?: string[]
  pendingOwner?: boolean
}

const sections: Section[] = [
  {
    title: '1. Data yang Diproses',
    paragraphs: [
      'Untuk dapat berfungsi, LangkahTani memproses jenis data berikut:',
    ],
    bullets: [
      'Data akun: email dan nama yang Anda berikan saat mendaftar — atau email, nama, dan foto profil dari akun Google Anda bila Anda memilih Masuk dengan Google.',
      'Lokasi kebun: koordinat dan nama wilayah yang Anda tentukan saat onboarding atau ubah di Pengaturan — dipakai untuk cuaca dan rekomendasi tanaman.',
      'Data tanaman dan kegiatan: jenis tanaman, media tanam, progres, tugas perawatan yang Anda tandai selesai.',
      'Foto tanaman: diunggah ketika Anda menggunakan fitur pindai/analisis kesehatan tanaman.',
      'Percakapan Chat AI: pesan teks yang Anda kirim ke asisten AI.',
      'Data teknis dasar: catatan operasional server untuk keamanan dan pemecahan masalah (tanpa mencatat kata sandi, token, atau kunci API).',
    ],
  },
  {
    title: '2. Tujuan Penggunaan',
    paragraphs: [
      'Data diproses semata untuk menyediakan dan meningkatkan layanan yang Anda minta:',
    ],
    bullets: [
      'Menyesuaikan panduan, rekomendasi tanaman, dan jadwal perawatan dengan lokasi dan kondisi Anda.',
      'Menampilkan prakiraan cuaca untuk lokasi kebun.',
      'Menganalisis foto tanaman yang Anda unggah untuk membantu deteksi masalah.',
      'Menjawab pertanyaan Anda melalui Chat AI dalam ruang lingkup pertanian dan fitur aplikasi.',
      'Menjaga keamanan akun dan mencegah penyalahgunaan.',
    ],
  },
  {
    title: '3. Autentikasi',
    paragraphs: [
      'Autentikasi dikelola oleh Supabase Auth melalui dua jalur: email + kata sandi (dengan verifikasi email), dan login Google (OAuth 2.0).',
      'Bila Anda memilih Masuk dengan Google, aplikasi menerima identitas akun Google Anda — email, nama, dan foto profil — yang dipakai semata untuk proses masuk serta menampilkan nama dan foto Anda di aplikasi. Aplikasi tidak meminta, mengakses, atau menyimpan data dari layanan Google lain (mis. Gmail, Google Drive, atau Kalender).',
      'Sesi Anda dijaga melalui token autentikasi; LangkahTani tidak pernah meminta kata sandi atau kode OTP Anda di luar halaman masuk resmi.',
    ],
  },
  {
    title: '4. Penyimpanan',
    paragraphs: [
      'Data aplikasi disimpan pada layanan basis data dan penyimpanan Supabase: data terstruktur (akun, tanaman, tugas, percakapan) di PostgreSQL, dan foto tanaman pada area penyimpanan khusus aplikasi. Setiap data hanya dapat diakses oleh pemiliknya melalui aturan akses tingkat baris (RLS) yang aktif pada tabel dan penyimpanan.',
    ],
  },
  {
    title: '5. Pemrosesan oleh Pihak Ketiga',
    paragraphs: [
      'Untuk menyediakan sebagian fitur, data tertentu diproses oleh layanan pihak ketiga berikut:',
    ],
    bullets: [
      'Supabase — autentikasi, basis data, dan penyimpanan foto.',
      'Penyedia AI (Google Gemini, Groq, dan/atau OpenRouter, sesuai konfigurasi) — pesan Chat AI dan foto yang Anda kirim untuk analisis diproses untuk menghasilkan jawaban.',
      'Open-Meteo — prakiraan cuaca berdasarkan koordinat lokasi kebun (tanpa data akun).',
      'Nominatim (OpenStreetMap) — menerjemahkan koordinat menjadi nama wilayah untuk ditampilkan di widget cuaca.',
    ],
  },
  {
    title: '6. Keamanan',
    paragraphs: [
      'LangkahTani menerapkan sejumlah lapisan keamanan, di antaranya: verifikasi token untuk seluruh akses data pengguna, aturan akses tingkat baris pada database, pembatasan jumlah permintaan (rate limiting), penyimpanan terenkripsi untuk kredensial layanan pihak ketiga di sisi backend, serta penyensoran otomatis kredensial dari catatan operasional.',
      'Namun, tidak ada sistem yang sepenuhnya bebas risiko. Mohon segera ubah kata sandi Anda bila mencurigai akun Anda tidak aman.',
    ],
  },
  {
    title: '7. Cookie',
    paragraphs: [
      'LangkahTani menggunakan cookie yang diperlukan untuk mempertahankan sesi masuk Anda. Saat ini tidak ada cookie iklan atau pelacakan pihak ketiga yang dipasang oleh aplikasi.',
    ],
  },
  {
    title: '8. Retensi & Penghapusan Data',
    paragraphs: [
      'Ketentuan berapa lama data disimpan setelah akun dihapus atau tidak aktif, serta mekanisme penghapusan akun mandiri, memerlukan keputusan pemilik proyek dan akan dilengkapi di bagian ini.',
    ],
    pendingOwner: true,
  },
  {
    title: '9. Hak Pengguna',
    paragraphs: [
      'Mekanisme resmi untuk meminta akses, koreksi, atau penghapusan data Anda (termasuk riwayat percakapan AI dan foto) menunggu penetapan kanal resmi oleh pemilik proyek — lihat halaman Kontak.',
    ],
    pendingOwner: true,
  },
  {
    title: '10. Perubahan Kebijakan',
    paragraphs: [
      'Kebijakan ini dapat diperbarui sewaktu-waktu. Versi terbaru selalu tersedia di halaman ini.',
    ],
  },
]
</script>

<template>
  <div>
    <!-- Header halaman -->
    <section class="bg-gradient-to-b from-mint to-surface section-eco">
      <div class="container-eco">
        <NuxtLink
          to="/"
          class="inline-flex items-center gap-1.5 text-sm text-slate hover:text-forest-600 transition-colors duration-200 mb-6"
        >
          <ArrowLeft :size="16" />
          Kembali ke Beranda
        </NuxtLink>
        <h1 class="text-charcoal mb-3">Kebijakan Privasi</h1>
        <p class="text-slate max-w-2xl leading-relaxed">
          Jenis data yang diproses LangkahTani, tujuannya, dan layanan pihak
          ketiga yang terlibat — disusun sesuai implementasi nyata aplikasi.
        </p>
        <div class="mt-6">
          <DukunganNav />
        </div>
      </div>
    </section>

    <section class="bg-white section-eco">
      <div class="container-eco max-w-3xl">
        <!-- Penanda draft -->
        <div class="flex items-start gap-3 bg-amber-50 border border-amber-200 rounded-2xl p-5 mb-10">
          <TriangleAlert :size="20" class="text-amber-600 shrink-0 mt-0.5" />
          <div class="text-sm text-amber-800 leading-relaxed">
            <p class="font-semibold mb-1">Dokumen Draft — Perlu Konfirmasi Pemilik Proyek</p>
            <p>
              Halaman ini disusun dari penerapan nyata aplikasi, namun
              <strong>belum merupakan dokumen privasi final</strong>. Bagian
              yang memerlukan keputusan pemilik (retensi data, hak pengguna)
              ditandai khusus. Klaim keamanan di halaman ini hanya mencerminkan
              mekanisme yang benar-benar diterapkan, tanpa jaminan tambahan.
            </p>
          </div>
        </div>

        <!-- Ringkasan singkat -->
        <div class="flex items-start gap-3 bg-mint rounded-2xl p-5 mb-10">
          <ShieldCheck :size="20" class="text-forest-600 shrink-0 mt-0.5" />
          <p class="text-sm text-slate leading-relaxed">
            <span class="font-semibold text-charcoal">Ringkasan:</span>
            LangkahTani hanya memproses data yang Anda berikan dan data yang
            dibutuhkan untuk fitur yang Anda pakai. Lokasi, foto, dan
            percakapan AI tidak dibagikan untuk iklan. Foto dan percakapan
            diproses oleh penyedia AI yang dipakai aplikasi agar fitur
            analisis dan Chat AI dapat berfungsi.
          </p>
        </div>

        <!-- Isi kebijakan -->
        <div class="space-y-8">
          <article
            v-for="section in sections"
            :key="section.title"
            :class="section.pendingOwner ? 'bg-amber-50/60 border border-amber-200 rounded-2xl p-6' : ''"
          >
            <h2 class="text-lg font-semibold text-charcoal mb-3">
              {{ section.title }}
              <span
                v-if="section.pendingOwner"
                class="ml-2 align-middle text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 bg-amber-100 text-amber-700 rounded-full"
              >
                Menunggu Konfirmasi
              </span>
            </h2>
            <p
              v-for="(p, i) in section.paragraphs"
              :key="i"
              class="text-sm text-slate leading-relaxed mb-3"
            >
              {{ p }}
            </p>
            <ul v-if="section.bullets" class="space-y-2">
              <li
                v-for="(b, i) in section.bullets"
                :key="i"
                class="flex items-start gap-2 text-sm text-slate"
              >
                <span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-forest-500 shrink-0" />
                {{ b }}
              </li>
            </ul>
          </article>
        </div>

        <!-- Navigasi silang -->
        <div class="mt-12 pt-8 border-t border-gray-100">
          <p class="text-sm text-slate mb-4">Dokumen lain:</p>
          <div class="flex flex-wrap gap-3 text-sm">
            <NuxtLink to="/dukungan/syarat-ketentuan" class="text-forest-600 hover:underline">
              Syarat &amp; Ketentuan
            </NuxtLink>
            <NuxtLink to="/dukungan/faq" class="text-forest-600 hover:underline">
              FAQ
            </NuxtLink>
            <NuxtLink to="/dukungan/kontak" class="text-forest-600 hover:underline">
              Kontak
            </NuxtLink>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
