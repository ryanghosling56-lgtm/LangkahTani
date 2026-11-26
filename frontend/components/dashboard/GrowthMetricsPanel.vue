<script setup lang="ts">
/**
 * GrowthMetricsPanel - Metrik pertumbuhan + info perawatan
 * =========================================================
 * Prinsip integritas data yang dijaga di sini:
 *   - `null` = belum pernah dicatat  -> tampil "Belum dicatat" + ajakan mencatat.
 *   - `0`    = pengguna memang mencatat nol -> tampil "0".
 *   - TIDAK PERNAH angka hasil tebakan sistem dicampur dengan data terukur.
 *   - Rekomendasi sistem (dari roadmap) ditandai jelas sebagai "Estimasi",
 *     terpisah dari data pengguna.
 *   - Delta antar-catatan memakai selisih riil dua catatan terakhir, dan bila
 *     hanya ada <=1 catatan ditulis "Belum ada pembanding" (bukan 0).
 */
import { computed } from 'vue'
import type { GrowthLog, GrowthMetrics } from '~/types/growth'

const props = withDefaults(defineProps<{
  metrics: GrowthMetrics | null
  /** Data care (rekomendasi) dari roadmap, jika tersedia. */
  care?: Record<string, any> | null
  loading?: boolean
  /** true bila belum ada catatan pertumbuhan sama sekali. */
  empty?: boolean
  /** Catatan terakhir (untuk deskripsi bebas yang tidak ada di agregat metrics). */
  latestLog?: GrowthLog | null
  /** Tips perawatan umum dari master tanaman (ditandai sebagai sumber sistem). */
  careTips?: string | null
  /** Sembunyikan header internal (dipakai bila panel dibungkus accordion). */
  showHeading?: boolean
  /** Tampilkan bagian "Perawatan & kondisi". */
  showCare?: boolean
  /** true = render HANYA daftar perawatan (untuk mode accordion). */
  careOnly?: boolean
}>(), {
  care: null,
  empty: false,
  latestLog: null,
  careTips: null,
  showHeading: true,
  showCare: true,
  careOnly: false,
})

const emit = defineEmits<{
  (e: 'add-note'): void
}>()

/** Nilai terukur terakhir + delta terhadap catatan sebelumnya (key = backend). */
const rows = computed(() => {
  const m = props.metrics
  if (!m) return []
  const canopyLabel = m.canopy_measure_type === 'stem_diameter'
    ? 'Diameter batang'
    : 'Lebar kanop'
  return [
    {
      key: 'height',
      label: 'Tinggi',
      unit: 'cm',
      value: m.height_cm ?? null,
      delta: m.height_delta_cm ?? null,
      icon: 'M12 3v18M7 8l5-5 5 5',
    },
    {
      key: 'leaves',
      label: 'Jumlah daun',
      unit: 'helai',
      value: m.leaf_count ?? null,
      delta: m.leaf_count_delta ?? null,
      icon: 'M4 19c8 0 14-6 16-15-9 1-16 7-16 15z',
    },
    {
      key: 'canopy',
      label: canopyLabel,
      unit: 'cm',
      value: m.canopy_width_cm ?? null,
      delta: m.canopy_width_delta_cm ?? null,
      icon: 'M3 12h18M6 8h12M6 16h12',
    },
  ] as Array<{
    key: string
    label: string
    unit: string
    value: number | null
    delta: number | null
    icon: string
  }>
})

const careRows = computed(() => {
  const care = props.care || {}
  const metrics = props.metrics
  const out: Array<{ label: string; value: string; source: 'user' | 'system' }> = []

  const push = (label: string, value: unknown, source: 'user' | 'system') => {
    if (value === null || value === undefined || value === '') return
    out.push({ label, value: String(value), source })
  }

  // Data perawatan dari catatan terakhir (aktual, milik pengguna)
  if (metrics) {
    push('Penyiraman', metrics.watering_volume_ml != null
      ? `${metrics.watering_volume_ml} ml${metrics.watering_frequency ? ` / ${metrics.watering_frequency}` : ''}`
      : null, 'user')
    push('Pemupukan', metrics.fertilizer_type
      ? `${metrics.fertilizer_type}${metrics.fertilizer_dose ? ` — ${metrics.fertilizer_dose}` : ''}`
      : null, 'user')
    push('Kondisi fisik', metrics.condition_status, 'user')
    push('Hama/penyakit', metrics.symptoms, 'user')
    push('Warna daun', metrics.leaf_color, 'user')
    push('Catatan terakhir', props.latestLog?.description ?? null, 'user')
  }

  // Rekomendasi sistem dari roadmap (estimasi, bukan pengukuran)
  if (care.sunlight) push('Cahaya matahari', care.sunlight, 'system')
  if (care.water) push('Air (estimasi)', care.water, 'system')
  if (care.fertilizer) push('Pupuk (estimasi)', care.fertilizer, 'system')
  if (care.temperature) push('Suhu (estimasi)', care.temperature, 'system')
  if (care.humidity) push('Kelembapan (estimasi)', care.humidity, 'system')
  if (props.careTips) push('Tips perawatan tanaman', props.careTips, 'system')

  return out
})

