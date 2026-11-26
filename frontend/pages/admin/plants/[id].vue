<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Edit Tanaman - Admin LangkahTani' })

const route = useRoute()
const plantId = String(route.params.id)
</script>

<template>
  <PlantForm :plant-id="plantId" />
</template>