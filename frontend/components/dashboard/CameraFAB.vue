<script setup lang="ts">
/**
 * CameraFAB - Floating Action Button for plant photo capture.
 * Menu opens upward from the FAB.
 */
import { Camera, X, Image, Aperture, Leaf } from '@lucide/vue'

const emit = defineEmits<{
  (e: 'capture', file: File): void
  (e: 'close'): void
}>()

const showOptions = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const cameraInput = ref<HTMLInputElement | null>(null)

function openCamera() {
  showOptions.value = false
  cameraInput.value?.click()
}

function openGallery() {
  showOptions.value = false
  fileInput.value?.click()
}

function handleFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) {
    emit('capture', file)
    showOptions.value = false
  }
  input.value = ''
}

function toggleOptions() {
  showOptions.value = !showOptions.value
}

function closeOptions() {
  showOptions.value = false
  emit('close')
}
</script>

<template>
  <div class="fixed bottom-6 right-6 z-40">
    <!-- Backdrop -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="showOptions"
        class="fixed inset-0 bg-black/20 backdrop-blur-sm -z-10"
        @click="closeOptions"
      />
    </Transition>

    <!-- FAB Button with Pulse (bottom) -->
    <div class="relative">
      <div
        v-if="!showOptions"
        class="absolute inset-0 rounded-full bg-emerald-400 animate-ping opacity-20"
      />
      <button
        type="button"
        class="relative w-14 h-14 rounded-full flex items-center justify-center shadow-xl transition-all duration-300 hover:scale-110 active:scale-95"
        :class="[
          showOptions
            ? 'bg-gray-600 text-white shadow-gray-300'
            : 'bg-gradient-to-br from-emerald-500 to-green-600 text-white shadow-emerald-300',
        ]"
        @click="toggleOptions"
      >
        <Camera v-if="!showOptions" :size="24" class="transition-transform duration-300" />
        <X v-else :size="24" class="transition-transform duration-300 rotate-0" />
      </button>
    </div>

    <!-- Option buttons (ABOVE FAB) -->
    <Transition
      enter-active-class="transition-all duration-250 ease-out"
      leave-active-class="transition-all duration-200 ease-in"
      enter-from-class="opacity-0 scale-90 translate-y-4"
      enter-to-class="opacity-100 scale-100 translate-y-0"
      leave-from-class="opacity-100 scale-100 translate-y-0"
      leave-to-class="opacity-0 scale-90 translate-y-4"
    >
      <div v-if="showOptions" class="absolute bottom-[72px] right-0 w-64">
        <!-- Title -->
        <div class="bg-white rounded-t-2xl shadow-xl border border-gray-100 px-4 py-3 border-b-0">
          <div class="flex items-center gap-2">
            <Leaf :size="14" class="text-emerald-500" />
            <span class="text-xs font-bold text-gray-900 uppercase tracking-wider">Pindai Tanaman</span>
          </div>
          <p class="text-[11px] text-gray-500 mt-0.5">Ambil foto untuk analisis kesehatan</p>
        </div>

        <!-- Options -->
        <div class="bg-white rounded-b-2xl shadow-xl border border-gray-100 overflow-hidden divide-y divide-gray-50">
          <!-- Camera -->
          <button
            type="button"
            class="w-full flex items-center gap-3 px-4 py-3.5 hover:bg-emerald-50 transition-colors group"
            @click="openCamera"
          >
            <div class="w-10 h-10 bg-emerald-100 rounded-xl flex items-center justify-center group-hover:bg-emerald-200 transition-colors shrink-0">
              <Aperture :size="20" class="text-emerald-600" />
            </div>
            <div class="text-left min-w-0">
              <p class="text-sm font-semibold text-gray-900">Ambil Foto</p>
              <p class="text-[11px] text-gray-500">Gunakan kamera</p>
            </div>
          </button>

          <!-- Gallery -->
          <button
            type="button"
            class="w-full flex items-center gap-3 px-4 py-3.5 hover:bg-blue-50 transition-colors group"
            @click="openGallery"
          >
            <div class="w-10 h-10 bg-blue-100 rounded-xl flex items-center justify-center group-hover:bg-blue-200 transition-colors shrink-0">
              <Image :size="20" class="text-blue-600" />
            </div>
            <div class="text-left min-w-0">
              <p class="text-sm font-semibold text-gray-900">Pilih dari Galeri</p>
              <p class="text-[11px] text-gray-500">Upload foto tersimpan</p>
            </div>
          </button>
        </div>
      </div>
    </Transition>

    <!-- Hidden inputs -->
    <input
      ref="cameraInput"
      type="file"
      accept="image/*"
      capture="environment"
      class="hidden"
      @change="handleFileChange"
    />
    <input
      ref="fileInput"
      type="file"
      accept="image/*"
      class="hidden"
      @change="handleFileChange"
    />
  </div>
</template>