function formatDelta(delta: number | null, unit: string): string | null {
  if (delta === null || delta === undefined) return null
  if (delta === 0) return 'tetap'
  const sign = delta > 0 ? '+' : ''
  return `${sign}${delta} ${unit}`
}
</script>

<template>
  <section aria-label="Metrik pertumbuhan">
    <div v-if="showHeading && !careOnly" class="flex items-center justify-between gap-3 mb-3">
      <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
        <svg class="w-4 h-4 text-forest-500" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>
        </svg>
        Pengukuran terakhir
      </h4>
      <span class="text-[10px] text-gray-400">Data terukur milik Anda</span>
    </div>

    <!-- Loading -->
    <div v-if="loading && !careOnly" class="grid grid-cols-1 sm:grid-cols-3 gap-3">
      <div v-for="i in 3" :key="i" class="h-20 rounded-2xl bg-gray-100 animate-pulse" />
    </div>

    <!-- Kosong: belum ada catatan -->
    <div
      v-else-if="!careOnly && (empty || !metrics || rows.every(r => r.value === null))"
      class="rounded-2xl border border-dashed border-gray-300 bg-gray-50 p-5 text-center"
    >
      <div class="mx-auto w-10 h-10 rounded-full bg-white flex items-center justify-center mb-2">
        <svg class="w-5 h-5 text-gray-400" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>
        </svg>
      </div>
      <p class="text-sm font-semibold text-charcoal">Belum dicatat</p>
      <p class="text-xs text-slate mt-1">
        Tinggi, jumlah daun, dan lebar kanop belum pernah diukur untuk tanaman ini.
        Sistem tidak mengarang angkanya.
      </p>
      <button
        type="button"
        class="mt-3 inline-flex items-center gap-1.5 rounded-full bg-forest-600 hover:bg-forest-700
               text-white text-xs font-bold px-4 py-2 transition-colors"
        @click="emit('add-note')"
      >
        <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 5v14M5 12h14"/>
        </svg>
        Catat pengukuran pertama
      </button>
    </div>

    <!-- Metrik -->
    <div v-else-if="!careOnly" class="grid grid-cols-1 sm:grid-cols-3 gap-3">
      <article
        v-for="row in rows"
        :key="row.key"
        class="rounded-2xl border border-forest-100 bg-white p-4"
      >
        <div class="flex items-center gap-1.5 text-slate">
          <svg class="w-3.5 h-3.5 text-forest-500" viewBox="0 0 24 24" fill="none"
               stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path :d="row.icon" />
          </svg>
          <span class="text-[11px] font-semibold">{{ row.label }}</span>
        </div>

        <p v-if="row.value !== null && row.value !== undefined" class="mt-1.5">
          <span class="text-2xl font-extrabold text-charcoal">{{ row.value }}</span>
          <span class="text-xs text-slate ml-1">{{ row.unit }}</span>
        </p>
        <p v-else class="mt-1.5 text-sm font-semibold text-gray-400">Belum dicatat</p>

        <p class="text-[10px] mt-1.5">
          <template v-if="row.value === null || row.value === undefined">
            <button
              type="button"
              class="text-forest-600 font-bold hover:underline"
              @click="emit('add-note')"
            >
              Tambah catatan
            </button>
          </template>
          <template v-else-if="formatDelta(row.delta, row.unit)">
            <span
              :class="row.delta && row.delta > 0
                ? 'text-forest-600 font-bold'
                : row.delta && row.delta < 0
                  ? 'text-amber-600 font-bold'
                  : 'text-gray-400'"
            >
              {{ formatDelta(row.delta, row.unit) }}
            </span>
            <span class="text-gray-400"> vs catatan sebelumnya</span>
          </template>
          <template v-else>
            <span class="text-gray-400">Belum ada pembanding</span>
          </template>
        </p>
      </article>
    </div>

    <!-- Info perawatan (aktual + estimasi, ditandai) -->
    <div v-if="careRows.length && (careOnly || showCare)" class="mt-5">
      <div class="flex items-center justify-between gap-3 mb-2">
        <h4 class="text-sm font-bold text-charcoal">Perawatan & kondisi</h4>
        <span class="text-[10px] text-gray-400">
          <span class="text-forest-600 font-bold">Petak hijau</span> = data Anda ·
          bertanda estimasi = saran sistem
        </span>
      </div>
      <ul class="rounded-2xl border border-forest-100 divide-y divide-forest-50 overflow-hidden bg-white">
        <li
          v-for="row in careRows"
          :key="row.label"
          class="flex items-start justify-between gap-3 px-4 py-2.5"
        >
          <span class="text-xs text-slate shrink-0">{{ row.label }}</span>
          <span
            class="text-xs text-charcoal text-right"
            :class="row.source === 'system' ? 'text-slate italic' : 'font-semibold'"
          >
            {{ row.value }}
            <span v-if="row.source === 'system'" class="block text-[9px] text-gray-400 not-italic">
              estimasi sistem
            </span>
          </span>
        </li>
      </ul>
    </div>
  </section>
</template>
