<script setup lang="ts">
/**
 * Bantuan — Halaman Dukungan
 * Panduan penggunaan LangkahTani langkah demi langkah + solusi masalah
 * umum yang dirujuk ke halaman/fitur terkait. Semua isinya mengikuti
 * perilaku aplikasi yang benar-benar ada (tidak mengarang fitur).
 */
import {
  ArrowLeft,
  BookOpen,
  ChevronRight,
  LifeBuoy,
  MessageCircleQuestion,
  Rocket,
  Wrench,
  Mail,
  MapPin,
  CloudRain,
  MessageSquare,
} from '@lucide/vue'
import type { Component } from 'vue'

definePageMeta({ layout: 'default' })

useHead({ title: 'Bantuan - LangkahTani' })

const siteUrl = useRuntimeConfig().public.siteUrl as string
useSeoMeta({
  title: 'Bantuan - LangkahTani',
  description:
    'Panduan penggunaan LangkahTani dan solusi masalah umum: akun, onboarding, tanaman, tugas, cuaca, dan Chat AI.',
  ogTitle: 'Bantuan - LangkahTani',
  ogUrl: siteUrl + '/dukungan/bantuan',
})
useHead({
  title: 'Bantuan - LangkahTani',
  link: [{ rel: 'canonical', href: siteUrl + '/dukungan/bantuan' }],
})

interface GuideItem {
  title: string
  body: string
  icon: Component
}

interface TroubleItem {
  problem: string
  solution: string
  link?: { label: string; to: string }
}

const guides: GuideItem[] = [
  {
    title: 'Mulai: daftar sampai onboarding',
    body: 'Buat akun dari halaman Masuk (email + kata sandi, atau Masuk dengan Google), verifikasi email bila diminta, lalu ikuti onboarding singkat untuk mengatur lokasi kebun dan media tanam.',
    icon: Rocket,
  },
  {
    title: 'Tambah & rawat tanaman',
    body: 'Dari Kebun Saya, tambahkan tanaman yang ingin dibudidayakan. LangkahTani membuatkan roadmap perawatan berbasis fase tumbuh dan tugas harian yang bisa Anda tandai selesai.',
    icon: MapPin,
  },
  {
    title: 'Manfaatkan Pengetahuan',
    body: 'Buka modul Pengetahuan untuk artikel edukasi dan Buku Panduan per tanaman. Halaman publiknya bisa dilihat tanpa login; konten penuh memerlukan akun.',
    icon: BookOpen,
  },
  {
    title: 'Tanya Chat AI',
    body: 'Gunakan Chat AI untuk pertanyaan seputar pertanian, tanaman, dan fitur aplikasi. Anda juga bisa mengirim foto tanaman untuk dibantu menganalisis kondisinya.',
    icon: MessageSquare,
  },
  {
    title: 'Pantau cuaca kebun',
    body: 'Widget cuaca menampilkan prakiraan untuk koordinat lokasi kebun Anda. Atar lokasi kebun lewat Pengaturan bila pindah tempat.',
    icon: CloudRain,
  },
]

