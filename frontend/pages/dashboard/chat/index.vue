<script setup lang="ts">
/**
 * Halaman CHAT AI - pusat interaksi AI terpadu.
 * Layout 2 kolom pas viewport (tanpa scroll halaman):
 *   [sidebar Riwayat (kiri, collapsible)] [chat]
 * - Sidebar tertutup default; dibuka lewat titik tiga (⋮) di header chat
 * - Desktop: sidebar dalam halaman. Mobile: overlay slide dari kiri.
 */
import { ref, watch, onMounted } from 'vue'
import ChatWindow from '~/components/chat/ChatWindow.vue'
import ChatHistorySidebar from '~/components/chat/ChatHistorySidebar.vue'
import ChatRail from '~/components/chat/ChatRail.vue'
import { useChatAI } from '~/composables/useChatAI'
// eslint-disable-next-line @typescript-eslint/no-unused-vars
// ChatTopbarHeader auto-import (dirender dari layouts/dashboard.vue saat route chat aktif)

definePageMeta({
  layout: 'dashboard',
  // Chat AI butuh login (revisi gerbang onboarding): halaman ini TIDAK
  // memakai middleware sama sekali sebelumnya — siapa pun bisa membuka URL
  // /dashboard/chat tanpa sesi. Middleware auth menutup celah tersebut.
  // Chat AI TIDAK dikunci onboarding (sama seperti Pengetahuan & Pengaturan).
  middleware: 'auth',
})

useHead({ title: 'Chat AI - LangkahTani' })

const {
  conversations,
  loadingHistory,
  historyError,
  sessionExpired,
  historyFilter,
  historySearch,
  conversationId,
  fetchConversations,
  openConversation,
  deleteConversation,
  startNewChat,
} = useChatAI()

// State global (useState) agar ChatTopbarHeader (dirender dari layout)
// bisa ikut membuka riwayat — khusus pemicu mobile.
const showHistory = useState<boolean>('chat-ai-history-open', () => false)

// Preferensi buka/tutup sidebar persisten antar kunjungan (localStorage).
// Restore hanya di desktop — di mobile sidebar adalah overlay, jangan
// tiba-tiba terbuka sendiri saat halaman dimuat.
const HISTORY_PREF_KEY = 'langkahtani:chat-history-open'

onMounted(() => {
  try {
    const saved = localStorage.getItem(HISTORY_PREF_KEY)
    const isDesktop = window.matchMedia('(min-width: 1024px)').matches
    if (saved === '1' && isDesktop) showHistory.value = true
  } catch {
    /* localStorage tidak tersedia — abaikan */
  }
})

// Filter/search -> refetch (debounce sederhana untuk search)
let searchTimer: ReturnType<typeof setTimeout> | null = null
watch([historyFilter, historySearch], ([, s], [oldF, oldS]) => {
  if (!showHistory.value) return
  if (s !== oldS) {
    if (searchTimer) clearTimeout(searchTimer)
    searchTimer = setTimeout(() => fetchConversations(), 300)
  } else {
    fetchConversations()
  }
})

watch(showHistory, (open) => {
  try {
    localStorage.setItem(HISTORY_PREF_KEY, open ? '1' : '0')
  } catch {
    /* abaikan */
  }
  if (open) fetchConversations()
})

// Search dari rail: buka sidebar + fokus ke baris pencarian di dalamnya
const sidebarRef = ref<InstanceType<typeof ChatHistorySidebar> | null>(null)

function openSearchFromRail() {
  showHistory.value = true
  // tunggu sidebar terpasang lalu buka baris pencariannya
  requestAnimationFrame(() => sidebarRef.value?.openSearch())
}

function newChatFromRail() {
  startNewChat()
}

function onOpen(id: string) {
  openConversation(id)
}

async function onDelete(id: string) {
  await deleteConversation(id)
}
</script>

<template>
  <!-- Tinggi = viewport - topbar(4rem); banners otomatis menyusutkan via flex -->
  <div class="chat-page flex flex-col" style="height: calc(100dvh - 4rem)">
    <div class="flex flex-1 min-h-0">
      <!-- Chat utama (header internal disembunyikan — judul pindah ke topbar) -->
      <div class="flex-1 min-w-0 flex flex-col h-full">
        <ChatWindow class="flex-1 min-h-0" hide-header />
      </div>

      <!-- Rail ikon KANAN (desktop) — HANYA saat riwayat TERTUTUP.
           Saat terbuka, aksinya redundan dgn sidebar (search/tutup/chat baru
           sudah ada di dalamnya) -> rail dihapus agar bersih. -->
      <div v-if="!showHistory" class="hidden lg:block h-full shrink-0">
        <ChatRail
          :history-open="showHistory"
          @toggle-history="showHistory = !showHistory"
          @search="openSearchFromRail"
          @new="newChatFromRail"
        />
      </div>

      <!-- Sidebar riwayat KANAN (desktop, collapsible — gaya panel Projects) -->
      <Transition name="slide">
        <aside
          v-if="showHistory"
          class="hidden lg:block w-72 xl:w-80 shrink-0 border-l border-slate-200 bg-white h-full overflow-hidden"
        >
          <ChatHistorySidebar
            ref="sidebarRef"
            :conversations="conversations"
            :loading="loadingHistory"
            :error="historyError"
            :session-expired="sessionExpired"
            v-model:filter="historyFilter"
            v-model:search="historySearch"
            :active-id="conversationId"
            @open="onOpen"
            @delete="onDelete"
            @new="startNewChat"
            @retry="fetchConversations"
            @close="showHistory = false"
          />
        </aside>
      </Transition>

      <!-- Mobile: sidebar jadi overlay slide dari KANAN -->
      <Teleport to="body">
        <Transition name="fade">
          <div v-if="showHistory" class="fixed inset-0 z-50 lg:hidden">
            <div class="absolute inset-0 bg-black/40" @click="showHistory = false" />
            <div class="absolute right-0 top-0 bottom-0 w-[85%] max-w-xs bg-white shadow-2xl">
              <ChatHistorySidebar
                :conversations="conversations"
                :loading="loadingHistory"
                :error="historyError"
                :session-expired="sessionExpired"
                v-model:filter="historyFilter"
                v-model:search="historySearch"
                :active-id="conversationId"
                @open="onOpen"
                @delete="onDelete"
                @new="startNewChat(); showHistory = false"
                @retry="fetchConversations"
                @close="showHistory = false"
              />
            </div>
          </div>
        </Transition>
      </Teleport>
    </div>
  </div>
</template>

<style>
.chat-page .slide-enter-active,
.chat-page .slide-leave-active {
  transition: all 0.2s ease;
  overflow: hidden;
}
.chat-page .slide-enter-from,
.chat-page .slide-leave-to {
  width: 0;
  opacity: 0;
}
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
