<script setup lang="ts">
import { computed } from 'vue'

// --- Types ---
type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'
type ButtonSize = 'sm' | 'md' | 'lg'

// --- Props ---
const props = withDefaults(defineProps<{
  variant?: ButtonVariant
  size?: ButtonSize
  disabled?: boolean
  tooltip?: string
  ariaLabel: string
}>(), {
  variant: 'ghost',
  size: 'md',
  disabled: false,
})

// --- Emit ---
const emit = defineEmits<{
  (e: 'click', event: MouseEvent): void
}>()

// --- Computed ---
const variantClasses = computed(() => {
  const base = 'inline-flex items-center justify-center rounded-xl transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed'

  const variants: Record<ButtonVariant, string> = {
    primary: `${base} bg-forest-600 text-white hover:bg-forest-500 active:bg-forest-700 focus-visible:ring-forest-500 shadow-eco-sm`,
    secondary: `${base} bg-mint text-forest-600 hover:bg-mint-dark active:bg-mint focus-visible:ring-sage`,
    outline: `${base} border-2 border-forest-600 text-forest-600 hover:bg-forest-50 active:bg-forest-100 focus-visible:ring-forest-500`,
    ghost: `${base} text-charcoal hover:bg-gray-100 active:bg-gray-200 focus-visible:ring-gray-400`,
    danger: `${base} bg-red-600 text-white hover:bg-red-700 active:bg-red-800 focus-visible:ring-red-500`,
  }

  return variants[props.variant]
})

const sizeClasses = computed(() => {
  const sizes: Record<ButtonSize, string> = {
    sm: 'w-8 h-8',
    md: 'w-10 h-10',
    lg: 'w-12 h-12',
  }
  return sizes[props.size]
})

// --- Handler ---
function handleClick(event: MouseEvent) {
  if (!props.disabled) {
    emit('click', event)
  }
}
</script>

<template>
  <button
    type="button"
    :disabled="disabled"
    :aria-label="ariaLabel"
    :title="tooltip || ariaLabel"
    :class="[variantClasses, sizeClasses]"
    @click="handleClick"
  >
    <slot />
  </button>
</template>
