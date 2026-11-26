<script setup lang="ts">
/**
 * PlantEvolutionStage - Visualisasi utama evolusi tanaman
 * =======================================================
 * Ilustrasi besar + label fase + indikator sumber (estimasi/konfirmasi) yang
 * melakukan transisi halus antar tahap.
 *
 * Aturan animasi yang dijaga di sini:
 *   - Transisi HANYA berjalan ketika `transitionKey` benar-benar berubah
 *     (tahap/ID tanaman/ID catatan riwayat). Re-render biasa TIDAK memicu
 *     animasi, karena key tidak berubah.
 *   - Container berukuran tetap (aspect-ratio + tinggi eksplisit) ->
 *     tidak ada layout shift saat ilustrasi bertukar.
 *   - preferensi reduced-motion dihormati: pada prefers-reduced-motion transisi dimatikan
 *     sama sekali, tanpa kehilangan fungsionalitas (label & ilustrasi tetap
 *     berubah, hanya tanpa efek).
 *
 * Saat melihat riwayat catatan lama, tahap TIDAK dimajukan - hanya tampilan
 * yang berubah. `viewMode='history'` menjelaskan hal itu pada labelnya.
 *
 * Hero interaktif (segiempat):
 *   - Slider fase roadmap (geser/klik) untuk MEMPRITINJAU ilustrasi tiap fase.
 *     Pratinjau murni tampilan: TIDAK PERNAH mengubah fase aktif & tidak
 *     menulis apa pun. Fase hanya berubah setelah pengguna menekan tombol
 *     konfirmasi eksplisit (emit 'select-phase' -> panel konfirmasi di
 *     PlantProgressDetail dengan catatan opsional).
 *   - Chip ringkas progress % / hari ke / sisa hari di bawah ilustrasi.
 */
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import {
  STAGE_LABEL, STAGE_DESCRIPTION, GROWTH_STAGES, stageIndex, stageForPhase,
} from '~/utils/plantPhases'
import type { GrowthStage, RoadmapPhaseLike } from '~/utils/plantPhases'

const props = withDefaults(defineProps<{
  stage: GrowthStage
  plantName?: string | null
  category?: string | null
  imagePath?: string | null
  phaseNumber?: number | null
  phaseName?: string | null
  phaseSource?: 'system_estimate' | 'user_confirmed'
  /** Sumber tahap: 'live' = fase aktif, 'history' = sedang melihat riwayat. */
  viewMode?: 'live' | 'history'
  ageDays?: number | null
  loading?: boolean
  /** Hari tanam saat ini (untuk fil segmen fase aktif di timeline). */
  dayNumber?: number | null
  /** Daftar fase roadmap tanaman ini (mengaktifkan slider pratinjau fase). */
  phaseList?: RoadmapPhaseLike[] | null
  /** Nomor fase AKTIF (posisi awal slider). */
  activePhaseNumber?: number | null
  /** Chip ringkas: progress % / sisa hari / caption status khusus. */
  progressPercent?: number | null
  daysLeft?: number | null
  statusCaption?: string | null
  /** Menonaktifkan slider (mis. saat sedang melihat riwayat catatan). */
  locked?: boolean
}>(), {
  viewMode: 'live',
  phaseSource: 'system_estimate',
  phaseList: null,
  activePhaseNumber: null,
  progressPercent: null,
  daysLeft: null,
  statusCaption: null,
  locked: false,
  dayNumber: null,
})

const emit = defineEmits<{
  (e: 'exit-history'): void
  /** Minta konfirmasi/koreksi eksplisit ke fase tertentu (menulis data). */
  (e: 'select-phase', phaseNumber: number): void
}>()

// ============================================================
// Pratinjau fase via slider (MURNI tampilan)
// Menggeser slider TIDAK PERNAH mengubah fase aktif & tidak menulis apa pun.
// Fase hanya berubah lewat emit 'select-phase' -> panel konfirmasi eksplisit.
// ============================================================
const orderedPhases = computed<RoadmapPhaseLike[]>(() =>
  [...(props.phaseList ?? [])].sort((a, b) => (a.phase || 0) - (b.phase || 0)),
)

const activeIndex = computed(() => {
  const i = orderedPhases.value.findIndex(p => p.phase === props.activePhaseNumber)
  return i >= 0 ? i : -1
})

const previewIndex = ref<number | null>(null)

// Kembali ke posisi fase aktif ketika tanaman / fase aktif berganti
watch(
  () => [props.plantName, props.activePhaseNumber, orderedPhases.value.length],
  () => { previewIndex.value = null },
)

const sliderIndex = computed(() => {
  const n = orderedPhases.value.length
  if (n === 0) return 0
  if (previewIndex.value != null) return Math.min(Math.max(previewIndex.value, 0), n - 1)
  return activeIndex.value >= 0 ? activeIndex.value : 0
})

