<script setup lang="ts">
/**
 * BrandLogo - Komponen logo LangkahTani yang reusable.
 *
 * Variant (menggunakan asset asli dari assets/images, tanpa konversi SVG):
 * - primary    : Logo lengkap horizontal (symbol + wordmark) untuk background terang
 * - icon       : Symbol saja, warna putih - untuk background gelap/hijau
 * - icon-badge : Symbol putih di dalam chip forest-600 - untuk background terang compact
 * - monochrome : Symbol monochrome gelap - untuk background terang
 *
 * Ukuran diatur lewat imgClass / badgeClass agar tetap proporsional per konteks.
 */
import { computed, shallowRef, watch } from 'vue'
import logoWeb from '~/assets/images/LangkahTani-LogoWeb.png'

type BrandVariant = 'primary' | 'icon' | 'icon-badge' | 'monochrome'

const props = withDefaults(
  defineProps<{
    variant?: BrandVariant
    alt?: string
    imgClass?: string
    badgeClass?: string
  }>(),
  {
    variant: 'primary',
    alt: 'LangkahTani',
    imgClass: 'h-9',
    badgeClass: 'w-8 h-8 rounded-lg',
  },
)

// [T22 §5/§27] Static import untuk varian icon & monochrome membuat
// vue-bundle-renderer menambahkan <link rel="prefetch" as="image"> untuk
// KETIGA file logo di SEMUA halaman (89 KB + 76 KB terunduh percuma —
// saat ini hanya varian `primary` yang dipakai di UI). Kedua file itu kini
// di-import (dimuat) hanya saat varian yang membutuhkannya benar-benar
// dirender; varian primary tetap eager seperti sebelumnya.
const src = shallowRef<string>(logoWeb)

watch(
  () => props.variant,
  async (variant) => {
    if (variant === 'primary') {
      src.value = logoWeb
      return
    }
    try {
      const mod =
        variant === 'monochrome'
          ? await import('~/assets/images/LangkahTani-LogoMonochrome.png')
          : await import('~/assets/images/LangkahTani-LogoMobile.png')
      // Jangan tukar URL bila varian sudah berubah saat import berjalan
      if (props.variant === variant) src.value = mod.default
    } catch (e) {
      console.warn('[LangkahTani] BrandLogo: gagal memuat varian', variant, e)
    }
  },
  { immediate: true },
)

const srcUrl = computed(() => src.value)
</script>

<template>
  <!-- Symbol dalam chip hijau: untuk area compact ber-background terang -->
  <span
    v-if="variant === 'icon-badge'"
    class="inline-flex shrink-0 items-center justify-center overflow-hidden bg-forest-600"
    :class="badgeClass"
  >
    <img
      :src="srcUrl"
      :alt="alt"
      class="h-[68%] w-[68%] object-contain object-center"
      decoding="async"
      draggable="false"
    />
  </span>

  <!-- Logo langsung: primary / icon / monochrome -->
  <img
    v-else
    :src="srcUrl"
    :alt="alt"
    class="w-auto object-contain"
    :class="imgClass"
    decoding="async"
    draggable="false"
  />
</template>
