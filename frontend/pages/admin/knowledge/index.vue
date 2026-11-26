<script setup lang="ts">
/**
 * Admin - Kelola Pengetahuan (redirect)
 * Menu final langsung memisah ke 2 modul (Modul Artikel & Modul Panduan
 * Tanaman) di sidebar — hub lama dialihkan ke Modul Artikel.
 */
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

await navigateTo('/admin/knowledge/artikel', { replace: true })
</script>