const troubles: TroubleItem[] = [
  {
    problem: 'Email verifikasi tidak diterima',
    solution: 'Periksa folder spam/kotak masuk terkirim, pastikan alamat email benar, lalu kirim ulang verifikasi dari halaman Masuk. Jika terdaftar dengan Google, gunakan tombol Masuk dengan Google.',
  },
  {
    problem: 'Lupa kata sandi',
    solution: 'Gunakan "Lupa Kata Sandi" di halaman Masuk dan ikuti tautan pengaturan ulang yang dikirim ke email. Akun yang mendaftar via Google diatur melalui akun Google mereka.',
    link: { label: 'Halaman lupa kata sandi', to: '/auth/forgot-password' },
  },
  {
    problem: 'Tombol Masuk dengan Google tidak bisa dipakai / email sudah terdaftar',
    solution: 'Email yang sama bisa terhubung ke dua metode masuk yang berbeda. Jika terdaftar dengan email + kata sandi, gunakan cara itu — atau daftar ulang dengan Google menggunakan email berbeda.',
    link: { label: 'Lihat FAQ akun', to: '/dukungan/faq' },
  },
  {
    problem: 'Lokasi kebun salah / cuaca tidak sesuai',
    solution: 'Ubah lokasi kebun melalui menu Pengaturan. Prakiraan cuaca dan jadwal tugas akan mengikuti koordinat terbaru.',
  },
  {
    problem: 'Tugas penyiraman kok dilewati?',
    solution: 'Ini disengaja: saat hujan diperkirakan turun, tugas siram dilewati otomatis untuk menghindari penyiraman berlebih. Saat cuaca kembali cerah, tugas yang terlewat dilepas kembali.',
  },
  {
    problem: 'Chat AI menjawab dengan penolakan',
    solution: 'Chat AI dibatasi topik pertanian, tanaman, dan fitur aplikasi. Rumuskan pertanyaan dalam ruang lingkup itu; untuk diagnosa serius, verifikasi juga dengan ahli setempat.',
  },
  {
    problem: 'Halaman terasa bermasalah / fitur tidak muncul',
    solution: 'Coba muat ulang halaman, periksa koneksi internet, dan gunakan peramban modern terbaru. Jika masih bermasalah, siapkan tangkapan layar dan perangkat yang dipakai untuk laporan.',
    link: { label: 'Cara menyampaikan laporan', to: '/dukungan/kontak' },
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
        <h1 class="text-charcoal mb-3">Bantuan</h1>
        <p class="text-slate max-w-2xl leading-relaxed">
          Panduan penggunaan LangkahTani dari awal sampai mahir serta
          solusi untuk masalah yang paling sering terjadi.
        </p>
        <div class="mt-6">
          <DukunganNav />
        </div>
      </div>
    </section>

    <!-- Panduan penggunaan -->
    <section class="bg-white section-eco" aria-labelledby="panduan-heading">
      <div class="container-eco max-w-3xl">
        <div class="flex items-center gap-3 mb-8">
          <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl shrink-0">
            <Rocket :size="20" class="text-forest-600" />
          </span>
          <h2 id="panduan-heading" class="text-xl font-display font-bold text-charcoal">
            Panduan Penggunaan
          </h2>
        </div>

        <ol class="space-y-4">
          <li
            v-for="(item, i) in guides"
            :key="item.title"
            class="flex items-start gap-4 bg-surface rounded-2xl border border-gray-100 p-5"
          >
            <span class="w-8 h-8 bg-forest-600 rounded-xl flex items-center justify-center shrink-0">
              <span class="text-sm font-bold text-white">{{ i + 1 }}</span>
            </span>
            <div class="min-w-0">
              <h3 class="flex items-center gap-2 text-base font-semibold text-charcoal mb-1">
                <component :is="item.icon" :size="16" class="text-forest-600 shrink-0" />
                {{ item.title }}
              </h3>
              <p class="text-sm text-slate leading-relaxed">{{ item.body }}</p>
            </div>
          </li>
        </ol>
      </div>
    </section>

    <!-- Solusi masalah umum -->
    <section class="bg-surface section-eco" aria-labelledby="trouble-heading">
      <div class="container-eco max-w-3xl">
        <div class="flex items-center gap-3 mb-8">
          <span class="flex items-center justify-center w-10 h-10 bg-white border border-gray-100 rounded-xl shrink-0">
            <Wrench :size="20" class="text-forest-600" />
          </span>
          <h2 id="trouble-heading" class="text-xl font-display font-bold text-charcoal">
            Solusi Masalah Umum
          </h2>
        </div>

        <div class="space-y-4">
          <details
            v-for="item in troubles"
            :key="item.problem"
            class="group bg-white rounded-2xl border border-gray-100 open:shadow-eco-sm transition-shadow duration-200"
          >
            <summary class="flex items-center justify-between gap-4 cursor-pointer select-none px-5 py-4 text-sm font-semibold text-charcoal list-none [&::-webkit-details-marker]:hidden">
              {{ item.problem }}
              <ChevronRight
                :size="16"
                class="text-slate shrink-0 transition-transform duration-200 group-open:rotate-90"
              />
            </summary>
            <div class="px-5 pb-5">
              <p class="text-sm text-slate leading-relaxed">{{ item.solution }}</p>
              <NuxtLink
                v-if="item.link"
                :to="item.link.to"
                class="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-forest-600 hover:underline"
              >
                {{ item.link.label }}
              </NuxtLink>
            </div>
          </details>
        </div>
      </div>
    </section>

    <!-- Bantuan tambahan -->
    <section class="bg-white section-eco">
      <div class="container-eco max-w-3xl">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <NuxtLink
            to="/dukungan/faq"
            class="flex items-start gap-3 bg-surface rounded-2xl border border-gray-100 p-5 hover:shadow-eco-sm transition-shadow duration-200"
          >
            <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl shrink-0">
              <MessageCircleQuestion :size="20" class="text-forest-600" />
            </span>
            <span>
              <span class="block text-base font-semibold text-charcoal mb-1">Pertanyaan Umum</span>
              <span class="block text-sm text-slate leading-relaxed">
                Jawaban ringkas tentang akun, fitur, dan kebijakan layanan.
              </span>
            </span>
          </NuxtLink>

          <NuxtLink
            to="/dukungan/kontak"
            class="flex items-start gap-3 bg-surface rounded-2xl border border-gray-100 p-5 hover:shadow-eco-sm transition-shadow duration-200"
          >
            <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl shrink-0">
              <Mail :size="20" class="text-forest-600" />
            </span>
            <span>
              <span class="block text-base font-semibold text-charcoal mb-1">Kontak</span>
              <span class="block text-sm text-slate leading-relaxed">
                Kanal kontak resmi dan cara menyampaikan laporan masalah.
              </span>
            </span>
          </NuxtLink>
        </div>

        <div class="mt-8 flex items-start gap-3 bg-mint rounded-2xl p-5">
          <LifeBuoy :size="20" class="text-forest-600 shrink-0 mt-0.5" />
          <p class="text-sm text-slate leading-relaxed">
            Tidak menemukan jawaban yang dicari? Mulai dari
            <NuxtLink to="/dukungan/faq" class="text-forest-600 font-semibold hover:underline">FAQ</NuxtLink>,
            lalu simpan tangkapan layar dan detail perangkat Anda sebelum
            menghubungi kami melalui halaman
            <NuxtLink to="/dukungan/kontak" class="text-forest-600 font-semibold hover:underline">Kontak</NuxtLink>.
          </p>
        </div>
      </div>
    </section>
  </div>
</template>
