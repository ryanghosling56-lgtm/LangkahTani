<script setup lang="ts">
import { computed } from 'vue'
import { Loader2 } from '@lucide/vue'

// --- Types ---
type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger'
type ButtonSize = 'sm' | 'md' | 'lg'

// --- Props ---
const props = withDefaults(defineProps<{
  variant?: ButtonVariant
  size?: ButtonSize
  disabled?: boolean
  loading?: boolean
  icon?: string
  iconPosition?: 'left' | 'right'
  fullWidth?: boolean
  type?: 'button' | 'submit' | 'reset'
}>(), {
  variant: 'primary',
  size: 'md',
  disabled: false,
  loading: false,
  iconPosition: 'left',
  fullWidth: false,
  type: 'button',
})

// --- Emit ---
const emit = defineEmits<{
  (e: 'click', event: MouseEvent): void
}>()

// --- Computed ---
const variantClasses = computed(() => {
  const base = 'inline-flex items-center justify-center font-semibold rounded-xl transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed'

  const variants: Record<ButtonVariant, string> = {
    primary: `${base} bg-forest-600 text-white hover:bg-forest-500 active:bg-forest-700 focus-visible:ring-forest-500 shadow-eco hover:shadow-eco-md`,
    secondary: `${base} bg-mint text-forest-600 hover:bg-mint-dark active:bg-mint focus-visible:ring-sage`,
    outline: `${base} border-2 border-forest-600 text-forest-600 hover:bg-forest-50 active:bg-forest-100 focus-visible:ring-forest-500`,
    ghost: `${base} text-forest-600 hover:bg-mint active:bg-mint-dark focus-visible:ring-forest-500`,
    danger: `${base} bg-red-600 text-white hover:bg-red-700 active:bg-red-800 focus-visible:ring-red-500 shadow-eco hover:shadow-eco-md`,
  }

  return variants[props.variant]
})

const sizeClasses = computed(() => {
  const sizes: Record<ButtonSize, string> = {
    sm: 'px-3 py-1.5 text-sm gap-1.5',
    md: 'px-5 py-2.5 text-sm gap-2',
    lg: 'px-7 py-3.5 text-base gap-2.5',
  }
  return sizes[props.size]
})

const widthClasses = computed(() => props.fullWidth ? 'w-full' : '')

// --- Handler ---
function handleClick(event: MouseEvent) {
  if (!props.disabled && !props.loading) {
    emit('click', event)
  }
}
</script>

<template>
  <button
    :type="type"
    :disabled="disabled || loading"
    :class="[variantClasses, sizeClasses, widthClasses]"
    @click="handleClick"
  >
    <span v-if="loading" class="animate-spin">
      <Loader2 :size="size === 'sm' ? 14 : size === 'lg' ? 20 : 16" />
    </span>
    <span v-else-if="icon && iconPosition === 'left'" class="shrink-0">
      <slot name="icon-left" />
    </span>
    <span class="truncate">
      <slot />
    </span>
    <span v-if="icon && iconPosition === 'right'" class="shrink-0">
      <slot name="icon-right" />
    </span>
  </button>
</template>
