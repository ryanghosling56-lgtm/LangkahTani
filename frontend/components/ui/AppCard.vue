<script setup lang="ts">
import { computed } from 'vue'

// --- Types ---
type CardPadding = 'none' | 'sm' | 'md' | 'lg'

// --- Props ---
const props = withDefaults(defineProps<{
  padding?: CardPadding
  bordered?: boolean
  hoverable?: boolean
  clickable?: boolean
}>(), {
  padding: 'md',
  bordered: false,
  hoverable: false,
  clickable: false,
})

// --- Emit ---
const emit = defineEmits<{
  (e: 'click', event: MouseEvent): void
}>()

// --- Computed ---
const paddingClasses = computed(() => {
  const paddings: Record<CardPadding, string> = {
    none: '',
    sm: 'p-4',
    md: 'p-6',
    lg: 'p-8',
  }
  return paddings[props.padding]
})

const cardClasses = computed(() => {
  const classes = [
    'rounded-2xl bg-white transition-all duration-200',
    paddingClasses.value,
  ]

  if (props.bordered) {
    classes.push('border border-gray-200')
  } else {
    classes.push('shadow-eco')
  }

  if (props.hoverable) {
    classes.push('hover:shadow-eco-md hover:-translate-y-0.5')
  }

  if (props.clickable) {
    classes.push('cursor-pointer active:translate-y-px')
  }

  return classes.join(' ')
})

// --- Handler ---
function handleClick(event: MouseEvent | KeyboardEvent) {
  if (props.clickable) {
    emit('click', event as MouseEvent)
  }
}
</script>

<template>
  <div
    :class="cardClasses"
    :role="clickable ? 'button' : undefined"
    :tabindex="clickable ? 0 : undefined"
    @click="handleClick"
    @keydown.enter="handleClick"
    @keydown.space.prevent="handleClick"
  >
    <slot />
  </div>
</template>
