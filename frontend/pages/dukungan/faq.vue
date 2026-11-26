<script setup lang="ts">
/**
 * FAQ — Halaman Dukungan
 * Pertanyaan umum disusun dari perilaku AKTUAL aplikasi (alur daftar,
 * onboarding, tugas harian, Pengetahuan, Chat AI, cuaca). Tanpa klaim
 * yang belum didukung implementasi.
 */
import { ArrowLeft, ChevronRight } from '@lucide/vue'

definePageMeta({ layout: 'default' })

useHead({ title: 'FAQ - LangkahTani' })

const siteUrl = useRuntimeConfig().public.siteUrl as string
useSeoMeta({
  title: 'FAQ - LangkahTani',
  description:
    'Pertanyaan umum LangkahTani: pendaftaran, login email/Google, onboarding, tanaman, tugas perawatan, Pengetahuan, Chat AI, dan cuaca.',
  ogTitle: 'FAQ - LangkahTani',
  ogUrl: siteUrl + '/dukungan/faq',
})
useHead({
  title: 'FAQ - LangkahTani',
  link: [{ rel: 'canonical', href: siteUrl + '/dukungan/faq' }],
})

interface FaqGroup {
  title: string
  items: { q: string; a: string }[]
}

const groups: FaqGroup[] = [
  {
    title: 'Akun & Akses',
    items: [
      {
        q: 'Apa itu LangkahTani?',
        a: 'LangkahTani adalah platform pemandu bertani berbasis AI untuk petani pemula dan urban farmer. Aplikasi ini membantu membuat jadwal perawatan tanaman, memberikan panduan langkah demi langkah, mendiagnosis kesehatan tanaman dari foto, dan menyajikan informasi cuaca untuk lokasi kebun Anda.',
      },
      {
        q: 'Berapa biaya menggunakan LangkahTani?',
        a: 'Saat ini LangkahTani dapat digunakan secara gratis. Tidak ada paket berbayar yang ditawarkan di dalam aplikasi.',
      },
      {
        q: 'Bagaimana cara mendaftar?',
        a: 'Daftar melalui halaman Masuk dengan email dan kata sandi, atau gunakan tombol "Masuk dengan Google" (OAuth 2.0 melalui Supabase Auth). Jika mendaftar dengan email, Anda perlu memverifikasi email sesuai tautan yang dikirim ke kotak masuk Anda, lalu melanjutkan ke proses pengaturan awal (onboarding).',
      },
      {
        q: 'Apa data Google yang digunakan saat Masuk dengan Google?',
        a: 'Saat Anda memilih Masuk dengan Google, aplikasi menerima identitas akun Google Anda (email, nama, dan foto profil) melalui Supabase Auth semata untuk proses masuk dan menampilkan nama/foto Anda di aplikasi. Aplikasi tidak meminta akses ke layanan Google lainnya (Gmail, Drive, dll.).',
      },
      {
        q: 'Saya lupa kata sandi. Bagaimana?',
        a: 'Gunakan fitur "Lupa Kata Sandi" di halaman masuk. Masukkan email terdaftar dan ikuti instruksi pengaturan ulang yang dikirim ke email Anda. Untuk akun yang mendaftar dengan Google, kata sandi diatur pada akun Google Anda.',
      },
      {
        q: 'Di perangkat apa saja LangkahTani bisa dibuka?',
        a: 'LangkahTani berjalan di peramban (browser) — dapat diakses dari ponsel maupun komputer, tanpa perlu instalasi aplikasi.',
      },
    ],
  },
  {
    title: 'Onboarding & Lokasi',
    items: [
      {
        q: 'Apa itu onboarding dan mengapa perlu dilakukan?',
        a: 'Onboarding mengatur lokasi kebun, jenis media tanam (pot, tanah langsung, atau hidroponik), dan preferensi Anda. Data ini dipakai untuk merekomendasikan tanaman yang sesuai dan menyesuaikan jadwal perawatan dengan cuaca di lokasi Anda.',
      },
      {
        q: 'Bagaimana jika lokasi saya berubah?',
        a: 'Ubah lokasi melalui menu Pengaturan. Data cuaca dan jadwal tugas akan mengikuti koordinat lokasi terbaru Anda.',
      },
      {
        q: 'Apakah lokasi saya dilacak terus-menerus?',
        a: 'Tidak. Lokasi hanya digunakan saat Anda menentukannya (melalui deteksi browser pada saat pengaturan atau pencarian manual). LangkahTani tidak melacak lokasi Anda secara berkelanjutan.',
      },
    ],
  },
  {
    title: 'Tanaman & Tugas Perawatan',
    items: [
      {
        q: 'Bagaimana daftar tanaman ditentukan?',
        a: 'Rekomendasi tanaman disesuaikan dengan lokasi, kondisi cuaca, dan media tanam yang Anda pilih saat onboarding.',
      },
      {
        q: 'Dari mana tugas harian berasal?',
        a: 'Setiap tanaman memiliki roadmap perawatan berdasarkan fase tumbuhnya. Dari roadmap itu dibuat tugas harian (menyiram, memupuk, memeriksa, dan sebagainya) yang dapat Anda tandai selesai.',
      },
      {
        q: 'Mengapa tugas penyiraman kadang dilewati otomatis?',
        a: 'Berdasarkan prakiraan cuaca, tugas penyiraman dapat dilewati otomatis saat hujan diperkirakan terjadi — untuk menghindari penyiraman berlebih yang merusak akar. Saat cuaca berubah menjadi cerah, tugas yang terlewat akan dilepas kembali.',
      },
      {
        q: 'Apa fitur "Kebun Saya"?',
        a: 'Kebun Saya menampilkan daftar tanaman Anda beserta progres tumbuh, fase saat ini, dan sisa waktu menuju panen.',
      },
    ],
  },
  {
    title: 'Pengetahuan',
    items: [
      {
        q: 'Apa itu Pengetahuan LangkahTani?',
        a: 'Modul Pengetahuan berisi artikel edukasi bertani dan Buku Panduan Tanaman (ensiklopedia per tanaman berisi langkah budidaya). Halaman publiknya dapat dilihat tanpa login, sedangkan konten penuh memerlukan masuk ke akun.',
      },
      {
        q: 'Apakah isi Pengetahuan bisa diandalkan sepenuhnya?',
        a: 'Konten Pengetahuan disusun sebagai panduan umum untuk membantu pemula. Selalu pertimbangkan kondisi spesifik lahan atau tanaman Anda; untuk kasus serius (wabah hama luas, kerugian besar), konsultasikan juga dengan penyuluh atau ahli pertanian setempat.',
      },
    ],
  },
  {
    title: 'Chat AI',
    items: [
      {
        q: 'Apa fungsi Chat AI di LangkahTani?',
        a: 'Chat AI adalah asisten khusus pertanian untuk LangkahTani: tanya seputar perawatan tanaman, hama dan penyakit, pemupukan, penyiraman, cuaca untuk kegiatan bertani, serta cara menggunakan fitur aplikasi. Anda juga bisa mengirim foto tanaman untuk dibantu menganalisis kondisinya.',
      },
      {
        q: 'Mengapa pertanyaan di luar topik pertanian dijawab dengan penolakan?',
        a: 'Chat AI dirancang sebagai asisten khusus LangkahTani, sehingga hanya melayani pertanyaan yang relevan dengan pertanian, tanaman, dan fitur aplikasi. Pertanyaan di luar ruang lingkup itu akan dijawab dengan sopan dan diarahkan kembali ke topik yang bisa dibantu.',
      },
      {
        q: 'Apakah jawaban AI selalu benar?',
        a: 'Tidak. Jawaban AI adalah bantuan berbasis informasi umum dan bisa keliru. Gunakan sebagai panduan awal, lalu verifikasi dengan sumber tepercaya untuk keputusan penting.',
      },
    ],
  },
  {
    title: 'Cuaca',
    items: [
      {
        q: 'Dari mana data cuaca berasal?',
        a: 'Data cuaca diambil dari layanan Open-Meteo berdasarkan koordinat lokasi kebun Anda, mencakup prakiraan suhu, hujan, angin, dan kondisi cuaca.',
      },
      {
        q: 'Apa arti "jadwal hujan" pada widget cuaca?',
        a: 'Jadwal hujan adalah rentang jam hari ini yang berpotensi menurunkan hujan (berdasarkan data per jam). Informasi ini dipakai widget untuk menampilkan perkiraan waktu hujan, terpisah dari kondisi cuaca saat ini.',
      },
      {
        q: 'Mengapa cuaca di widget berbeda dari aplikasi cuaca lain?',
        a: 'Prakiraan cuaca bersifat estimasi dan setiap layanan dapat berbeda sumber modelnya. Widget LangkahTani mengikuti data Open-Meteo untuk koordinat lokasi kebun Anda.',
      },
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
        <h1 class="text-charcoal mb-3">Pertanyaan Umum (FAQ)</h1>
        <p class="text-slate max-w-2xl leading-relaxed">
          Jawaban atas pertanyaan yang paling sering diajukan seputar akun,
          onboarding, pengelolaan tanaman, Chat AI, dan cuaca di LangkahTani.
        </p>
        <div class="mt-6">
          <DukunganNav />
        </div>
      </div>
    </section>

    <!-- Daftar FAQ -->
    <section class="bg-white section-eco">
      <div class="container-eco max-w-3xl">
        <div v-for="group in groups" :key="group.title" class="mb-12 last:mb-0">
          <h2 class="text-xl font-display font-bold text-charcoal mb-5">
            {{ group.title }}
          </h2>
          <div class="space-y-4">
            <details
              v-for="item in group.items"
              :key="item.q"
              class="group bg-surface rounded-2xl border border-gray-100 open:shadow-eco-sm transition-shadow duration-200"
            >
              <summary class="flex items-center justify-between gap-4 cursor-pointer select-none px-5 py-4 text-sm font-semibold text-charcoal list-none [&::-webkit-details-marker]:hidden">
                {{ item.q }}
                <ChevronRight
                  :size="16"
                  class="text-slate shrink-0 transition-transform duration-200 group-open:rotate-90"
                />
              </summary>
              <p class="px-5 pb-5 text-sm text-slate leading-relaxed">
                {{ item.a }}
              </p>
            </details>
          </div>
        </div>

        <!-- Navigasi silang -->
        <div class="mt-12 pt-8 border-t border-gray-100">
          <p class="text-sm text-slate mb-4">
            Masih ada pertanyaan lain? Lihat juga:
          </p>
          <div class="flex flex-wrap gap-3 text-sm">
            <NuxtLink to="/dukungan/syarat-ketentuan" class="text-forest-600 hover:underline">
              Syarat &amp; Ketentuan
            </NuxtLink>
            <NuxtLink to="/dukungan/kebijakan-privasi" class="text-forest-600 hover:underline">
              Kebijakan Privasi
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
