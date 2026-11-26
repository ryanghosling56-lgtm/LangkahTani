<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Tambah Artikel - Admin LangkahTani' })
</script>

<template>
  <ArticleForm />
</template>