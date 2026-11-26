<script setup lang="ts">
/**
 * ChatTopbarHeader - Header Chat AI yang "melayang" DI ATAS topbar dashboard
 * (sejajar logo LangkahTani), HANYA saat halaman Chat aktif.
 *
 * Tujuan: halaman chat jadi lebih luas — header internal ChatWindow tidak
 * dirender (prop `hide-header`), dan judul/subtitle/chip Limit pindah ke sini.
 *
 * Posisi: absolute top-0 h-16 (setinggi topbar), kartu pill di area tengah-
 * kanan agar tidak menutupi logo (kiri) dan avatar/notifikasi (kanan).
 */
import { MessageCircle, Gauge, RotateCcw, History } from '@lucide/vue'
import { useChatAI } from '~/composables/useChatAI'

const { meta, dailyUsed, dailyLimit, fetchAIInfo } = useChatAI()

// Pemicu buka riwayat (state global dari halaman chat). Khusus mobile —
// rail ikon disembunyikan di layar kecil.
const showHistory = useState<boolean>('chat-ai-history-open', () => false)

const quotaLabel = computed(() =>
  dailyLimit.value > 0 ? `${dailyUsed.value}/${dailyLimit.value}` : '',
)
const quotaPct = computed(() =>
  dailyLimit.value > 0 ? Math.min(100, Math.round((dailyUsed.value / dailyLimit.value) * 100)) : 0,
)
const quotaTone = computed(() =>
  dailyUsed.value >= dailyLimit.value
    ? { chip: 'bg-red-50 text-red-700 border-red-200', bar: 'bg-red-500', ring: 'text-red-600' }
    : dailyUsed.value >= dailyLimit.value * 0.8
      ? { chip: 'bg-amber-50 text-amber-700 border-amber-200', bar: 'bg-amber-500', ring: 'text-amber-600' }
      : { chip: 'bg-slate-50 text-slate-600 border-slate-200', bar: 'bg-forest-500', ring: 'text-slate-600' },
)
const showLimit = ref(false)
</script>

<template>
  <!-- FIXED agar ikut sticky topbar saat scroll.
       Desktop: tepat di KANAN logo sidebar (260px + 16px gap).
       Mobile: logo di topbar kiri -> pill di tengah (kompak). -->
  <div class="fixed top-2.5 z-40 pointer-events-none left-1/2 -translate-x-1/2 lg:left-[276px] lg:translate-x-0">
    <!-- Kartu pill header chat: pointer-events aktif khusus kartu -->
    <div class="flex items-center gap-2.5 pointer-events-auto bg-white/95 backdrop-blur-md border border-slate-200 rounded-lg pl-2.5 pr-3 py-1.5 shadow-sm max-w-[92vw]">
      <div class="w-8 h-8 rounded-lg bg-forest-600 text-white flex items-center justify-center shrink-0">
        <MessageCircle class="w-4 h-4" />
      </div>
      <div class="min-w-0 max-w-[38vw] sm:max-w-[280px]">
        <h1 class="text-sm font-bold text-gray-900 leading-tight truncate">Chat AI</h1>
        <p class="text-[10px] text-slate-500 leading-tight truncate hidden sm:block">Asisten pertanian pribadimu</p>
      </div>
      <!-- Badge provider -->
      <span
        v-if="meta"
        class="hidden md:inline-flex px-2 py-0.5 rounded-full bg-slate-100 text-[10px] font-semibold capitalize shrink-0"
      >{{ meta.provider }}</span>
      <!-- Riwayat (mobile): rail ikon disembunyikan di layar kecil -->
      <button
        type="button"
        class="lg:hidden p-1.5 rounded-full text-slate-500 hover:bg-slate-100 hover:text-forest-700 transition-colors shrink-0"
        aria-label="Buka riwayat chat"
        @click="showHistory = true"
      >
        <History class="w-4 h-4" />
      </button>
      <!-- Menu LIMIT: tombol gauge + popover detail (dipindah dari ChatWindow) -->
      <div v-if="quotaLabel" class="relative shrink-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 px-2 py-1 rounded-full border text-[10px] font-semibold transition-colors"
          :class="[quotaTone.chip, showLimit ? 'ring-2 ring-forest-200' : '']"
          aria-label="Batas penggunaan AI"
          @click="showLimit = !showLimit"
        >
          <Gauge class="w-3.5 h-3.5" :class="quotaTone.ring" />
          <span class="tabular-nums">{{ quotaLabel }}</span>
        </button>

        <!-- Popover detail limit -->
        <div
          v-if="showLimit"
          class="absolute left-0 top-full mt-2 w-64 bg-white rounded-xl shadow-lg border border-slate-200 p-3.5 z-50"
        >
          <div class="flex items-center justify-between mb-2">
            <p class="text-xs font-bold text-gray-900">Batas Penggunaan AI</p>
            <span class="text-[10px] font-semibold" :class="quotaTone.ring">{{ quotaPct }}%</span>
          </div>
          <div class="h-1.5 rounded-full bg-slate-100 overflow-hidden mb-2">
            <div class="h-full rounded-full transition-all" :class="quotaTone.bar" :style="{ width: quotaPct + '%' }" />
          </div>
          <p class="text-[11px] text-slate-600 leading-relaxed">
            <span class="font-bold tabular-nums">{{ dailyUsed }}</span> dari
            <span class="font-bold tabular-nums">{{ dailyLimit }}</span> pesan dipakai dalam 24 jam terakhir.
          </p>
          <p class="text-[10px] text-slate-400 mt-1.5">Jumlah pesan akan kembali tersedia setelah 24 jam berlalu.</p>
          <button
            type="button"
            class="mt-2.5 inline-flex items-center gap-1 text-[10px] font-semibold text-forest-700 hover:text-forest-800"
            @click="fetchAIInfo(); showLimit = false"
          >
            <RotateCcw class="w-3 h-3" /> Muat ulang
          </button>
        </div>
        <div v-if="showLimit" class="fixed inset-0 z-40" @click="showLimit = false" />
      </div>
    </div>
  </div>
</template>
