<script setup lang="ts">
/**
 * Admin - Image Upload
 * Upload an image to the 'content' bucket OR paste a URL directly.
 * Emits the final public URL via v-model.
 */
import { UploadCloud, ImageIcon, X, Link2, Loader2 } from '@lucide/vue'

const props = defineProps<{
  modelValue: string | null
  folder?: 'articles' | 'plants'
  label?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string | null): void
}>()

const { uploadImage, showToast } = useAdmin()

const uploading = ref(false)
const error = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

const MAX_SIZE = 5 * 1024 * 1024 // 5MB

async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  error.value = ''

  // Validate type
  if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(file.type)) {
    error.value = 'Format tidak didukung. Gunakan JPG, PNG, WebP, atau GIF.'
    return
  }
  // Validate size
  if (file.size > MAX_SIZE) {
    error.value = `Ukuran gambar terlalu besar (${(file.size / 1024 / 1024).toFixed(1)} MB). Maksimal 5 MB.`
    return
  }

  uploading.value = true
  try {
    const url = await uploadImage(file, props.folder || 'articles')
    if (url) {
      emit('update:modelValue', url)
      showToast('Gambar berhasil diunggah')
    } else {
      error.value = 'Gagal mengunggah gambar. Cek koneksi atau izin bucket.'
    }
  } finally {
    uploading.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}

function clearImage() {
  emit('update:modelValue', null)
}
</script>

<template>
  <div>
    <p v-if="label" class="text-xs font-semibold text-gray-700 mb-1.5">{{ label }}</p>

    <!-- Preview -->
    <div v-if="modelValue" class="relative w-full max-w-[260px]">
      <div class="relative rounded-xl overflow-hidden border border-gray-200 bg-gray-50 aspect-video">
        <img :src="modelValue" :alt="label || 'Preview'" class="w-full h-full object-cover" />
        <span v-if="uploading" class="absolute inset-0 bg-black/40 flex items-center justify-center">
          <Loader2 :size="20" class="text-white animate-spin" />
        </span>
      </div>
      <button
        type="button"
        class="absolute -top-2 -right-2 w-7 h-7 rounded-full bg-red-600 text-white flex items-center justify-center shadow-md hover:bg-red-700 transition-colors"
        title="Hapus gambar"
        @click="clearImage"
      >
        <X :size="14" />
      </button>
    </div>

    <!-- Upload area -->
    <!-- Satu baris horizontal: tombol upload (kiri) + pembatas + input URL
         (kanan) — hemat ruang vertikal. Mobile tetap aman via flex-wrap. -->
    <div v-else>
      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          :disabled="uploading"
          class="flex items-center justify-center gap-2 shrink-0 px-4 py-2.5 rounded-xl border-2 border-dashed border-gray-300 text-sm font-medium text-gray-500 hover:border-forest-500 hover:text-forest-600 hover:bg-forest-50/40 transition-colors disabled:opacity-60"
          @click="fileInput?.click()"
        >
          <Loader2 v-if="uploading" :size="16" class="animate-spin" />
          <UploadCloud v-else :size="16" />
          {{ uploading ? 'Mengunggah...' : 'Pilih Gambar (maks 5MB)' }}
        </button>
        <input
          ref="fileInput"
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          class="hidden"
          @change="onFileSelected"
        />

        <!-- Pembatas "atau" -->
        <div class="flex items-center gap-2 text-[11px] text-gray-400">
          <span class="h-px w-4 bg-gray-200" />
          atau
          <span class="h-px w-4 bg-gray-200" />
        </div>

        <!-- Paste URL (kanan) -->
        <div class="relative flex-1 min-w-[200px] max-w-sm">
          <Link2 :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="url"
            placeholder="Tempel URL gambar..."
            class="w-full pl-9 pr-3 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
            @blur="(e) => (e.target as HTMLInputElement).value.trim() ? emit('update:modelValue', (e.target as HTMLInputElement).value.trim()) : null"
          />
        </div>
      </div>

      <p v-if="error" class="text-xs text-red-600 mt-2">{{ error }}</p>
    </div>

    <div v-if="modelValue" class="flex items-center gap-1.5 mt-1.5 text-[11px] text-gray-400">
      <ImageIcon :size="12" />
      Gambar terpasang
    </div>
  </div>
</template>