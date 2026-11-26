<script setup lang="ts">
/**
 * ChatComposer - Input area Chat AI.
 * [+] [Tulis pesan...] [Mode] [Kirim]
 * - Tombol '+' membuka menu: Upload foto / Analisis dengan kamera
 * - Upload: file input (gallery)
 * - Kamera: input capture="environment" (kamera belakang di mobile)
 * - Preview foto terlampir sebelum kirim; kirim tanpa teks = analisis foto
 */
import { ref, computed, nextTick, onMounted } from 'vue'
import { Plus, ImagePlus, Camera, Send, X, RefreshCw, Square, Gauge, Zap, Brain, Sparkles } from '@lucide/vue'
import { useChatAI } from '~/composables/useChatAI'
import type { ChatMode } from '~/composables/useChatAI'

// Penggunaan token (badge pindah ke baris bawah composer)
const { dailyUsed, dailyLimit, validateImageFile } = useChatAI()
const quotaLabel = computed(() =>
  dailyLimit.value > 0 ? `${dailyUsed.value}/${dailyLimit.value}` : '',
)
const quotaPct = computed(() =>
  dailyLimit.value > 0 ? Math.min(100, Math.round((dailyUsed.value / dailyLimit.value) * 100)) : 0,
)

const props = defineProps<{
  sending: boolean
  mode: ChatMode
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'send', payload: { text: string; file: File | null }): void
  (e: 'update:mode', value: ChatMode): void
  (e: 'stop'): void
}>()

const text = ref('')
const textareaEl = ref<HTMLTextAreaElement | null>(null)
const attachedFile = ref<File | null>(null)
const attachedPreview = ref<string | null>(null)
const attachedSource = ref<'file' | 'camera'>('file')
/** [T20 §18] Pesan validasi foto yang ditolak (signature/ukuran/rusak). */
const fileError = ref<string | null>(null)
const showModes = ref(false)
const showAttach = ref(false)

const fileInput = ref<HTMLInputElement | null>(null)
const cameraInput = ref<HTMLInputElement | null>(null)

const MODES: { id: ChatMode; label: string; desc: string; icon: any }[] = [
  { id: 'otomatis', label: 'Otomatis', desc: 'Sistem pilih model terbaik', icon: Sparkles },
  { id: 'super_cepat', label: 'Super Cepat', desc: 'Jawaban instan untuk tanya ringan', icon: Zap },
  { id: 'analisis', label: 'Analisis', desc: 'Analisis mendalam & reasoning', icon: Brain },
]

const currentMode = computed(() => MODES.find((m) => m.id === props.mode) || MODES[0])

