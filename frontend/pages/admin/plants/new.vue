<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Tambah Tanaman - Admin LangkahTani' })
</script>

<template>
  <PlantForm />
</template>