const previewPhase = computed<RoadmapPhaseLike | null>(() =>
  orderedPhases.value[sliderIndex.value] ?? null,
)

const isPreviewing = computed(() => {
  const p = previewPhase.value
  return p != null && p.phase !== props.activePhaseNumber
})

function onSlide(event: Event) {
  previewIndex.value = Number((event.target as HTMLInputElement).value)
}
function pickPhase(index: number) {
  previewIndex.value = index
}
function resetPreview() {
  previewIndex.value = null
}

// ============================================================
// Tahap/fase yang sedang DITAMPILKAN (pratinjau mengalahkan fase aktif)
// ============================================================
const shownStage = computed<GrowthStage>(() => {
  const p = previewPhase.value
  if (isPreviewing.value && p) {
    return stageForPhase(p, sliderIndex.value, orderedPhases.value.length)
  }
  return props.stage
})
const shownPhaseNumber = computed<number | null>(() =>
  isPreviewing.value ? previewPhase.value?.phase ?? null : props.phaseNumber ?? null,
)
const shownPhaseName = computed<string | null>(() =>
  isPreviewing.value ? previewPhase.value?.name ?? null : props.phaseName ?? null,
)

const stageLabel = computed(() => STAGE_LABEL[shownStage.value] || shownStage.value)
const stageDescription = computed(() => STAGE_DESCRIPTION[shownStage.value] || '')
const progressIndex = computed(() => stageIndex(shownStage.value))

// Bobot lebar tiap segmen timeline = durasi fase menurut roadmap
// (fase 10 hari lebih sempit dari fase 30 hari — data, bukan dekorasi).
function phaseWeight(p: RoadmapPhaseLike): number {
  const dur = p.duration_days
    ?? (p.start_day != null && p.end_day != null ? p.end_day - p.start_day + 1 : null)
  return Math.max(1, Math.round(dur ?? 1))
}

/**
 * Isi fil tiap segmen timeline (0..100) — dari hari tanam NYATA:
 *   fase lampau = 100, fase aktif = progres dalam fase (dari start/end_day),
 *   fase berikutnya = 0. Bila hari tidak diketahui -> setengah (netral).
 * Fase biologis TIDAK disimpulkan dari angka ini (tetap dari konfirmasi/estimasi).
 */
function segmentFill(i: number, p: RoadmapPhaseLike): number {
  if (activeIndex.value < 0) return 0
  if (i < activeIndex.value) return 100
  if (i > activeIndex.value) return 0
  const day = props.dayNumber
  if (day == null || p.start_day == null || p.end_day == null) return 50
  const dur = Math.max(1, p.end_day - p.start_day + 1)
  const into = Math.min(dur, Math.max(0, day - p.start_day + 1))
  return Math.round((into / dur) * 100)
}

// Warna/indikator label fase: selesai (abu) / aktif (hijau tebal) / berikutnya (muda)
// dan pratinjau (amber, mengikuti slider).
function labelColor(i: number): string {
  if (isPreviewing.value && i === sliderIndex.value) {
    return 'text-amber-800 border-amber-400 font-bold bg-amber-50'
  }
  if (i === activeIndex.value) return 'text-forest-700 border-forest-500 font-bold'
  if (activeIndex.value >= 0 && i < activeIndex.value) return 'text-gray-500 border-transparent'
  return 'text-gray-400 border-transparent'
}

const sourceLabel = computed(() =>
  props.phaseSource === 'user_confirmed' ? 'Dikonfirmasi pengguna' : 'Estimasi sistem',
)
const sourceIsConfirmed = computed(() => props.phaseSource === 'user_confirmed')
const isHistory = computed(() => props.viewMode === 'history')

/**
 * Kunci transisi. Berubah HANYA bila konten yang ditampilkan benar-benar
 * berbeda -> refresh data yang sama tidak men-trigger animasi ulang.
 */
const transitionKey = computed(() =>
  `${props.plantName || 'x'}::${shownStage.value}::${props.viewMode}::${shownPhaseNumber.value ?? 'na'}`,
)

const reducedMotion = ref(false)
onMounted(() => {
  if (!import.meta.client) return
  const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
  reducedMotion.value = mq.matches
  const handler = (e: MediaQueryListEvent) => { reducedMotion.value = e.matches }
  if (mq.addEventListener) mq.addEventListener('change', handler)
  else mq.addListener(handler)
  onUnmounted(() => {
    if (mq.removeEventListener) mq.removeEventListener('change', handler)
    else mq.removeListener(handler)
  })
})
</script>

