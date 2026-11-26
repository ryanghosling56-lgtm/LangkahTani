<script setup lang="ts">
/**
 * ChatRail - Strip ikon vertikal di KANAN (menemani sidebar riwayat kanan).
 * Selalu terlihat: toggle panel riwayat, pencarian, chat baru.
 * Setiap ikon punya tooltip label di KIRI saat hover (pure CSS,
 * tanpa dependency). Search/chat baru didelegasikan ke sidebar via event.
 */
import { PanelRight, PanelRightClose, Search, SquarePen } from '@lucide/vue'

defineProps<{ historyOpen: boolean }>()

const emit = defineEmits<{
  (e: 'toggle-history'): void
  (e: 'search'): void
  (e: 'new'): void
}>()
</script>

<template>
  <div class="w-[52px] shrink-0 h-full flex flex-col items-center py-3 gap-1.5 bg-white border-l border-slate-200">
    <!-- Toggle panel riwayat -->
    <div class="relative group">
      <button
        type="button"
        class="w-9 h-9 rounded-lg flex items-center justify-center transition-colors"
        :class="historyOpen ? 'bg-mint-light text-forest-700' : 'text-slate-500 hover:bg-slate-100 hover:text-forest-700'"
        :aria-expanded="historyOpen"
        aria-label="Buka/tutup riwayat chat"
        @click="emit('toggle-history')"
      >
        <component :is="historyOpen ? PanelRightClose : PanelRight" class="w-[18px] h-[18px]" />
      </button>
      <span
        class="rail-tooltip"
        :class="historyOpen ? 'opacity-0 pointer-events-none' : ''"
      >{{ historyOpen ? 'Tutup riwayat' : 'Riwayat chat' }}</span>
    </div>

    <!-- Pencarian (membuka sidebar + baris search) -->
    <div class="relative group">
      <button
        type="button"
        class="w-9 h-9 rounded-lg flex items-center justify-center text-slate-500 hover:bg-slate-100 hover:text-forest-700 transition-colors"
        aria-label="Cari percakapan"
        @click="emit('search')"
      >
        <Search class="w-[18px] h-[18px]" />
      </button>
      <span class="rail-tooltip">Cari percakapan</span>
    </div>

    <!-- Chat baru -->
    <div class="relative group">
      <button
        type="button"
        class="w-9 h-9 rounded-lg flex items-center justify-center text-slate-500 hover:bg-slate-100 hover:text-forest-700 transition-colors"
        aria-label="Chat baru"
        @click="emit('new')"
      >
        <SquarePen class="w-[18px] h-[18px]" />
      </button>
      <span class="rail-tooltip">Chat baru</span>
    </div>
  </div>
</template>

<style scoped>
/* Tooltip murni CSS: muncul di KIRI ikon saat hover/focus (rail di kanan) */
.rail-tooltip {
  position: absolute;
  right: calc(100% + 10px);
  top: 50%;
  transform: translateY(50%) translateX(4px);
  padding: 5px 9px;
  border-radius: 8px;
  background: #1f2937; /* charcoal */
  color: #fff;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  opacity: 0;
  visibility: hidden;
  pointer-events: none;
  transition: opacity 0.15s ease 0.35s, transform 0.15s ease 0.35s;
  box-shadow: 0 4px 12px rgb(0 0 0 / 0.15);
  z-index: 60;
}
.rail-tooltip::before {
  /* panah kecil menghadap kanan */
  content: '';
  position: absolute;
  left: 100%;
  top: 50%;
  transform: translateY(-50%);
  border: 5px solid transparent;
  border-left-color: #1f2937;
}
.group:hover .rail-tooltip,
.group:focus-within .rail-tooltip {
  opacity: 1;
  visibility: visible;
  transform: translateY(50%) translateX(0);
}

/* Hormati preferensi reduce-motion */
@media (prefers-reduced-motion: reduce) {
  .rail-tooltip {
    transition: none;
  }
}
</style>
