<script setup lang="ts">
import { computed } from 'vue'

// --- Types ---
type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info'
type BadgeSize = 'sm' | 'md'

// --- Props ---
const props = withDefaults(defineProps<{
  variant?: BadgeVariant
  size?: BadgeSize
  dot?: boolean
}>(), {
  variant: 'default',
  size: 'md',
  dot: false,
})

// --- Computed ---
const variantClasses = computed(() => {
  const variants: Record<BadgeVariant, string> = {
    default: 'bg-gray-100 text-gray-700',
    success: 'bg-mint text-forest-600',
    warning: 'bg-amber-50 text-amber-700',
    danger: 'bg-red-50 text-red-700',
    info: 'bg-blue-50 text-blue-700',
  }
  return variants[props.variant]
})

const sizeClasses = computed(() => {
  const sizes: Record<BadgeSize, string> = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-2.5 py-1 text-sm',
  }
  return sizes[props.size]
})

const dotClasses = computed(() => {
  const dotColors: Record<BadgeVariant, string> = {
    default: 'bg-gray-500',
    success: 'bg-forest-500',
    warning: 'bg-amber-500',
    danger: 'bg-red-500',
    info: 'bg-blue-500',
  }
  return dotColors[props.variant]
})
</script>

<template>
  <span
    :class="[
      'inline-flex items-center gap-1.5 font-medium rounded-full',
      variantClasses,
      sizeClasses,
    ]"
  >
    <span
      v-if="dot"
      :class="['w-1.5 h-1.5 rounded-full shrink-0', dotClasses]"
      aria-hidden="true"
    />
    <slot />
  </span>
</template>