<template>
  <section aria-label="Visualisasi pertumbuhan tanaman">
    <!-- Stage viewer: tinggi TETAP agar ilustrasi bertukar tanpa layout shift -->
    <div
      class="relative w-full rounded-3xl overflow-hidden shadow-sm
             bg-gradient-to-b from-mint-light via-mint to-white
             h-[290px] sm:h-[350px] flex items-end justify-center"
      :class="reducedMotion ? '' : 'transition-colors duration-500'"
    >
      <!-- Badge pratinjau fase (saat slider digeser ke fase lain) -->
      <span
        v-if="isPreviewing"
        class="absolute top-3 left-3 z-10 inline-flex items-center gap-1 rounded-full px-2.5 py-1
               text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200 shadow-sm"
        title="Sedang melihat pratinjau ilustrasi - fase aktif tanaman TIDAK berubah"
      >
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>
        </svg>
        Pratinjau fase
      </span>

      <!-- Badge mode riwayat (sumber fase tampil sebagai teks di bawah ilustrasi) -->
      <div v-if="isHistory" class="absolute top-3 left-3 z-10">
        <span
          class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold
                 bg-amber-100 text-amber-800 border border-amber-200 shadow-sm"
        >
          <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>
          </svg>
          Melihat riwayat
          <button
            type="button"
            class="underline underline-offset-2 hover:text-amber-900"
            @click="emit('exit-history')"
          >
            kembali
          </button>
        </span>
      </div>

      <!-- Ilustrasi (transisi hanya saat transitionKey berubah) -->
      <Transition
        mode="out-in"
        :enter-active-class="reducedMotion ? '' : 'transition-all duration-500 ease-out'"
        :leave-active-class="reducedMotion ? '' : 'transition-all duration-300 ease-in'"
        :enter-from-class="reducedMotion ? '' : 'opacity-0 translate-y-6 scale-95'"
        :enter-to-class="reducedMotion ? '' : 'opacity-100 translate-y-0 scale-100'"
        :leave-from-class="reducedMotion ? '' : 'opacity-100 translate-y-0 scale-100'"
        :leave-to-class="reducedMotion ? '' : 'opacity-0 -translate-y-3 scale-95'"
      >
        <div :key="transitionKey" class="flex items-end justify-center w-full pb-1">
          <PlantStageIllustration
            v-if="!loading"
            :stage="shownStage"
            :plant-name="plantName"
            :category="category"
            :image-path="imagePath"
            :size="260"
            class="drop-shadow-[0_8px_16px_rgba(30,70,32,0.18)]"
          />
          <div v-else class="w-[260px] h-[260px] flex items-end justify-center">
            <div class="w-40 h-40 rounded-full bg-white/60 animate-pulse" />
          </div>
        </div>
      </Transition>

      <!-- Ground line -->
      <div class="absolute bottom-0 left-0 right-0 h-px bg-forest-200/60" />
    </div>

    <!-- Nama fase aktif + sumbernya (estimasi/konfirmasi) -->
    <div class="mt-3 text-center">
      <div class="flex flex-wrap items-center justify-center gap-2">
        <h3 class="text-base font-bold text-charcoal leading-snug">
          {{ shownPhaseName || stageLabel }}
        </h3>
        <span
          v-if="statusCaption"
          class="inline-flex items-center rounded-full bg-amber-100 border border-amber-200
                 px-2 py-0.5 text-[10px] font-bold text-amber-700"
        >
          {{ statusCaption }}
        </span>
      </div>
      <p class="mt-1 text-[11px] text-slate">
        <template v-if="isPreviewing">
          Pratinjau ilustrasi — fase aktif: <strong class="text-charcoal">{{ phaseName || stageLabel }}</strong>
        </template>
        <template v-else>
          {{ sourceLabel }}
          <template v-if="shownPhaseNumber && orderedPhases.length">
            · Fase {{ shownPhaseNumber }} dari {{ orderedPhases.length }}
          </template>
        </template>
      </p>
    </div>

    <!-- Progress & umur + timeline fase (selesai / aktif / berikutnya) -->
    <div class="mt-4 rounded-2xl border border-gray-100 bg-white p-4">
      <div class="mb-3 flex items-end justify-between gap-3">
        <div class="min-w-0">
          <p class="text-[10px] font-bold uppercase tracking-wider text-gray-400">Progress &amp; Umur</p>
          <p class="mt-0.5 text-forest-700 leading-none">
            <span class="text-xl font-extrabold">{{ progressPercent ?? '—' }}</span><span class="text-[11px] font-bold">%</span>
          </p>
        </div>
        <p class="text-right text-[11px] leading-snug text-slate">
          <strong class="text-charcoal">Hari {{ ageDays ?? '—' }}</strong>
          <template v-if="daysLeft != null">
            <span class="block text-[10px] text-gray-400">sisa {{ daysLeft }} hari</span>
          </template>
        </p>
      </div>

      <!-- Timeline fase (lebar segmen = durasi menurut roadmap; fil dari hari tanam) -->
      <div v-if="orderedPhases.length > 1" class="relative">
        <div class="flex gap-1" aria-hidden="true">
          <div
            v-for="(p, i) in orderedPhases"
            :key="p.phase"
            class="relative h-2.5 overflow-hidden rounded-full bg-gray-200"
            :style="{ flexGrow: phaseWeight(p), flexBasis: '0%' }"
          >
            <div
              class="absolute inset-y-0 left-0 rounded-full ease-out"
              :class="[
                reducedMotion ? 'transition-none' : 'transition-all duration-700',
                i === activeIndex ? 'bg-forest-600' : 'bg-forest-300',
              ]"
              :style="{ width: `${segmentFill(i, p)}%` }"
            />
          </div>
        </div>

        <!-- Geser/klik = pratinjau ilustrasi fase; TIDAK menulis data -->
        <input
          type="range"
          min="0"
          :max="orderedPhases.length - 1"
          step="1"
          :value="sliderIndex"
          :disabled="locked"
          :aria-label="`Geser pratinjau ${orderedPhases.length} fase roadmap`"
          class="absolute inset-0 -top-3 h-9 w-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
          @input="onSlide"
        >

        <!-- Label fase: selesai (abu) / aktif (hijau tebal) / berikutnya (muda) -->
        <div class="mt-1.5 flex gap-1">
          <button
            v-for="(p, i) in orderedPhases"
            :key="`label-${p.phase}`"
            type="button"
            class="truncate rounded-md border-b-2 px-0.5 pb-1 pt-0.5 text-center text-[10px]
                   leading-tight transition-colors focus:outline-none
                   focus-visible:ring-2 focus-visible:ring-forest-300"
            :style="{ flexGrow: phaseWeight(p), flexBasis: '0%' }"
            :class="labelColor(i)"
            :title="`Fase ${p.phase}: ${p.name}`"
            :disabled="locked"
            @click="pickPhase(i)"
          >
            {{ p.name }}
          </button>
        </div>

        <!-- Aksi pratinjau: konfirmasi eksplisit ATAU kembali ke fase aktif -->
        <div
          v-if="isPreviewing && !locked"
          class="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl
                 border border-amber-200 bg-amber-50 px-3 py-2"
        >
          <p class="text-[11px] text-amber-800 leading-snug">
            Pratinjau <strong>{{ shownPhaseName || stageLabel }}</strong> —
            fase aktif tetap <strong>{{ phaseName || stageLabel }}</strong>.
          </p>
          <div class="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              class="rounded-full bg-forest-600 hover:bg-forest-700 text-white text-[11px]
                     font-bold px-3 py-1.5 transition-colors"
              title="Jadikan fase ini sebagai fase aktif - konfirmasi eksplisit dengan catatan opsional"
              @click="emit('select-phase', previewPhase?.phase ?? 0)"
            >
              Konfirmasi fase ini
            </button>
            <button
              type="button"
              class="text-[11px] font-bold text-amber-800 underline underline-offset-2"
              @click="resetPreview"
            >
              Kembali
            </button>
          </div>
        </div>
      </div>

      <!-- Fallback: indikator 5 tahap kanonik (roadmap fase tidak tersedia) -->
      <ol
        v-else
        class="grid grid-cols-5 gap-1.5"
        aria-label="Tahap evolusi tanaman"
      >
        <li
          v-for="(s, i) in GROWTH_STAGES"
          :key="s"
          class="flex flex-col items-center gap-1"
          :title="STAGE_LABEL[s]"
        >
          <div
            class="w-full h-2 rounded-full"
            :class="i < progressIndex
              ? 'bg-forest-500'
              : i === progressIndex
                ? 'bg-forest-400'
                : 'bg-gray-200'"
          />
          <span
            class="text-[9px] text-center leading-tight"
            :class="i === progressIndex ? 'text-forest-700 font-bold' : 'text-gray-400'"
          >
            {{ STAGE_LABEL[s].split(' / ')[0] }}
          </span>
        </li>
      </ol>
    </div>

    <!-- Deskripsi tahap (mengikuti pratinjau) + penjelasan ilustrasi -->
    <p v-if="stageDescription" class="mt-3 px-1 text-xs leading-relaxed text-slate">
      {{ stageDescription }}
    </p>
    <p class="mt-2 px-1 text-[10px] leading-snug text-gray-400">
      Ilustrasi bukan bukti kondisi aktual tanaman — kondisi sebenarnya
      tercatat pada catatan pertumbuhan.
    </p>
  </section>
</template>
