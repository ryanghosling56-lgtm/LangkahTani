<script setup lang="ts">
/**
 * PlantProgressDetail - Panel "Living Dashboard" di modal Detail Progress
 * =======================================================================
 * Menggabungkan SEMUA yang dibutuhkan visualisasi evolusi pertumbuhan
 * (hierarki: ilustrasi -> progress/timeline -> aksi -> detail terlipat):
 *   1. Hero: ilustrasi besar + transisi antar tahap + timeline fase
 *      interaktif (geser/klik = pratinjau; murni tampilan) + progress & umur
 *      (PlantEvolutionStage)
 *   2. Ringkasan estimasi vs konfirmasi (dengan aksi reset eksplisit)
 *   3. CTA utama "Analisis Tanaman" (AI) + opsi "Catat Manual" + form catatan
 *      (GrowthLogForm) + panel alur analisis (PlantAnalysisPanel)
 *   4. Ringkasan pengukuran terakhir (GrowthMetricsPanel)
 *   5. Terlipat (accordion): Perawatan & Kondisi, Riwayat Analisis (AI,
 *      terpisah dari catatan manual), Riwayat Catatan + Riwayat perubahan
 *      fase (GrowthHistoryList/GrowthMetricsPanel/PlantAnalysisHistory)
 *
 * Aturan yang dijaga:
 *   - SATU sumber data: payload `GET /growth` (sama untuk kartu & modal).
 *     Kalau backend belum siap (mis. migrasi 052 belum dijalankan), panel
 *     degradasi anggun ke roadmap frontend yang sudah ada - data lama tidak
 *     pernah dihapus atau diganti.
 *   - Membaca TIDAK PERNAH mengubah fase. Fase hanya berubah lewat aksi
 *     eksplisit pengguna (konfirmasi/koreksi) atau koreksi tanggal tanam.
 *   - Melihat riwayat catatan lama HANYA mengubah tampilan (mode history),
 *     tidak mengubah fase aktif.
 *   - "Belum dicatat" (null) tidak pernah ditampilkan sebagai 0.
 */
import { computed, ref, watch, nextTick } from 'vue'
import { Leaf, ChevronDown, History, Plus, ScanSearch } from '@lucide/vue'
import type { GrowthLog, GrowthLogInput, PhaseEvent, PlantAnalysis } from '~/types/growth'
import type { GrowthStage, RoadmapPhaseLike } from '~/utils/plantPhases'
import {
  stageForPhase,
  resolveActiveStage,
  STAGE_LABEL,
} from '~/utils/plantPhases'
import { stageForGrowth, illustrationFor } from '~/composables/usePlantGrowth'

const props = withDefaults(defineProps<{
  cropId: string
  plantName?: string | null
  scientificName?: string | null
  category?: string | null
  careTips?: string | null
  /** Roadmap frontend (fallback + sumber fase saat backend belum tersedia). */
  phases?: RoadmapPhaseLike[] | null
  dayNumber?: number | null
  currentPhase?: number | null
  /** True bila tanaman sudah panen (tampilan tetap konsisten). */
  harvested?: boolean
  /** Chip ringkas di hero (dihalaman induk): progress % / sisa hari / status. */
  progressPercent?: number | null
  daysLeft?: number | null
  statusCaption?: string | null
}>(), {
  phases: null,
  dayNumber: null,
  currentPhase: null,
  harvested: false,
  careTips: null,
  progressPercent: null,
  daysLeft: null,
  statusCaption: null,
})

const emit = defineEmits<{
  (e: 'feedback', payload: { type: 'success' | 'error'; text: string }): void
}>()

const {
  stateFor,
  fetchGrowth,
  fetchPhaseEvents,
  createLog,
  updateLog,
  deleteLog,
  confirmPhase,
  resetPhase,
  eventsFor,
} = usePlantGrowth()

// ============================================================
// Data (baca-saja dari backend; degradasi anggun ke roadmap)
// ============================================================
const growthState = computed(() => stateFor(props.cropId))
const growth = computed(() => growthState.value.data)
const loading = computed(() => growthState.value.loading && !growth.value)
const loadError = computed(() => growthState.value.error)

