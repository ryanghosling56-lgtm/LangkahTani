<script setup lang="ts">
import { AlertTriangle, X, Loader2 } from '@lucide/vue'

const props = defineProps<{
  open: boolean
  title?: string
  message?: string
  confirmText?: string
  cancelText?: string
  loading?: boolean
}>()

const emit = defineEmits<{
  (e: 'confirm'): void
  (e: 'cancel'): void
}>()
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="open"
        class="fixed inset-0 z-[90] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm"
        @click.self="emit('cancel')"
      >
        <Transition
          enter-active-class="transition duration-200 ease-out"
          leave-active-class="transition duration-150 ease-in"
          enter-from-class="opacity-0 scale-95 translate-y-2"
          enter-to-class="opacity-100 scale-100 translate-y-0"
          leave-from-class="opacity-100 scale-100 translate-y-0"
          leave-to-class="opacity-0 scale-95 translate-y-2"
        >
          <div
            v-if="open"
            class="w-full max-w-sm bg-white rounded-2xl shadow-xl border border-gray-200 p-5 max-h-[85vh] overflow-y-auto"
          >
            <div class="flex items-start gap-3">
              <div class="w-10 h-10 rounded-xl bg-red-50 flex items-center justify-center shrink-0">
                <AlertTriangle :size="20" class="text-red-600" />
              </div>
              <div class="flex-1 min-w-0">
                <h3 class="text-sm font-bold text-gray-900">
                  {{ title || 'Konfirmasi' }}
                </h3>
                <p class="text-xs text-gray-500 mt-1 leading-relaxed">
                  {{ message }}
                </p>
              </div>
              <button
                type="button"
                class="p-1 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
                @click="emit('cancel')"
              >
                <X :size="16" />
              </button>
            </div>

            <div class="flex gap-2 mt-5">
              <button
                type="button"
                class="flex-1 px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
                @click="emit('cancel')"
              >
                {{ cancelText || 'Batal' }}
              </button>
              <button
                type="button"
                :disabled="loading"
                class="flex-1 px-4 py-2.5 rounded-xl text-sm font-semibold bg-red-600 text-white hover:bg-red-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                @click="emit('confirm')"
              >
                <Loader2 v-if="loading" :size="14" class="animate-spin" />
                {{ confirmText || 'Hapus' }}
              </button>
            </div>
          </div>
        </Transition>
      </div>
    </Transition>
  </Teleport>
</template>