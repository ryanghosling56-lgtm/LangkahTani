<script setup lang="ts">
/**
 * ChatWindow - Area percakapan utama Chat AI.
 * - Welcome state dengan contoh prompt (klik = kirim langsung)
 * - Daftar pesan + auto-scroll ke bawah
 * - Header menampilkan meta provider aktif
 */
import { nextTick, ref, watch, onMounted, onBeforeUnmount, computed } from 'vue'
import { Bot, AlertTriangle, X, ArrowDown, MessageSquare, ArrowRight, Camera, ImagePlus } from '@lucide/vue'
import { useChatAI, type ChatMode } from '~/composables/useChatAI'
import ChatMessage from './ChatMessage.vue'
import ChatComposer from './ChatComposer.vue'

const {
  messages,
  conversationId,
  sending,
  error,
  sessionExpired,
  meta,
  mode,
  sendMessage,
  stopGeneration,
  validateImageFile,
  fetchAIInfo,
  backgroundDone,
  openConversation,
  hasMoreMessages,
  loadingOlder,
  loadOlderMessages,
} = useChatAI()

const localMode = ref<ChatMode>(mode.value)
watch(localMode, (v) => (mode.value = v))

const bottomAnchor = ref<HTMLElement | null>(null)
const showImage = ref<string | null>(null)

// Scroll-to-bottom: tombol muncul hanya saat user membaca ke atas
const listEl = ref<HTMLElement | null>(null)
const showScrollBtn = ref(false)
function onListScroll() {
  const el = listEl.value
  if (!el) return
  showScrollBtn.value = el.scrollHeight - el.scrollTop - el.clientHeight > 160
}

// Paginasi riwayat (§5): muat pesan lebih lama TANPA melempar viewport
// ke bawah — flag menahan auto-scroll watch selama prepend berlangsung,
// lalu posisi scroll disesuaikan tinggi konten bertambah.
let holdingScroll = false
async function onLoadOlder() {
  if (loadingOlder.value || sending.value) return
  holdingScroll = true
  const el = listEl.value
  const prevHeight = el?.scrollHeight ?? 0
  const prevTop = el?.scrollTop ?? 0
  try {
    await loadOlderMessages()
    await nextTick()
    if (el) el.scrollTop = prevTop + (el.scrollHeight - prevHeight)
  } finally {
    setTimeout(() => { holdingScroll = false }, 80)
  }
}

watch(
  () => messages.value.length + (messages.value[messages.value.length - 1]?.content.length ?? 0),
  async () => {
    if (holdingScroll) return // prepend halaman lama → jangan auto-scroll
    await nextTick()
    bottomAnchor.value?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  },
)

// Kuota harian di-fetch saat mount (dipakai ChatTopbarHeader via state global)
onMounted(() => {
  fetchAIInfo()
  listEl.value?.addEventListener('scroll', onListScroll, { passive: true })
})
onBeforeUnmount(() => listEl.value?.removeEventListener('scroll', onListScroll))

const EXAMPLES = [
  { emoji: '🦟', text: 'Daun cabai saya menguning, kenapa?' },
  { emoji: '💧', text: 'Cara menyiraman tomat yang benar?' },
  { emoji: '🌱', text: 'Tanaman saya sekarang harus ngapain?' },
  { emoji: '🐞', text: 'Bagaimana mengatasi kutu daun secara organik?' },
]

function onSend(payload: { text: string; file: File | null }) {
  sendMessage(payload)
}

// ============================================================
// Tombol aksi cepat "Analisis Foto" (ala FAB dashboard)
// ------------------------------------------------------------
// Sebelumnya untuk scan/kamera user harus membuka menu (+) di dalam
// composer. Sekarang tersedia tombol melayang sekali-tap di atas composer.
// Foto yang dipilih LANGSUNG dikirim tanpa teks = analisis foto, dan
// percakapan tersimpan bertipe "image_analysis" sehingga muncul di Riwayat
// Chat pada filter "Analisis Foto".
// ============================================================
const showScanMenu = ref(false)
const scanInput = ref<HTMLInputElement | null>(null)
const cameraInput = ref<HTMLInputElement | null>(null)

function pickScan(kind: 'file' | 'camera') {
  showScanMenu.value = false
  if (kind === 'camera') cameraInput.value?.click()
  else scanInput.value?.click()
}

async function onScanChosen(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  // [T20 §2/§3/§4] validasi signature + ukuran + decoding di browser;
  // backend MEMVERIFIKASI ULANG (otoritas final) sebelum analisis AI.
  const invalid = await validateImageFile(file)
  if (invalid) {
    error.value = invalid
    return
  }
  error.value = null
  // Tanpa teks -> backend menandainya sebagai analisis foto (image_analysis).
  sendMessage({ text: '', file })
}