watch(
  () => props.cropId,
  async (id) => {
    if (!id) return
    // Tanaman berganti: alur/foto analisis lama dibersihkan, panel ditutup
    analysisOpen.value = false
    guardCropSwitch(id)
    if (!growthState.value.data) await fetchGrowth(id)
    await fetchPhaseEvents(id)
    // Riwayat analisis dimuat terpisah (membukanya tidak mengubah fase)
    await ensureHistory(id)
  },
  { immediate: true },
)

const phaseEvents = computed<PhaseEvent[]>(() => eventsFor(props.cropId))

// ============================================================
// Analisis Tanaman (AI): alur foto -> hasil -> tinjau/konfirmasi
// Riwayat analisis TAMPAH terpisah di accordion sendiri. Konfirmasi fase
// dari hasil AI tetap lewat alur fase user yang sudah ada (onHeroSelectPhase).
// ============================================================
const {
  ensureHistory,
  historyFor,
  historyState,
  historyError: analysisHistoryError,
  guardCropSwitch,
  openFromHistory,
} = usePlantAnalysis()

const analysisOpen = ref(false)
const analysisHistory = computed(() => historyFor(props.cropId))
const analysisHistoryLoading = computed(() => historyState(props.cropId).value)

// Ringkasan kondisi HANYA dari analisis yang sudah dikonfirmasi user.
// Estimasi AI yang masih draft tidak pernah dipakai sebagai "kondisi terkini".
const latestConfirmedAnalysis = computed<PlantAnalysis | null>(() =>
  analysisHistory.value.find((a) => a.is_confirmed) ?? null,
)
const ANALYSIS_CONDITION_LABEL: Record<string, string> = {
  healthy: 'Sehat',
  mild_issue: 'Masalah ringan',
  moderate_issue: 'Masalah sedang',
  severe_issue: 'Kondisi buruk',
  uncertain: 'Perlu pemeriksaan lanjut',
}
const latestConditionLabel = computed(() => {
  const c = latestConfirmedAnalysis.value?.overall_condition
  return c ? ANALYSIS_CONDITION_LABEL[c] || 'Perlu pemeriksaan lanjut' : 'Belum disimpulkan'
})
const latestAnalysisCaption = computed(() => {
  const iso = latestConfirmedAnalysis.value?.created_at
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleDateString('id-ID', {
      day: 'numeric', month: 'short', year: 'numeric',
    })
  } catch {
    return ''
  }
})

/** "Sedang ditampilkan" di accordion riwayat -> buka panel dengan hasil itu. */
function onOpenAnalysisFromHistory(a: PlantAnalysis) {
  openFromHistory(props.cropId, a)
  analysisOpen.value = true
}

/** Buka accordion riwayat = refresh daftar (baca-saja; fase tidak berubah). */
function onAnalysisToggle(e: Event) {
  const el = e.currentTarget as HTMLDetailsElement | null
  if (el?.open) void ensureHistory(props.cropId)
}

// Fase timeline: pakai payload backend bila ada, kalau tidak roadmap frontend
const phases = computed<RoadmapPhaseLike[]>(() => {
  const fromBackend = growth.value?.phases
  if (fromBackend && fromBackend.length) return fromBackend
  return props.phases ?? []
})

const dayNumber = computed(() => props.dayNumber ?? growth.value?.age_days ?? 1)

const phaseList = computed(() =>
  [...phases.value].sort((a, b) => (a.phase || 0) - (b.phase || 0)),
)

// ============================================================
// Fase aktif + sumbernya (estimasi vs konfirmasi)
// ============================================================
const phaseSource = computed(() => growth.value?.phase_source ?? 'system_estimate')
const phaseNumber = computed(() =>
  growth.value?.current_phase ?? props.currentPhase ?? null,
)
const phaseName = computed(() => {
  if (growth.value?.current_phase_name) return growth.value.current_phase_name
  const hit = phaseList.value.find((p) => p.phase === phaseNumber.value)
  return hit?.name ?? null
})
const estimatedPhaseName = computed(() => growth.value?.estimated_phase_name ?? null)
const estimatedDiffers = computed(() => Boolean(growth.value?.estimated_phase_differs))
const phaseDescription = computed(() => growth.value?.phase_description ?? null)

