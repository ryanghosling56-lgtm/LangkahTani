<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Tambah Tugas - Admin LangkahTani' })

const route = useRoute()
const plantId = (route.query.plant as string) || undefined
const phase = (route.query.phase as string) || undefined
</script>

<template>
  <TaskForm :prefill-plant-id="plantId" :prefill-phase="phase" />
</template>