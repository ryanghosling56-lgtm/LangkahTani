<script setup lang="ts">
/**
 * Kontak — Halaman Dukungan
 * Hanya menampilkan kanal yang BENAR-BENAR tersedia dan dapat diverifikasi.
 * Saat ini belum ada kanal dukungan publik resmi diimplementasikan dalam
 * aplikasi (tidak ada formulir kontak, email dukungan publik, atau nomor
 * telepon yang terverifikasi) — jadi halaman ini menyatakan hal itu
 * secara jujur dan mengarahkan ke FAQ, tanpa mengarang alamat kontak.
 */
import { ArrowLeft, MessageCircleQuestion, Mail, ShieldAlert } from '@lucide/vue'

definePageMeta({ layout: 'default' })

useHead({ title: 'Kontak - LangkahTani' })

const siteUrl = useRuntimeConfig().public.siteUrl as string
useSeoMeta({
  title: 'Kontak - LangkahTani',
  description:
    'Kanal kontak resmi LangkahTani dan panduan menyampaikan masukan atau laporan masalah.',
  ogTitle: 'Kontak - LangkahTani',
  ogUrl: siteUrl + '/dukungan/kontak',
})
useHead({
  title: 'Kontak - LangkahTani',
  link: [{ rel: 'canonical', href: siteUrl + '/dukungan/kontak' }],
})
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
        <h1 class="text-charcoal mb-3">Kontak</h1>
        <p class="text-slate max-w-2xl leading-relaxed">
          Cara menghubungi tim LangkahTani dan hal yang perlu disiapkan
          saat Anda ingin menyampaikan masukan atau melaporkan masalah.
        </p>
        <div class="mt-6">
          <DukunganNav />
        </div>
      </div>
    </section>

    <section class="bg-white section-eco">
      <div class="container-eco max-w-3xl">
        <!-- Kanal resmi -->
        <div class="bg-surface rounded-2xl border border-gray-100 p-6 mb-8">
          <div class="flex items-start gap-3 mb-4">
            <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl shrink-0">
              <Mail :size="20" class="text-forest-600" />
            </span>
            <div>
              <h2 class="text-lg font-semibold text-charcoal">Kanal Kontak Resmi</h2>
              <p class="text-sm text-slate leading-relaxed mt-1">
                Kanal kontak resmi (email dukungan) belum ditampilkan di halaman
                ini karena memerlukan konfirmasi pemilik proyek terlebih dahulu.
                Halaman ini akan diperbarui begitu kanal resmi tersedia dan
                dapat diverifikasi.
              </p>
            </div>
          </div>
          <p class="text-sm text-slate leading-relaxed">
            Agar tetap aman: jangan pernah mengirimkan kata sandi, kode OTP,
            atau kunci API Anda kepada pihak mana pun yang mengaku mewakili
            LangkahTani. Tim LangkahTani tidak akan pernah meminta informasi
            tersebut.
          </p>
        </div>

        <!-- Menyampaikan masukan / laporan -->
        <div class="bg-surface rounded-2xl border border-gray-100 p-6 mb-8">
          <div class="flex items-start gap-3 mb-4">
            <span class="flex items-center justify-center w-10 h-10 bg-mint rounded-xl shrink-0">
              <MessageCircleQuestion :size="20" class="text-forest-600" />
            </span>
            <div>
              <h2 class="text-lg font-semibold text-charcoal">Menyampaikan Masukan atau Laporan Masalah</h2>
            </div>
          </div>
          <p class="text-sm text-slate leading-relaxed mb-3">
            Ketika kanal resmi sudah tersedia, sertakan hal berikut agar
            laporan dapat ditindaklanjuti dengan cepat:
          </p>
          <ul class="space-y-2 text-sm text-slate">
            <li class="flex items-start gap-2">
              <span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-forest-500 shrink-0" />
              Email yang Anda gunakan untuk mendaftar (untuk verifikasi akun).
            </li>
            <li class="flex items-start gap-2">
              <span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-forest-500 shrink-0" />
              Deskripsi singkat masalah: apa yang dilakukan, apa yang
              diharapkan, dan apa yang terjadi.
            </li>
            <li class="flex items-start gap-2">
              <span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-forest-500 shrink-0" />
              Tangkapan layar (screenshot) bila memungkinkan.
            </li>
            <li class="flex items-start gap-2">
              <span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-forest-500 shrink-0" />
              Perangkat dan peramban yang dipakai.
            </li>
          </ul>
        </div>

        <!-- Pertanyaan umum -->
        <div class="bg-mint rounded-2xl p-6 flex items-start gap-3">
          <span class="flex items-center justify-center w-10 h-10 bg-white rounded-xl shrink-0">
            <ShieldAlert :size="20" class="text-forest-600" />
          </span>
          <div>
            <h2 class="text-lg font-semibold text-charcoal mb-1">Cek FAQ Dahulu</h2>
            <p class="text-sm text-slate leading-relaxed mb-3">
              Banyak pertanyaan umum tentang akun, onboarding, tanaman, tugas,
              Pengetahuan, Chat AI, dan cuaca sudah dijawab di halaman FAQ.
            </p>
            <NuxtLink
              to="/dukungan/faq"
              class="inline-flex items-center gap-2 text-sm font-semibold text-forest-600 hover:underline"
            >
              Buka FAQ
            </NuxtLink>
          </div>
        </div>

        <!-- Navigasi silang -->
        <div class="mt-12 pt-8 border-t border-gray-100">
          <p class="text-sm text-slate mb-4">Dokumen lain:</p>
          <div class="flex flex-wrap gap-3 text-sm">
            <NuxtLink to="/dukungan/syarat-ketentuan" class="text-forest-600 hover:underline">
              Syarat &amp; Ketentuan
            </NuxtLink>
            <NuxtLink to="/dukungan/kebijakan-privasi" class="text-forest-600 hover:underline">
              Kebijakan Privasi
            </NuxtLink>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