const activeStage = computed<GrowthStage>(() => {
  if (growth.value) {
    return stageForGrowth({
      phases: phaseList.value,
      dayNumber: dayNumber.value,
      phaseSource: growth.value.phase_source,
      currentPhase: growth.value.current_phase,
    })
  }
  // Backend belum tersedia: tetap pakai aturan posisi fase milik tanaman ini
  return resolveActiveStage({
    phases: phaseList.value,
    dayNumber: dayNumber.value,
    phaseOverride: null,
  })
})

// ============================================================
// Riwayat: menampilkan catatan lama TANPA mengubah fase aktif
// ============================================================
const viewLog = ref<GrowthLog | null>(null)
const isHistory = computed(() => viewLog.value !== null)

function stageForLog(log: GrowthLog): GrowthStage {
  const idx = log.phase_number != null ? Math.max(0, log.phase_number - 1) : 0
  return stageForPhase({ name: log.phase_name }, idx, Math.max(1, phaseList.value.length))
}

const displayStage = computed<GrowthStage>(() =>
  viewLog.value ? stageForLog(viewLog.value) : activeStage.value,
)

const displayPhaseNumber = computed(() =>
  viewLog.value ? viewLog.value.phase_number ?? phaseNumber.value : phaseNumber.value,
)
const displayPhaseName = computed(() =>
  viewLog.value ? viewLog.value.phase_name ?? phaseName.value : phaseName.value,
)
const displayPhaseSource = computed<'system_estimate' | 'user_confirmed'>(() =>
  viewLog.value
    ? (viewLog.value.phase_source ?? phaseSource.value)
    : phaseSource.value,
)

const imagePath = computed(() =>
  illustrationFor({
    plantName: props.plantName,
    stage: displayStage.value,
    phaseImages: growth.value?.phase_images ?? null,
  }).path,
)

function exitHistory() {
  viewLog.value = null
}

// ============================================================
// Form catatan (tambah / ubah)
// ============================================================
const showForm = ref(false)
const editingLog = ref<GrowthLog | null>(null)
const saving = ref(false)

function openAddForm() {
  editingLog.value = null
  showForm.value = true
  exitHistory()
}
function openEditForm(log: GrowthLog) {
  editingLog.value = log
  showForm.value = true
  exitHistory()
}
function closeForm() {
  showForm.value = false
  editingLog.value = null
}

async function onSubmit(payload: GrowthLogInput) {
  saving.value = true
  try {
    const ok = editingLog.value
      ? await updateLog(props.cropId, editingLog.value.id, payload)
      : await createLog(props.cropId, payload)
    if (ok) {
      emit('feedback', {
        type: 'success',
        text: editingLog.value
          ? 'Catatan pertumbuhan diperbarui.'
          : 'Catatan pertumbuhan tersimpan.',
      })
      closeForm()
    } else {
      emit('feedback', {
        type: 'error',
        text: growthState.value.error || 'Gagal menyimpan catatan pertumbuhan.',
      })
    }
  } finally {
    saving.value = false
  }
}

async function onRemoveLog(log: GrowthLog) {
  saving.value = true
  try {
    const ok = await deleteLog(props.cropId, log.id)
    if (viewLog.value?.id === log.id) exitHistory()
    emit('feedback', ok
      ? { type: 'success', text: 'Catatan pertumbuhan dihapus.' }
      : { type: 'error', text: growthState.value.error || 'Gagal menghapus catatan.' })
  } finally {
    saving.value = false
  }
}

function onSelectLog(log: GrowthLog) {
  viewLog.value = viewLog.value?.id === log.id ? null : log
}

// ============================================================
// Konfirmasi / koreksi fase (hanya eksplisit, tidak pernah otomatis)
// ============================================================
const pendingPhase = ref<number | null>(null)
const phaseNote = ref('')
const phaseBusy = ref(false)

function askConfirmPhase(p: RoadmapPhaseLike) {
  if (p.phase === phaseNumber.value) return
  pendingPhase.value = p.phase
  phaseNote.value = ''
}

/**
 * Dipanggil dari hero (tombol "Konfirmasi fase ini" pada slider pratinjau).
 * Pratinjau slider TIDAK menulis apa pun; tulis data terjadi hanya setelah
 * pengguna menekan tombol "Konfirmasi fase" pada panel di bawah ini.
 */