/**
 * hide-header: saat dipakai di halaman chat dashboard, judul + Limit pindah
 * ke ChatTopbarHeader (sejajar logo topbar) — area chat jadi lebih luas.
 * Popover Limit tetap tersedia di mode ini via ikon gauge di atas.
 */
const props = withDefaults(defineProps<{ hideHeader?: boolean }>(), {
  hideHeader: false,
})
</script>

<template>
  <div class="relative flex flex-col h-full bg-surface">
    <!-- Header (disembunyikan bila judul pindah ke ChatTopbarHeader) -->
    <div v-if="!hideHeader" class="flex items-center justify-between gap-3 px-4 py-3 border-b border-slate-200 bg-white shrink-0">
      <div class="flex items-center gap-2.5 min-w-0">
        <div class="w-9 h-9 rounded-xl bg-forest-600 text-white flex items-center justify-center shrink-0">
          <Bot class="w-5 h-5" />
        </div>
        <div class="min-w-0">
          <h1 class="text-sm font-bold text-gray-900 truncate">Chat AI</h1>
          <p class="text-[11px] text-slate-500 truncate">
            Asisten pertanian pribadimu — tanya apa saja
          </p>
        </div>
      </div>
      <div class="flex items-center gap-1.5 shrink-0">
        <span v-if="meta" class="hidden sm:inline-flex items-center gap-1 text-[10px] text-slate-400">
          <span class="px-2 py-0.5 rounded-full bg-slate-100 font-semibold capitalize">{{ meta.provider }}</span>
        </span>
      </div>
    </div>

    <!-- Error banner -->
    <div v-if="error" class="mx-4 mt-2 flex items-start gap-2 rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
      <AlertTriangle class="w-4 h-4 shrink-0 mt-0.5" />
      <span class="flex-1">{{ error }}</span>
      <NuxtLink
        v-if="sessionExpired"
        to="/auth?redirect=/dashboard/chat"
        class="px-2.5 py-1 rounded-lg bg-red-600 text-white font-semibold hover:bg-red-700 transition-colors shrink-0"
      >
        Login ulang
      </NuxtLink>
      <button type="button" class="p-0.5 hover:bg-red-100 rounded" aria-label="Tutup" @click="error = null">
        <X class="w-3.5 h-3.5" />
      </button>
    </div>

    <!-- Toast: jawaban selesai di percakapan lain (user pindah view
         saat stream berjalan) — pintasan langsung ke percakapan itu -->
    <div
      v-if="backgroundDone && backgroundDone.conversationId !== conversationId"
      class="mx-4 mt-2 flex items-center gap-2.5 rounded-xl bg-mint-light border border-forest-200 px-3 py-2 text-xs text-forest-800 shadow-sm"
    >
      <MessageSquare class="w-4 h-4 shrink-0 text-forest-600" />
      <span class="flex-1 min-w-0">
        <span class="font-semibold">Jawaban siap:</span>
        <span class="text-forest-700"> "{{ backgroundDone.title }}"</span>
      </span>
      <button
        type="button"
        class="flex items-center gap-1 px-2 py-1 rounded-lg bg-forest-600 text-white font-semibold hover:bg-forest-700 transition-colors shrink-0"
        @click="openConversation(backgroundDone.conversationId)"
      >
        Buka
        <ArrowRight class="w-3.5 h-3.5" />
      </button>
    </div>

    <!-- Daftar pesan -->
    <div ref="listEl" class="relative flex-1 overflow-y-auto px-4 py-4 space-y-4">
      <!-- Welcome -->
      <div v-if="!messages.length" class="h-full flex flex-col items-center justify-center text-center px-4">
        <div class="w-16 h-16 rounded-2xl bg-forest-600 text-white flex items-center justify-center mb-4 shadow-lg shadow-forest-600/20">
          <Bot class="w-8 h-8" />
        </div>
        <h2 class="text-lg font-bold text-gray-900 mb-1">Halo! Saya LangkahTani AI 🌾</h2>
        <p class="text-sm text-slate-500 max-w-sm mb-6">
          Tanya apa saja seputar tanamanmu, atau kirim foto untuk saya analisis — hama, penyakit, nutrisi, dan lainnya.
        </p>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-md">
          <button
            v-for="ex in EXAMPLES"
            :key="ex.text"
            type="button"
            class="px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white text-xs text-slate-600 hover:border-forest-300 hover:bg-mint-light hover:text-forest-700 transition-colors text-left"
            @click="onSend({ text: ex.text, file: null })"
          >
            {{ ex.emoji }} {{ ex.text }}
          </button>
        </div>
      </div>

      <!-- §5: muat halaman pesan lebih lama (infinite loading ke atas) -->
      <div v-if="messages.length && hasMoreMessages" class="flex justify-center pb-1">
        <button
          type="button"
          class="px-3.5 py-1.5 rounded-full border border-slate-200 bg-white text-xs text-slate-600 hover:border-forest-300 hover:text-forest-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
          :disabled="loadingOlder || sending"
          @click="onLoadOlder"
        >
          {{ loadingOlder ? 'Memuat…' : 'Muat pesan lebih lama' }}
        </button>
      </div>

      <ChatMessage
        v-for="(m, i) in messages"
        :key="m.id || `msg-${i}`"
        :message="m"
        @open-image="showImage = $event"
      />
      <div ref="bottomAnchor" />
    </div>

    <!-- Tombol melayang di atas composer.
         Pembungkus h-0 = tidak memakan ruang layout, jadi tombolnya selalu
         nempel di atas composer walau composer tumbuh saat tulisan panjang
         (dulu tombol scroll "bottom-24" bisa tertimpa composer). -->
    <div class="relative shrink-0 h-0">
      <div class="absolute bottom-3 right-3 sm:right-4 z-20 flex flex-col items-end gap-2">
        <!-- Scroll ke pesan terbaru (muncul saat user membaca ke atas) -->
        <button
          v-if="showScrollBtn"
          type="button"
          class="p-2.5 rounded-full bg-white border border-slate-200 shadow-lg text-slate-600 hover:text-forest-700 hover:border-forest-300 transition-all"
          aria-label="Scroll ke pesan terbaru"
          @click="bottomAnchor?.scrollIntoView({ behavior: 'smooth', block: 'end' })"
        >
          <ArrowDown class="w-4 h-4" />
        </button>

        <!-- FAB Analisis Foto: sekali tap untuk scan/kamera -->
        <div class="relative">
          <button
            type="button"
            class="w-14 h-14 rounded-full bg-forest-600 text-white flex items-center justify-center shadow-lg shadow-forest-600/30 hover:bg-forest-700 hover:scale-105 active:scale-95 transition-all disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100"
            :disabled="sending"
            :aria-label="showScanMenu ? 'Tutup menu analisis foto' : 'Analisis foto tanaman'"
            :aria-expanded="showScanMenu"
            title="Analisis foto tanaman"
            @click="showScanMenu = !showScanMenu"
          >
            <X v-if="showScanMenu" class="w-6 h-6" />
            <Camera v-else class="w-6 h-6" />
          </button>

          <!-- Menu aksi: Scan Foto (galeri) / Kamera -->
          <div
            v-if="showScanMenu"
            class="absolute bottom-full right-0 mb-2 w-60 bg-white rounded-xl shadow-lg border border-slate-200 overflow-hidden z-30"
          >
            <p class="px-3 pt-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">Analisis Foto</p>
            <button
              type="button"
              class="w-full flex items-center gap-2.5 px-3 py-2.5 text-left text-sm text-slate-700 hover:bg-mint-light hover:text-forest-700 transition-colors"
              @click="pickScan('file')"
            >
              <ImagePlus class="w-4 h-4 text-forest-600 shrink-0" />
              <span class="min-w-0">
                <span class="block font-medium">Scan Foto</span>
                <span class="block text-[10px] text-slate-400">Pilih foto dari galeri</span>
              </span>
            </button>
            <button
              type="button"
              class="w-full flex items-center gap-2.5 px-3 py-2.5 text-left text-sm text-slate-700 hover:bg-mint-light hover:text-forest-700 transition-colors"
              @click="pickScan('camera')"
            >
              <Camera class="w-4 h-4 text-forest-600 shrink-0" />
              <span class="min-w-0">
                <span class="block font-medium">Kamera</span>
                <span class="block text-[10px] text-slate-400">Ambil foto langsung</span>
              </span>
            </button>
            <p class="px-3 pt-1 pb-2.5 text-[10px] text-slate-400 border-t border-slate-100 mt-1">
              Hasil analisis tersimpan otomatis di Riwayat → Analisis Foto.
            </p>
          </div>

          <!-- Klik di luar menu = tutup -->
          <div v-if="showScanMenu" class="fixed inset-0 z-20" @click="showScanMenu = false" />
        </div>
      </div>
    </div>

    <!-- Input file tersembunyi untuk FAB (galeri & kamera) -->
    <input ref="scanInput" type="file" accept="image/*" class="hidden" @change="onScanChosen" />
    <input ref="cameraInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onScanChosen" />

    <!-- Composer -->
    <ChatComposer
      class="shrink-0"
      :sending="sending"
      v-model:mode="localMode"
      @send="onSend"
      @stop="stopGeneration"
    />

    <!-- Lightbox foto -->
    <div v-if="showImage" class="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-6" @click="showImage = null">
      <img :src="showImage" alt="Foto tanaman" class="max-w-full max-h-full rounded-xl object-contain" />
      <button type="button" class="absolute top-4 right-4 p-2 rounded-full bg-white/10 text-white hover:bg-white/20" aria-label="Tutup">
        <X class="w-5 h-5" />
      </button>
    </div>
  </div>
</template>
