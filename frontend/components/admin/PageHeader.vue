<script setup lang="ts">
defineProps<{
  title: string
  subtitle?: string
}>()
</script>

<template>
  <div class="flex flex-col sm:flex-row sm:items-center gap-3 mb-6">
    <div class="flex-1 min-w-0">
      <!-- Optional back navigation above the title -->
      <div v-if="$slots.back" class="mb-1.5">
        <slot name="back" />
      </div>
      <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">{{ title }}</h1>
      <p v-if="subtitle" class="text-sm text-gray-500 mt-1">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.action" class="shrink-0">
      <slot name="action" />
    </div>
  </div>
</template>