function onHeroSelectPhase(phaseNum: number) {
  const p = phaseList.value.find((x) => x.phase === phaseNum)
  if (!p) return
  askConfirmPhase(p)
  if (!import.meta.client) return
  nextTick(() => {
    document.getElementById('phase-confirm-panel')
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })
}
function cancelConfirmPhase() {
  pendingPhase.value = null
  phaseNote.value = ''
}
async function doConfirmPhase() {
  if (pendingPhase.value == null) return
  phaseBusy.value = true
  try {
    const ok = await confirmPhase(props.cropId, pendingPhase.value, phaseNote.value || undefined)
    emit('feedback', ok
      ? { type: 'success', text: 'Fase dikonfirmasi - ditandai sebagai konfirmasi pengguna.' }
      : { type: 'error', text: growthState.value.error || 'Gagal mengonfirmasi fase.' })
    if (ok) cancelConfirmPhase()
  } finally {
    phaseBusy.value = false
  }
}
async function doResetPhase() {
  phaseBusy.value = true
  try {
    const ok = await resetPhase(props.cropId)
    emit('feedback', ok
      ? { type: 'success', text: 'Fase kembali mengikuti estimasi sistem.' }
      : { type: 'error', text: growthState.value.error || 'Gagal mengembalikan fase ke estimasi.' })
  } finally {
    phaseBusy.value = false
  }
}

// Info perawatan sistem (bila roadmap tanaman ini memuat kunci tsb)
const careFromPhase = computed<Record<string, any> | null>(() => {
  const active = phaseList.value.find((p) => p.phase === phaseNumber.value)
  if (!active) return null
  const pick: Record<string, any> = {}
  const map: Record<string, string[]> = {
    sunlight: ['sunlight', 'cahaya', 'light'],
    water: ['water', 'air', 'penyiraman'],
    fertilizer: ['fertilizer', 'pemupukan', 'nutrisi'],
    temperature: ['temperature', 'suhu'],
    humidity: ['humidity', 'kelembapan'],
  }
  for (const [key, candidates] of Object.entries(map)) {
    const hit = candidates.find((c) => (active as any)[c] != null)
    if (hit) pick[key] = (active as any)[hit]
  }
  return Object.keys(pick).length ? pick : null
})

const metrics = computed(() => growth.value?.metrics ?? null)
const hasAnyLog = computed(() => (growth.value?.growth_log_total ?? 0) > 0)
const retryFetch = () => fetchGrowth(props.cropId)

const stageLabelText = computed(() => STAGE_LABEL[displayStage.value] || displayStage.value)
</script>

