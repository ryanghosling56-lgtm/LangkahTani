<script setup lang="ts">
import { computed, ref } from 'vue'

// --- Types ---
type InputType = 'text' | 'email' | 'password' | 'number' | 'tel' | 'url' | 'search'

// --- Props ---
const props = withDefaults(defineProps<{
  modelValue?: string | number
  type?: InputType
  label?: string
  placeholder?: string
  error?: string
  hint?: string
  disabled?: boolean
  required?: boolean
  id?: string
}>(), {
  type: 'text',
  disabled: false,
  required: false,
})

// --- Emit ---
const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'focus', event: FocusEvent): void
  (e: 'blur', event: FocusEvent): void
}>()

// --- Refs ---
const inputRef = ref<HTMLInputElement | null>(null)
const isFocused = ref(false)

// --- Computed ---
const inputId = computed(() => props.id || `input-${Math.random().toString(36).slice(2, 9)}`)

const inputClasses = computed(() => {
  const base = 'w-full rounded-xl border bg-white px-4 py-3 text-charcoal text-sm transition-all duration-200 placeholder:text-slate focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed'

  if (props.error) {
    return `${base} border-red-400 focus:border-red-500 focus:ring-2 focus:ring-red-100`
  }

  if (isFocused.value) {
    return `${base} border-forest-500 ring-2 ring-forest-100`
  }

  return `${base} border-gray-200 hover:border-gray-300`
})

// --- Handlers ---
function onInput(event: Event) {
  const target = event.target as HTMLInputElement
  emit('update:modelValue', target.value)
}

function onFocus(event: FocusEvent) {
  isFocused.value = true
  emit('focus', event)
}

function onBlur(event: FocusEvent) {
  isFocused.value = false
  emit('blur', event)
}

// --- Expose ---
defineExpose({
  focus: () => inputRef.value?.focus(),
  blur: () => inputRef.value?.blur(),
})
</script>

<template>
  <div class="w-full">
    <label
      v-if="label"
      :for="inputId"
      class="mb-1.5 block text-sm font-medium text-charcoal"
    >
      {{ label }}
      <span v-if="required" class="text-red-500 ml-0.5">*</span>
    </label>

    <div class="relative">
      <input
        :id="inputRef?.id || inputId"
        ref="inputRef"
        :type="type"
        :value="modelValue"
        :placeholder="placeholder"
        :disabled="disabled"
        :required="required"
        :class="inputClasses"
        :aria-invalid="!!error"
        :aria-describedby="error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined"
        @input="onInput"
        @focus="onFocus"
        @blur="onBlur"
      />
    </div>

    <p
      v-if="error"
      :id="`${inputId}-error`"
      class="mt-1.5 text-sm text-red-600"
      role="alert"
    >
      {{ error }}
    </p>

    <p
      v-else-if="hint"
      :id="`${inputId}-hint`"
      class="mt-1.5 text-sm text-slate"
    >
      {{ hint }}
    </p>
  </div>
</template>
