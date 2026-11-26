<script setup lang="ts">
import { CheckCircle2, AlertCircle, Info, X } from '@lucide/vue'

const { toast, dismissToast } = useAdmin()

const icons = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
}

const colors = {
  success: 'bg-forest-600 text-white',
  error: 'bg-red-600 text-white',
  info: 'bg-gray-800 text-white',
}
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition duration-200 ease-out"
      leave-active-class="transition duration-150 ease-in"
      enter-from-class="opacity-0 translate-y-2"
      enter-to-class="opacity-100 translate-y-0"
      leave-from-class="opacity-100 translate-y-0"
      leave-to-class="opacity-0 translate-y-2"
    >
      <div
        v-if="toast"
        class="fixed bottom-5 right-5 z-[100] flex items-center gap-3 pl-4 pr-3 py-3 rounded-xl shadow-lg"
        :class="colors[toast.type]"
        role="status"
      >
        <component :is="icons[toast.type] || Info" :size="18" class="shrink-0" />
        <p class="text-sm font-medium max-w-[280px]">{{ toast.message }}</p>
        <button
          type="button"
          class="ml-1 p-1 rounded-lg hover:bg-white/20 transition-colors"
          @click="dismissToast"
        >
          <X :size="14" />
        </button>
      </div>
    </Transition>
  </Teleport>
</template>