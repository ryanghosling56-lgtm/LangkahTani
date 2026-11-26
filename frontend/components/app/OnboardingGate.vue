<script setup lang="ts">
/**
 * LangkahTani - Onboarding Gate (revisi: gerbang akses menu dashboard).
 *
 * Menampilkan "notifikasi lengkapi onboarding" pada halaman yang TERKUNCI
 * (Dashboard, Kebun Saya, Tugas, Panen & Prestasi) selama user belum
 * menyelesaikan onboarding. Halaman lain (Pengetahuan, Chat AI,
 * Pengaturan) tetap bisa diakses dengan login saja.
 *
 * Dipakai oleh layouts/dashboard.vue sebagai pengganti <slot> saat
 * onboarding belum selesai — sehingga user mendarat di dashboard dengan
 * menu terkunci + notifikasi (bukan redirect bolak-balik).
 */
import { Lock, Sprout, BookOpen, MessageCircle, Settings, ArrowRight } from '@lucide/vue'
</script>

<template>
  <div class="min-h-[70vh] flex items-center justify-center px-4 py-10">
    <!-- Notifikasi lengkapi onboarding -->
    <div class="max-w-md w-full text-center">
      <div class="w-16 h-16 bg-amber-50 border border-amber-100 rounded-2xl flex items-center justify-center mx-auto mb-5">
        <Lock :size="28" class="text-amber-600" />
      </div>

      <h2 class="text-lg font-bold text-gray-900 mb-2">
        Lengkapi Onboarding Dulu
      </h2>
      <p class="text-sm text-gray-500 leading-relaxed mb-6">
        Menu <strong class="text-gray-700">Dashboard, Kebun Saya, Tugas,</strong> dan
        <strong class="text-gray-700"> Panen &amp; Prestasi</strong> baru terbuka setelah profil
        kebun dan tanaman pertama kamu lengkap. Butuh sekitar 1 menit.
      </p>

      <NuxtLink
        to="/onboarding"
        class="inline-flex items-center gap-2 px-6 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-eco hover:shadow-eco-md"
      >
        <Sprout :size="16" />
        Lengkapi Sekarang
        <ArrowRight :size="16" />
      </NuxtLink>

      <!-- Yang tetap bisa diakses -->
      <div class="mt-8 pt-6 border-t border-gray-100">
        <p class="text-[11px] font-semibold text-gray-400 uppercase tracking-wider mb-3">
          Sudah bisa kamu akses
        </p>
        <div class="flex items-center justify-center gap-4 sm:gap-6">
          <NuxtLink
            to="/dashboard/knowledge"
            class="inline-flex items-center gap-1.5 text-xs font-medium text-gray-600 hover:text-forest-600 transition-colors"
          >
            <BookOpen :size="14" class="text-forest-500" />
            Pengetahuan
          </NuxtLink>
          <NuxtLink
            to="/dashboard/chat"
            class="inline-flex items-center gap-1.5 text-xs font-medium text-gray-600 hover:text-forest-600 transition-colors"
          >
            <MessageCircle :size="14" class="text-forest-500" />
            Chat AI
          </NuxtLink>
          <NuxtLink
            to="/dashboard/settings"
            class="inline-flex items-center gap-1.5 text-xs font-medium text-gray-600 hover:text-forest-600 transition-colors"
          >
            <Settings :size="14" class="text-forest-500" />
            Pengaturan
          </NuxtLink>
        </div>
      </div>
    </div>
  </div>
</template>
