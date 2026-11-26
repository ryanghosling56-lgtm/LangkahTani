<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Edit Artikel - Admin LangkahTani' })

const route = useRoute()
const articleId = String(route.params.id)
</script>

<template>
  <ArticleForm :article-id="articleId" />
</template>