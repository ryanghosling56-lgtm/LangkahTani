<script setup lang="ts">
/**
 * LangkahTani - Layout Onboarding (revisi).
 *
 * Halaman /onboarding memakai layout TANPA header menu & tanpa footer:
 * user sedang/hrus menyelesaikan profil, jadi menu navigasi (Beranda,
 * Fitur, Pengetahuan, Mulai Bertani) tidak boleh tampil di atas —
 * hanya logo kecil + isi flow onboarding.
 *
 * Sengaja tidak ada link logout di sini: onboarding adalah langkah wajib
 * menuju dashboard, dan user bisa keluar lewat browser bila perlu.
 */
</script>

<template>
  <div class="min-h-screen bg-surface flex flex-col">
    <!-- Baris logo tipis (bukan menu navigasi) -->
    <div class="w-full border-b border-gray-100 bg-white/70 backdrop-blur-sm shrink-0">
      <div class="container-eco flex items-center h-16">
        <NuxtLink to="/" aria-label="LangkahTani - Beranda" class="inline-flex items-center">
          <BrandLogo variant="primary" img-class="h-10" />
        </NuxtLink>
      </div>
    </div>

    <!-- Isi onboarding -->
    <main class="flex-1">
      <slot />
    </main>
  </div>
</template>
