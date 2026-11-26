<script setup lang="ts">
/**
 * GrowthHistoryList - Riwayat catatan pertumbuhan
 * ================================================
 * - Menampilkan daftar catatan terbaru (tanggal terlama -> terbaru).
 * - Klik salah satu catatan -> men-preview ilustrasi & metrik catatan tsb
 *   pada visualisasi utama TANPA mengubah fase aktif (mode `history`).
 * - Tombol "Kembali ke fase aktif" dipancarkan lewat `select` / `exit`.
 * - Hanya boleh mengubah/menghapus milik sendiri; backend juga menegakkan ini.
 */
import { computed } from 'vue'
import type { GrowthLog } from '~/types/growth'
import { STAGE_LABEL, stageForPhase } from '~/utils/plantPhases'

const props = withDefaults(defineProps<{
  logs: GrowthLog[]
  loading?: boolean
  selectedId?: string | null
  editable?: boolean
  /** Sembunyikan header internal (dipakai bila daftar dibungkus accordion). */
  showHeading?: boolean
}>(), {
  loading: false,
  selectedId: null,
  editable: true,
  showHeading: true,
})

const emit = defineEmits<{
  (e: 'select', log: GrowthLog): void
  (e: 'edit', log: GrowthLog): void
  (e: 'remove', log: GrowthLog): void
  (e: 'add'): void
}>()

const sorted = computed(() =>
  [...props.logs].sort((a, b) => String(b.recorded_at).localeCompare(String(a.recorded_at))),
)

const confirmDelete = ref<string | null>(null)

function askDelete(log: GrowthLog) {
  confirmDelete.value = log.id
}
function cancelDelete() {
  confirmDelete.value = null
}
function doDelete(log: GrowthLog) {
  confirmDelete.value = null
  emit('remove', log)
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  try {
    return new Date(iso).toLocaleDateString('id-ID', {
      day: 'numeric', month: 'short', year: 'numeric',
    })
  } catch {
    return iso.slice(0, 10)
  }
}

function stageLabelOf(log: GrowthLog): string {
  const stage = stageForPhase({ name: log.phase_name }, 0, 1)
  return STAGE_LABEL[stage] || log.phase_name || '-'
}

const metricsLine = (log: GrowthLog): string => {
  const parts: string[] = []
  if (log.height_cm != null) parts.push(`${log.height_cm} cm`)
  if (log.leaf_count != null) parts.push(`${log.leaf_count} daun`)
  if (log.canopy_width_cm != null) {
    const what = log.canopy_measure_type === 'stem_diameter' ? 'diameter batang' : 'kanop'
    parts.push(`${log.canopy_width_cm} cm ${what}`)
  }
  return parts.length ? parts.join(' · ') : 'Belum ada pengukuran'
}
</script>

<template>
  <section aria-label="Riwayat catatan pertumbuhan">
    <div v-if="showHeading" class="flex items-center justify-between gap-3 mb-3">
      <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
        <svg class="w-4 h-4 text-forest-500" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>
        </svg>
        Riwayat catatan
        <span class="text-[10px] font-normal text-gray-400">({{ logs.length }})</span>
      </h4>
      <button
        type="button"
        class="inline-flex items-center gap-1 text-xs font-bold text-forest-700 hover:text-forest-800"
        @click="emit('add')"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2.5" stroke-linecap="round">
          <path d="M12 5v14M5 12h14"/>
        </svg>
        Tambah
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="space-y-2">
      <div v-for="i in 3" :key="i" class="h-16 rounded-2xl bg-gray-100 animate-pulse" />
    </div>

    <!-- Kosong -->
    <div
      v-else-if="!sorted.length"
      class="rounded-2xl border border-dashed border-gray-300 bg-gray-50 p-6 text-center"
    >
      <p class="text-sm font-semibold text-charcoal">Belum ada catatan pertumbuhan</p>
      <p class="text-xs text-slate mt-1">
        Setiap pengukuran yang Anda catat akan tersimpan di sini beserta tanggalnya.
        Riwayat tidak mengubah fase aktif tanaman.
      </p>
      <button
        type="button"
        class="mt-3 inline-flex items-center gap-1.5 rounded-full bg-forest-600 hover:bg-forest-700
               text-white text-xs font-bold px-4 py-2 transition-colors"
        @click="emit('add')"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2.5" stroke-linecap="round">
          <path d="M12 5v14M5 12h14"/>
        </svg>
        Catat sekarang
      </button>
    </div>

    <!-- Daftar -->
    <ul v-else class="space-y-2">
      <li
        v-for="log in sorted"
        :key="log.id"
        class="rounded-2xl border transition-colors"
        :class="selectedId === log.id
          ? 'border-forest-400 bg-mint-light/60'
          : 'border-forest-100 bg-white hover:border-forest-200'"
      >
        <button
          type="button"
          class="w-full text-left px-4 py-3"
          :aria-pressed="selectedId === log.id"
          @click="emit('select', log)"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <p class="text-xs font-bold text-charcoal flex flex-wrap items-center gap-1.5">
                {{ fmtDate(log.recorded_at) }}
                <span
                  v-if="selectedId === log.id"
                  class="inline-flex items-center rounded-full bg-forest-600 text-white
                         px-1.5 py-0.5 text-[9px]"
                >
                  sedang ditampilkan
                </span>
              </p>
              <p class="text-[11px] text-slate mt-0.5 truncate">
                {{ stageLabelOf(log) }}
                <template v-if="log.phase_source === 'user_confirmed'">
                  · <span class="text-forest-600 font-semibold">dikonfirmasi</span>
                </template>
              </p>
              <p class="text-[11px] text-charcoal/80 mt-1">
                {{ metricsLine(log) }}
              </p>
              <p
                v-if="log.description"
                class="text-[11px] text-slate mt-1 line-clamp-2"
              >
                {{ log.description }}
              </p>
            </div>

            <div class="shrink-0 flex flex-col items-end gap-1">
              <div
                v-if="log.photo_url"
                class="w-10 h-10 rounded-lg overflow-hidden border border-forest-100 bg-mint-light"
              >
                <NuxtImg
                  :src="log.photo_url"
                  :width="80" :height="80"
                  format="webp" quality="75"
                  fit="cover"
                  :alt="`Foto ${fmtDate(log.recorded_at)}`"
                  loading="lazy"
                  class="w-full h-full object-cover"
                />
              </div>
            </div>
          </div>
        </button>

        <!-- Aksi per catatan -->
        <div
          v-if="editable"
          class="px-4 pb-3 -mt-1 flex items-center justify-end gap-3"
        >
          <template v-if="confirmDelete === log.id">
            <span class="text-[10px] text-slate">Hapus catatan ini?</span>
            <button
              type="button"
              class="text-[10px] font-bold text-red-600 hover:underline"
              @click="doDelete(log)"
            >
              Ya, hapus
            </button>
            <button
              type="button"
              class="text-[10px] font-bold text-slate hover:underline"
              @click="cancelDelete"
            >
              Batal
            </button>
          </template>
          <template v-else>
            <button
              type="button"
              class="text-[10px] font-bold text-forest-700 hover:underline"
              @click="emit('edit', log)"
            >
              Ubah
            </button>
            <button
              type="button"
              class="text-[10px] font-bold text-red-500 hover:underline"
              @click="askDelete(log)"
            >
              Hapus
            </button>
          </template>
        </div>
      </li>
    </ul>
  </section>
</template>
