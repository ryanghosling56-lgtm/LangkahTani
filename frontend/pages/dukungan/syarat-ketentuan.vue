<script setup lang="ts">
/**
 * Syarat dan Ketentuan — Halaman Dukungan (DRAFT)
 * ============================================================
 * Disusun dari implementasi AKTUAL aplikasi (alur akun Supabase Auth,
 * fitur Chat AI, cuaca Open-Meteo, dll). Bagian yang memerlukan
 * keputusan/identitas pemilik proyek (badan hukum, hukum yang berlaku,
 * kontak resmi, ketentuan pembayaran masa depan) DITANDAI eksplisit
 * dan TIDAK dianggap final sampai dikonfirmasi pemilik proyek.
 */
import { ArrowLeft, Scale, TriangleAlert } from '@lucide/vue'

definePageMeta({ layout: 'default' })

useHead({ title: 'Syarat dan Ketentuan - LangkahTani' })

const siteUrl = useRuntimeConfig().public.siteUrl as string
useSeoMeta({
  title: 'Syarat dan Ketentuan - LangkahTani',
  description:
    'Syarat dan ketentuan penggunaan LangkahTani: ketentuan akun, pembatasan layanan, sifat informasi dan jawaban AI.',
  ogTitle: 'Syarat dan Ketentuan - LangkahTani',
  ogUrl: siteUrl + '/dukungan/syarat-ketentuan',
})
useHead({
  title: 'Syarat dan Ketentuan - LangkahTani',
  link: [{ rel: 'canonical', href: siteUrl + '/dukungan/syarat-ketentuan' }],
})

interface Section {
  title: string
  paragraphs: string[]
  bullets?: string[]
  /** true = bagian menunggu konfirmasi pemilik proyek */
  pendingOwner?: boolean
}

const sections: Section[] = [
  {
    title: '1. Penerimaan Syarat',
    paragraphs: [
      'Dengan membuat akun atau menggunakan LangkahTani, Anda dianggap telah membaca dan menyetujui syarat dan ketentuan ini. Jika Anda tidak menyetujui bagian mana pun, mohon tidak menggunakan layanan ini.',
    ],
  },
  {
    title: '2. Deskripsi Layanan',
    paragraphs: [
      'LangkahTani adalah platform pemandu bertani berbasis AI yang menyediakan, antara lain: panduan perawatan tanaman (roadmap dan tugas harian), informasi cuaca untuk lokasi kebun, modul pengetahuan bertani, serta Chat AI khusus topik pertanian dan analisis foto tanaman.',
      'LangkahTani adalah alat bantu informasi. Bukan pengganti konsultasi dengan penyuluh pertanian, ahli agronomi, atau profesional berlisensi.',
    ],
  },
  {
    title: '3. Akun Pengguna',
    paragraphs: [
      'Anda bertanggung jawab penuh atas keamanan akun Anda, termasuk kerahasiaan kata sandi. Informasi yang Anda berikan saat mendaftar harus benar.',
      'Akun dapat dibuat dengan email + kata sandi atau melalui Masuk dengan Google (OAuth 2.0). Untuk akun Google, pengaturan kata sandi dan keamanan akun dikelola pada akun Google Anda.',
      'Jangan membagikan kredensial akun Anda. Aktivitas yang terjadi melalui akun Anda menjadi tanggung jawab Anda.',
    ],
  },
  {
    title: '4. Penggunaan yang Diizinkan',
    paragraphs: [
      'Anda setuju menggunakan LangkahTani untuk tujuan yang sah dan berkaitan dengan kegiatan bertani dan pengelolaan tanaman.',
    ],
    bullets: [
      'Menggunakan Chat AI dalam ruang lingkup pertanian, tanaman, dan fitur aplikasi.',
      'Mengunggah foto tanaman yang menjadi hak Anda atau yang Anda miliki izinnya.',
      'Menjadikan panduan AI sebagai bahan pertimbangan, bukan satu-satunya dasar keputusan.',
    ],
  },
  {
    title: '5. Pembatasan Layanan',
    paragraphs: [
      'Anda tidak boleh:',
    ],
    bullets: [
      'Menyalahgunakan layanan untuk hal yang melanggar hukum yang berlaku.',
      'Mencoba menembus, membebani, atau mengganggu keamanan dan ketersediaan layanan.',
      'Mengunggah konten yang melanggar hak pihak lain.',
      'Menggunakan instruksi atau manipulasi untuk mengubah batasan keamanan sistem (termasuk memaksa AI keluar dari ruang lingkupnya).',
    ],
  },
  {
    title: '6. Sifat Informasi dan Jawaban AI',
    paragraphs: [
      'Informasi pertanian, cuaca, dan jawaban Chat AI disediakan "sebagaimana adanya" untuk membantu Anda. Kondisi setiap lahan dan tanaman berbeda, sehingga hasilnya dapat beragam.',
      'Anda tetap bertanggung jawab atas keputusan pertanian yang Anda ambil berdasarkan informasi di LangkahTani.',
    ],
  },
  {
    title: '7. Ketersediaan Layanan',
    paragraphs: [
      'Kami berupaya menjaga layanan tetap tersedia, namun dapat terjadi gangguan teknis, pemeliharaan, atau ketergantungan pada layanan pihak ketiga (basis data, penyedia AI, penyedia cuaca). Layanan dapat diperbarui dari waktu ke waktu.',
    ],
  },
  {
    title: '8. Perubahan Ketentuan',
    paragraphs: [
      'Ketentuan ini dapat diperbarui sewaktu-waktu. Versi terbaru akan selalu tersedia di halaman ini. Penggunaan layanan setelah perubahan berarti Anda menerima versi terbaru.',
    ],
  },
  {
    title: '9. Informasi Pemilik & Hukum yang Berlaku',
    paragraphs: [
      'Identitas penyelenggara layanan, domisili hukum, serta hukum yang berlaku atas ketentuan ini memerlukan konfirmasi pemilik proyek dan akan melengkapi halaman ini sebelum dianggap dokumen final.',
    ],
    pendingOwner: true,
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
        <h1 class="text-charcoal mb-3">Syarat dan Ketentuan</h1>
        <p class="text-slate max-w-2xl leading-relaxed">
          Aturan penggunaan layanan LangkahTani — disusun berdasarkan
          fitur yang benar-benar tersedia di aplikasi.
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
              Halaman ini disusun otomatis dari implementasi aplikasi dan
              <strong>belum merupakan dokumen hukum final</strong>. Bagian yang
              memerlukan keputusan pemilik proyek ditandai secara khusus.
              Jangan menganggap isinya sebagai nasihat hukum.
            </p>
          </div>
        </div>

        <!-- Isi ketentuan -->
        <div class="space-y-8">
          <article
            v-for="section in sections"
            :key="section.title"
            :class="section.pendingOwner ? 'bg-amber-50/60 border border-amber-200 rounded-2xl p-6' : ''"
          >
            <h2 class="flex items-center gap-2 text-lg font-semibold text-charcoal mb-3">
              <Scale v-if="section.pendingOwner" :size="16" class="text-amber-600" />
              {{ section.title }}
              <span
                v-if="section.pendingOwner"
                class="ml-2 text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 bg-amber-100 text-amber-700 rounded-full"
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
            <NuxtLink to="/dukungan/kebijakan-privasi" class="text-forest-600 hover:underline">
              Kebijakan Privasi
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
