<script setup lang="ts">
/**
 * DukunganNav — navigasi antar halaman Dukungan
 * (Syarat & Ketentuan, Kebijakan Privasi, FAQ, Bantuan, Kontak).
 * Satu komponen dipakai semua halaman dukungan agar navigasi konsisten
 * tanpa menduplikasi markup.
 */
const route = useRoute()

const links = [
  { label: 'FAQ', to: '/dukungan/faq' },
  { label: 'Bantuan', to: '/dukungan/bantuan' },
  { label: 'Kontak', to: '/dukungan/kontak' },
  { label: 'Kebijakan Privasi', to: '/dukungan/kebijakan-privasi' },
  { label: 'Syarat & Ketentuan', to: '/dukungan/syarat-ketentuan' },
]

const isActive = (to: string) => route.path === to
</script>

<template>
  <nav aria-label="Navigasi halaman dukungan" class="flex flex-wrap gap-2">
    <NuxtLink
      v-for="link in links"
      :key="link.to"
      :to="link.to"
      class="px-4 py-2 text-sm font-medium rounded-lg transition-colors duration-200"
      :class="
        isActive(link.to)
          ? 'bg-forest-600 text-white'
          : 'bg-white text-slate border border-gray-200 hover:text-charcoal hover:bg-mint'
      "
    >
      {{ link.label }}
    </NuxtLink>
  </nav>
</template>