<template>
  <section aria-label="Visualisasi progress dan evolusi pertumbuhan" class="space-y-6">
    <!-- Error backend (mis. migrasi 052 belum dijalankan): non-blocking -->
    <div
      v-if="loadError && !loading"
      class="flex items-start gap-2 p-3 rounded-xl border border-amber-200 bg-amber-50"
      role="status"
    >
      <svg class="w-4 h-4 text-amber-500 mt-0.5 shrink-0" viewBox="0 0 24 24" fill="none"
           stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/>
        <path d="M12 9v4"/><path d="M12 17h.01"/>
      </svg>
      <div class="flex-1 min-w-0">
        <p class="text-xs font-bold text-amber-800">Data pertumbuhan belum dapat dimuat</p>
        <p class="text-[11px] text-amber-700 mt-0.5">
          Ringkasan fase di atas tetap memakai roadmap tanaman Anda.
          Detail catatan akan muncul setelah layanan tersedia.
        </p>
        <p class="text-[10px] text-amber-600/80 mt-0.5 break-all">{{ loadError }}</p>
      </div>
      <button
        type="button"
        class="shrink-0 rounded-full border border-amber-300 text-amber-800 text-[11px]
               font-bold px-3 py-1 hover:bg-amber-100 transition-colors"
        @click="retryFetch"
      >
        Coba lagi
      </button>
    </div>

    <!-- Skeleton saat memuat -->
    <div v-if="loading" class="space-y-3" aria-busy="true" aria-label="Memuat visualisasi">
      <div class="h-[290px] sm:h-[350px] rounded-3xl bg-gray-100 animate-pulse" />
      <div class="h-4 w-1/2 rounded bg-gray-100 animate-pulse" />
      <div class="h-4 w-2/3 rounded bg-gray-100 animate-pulse" />
      <div class="grid grid-cols-3 gap-3">
        <div v-for="i in 3" :key="i" class="h-20 rounded-2xl bg-gray-100 animate-pulse" />
      </div>
    </div>

    <template v-else>
      <!-- 1. Hero: ilustrasi besar + info fase + slider pratinjau fase -->
      <PlantEvolutionStage
        :stage="displayStage"
        :plant-name="plantName"
        :category="category"
        :image-path="imagePath"
        :phase-number="displayPhaseNumber"
        :phase-name="displayPhaseName"
        :phase-source="displayPhaseSource"
        :view-mode="isHistory ? 'history' : 'live'"
        :age-days="dayNumber"
        :day-number="dayNumber"
        :phase-list="phaseList"
        :active-phase-number="displayPhaseNumber"
        :progress-percent="progressPercent"
        :days-left="daysLeft"
        :status-caption="statusCaption"
        :locked="isHistory"
        @exit-history="exitHistory"
        @select-phase="onHeroSelectPhase"
      />

      <!-- Ringkasan estimasi vs konfirmasi (ringkas; reset = aksi eksplisit) -->
      <div
        v-if="!isHistory && (estimatedDiffers || phaseSource === 'user_confirmed')"
        class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-100 bg-blue-50/70 px-3.5 py-2.5"
      >
        <p class="text-xs text-blue-800 leading-snug">
          <template v-if="estimatedDiffers">
            Fase aktif = konfirmasi Anda. Perkiraan sistem:
            <strong>{{ estimatedPhaseName || '-' }}</strong>.
          </template>
          <template v-else>Fase aktif dari konfirmasi Anda (bukan estimasi sistem).</template>
        </p>
        <button
          v-if="phaseSource === 'user_confirmed'"
          type="button"
          class="shrink-0 text-[11px] font-bold text-blue-700 underline underline-offset-2
                 disabled:opacity-50"
          :disabled="phaseBusy"
          @click="doResetPhase"
        >
          Kembali ke estimasi sistem
        </button>
      </div>

      <p v-if="phaseDescription && !isHistory" class="text-xs text-slate leading-relaxed -mt-3">
        {{ phaseDescription }}
      </p>

      <!-- CTA utama: Analisis Tanaman (AI) + opsi catat manual -->
      <div class="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex flex-col sm:flex-row gap-2 w-full sm:w-auto">
          <button
            type="button"
            class="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-forest-600
                   px-5 py-3.5 text-sm font-bold text-white shadow-sm transition-colors
                   hover:bg-forest-500 disabled:opacity-60 sm:w-auto"
            :aria-expanded="analysisOpen"
            @click="analysisOpen = !analysisOpen"
          >
            <ScanSearch :size="16" />
            {{ analysisOpen ? 'Tutup Analisis' : 'Analisis Tanaman' }}
          </button>
          <button
            type="button"
            class="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-white
                   border border-gray-200 px-4 py-3 text-xs font-bold text-gray-700
                   transition-colors hover:bg-gray-50 disabled:opacity-60 sm:w-auto"
            :disabled="saving"
            @click="showForm && !editingLog ? closeForm() : openAddForm()"
          >
            <Plus :size="14" />
            {{ showForm && !editingLog ? 'Tutup form catatan' : 'Catat Manual' }}
          </button>
        </div>
        <span class="text-[11px] text-slate">
          {{ hasAnyLog
            ? `${growth?.growth_log_total} catatan tersimpan`
            : 'Ukur langsung: tinggi, daun, kanop' }}
        </span>
      </div>

      <!-- Ringkasan kondisi dari analisis AI yang SUDAH dikonfirmasi user -->
      <div
        v-if="latestConfirmedAnalysis"
        class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-forest-100 bg-mint-light/40 px-3.5 py-2.5"
      >
        <p class="text-xs text-charcoal leading-snug">
          <span class="font-bold">Kondisi terakhir (AI, terkonfirmasi):</span>
          {{ latestConditionLabel }}
          <span v-if="latestAnalysisCaption" class="text-slate"> · {{ latestAnalysisCaption }}</span>
        </p>
        <button
          type="button"
          class="shrink-0 text-[11px] font-bold text-forest-700 underline underline-offset-2"
          @click="onOpenAnalysisFromHistory(latestConfirmedAnalysis)"
        >
          Lihat hasil
        </button>
      </div>

      <!-- Panel Analisis Tanaman (AI): foto -> hasil -> tinjau -> simpan riwayat -->
      <PlantAnalysisPanel
        v-if="analysisOpen"
        :crop-id="cropId"
        :plant-name="plantName"
        :phases="phaseList.length ? phaseList : null"
        :current-phase="phaseNumber"
        :current-phase-name="phaseName"
        :age-days="dayNumber"
        @close="analysisOpen = false"
        @apply-phase="onHeroSelectPhase"
      />

      <!-- Form catatan (muncul saat CTA ditekan) -->
      <Transition
        enter-active-class="transition-all duration-300 ease-out"
        leave-active-class="transition-all duration-200 ease-in"
        enter-from-class="opacity-0 -translate-y-2"
        leave-to-class="opacity-0 -translate-y-2"
      >
        <div
          v-if="showForm"
          class="rounded-2xl border border-forest-100 bg-white p-4 shadow-sm"
        >
          <GrowthLogForm
            :crop-id="cropId"
            :plant-name="plantName"
            :phase-number="phaseNumber"
            :phase-name="phaseName"
            :existing="editingLog"
            :saving="saving"
            @submit="onSubmit"
            @cancel="closeForm"
          />
        </div>
      </Transition>

      <!-- Panel konfirmasi fase (dipicu dari timeline/preview; tulis data hanya saat tombol Konfirmasi) -->
      <div
        v-if="pendingPhase !== null"
        id="phase-confirm-panel"
        class="rounded-xl border border-forest-200 bg-mint-light/60 p-3.5"
      >
        <p class="text-xs text-charcoal">
          Jadikan <strong>{{ phaseList.find(p => p.phase === pendingPhase)?.name }}</strong>
          sebagai fase aktif tanaman ini?
          <span class="block text-[10px] text-slate mt-0.5">
            Statusnya menjadi "Dikonfirmasi pengguna" (bukan estimasi sistem).
            Riwayat catatan tidak dihapus.
          </span>
        </p>
        <input
          v-model="phaseNote"
          type="text"
          maxlength="500"
          placeholder="Catatan koreksi (opsional): mis. sudah berbunga sejak minggu lalu"
          class="mt-2 w-full rounded-lg border border-gray-200 px-2.5 py-1.5 text-xs
                 focus:outline-none focus:ring-2 focus:ring-forest-200"
        >
        <div class="flex justify-end gap-2 mt-2">
          <button
            type="button"
            class="rounded-full px-3 py-1 text-[11px] font-bold text-slate hover:bg-white/70"
            @click="cancelConfirmPhase"
          >
            Batal
          </button>
          <button
            type="button"
            class="rounded-full bg-forest-600 hover:bg-forest-700 text-white text-[11px]
                   font-bold px-3.5 py-1 disabled:opacity-60"
            :disabled="phaseBusy"
            @click="doConfirmPhase"
          >
            {{ phaseBusy ? 'Menyimpan…' : 'Konfirmasi fase' }}
          </button>
        </div>
      </div>

      <!-- Ringkasan pengukuran terakhir (tinggi/daun/kanop) -->
      <GrowthMetricsPanel
        :metrics="metrics"
        :care="careFromPhase"
        :care-tips="careTips"
        :latest-log="growth?.latest_log ?? null"
        :empty="!hasAnyLog"
        :loading="growthState.loading"
        :show-heading="false"
        :show-care="false"
        @add-note="openAddForm"
      />

      <!-- Perawatan & kondisi (terlipat; data user + rekomendasi sistem) -->
      <details class="group rounded-2xl border border-gray-100 bg-white">
        <summary class="flex cursor-pointer select-none list-none items-center justify-between gap-3
                        px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest-300
                        [&::-webkit-details-marker]:hidden">
          <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
            <Leaf :size="15" class="text-forest-500" />
            Perawatan &amp; Kondisi
          </h4>
          <span class="flex items-center gap-2">
            <span class="text-[10px] text-gray-400">penyiraman · pupuk · hama</span>
            <ChevronDown :size="16" class="text-gray-400 transition-transform group-open:rotate-180" />
          </span>
        </summary>
        <div class="px-4 pb-4">
          <GrowthMetricsPanel
            :metrics="metrics"
            :care="careFromPhase"
            :care-tips="careTips"
            :latest-log="growth?.latest_log ?? null"
            :empty="!hasAnyLog"
            :loading="growthState.loading"
            care-only
          />
        </div>
      </details>

      <!-- Riwayat Analisis Tanaman (AI) — terlipat, terpisah dari catatan manual -->
      <details
        class="group rounded-2xl border border-gray-100 bg-white"
        @toggle="onAnalysisToggle"
      >
        <summary class="flex cursor-pointer select-none list-none items-center justify-between gap-3
                        px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest-300
                        [&::-webkit-details-marker]:hidden">
          <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
            <ScanSearch :size="15" class="text-forest-500" />
            Riwayat Analisis
            <span class="text-[10px] font-normal text-gray-400">({{ analysisHistory.length }})</span>
          </h4>
          <span class="flex items-center gap-2">
            <span class="text-[10px] text-gray-400">hasil AI · terpisah dari catatan</span>
            <ChevronDown :size="16" class="text-gray-400 transition-transform group-open:rotate-180" />
          </span>
        </summary>
        <div class="px-4 pb-4">
          <PlantAnalysisHistory
            :crop-id="cropId"
            :analyses="analysisHistory"
            :loading="analysisHistoryLoading"
            :error="analysisHistoryError"
            @open="onOpenAnalysisFromHistory"
          />
        </div>
      </details>

      <!-- Riwayat catatan + perubahan fase (terlipat; membuka TIDAK mengubah fase) -->
      <details class="group rounded-2xl border border-gray-100 bg-white">
        <summary class="flex cursor-pointer select-none list-none items-center justify-between gap-3
                        px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest-300
                        [&::-webkit-details-marker]:hidden">
          <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
            <History :size="15" class="text-forest-500" />
            Riwayat Catatan
            <span class="text-[10px] font-normal text-gray-400">({{ growth?.growth_log_total ?? 0 }})</span>
          </h4>
          <span class="flex items-center gap-2">
            <span v-if="isHistory" class="text-[10px] text-amber-700 font-semibold">sedang melihat riwayat</span>
            <ChevronDown :size="16" class="text-gray-400 transition-transform group-open:rotate-180" />
          </span>
        </summary>
        <div class="px-4 pb-4">
          <GrowthHistoryList
            :logs="growth?.growth_logs ?? []"
            :loading="growthState.loading"
            :selected-id="viewLog?.id ?? null"
            :editable="!saving"
            :show-heading="false"
            @select="onSelectLog"
            @edit="openEditForm"
            @remove="onRemoveLog"
            @add="openAddForm"
          />

          <!-- Riwayat perubahan fase (hanya dari aksi eksplisit) -->
          <div v-if="phaseEvents.length" class="mt-3">
            <p class="mb-1.5 text-[10px] font-bold uppercase tracking-wider text-gray-400">
              Perubahan fase
            </p>
            <ul class="space-y-1">
              <li
                v-for="ev in phaseEvents.slice(0, 3)"
                :key="ev.id"
                class="flex items-start gap-1.5 text-[11px] text-slate"
              >
                <span
                  class="mt-1 inline-block h-1.5 w-1.5 shrink-0 rounded-full"
                  :class="ev.action === 'reset_to_estimate' ? 'bg-blue-400' : 'bg-forest-400'"
                />
                <span>
                  {{ ev.action === 'reset_to_estimate'
                    ? 'Kembali ke estimasi sistem'
                    : `${ev.action === 'corrected' ? 'Koreksi' : 'Konfirmasi'} fase ke "${ev.to_phase_name || `fase ${ev.to_phase_number}`}"` }}
                  <template v-if="ev.note"> — {{ ev.note }}</template>
                  <span class="text-gray-400">
                    · {{ ev.created_at ? new Date(ev.created_at).toLocaleDateString('id-ID', { day: 'numeric', month: 'short' }) : '' }}
                  </span>
                </span>
              </li>
            </ul>
          </div>
        </div>
      </details>

      <!-- Sumber ilustrasi: tahap yang sedang ditampilkan -->
      <p class="text-[10px] leading-snug text-gray-400 -mt-2">
        Tahap ditampilkan: <strong>{{ stageLabelText }}</strong>
        <template v-if="isHistory">
          (pratinjau catatan {{ viewLog?.recorded_at
            ? new Date(viewLog.recorded_at).toLocaleDateString('id-ID')
            : '-' }} — fase aktif tidak berubah)
        </template>
      </p>
    </template>
  </section>
</template>