/** Ukuran file format Indonesia: "480 KB" / "1,2 MB". */
const fileSizeLabel = computed(() => {
  const bytes = attachedFile.value?.size || 0
  if (!bytes) return ''
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`
})

function pickFile() {
  showAttach.value = false
  attachedSource.value = 'file'
  fileInput.value?.click()
}

function pickCamera() {
  showAttach.value = false
  attachedSource.value = 'camera'
  cameraInput.value?.click()
}

async function onFileChosen(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  input.value = ''
  // [T20 §2/§3/§4] signature (bukan file.type), batas ukuran, dan decode
  // image — file non-gambar/corrupt berhenti SEBELUM jadi lampiran.
  const invalid = await validateImageFile(file)
  if (invalid) {
    fileError.value = invalid
    return
  }
  fileError.value = null
  // Ambil ulang: buang URL preview lama agar tidak bocor memori
  if (attachedPreview.value) URL.revokeObjectURL(attachedPreview.value)
  attachedFile.value = file
  attachedPreview.value = URL.createObjectURL(file)
}

/** Ambil ulang foto dari sumber yang sama (kamera → kamera, galeri → galeri). */
function retake() {
  if (attachedSource.value === 'camera') cameraInput.value?.click()
  else fileInput.value?.click()
}

function clearAttachment() {
  attachedFile.value = null
  if (attachedPreview.value) URL.revokeObjectURL(attachedPreview.value)
  attachedPreview.value = null
  fileError.value = null
}

function submit() {
  if (props.sending || props.disabled) return
  if (!text.value.trim() && !attachedFile.value) return
  emit('send', { text: text.value, file: attachedFile.value })
  text.value = ''
  clearAttachment()
  // Kembalikan tinggi ke 1 baris (kalau tidak, kotak tetap tinggi
  // setelah pesan terkirim).
  nextTick(autoGrow)
}

function onKeydown(ev: KeyboardEvent) {
  if (ev.key === 'Enter' && !ev.shiftKey) {
    ev.preventDefault()
    submit()
  }
}

/** Batas tinggi textarea (~8 baris) sebelum muncul scrollbar sendiri. */
const MAX_TEXTAREA_H = 200

/**
 * Textarea tumbuh otomatis: 1 baris saat kosong, melebar KE ATAS seiring
 * tulisan bertambah (composer ada di dasar kolom chat, jadi tingginya
 * menambah ke atas dan daftar pesan menyusut), berhenti di MAX_TEXTAREA_H
 * supaya tidak menutupi layar.
 */
function autoGrow() {
  const el = textareaEl.value
  if (!el) return
  el.style.height = 'auto'
  const next = Math.min(el.scrollHeight, MAX_TEXTAREA_H)
  el.style.height = next + 'px'
  el.style.overflowY = el.scrollHeight > MAX_TEXTAREA_H ? 'auto' : 'hidden'
}

onMounted(() => nextTick(autoGrow))
</script>

<template>
  <div class="border-t border-slate-200 bg-white/95 backdrop-blur px-3 py-3 sm:px-4">
    <!-- [T20 §18] Error validasi foto (ditolak sebelum jadi lampiran) -->
    <p
      v-if="fileError"
      role="alert"
      class="mb-2 flex items-start gap-2 rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700"
    >
      {{ fileError }}
    </p>
    <!-- Kartu composer ala referensi: kotak besar ber-border, textarea di
         atas, baris aksi + counter di bawah dalam kotak yang sama -->
    <!-- Preview foto terlampir -->
    <div v-if="attachedPreview" class="mb-2 flex items-center gap-2.5 bg-mint-light rounded-xl p-2 pr-3 max-w-xs">
      <img :src="attachedPreview" alt="Pratinjau" class="w-11 h-11 rounded-lg object-cover border border-white" />
      <div class="flex-1 min-w-0">
        <p class="text-xs font-semibold text-forest-700 truncate">Foto siap dianalisis</p>
        <p class="text-[10px] text-forest-600 truncate">
          <span v-if="fileSizeLabel" class="font-medium">{{ fileSizeLabel }} · </span>Bisa ditambah pertanyaan (opsional)
        </p>
      </div>
      <div class="flex items-center gap-0.5 shrink-0">
        <button
          type="button"
          class="p-1 rounded-full hover:bg-forest-100 text-forest-700 transition-colors"
          :aria-label="attachedSource === 'camera' ? 'Ambil ulang dengan kamera' : 'Pilih foto lain'"
          title="Ambil ulang"
          @click="retake"
        >
          <RefreshCw class="w-4 h-4" />
        </button>
        <button
          type="button"
          class="p-1 rounded-full hover:bg-forest-100 text-forest-700 transition-colors"
          aria-label="Hapus foto"
          @click="clearAttachment"
        >
          <X class="w-4 h-4" />
        </button>
      </div>
    </div>

    <!-- Kotak composer besar (border berwarna ala referensi: mint saat
         idle, forest saat fokus) -->
    <div class="rounded-2xl border-2 border-emerald-200 bg-white focus-within:border-forest-500 focus-within:ring-2 focus-within:ring-emerald-100 transition-all px-3 pt-2.5 pb-2">
      <!-- Textarea: ramping (1 baris) saat kosong, melebar ke atas saat
           tulisan makin banyak — berhenti di ~8 baris lalu scroll sendiri -->
      <textarea
        ref="textareaEl"
        v-model="text"
        rows="1"
        placeholder="Tanya apa saja tentang tanamanmu…"
        class="w-full resize-none bg-transparent text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none min-h-[22px] max-h-[200px]"
        :disabled="sending || disabled"
        @keydown="onKeydown"
        @input="autoGrow"
      />

      <!-- Baris bawah: aksi kiri · token kanan -->
      <div class="flex items-center gap-1.5 pt-1">
        <!-- Tombol '+' → menu Tambahkan ke chat -->
        <div class="relative shrink-0">
          <button
            type="button"
            class="p-2 rounded-lg text-slate-500 hover:bg-mint-light hover:text-forest-700 transition-colors"
            :class="showAttach ? 'bg-mint-light text-forest-700' : ''"
            :disabled="sending || disabled"
            aria-label="Tambahkan ke chat"
            @click="showAttach = !showAttach"
          >
            <Plus class="w-[18px] h-[18px]" />
          </button>

          <!-- Menu popup -->
          <div
            v-if="showAttach"
            class="absolute bottom-full left-0 mb-2 w-52 bg-white rounded-xl shadow-lg border border-slate-200 overflow-hidden z-20"
          >
            <p class="px-3 pt-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">Tambahkan ke chat</p>
            <button
              type="button"
              class="w-full flex items-center gap-2.5 px-3 py-2.5 text-left text-sm text-slate-700 hover:bg-mint-light hover:text-forest-700 transition-colors"
              @click="pickFile"
            >
              <ImagePlus class="w-4 h-4 text-forest-600 shrink-0" />
              Upload foto
            </button>
            <button
              type="button"
              class="w-full flex items-center gap-2.5 px-3 py-2.5 pb-3 text-left text-sm text-slate-700 hover:bg-mint-light hover:text-forest-700 transition-colors"
              @click="pickCamera"
            >
              <Camera class="w-4 h-4 text-forest-600 shrink-0" />
              Kamera Analisis 
            </button>
          </div>

          <!-- Klik di luar menu = tutup -->
          <div v-if="showAttach" class="fixed inset-0 z-10" @click="showAttach = false" />
        </div>

        <!-- Mode selector -->
        <div class="relative shrink-0">
          <button
            type="button"
            class="flex items-center gap-1.5 px-2.5 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            :class="mode !== 'otomatis' ? 'text-amber-700 bg-amber-50' : ''"
            :disabled="sending || disabled"
            @click="showModes = !showModes"
          >
            <component :is="currentMode.icon" class="w-4 h-4" />
            <span class="hidden md:inline">{{ currentMode.label }}</span>
          </button>

          <div
            v-if="showModes"
            class="absolute bottom-full left-0 mb-2 w-60 bg-white rounded-xl shadow-lg border border-slate-200 overflow-hidden z-20"
          >
            <button
              v-for="m in MODES"
              :key="m.id"
              type="button"
              class="w-full flex items-start gap-2.5 px-3 py-2.5 text-left hover:bg-mint-light transition-colors"
              :class="m.id === mode ? 'bg-mint-light' : ''"
              @click="emit('update:mode', m.id); showModes = false"
            >
              <component :is="m.icon" class="w-4 h-4 mt-0.5 shrink-0" :class="m.id === mode ? 'text-forest-600' : 'text-slate-400'" />
              <span>
                <span class="block text-xs font-bold text-gray-900">{{ m.label }}</span>
                <span class="block text-[10px] text-slate-500">{{ m.desc }}</span>
              </span>
            </button>
          </div>
        </div>

        <div class="flex-1" />

        <!-- Penggunaan token: pindah ke composer (badge + tooltip ringkas;
             detail penuh ada di popover Limit di pill topbar) -->
        <span
          v-if="quotaLabel"
          class="inline-flex items-center gap-1 px-2 py-1 rounded-full border text-[10px] font-semibold tabular-nums shrink-0"
          :class="
            dailyUsed >= dailyLimit
              ? 'bg-red-50 text-red-700 border-red-200'
              : dailyUsed >= dailyLimit * 0.8
                ? 'bg-amber-50 text-amber-700 border-amber-200'
                : 'bg-slate-50 text-slate-500 border-slate-200'
          "
          :title="`Pesan terpakai 24 jam terakhir: ${dailyUsed} dari ${dailyLimit} (${quotaPct}%)`"
        >
          <Gauge class="w-3 h-3" />
          {{ quotaLabel }}
        </span>

        <!-- Kirim / Stop (saat streaming) -->
        <button
          v-if="sending"
          type="button"
          class="p-2.5 rounded-xl bg-slate-800 text-white hover:bg-slate-700 transition-colors shrink-0"
          aria-label="Hentikan jawaban"
          title="Hentikan jawaban"
          @click="emit('stop')"
        >
          <Square class="w-4 h-4 fill-current" />
        </button>
        <button
          v-else
          type="button"
          class="p-2.5 rounded-xl bg-forest-600 text-white hover:bg-forest-700 transition-colors shrink-0 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="disabled || (!text.trim() && !attachedFile)"
          aria-label="Kirim"
          @click="submit"
        >
          <Send class="w-5 h-5" />
        </button>
      </div>
    </div>

    <!-- Input file tersembunyi -->
    <input ref="fileInput" type="file" accept="image/*" class="hidden" @change="onFileChosen" />
    <input ref="cameraInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onFileChosen" />
  </div>
</template>
