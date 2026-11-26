<script setup lang="ts">
/**
 * Meta Open Graph / Twitter global untuk semua halaman.
 * Detail dinamis (judul + description per artikel) dipasang via
 * useSeoMeta di halaman masing-masing dan otomatis menimpa default ini.
 * og:image memakai og-default.png (kartu berbrand 1200x630 di /public/images).
 */
useSeoMeta({
  ogImage: '/images/og-default.png',
  twitterImage: '/images/og-default.png',
})
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
