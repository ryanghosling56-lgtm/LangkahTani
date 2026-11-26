<script setup lang="ts">
import { ref, computed, onMounted, watch, nextTick } from 'vue'

// --- Props ---
const props = withDefaults(defineProps<{
  modelValue?: string
  length?: number
  disabled?: boolean
  error?: string
  autoFocus?: boolean
}>(), {
  modelValue: '',
  length: 6,
  disabled: false,
  autoFocus: true,
})

// --- Emit ---
const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'complete', value: string): void
  (e: 'focus'): void
  (e: 'blur'): void
}>()

// --- Refs ---
const inputs = ref<HTMLInputElement[]>([])
const focusedIndex = ref(0)

// --- Computed ---
const digits = computed(() => {
  const arr: string[] = []
  for (let i = 0; i < props.length; i++) {
    arr.push(props.modelValue[i] || '')
  }
  return arr
})

const isComplete = computed(() => props.modelValue.length === props.length)

// --- Methods ---
function handleInput(index: number, event: Event) {
  const target = event.target as HTMLInputElement
  const value = target.value

  // Only accept digits
  const digit = value.replace(/\D/g, '').slice(-1)

  // Update the value
  const newValue = props.modelValue.split('')
  while (newValue.length < props.length) {
    newValue.push('')
  }
  newValue[index] = digit

  const result = newValue.join('').slice(0, props.length)
  emit('update:modelValue', result)

  // Auto-advance to next input
  if (digit && index < props.length - 1) {
    nextTick(() => {
      inputs.value[index + 1]?.focus()
      inputs.value[index + 1]?.select()
    })
  }

  // Emit complete event
  if (result.length === props.length) {
    emit('complete', result)
  }
}

function handleKeydown(index: number, event: KeyboardEvent) {
  // Handle backspace
  if (event.key === 'Backspace') {
    if (!digits.value[index] && index > 0) {
      // Move to previous input
      const newValue = props.modelValue.split('')
      newValue[index - 1] = ''
      emit('update:modelValue', newValue.join('').slice(0, props.length))

      nextTick(() => {
        inputs.value[index - 1]?.focus()
      })
    } else {
      // Clear current input
      const newValue = props.modelValue.split('')
      newValue[index] = ''
      emit('update:modelValue', newValue.join('').slice(0, props.length))
    }
    event.preventDefault()
  }

  // Handle arrow keys
  if (event.key === 'ArrowLeft' && index > 0) {
    inputs.value[index - 1]?.focus()
    event.preventDefault()
  }
  if (event.key === 'ArrowRight' && index < props.length - 1) {
    inputs.value[index + 1]?.focus()
    event.preventDefault()
  }

  // Handle Enter
  if (event.key === 'Enter' && isComplete.value) {
    emit('complete', props.modelValue)
  }
}

function handlePaste(event: ClipboardEvent) {
  event.preventDefault()
  const pastedData = event.clipboardData?.getData('text') || ''
  const digits = pastedData.replace(/\D/g, '').slice(0, props.length)

  if (digits.length > 0) {
    emit('update:modelValue', digits)

    if (digits.length === props.length) {
      emit('complete', digits)
    } else {
      // Focus next empty input
      nextTick(() => {
        const nextIndex = Math.min(digits.length, props.length - 1)
        inputs.value[nextIndex]?.focus()
      })
    }
  }
}

function handleFocus(index: number) {
  focusedIndex.value = index
  emit('focus')
}

function handleBlur() {
  emit('blur')
}

// --- Expose ---
defineExpose({
  focus: () => inputs.value[0]?.focus(),
  clear: () => emit('update:modelValue', ''),
})

// --- Lifecycle ---
onMounted(() => {
  if (props.autoFocus) {
    nextTick(() => {
      inputs.value[0]?.focus()
    })
  }
})

// Watch for external value changes
watch(() => props.modelValue, (newVal) => {
  // If cleared externally, focus first input
  if (newVal === '') {
    nextTick(() => {
      inputs.value[0]?.focus()
    })
  }
})
</script>

<template>
  <div class="w-full">
    <div
      class="flex items-center justify-center gap-2 sm:gap-3"
      role="group"
      aria-label="Masukkan kode OTP"
    >
      <input
        v-for="(_, index) in length"
        :key="index"
        :ref="(el) => { if (el) inputs[index] = el as HTMLInputElement }"
        type="text"
        inputmode="numeric"
        autocomplete="one-time-code"
        :value="digits[index]"
        :disabled="disabled"
        :aria-label="`Digit OTP ${index + 1} dari ${length}`"
        :aria-invalid="!!error"
        maxlength="1"
        class="w-11 h-14 sm:w-12 sm:h-16 text-center text-xl font-bold rounded-xl border-2 transition-all duration-200 focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed"
        :class="[
          error
            ? 'border-red-400 focus:border-red-500 focus:ring-2 focus:ring-red-100'
            : focusedIndex === index
              ? 'border-forest-500 ring-2 ring-forest-100 bg-white text-charcoal'
              : digits[index]
                ? 'border-forest-400 bg-mint text-charcoal'
                : 'border-gray-200 hover:border-gray-300 bg-white text-charcoal'
        ]"
        @input="handleInput(index, $event)"
        @keydown="handleKeydown(index, $event)"
        @focus="handleFocus(index)"
        @blur="handleBlur"
        @paste="handlePaste"
      />
    </div>

    <!-- Error message -->
    <p
      v-if="error"
      class="mt-3 text-sm text-center text-red-600"
      role="alert"
    >
      {{ error }}
    </p>

    <!-- Helper text -->
    <p
      v-if="!error && !isComplete"
      class="mt-3 text-sm text-center text-slate"
    >
      Masukkan {{ length }} digit kode yang dikirim ke email Anda
    </p>
  </div>
</template>
