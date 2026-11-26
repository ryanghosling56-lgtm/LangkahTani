<script setup lang="ts">
definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Edit Tugas - Admin LangkahTani' })

const route = useRoute()
const taskId = String(route.params.id)
</script>

<template>
  <TaskForm :task-id="taskId" />
</template>