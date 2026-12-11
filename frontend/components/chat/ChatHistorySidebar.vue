<script setup lang="ts">
/**
 * ChatHistorySidebar - Sidebar riwayat gaya ChatGPT (di KIRI).
 * - Header: ikon search (buka baris pencarian) + tombol panel (buka/tutup)
 * - Daftar percakapan pas layar (flex-1 overflow-y-auto, tidak meluber)
 * - Desktop: sidebar dalam halaman (collapsible). Mobile: overlay slide.
 * - Hapus percakapan via hover (WAJIB lewat dialog konfirmasi)
 */
import { ref, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { Search, X, Trash2, MessageSquare, Camera, Plus, PanelLeftClose } from '@lucide/vue'
import type { ConversationSummary } from '~/composables/useChatAI'

const props = defineProps<{
  conversations: ConversationSummary[]
  loading: boolean
  /** §11: error memuat riwayat (tampil terpisah dari empty state). */
  error?: string | null
  sessionExpired?: boolean
  filter: string
  search: string
  activeId: string | null
}>()

const emit = defineEmits<{
  (e: 'update:filter', v: string): void
  (e: 'update:search', v: string): void
  (e: 'open', id: string): void
  (e: 'delete', id: string): void
  (e: 'new'): void
  (e: 'close'): void
  (e: 'retry'): void
}>()

const showSearch = ref(false)

// ---- Konfirmasi hapus -------------------------------------------------
// Menghapus riwayat chat itu permanen (percakapan + seluruh pesannya), jadi
// klik ikon tong sampah TIDAK langsung menghapus: dialog konfirmasi muncul
// dulu dan penghapusan hanya dijalankan setelah user menekan "Hapus".
const pendingDelete = ref<{ id: string; title: string } | null>(null)
const cancelBtn = ref<HTMLButtonElement | null>(null)

function askDelete(c: ConversationSummary) {
  pendingDelete.value = { id: c.id, title: c.title || 'Tanpa judul' }
}

function cancelDelete() {
  pendingDelete.value = null
}

function confirmDelete() {
  const target = pendingDelete.value
  pendingDelete.value = null
  if (target) emit('delete', target.id)
}

/** Esc = batal (Enter aman karena fokus awal ada di tombol Batal). */
function onWindowKeydown(ev: KeyboardEvent) {
  if (ev.key === 'Escape' && pendingDelete.value) cancelDelete()
}

watch(pendingDelete, async (v) => {
  if (v) {
    await nextTick()
    cancelBtn.value?.focus()
  }
})

onMounted(() => window.addEventListener('keydown', onWindowKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onWindowKeydown))

/** Dipanggil dari rail (ikon 🔍) untuk langsung membuka baris pencarian. */
function openSearch() {
  showSearch.value = true
}
defineExpose({ openSearch })

const FILTERS = [
  { id: 'semua', label: 'Semua' },
  { id: 'chat', label: 'Chat' },
  { id: 'analisis', label: 'Analisis Foto' },
]

function timeLabel(iso?: string): string {
  if (!iso) return ''
  const d = new Date(iso)
  const now = new Date()
  if (d.toDateString() === now.toDateString()) {
    return `Hari ini · ${d.getHours().toString().padStart(2, '0')}.${d.getMinutes().toString().padStart(2, '0')}`
  }
  const diffDays = Math.floor((now.getTime() - d.getTime()) / 86_400_000)
  if (diffDays === 1) return 'Kemarin'
  if (diffDays < 7) return `${diffDays} hari lalu`
  return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' })
}
</script>

<template>
  <div class="flex flex-col h-full w-full bg-white">
    <!-- Header ala ChatGPT: judul + search + tombol tutup panel -->
    <div class="flex items-center gap-1 px-3 h-14 border-b border-slate-100 shrink-0">
      <h2 class="text-sm font-bold text-gray-900 flex-1 min-w-0 truncate">Riwayat Chat</h2>
      <button
        type="button"
        class="p-2 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-forest-700 transition-colors"
        :class="showSearch ? 'bg-mint-light text-forest-700' : ''"
        aria-label="Cari percakapan"
        @click="showSearch = !showSearch"
      >
        <Search class="w-[18px] h-[18px]" />
      </button>
      <button
        type="button"
        class="p-2 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-forest-700 transition-colors"
        aria-label="Tutup panel riwayat"
        @click="emit('close')"
      >
        <PanelLeftClose class="w-[18px] h-[18px]" />
      </button>
    </div>

    <!-- Baris pencarian (muncul saat ikon search diklik) -->
    <div v-if="showSearch" class="px-3 pt-2.5 shrink-0">
      <div class="relative">
        <Search class="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400" />
        <input
          :value="search"
          type="text"
          placeholder="Cari percakapan…"
          autofocus
          class="w-full pl-8 pr-8 py-2 rounded-lg border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-forest-300 focus:border-forest-300"
          @input="emit('update:search', ($event.target as HTMLInputElement).value)"
        />
        <button
          v-if="search"
          type="button"
          class="absolute right-2 top-1/2 -translate-y-1/2 p-0.5 rounded text-slate-400 hover:text-slate-600"
          aria-label="Bersihkan pencarian"
          @click="emit('update:search', '')"
        >
          <X class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>

    <!-- Dialog konfirmasi hapus — di-Teleport ke body agar tidak terpotong
         oleh sidebar (overflow-hidden) dan tetap di atas overlay mobile -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        leave-active-class="transition-opacity duration-150"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div
          v-if="pendingDelete"
          class="fixed inset-0 z-[70] bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
          @click="cancelDelete"
        >
          <div
            class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
            role="dialog"
            aria-modal="true"
            aria-labelledby="chat-delete-title"
            @click.stop
          >
            <div class="flex items-start gap-3 mb-4">
              <div class="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center shrink-0">
                <Trash2 :size="18" class="text-red-600" />
              </div>
              <div class="min-w-0">
                <h3 id="chat-delete-title" class="text-sm font-bold text-gray-900">Hapus Percakapan Ini?</h3>
                <p class="text-xs text-gray-500 mt-0.5">
                  <span class="font-medium text-gray-700 line-clamp-2 break-words">"{{ pendingDelete.title }}"</span>
                  beserta seluruh pesannya akan dihapus permanen dan tidak bisa dikembalikan.
                </p>
              </div>
            </div>
            <div class="flex gap-2">
              <button
                ref="cancelBtn"
                type="button"
                class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
                @click="cancelDelete"
              >
                Batal
              </button>
              <button
                type="button"
                class="flex-1 px-4 py-2.5 bg-red-600 text-white text-sm font-semibold rounded-xl hover:bg-red-500 transition-colors"
                @click="confirmDelete"
              >
                Hapus
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- Tombol chat baru + filter -->
    <div class="px-3 pt-2.5 pb-2 space-y-2 shrink-0">
      <button
        type="button"
        class="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:border-forest-300 hover:bg-mint-light hover:text-forest-700 transition-colors"
        @click="emit('new')"
      >
        <Plus class="w-4 h-4" /> Chat Baru
      </button>
      <div class="flex gap-1.5">
        <button
          v-for="f in FILTERS"
          :key="f.id"
          type="button"
          class="px-2.5 py-1 rounded-full text-[11px] font-semibold transition-colors"
          :class="filter === f.id ? 'bg-forest-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'"
          @click="emit('update:filter', f.id)"
        >
          {{ f.label }}
        </button>
      </div>
    </div>

    <!-- Daftar percakapan: flex-1 + overflow = selalu pas layar -->
    <div class="flex-1 min-h-0 overflow-y-auto px-2 pb-3 space-y-0.5">
      <div v-if="loading" class="space-y-1.5 pt-1 px-1">
        <div v-for="i in 5" :key="i" class="h-11 rounded-lg bg-slate-100 animate-pulse" />
      </div>

      <!-- §11: gagal memuat ≠ kosong — tampilkan error + aksi coba lagi -->
      <div v-else-if="error" class="text-center pt-8 px-4">
        <p class="text-xs text-red-500 mb-3">{{ error }}</p>
        <NuxtLink
          v-if="sessionExpired"
          to="/auth?redirect=/dashboard/chat"
          class="inline-block px-3.5 py-1.5 rounded-full bg-forest-600 text-xs font-semibold text-white hover:bg-forest-700 transition-colors"
        >
          Login ulang
        </NuxtLink>
        <button
          v-else
          type="button"
          class="px-3 py-1.5 rounded-full bg-slate-100 text-xs font-semibold text-slate-600 hover:bg-slate-200 transition-colors"
          @click="emit('retry')"
        >
          Coba lagi
        </button>
      </div>

      <p v-else-if="!conversations.length" class="text-xs text-slate-400 text-center pt-8 px-4">
        Belum ada percakapan.<br />Mulai chat pertamamu 👋
      </p>

      <div
        v-for="c in conversations"
        v-else
        :key="c.id"
        class="group w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg cursor-pointer transition-colors"
        :class="activeId === c.id ? 'bg-mint-light' : 'hover:bg-slate-50'"
        role="button"
        tabindex="0"
        @click="emit('open', c.id)"
        @keydown.enter="emit('open', c.id)"
      >
        <div
          class="w-8 h-8 rounded-lg shrink-0 overflow-hidden flex items-center justify-center"
          :class="c.thumbnail ? '' : (c.type === 'image_analysis' ? 'bg-amber-50 text-amber-600' : 'bg-mint-light text-forest-600')"
        >
          <img v-if="c.thumbnail" :src="c.thumbnail" alt="" class="w-full h-full object-cover" loading="lazy" />
          <Camera v-else-if="c.type === 'image_analysis'" class="w-4 h-4" />
          <MessageSquare v-else class="w-4 h-4" />
        </div>

        <div class="flex-1 min-w-0">
          <p class="text-xs font-semibold text-gray-800 truncate">{{ c.title }}</p>
          <p class="text-[10px] text-slate-400 mt-0.5">
            {{ c.type === 'image_analysis' ? 'Analisis Foto' : 'Chat' }} · {{ timeLabel(c.updated_at) }}
          </p>
        </div>

        <button
          type="button"
          class="p-1.5 rounded-md text-slate-300 hover:text-red-500 hover:bg-red-50 transition-all opacity-0 group-hover:opacity-100 shrink-0"
          :class="activeId === c.id ? 'opacity-100' : ''"
          aria-label="Hapus percakapan"
          @click.stop="askDelete(c)"
        >
          <Trash2 class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  </div>
</template>
