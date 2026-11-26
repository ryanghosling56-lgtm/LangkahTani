<script setup lang="ts">
/**
 * LangkahTani - Tur Panduan Interaktif (Tahap 27)
 * ====================================================
 * Overlay spotlight + tooltip 7 langkah yang menyorot elemen dashboard
 * LangkahTani secara bergantian:
 *   1 profil -> 2 cuaca & insight -> 3 progres kebun ->
 *   4 menu Kebun -> 5 menu Tugas -> 6 menu Pengetahuan -> 7 menu Chat AI
 *
 * Mekanisme:
 *  - Elemen target dicari via atribut data-tour (definisi di
 *    ~/types/interactive-tour.ts, selector berprioritas: sidebar desktop
 *    lalu bottom-nav/aksi-cepat mobile) — target dipilih yang terlihat
 *    di viewport, lalu di-scroll ke tengah bila pinggir.
 *  - Cincin sorot memakai box-shadow 9999px => area target TETAP TERANG
 *    (lubang) sedangkan sisanya dim; elemen penangkap klik transparan
 *    memblokir interaksi di belakang tur.
 *  - Tooltip: desktop diposisikan di sisi yang muat (bawah/atas/kanan/
 *    kiri, di-clamp ke viewport); mobile fixed atas-bawah yang dijaga
 *    tidak menimpa target. Indikator "n dari 7".
 *  - Navigasi: Sebelumnya / Berikutnya / Lewati / Selesai; langkah
 *    terakhir menampilkan kartu penutup + CTA pertama kali.
 *
 * State & persistensi ada di useInteractiveTour (Supabase migrasi 048 +
 * fallback localStorage mode degradasi).
 */
import {
  User,
  CloudSun,
  TrendingUp,
  Sprout,
  ClipboardCheck,
  ClipboardList,
  BookOpen,
  MessageCircle,
  CheckCircle2,
} from '@lucide/vue'
import type { TourStepId } from '~/types/interactive-tour'
import { TOUR_STEPS, TOUR_TOTAL, TOUR_FINISH_TITLE } from '~/types/interactive-tour'

const tour = useInteractiveTour()
const route = useRoute()

// PENTING (Vue ref unwrap): ref di dalam objek TIDAK di-auto-unwrap
// template — ekspos sebagai binding top-level.
const isActive = tour.active
const isFinished = tour.finishedView
const stepIndex = tour.index
const currentStep = tour.step
const isFinalStep = tour.isLast
const hasCrops = tour.hasCrops

const STEP_ICONS: Record<TourStepId, any> = {
  profile: User,
  weather: CloudSun,
  growth: TrendingUp,
  'nav-kebun': Sprout,
  'nav-tugas': ClipboardCheck,
  'nav-pengetahuan': BookOpen,
  'nav-chat': MessageCircle,
}

const stepIcon = computed(() => STEP_ICONS[currentStep.value?.id] || Sprout)

// ===================== Ukuran & posisi =====================
const targetRect = ref<{ x: number; y: number; w: number; h: number } | null>(null)
const viewport = ref({ w: 1280, h: 800 })
const isDesktop = ref(true)
const tooltipRef = ref<HTMLElement | null>(null)
const tooltipSize = ref({ w: 340, h: 220 })

const TOOLTIP_W = 340

/**
 * Cari elemen target langkah. Prioritas: elemen yang sudah terlihat di
 * viewport; bila tak ada (mis. widget di bawah lipatan mobile), pakai
 * elemen yang sudah terender -> measure() akan meng-scroll ke tengah.
 */
function resolveTarget(): HTMLElement | null {
  if (!process.client) return null
  const step = TOUR_STEPS[Math.min(stepIndex.value, TOUR_TOTAL - 1)]
  let offscreen: HTMLElement | null = null
  for (const sel of step.selectors) {
    const els = document.querySelectorAll<HTMLElement>(sel)
    for (const el of els) {
      const r = el.getBoundingClientRect()
      if (r.width <= 0 || r.height <= 0) continue
      if (
        r.bottom > 0 && r.top < viewport.value.h &&
        r.right > 0 && r.left < viewport.value.w
      ) {
        return el
      }
      if (!offscreen) offscreen = el
    }
  }
  return offscreen
}

function measure(): void {
  if (!process.client || !isActive.value) return
  viewport.value = { w: window.innerWidth, h: window.innerHeight }
  isDesktop.value = window.innerWidth >= 1024

  if (isFinished.value) {
    targetRect.value = null
    return
  }

  const el = resolveTarget()
  if (!el) {
    targetRect.value = null
    return
  }
  let r = el.getBoundingClientRect()
  // Jauhkan target dari tepi viewport (tooltip mobile & topbar sticky)
  const margin = 96
  if (r.top < margin || r.bottom > viewport.value.h - margin) {
    el.scrollIntoView({ block: 'center' })
    r = el.getBoundingClientRect()
  }
  targetRect.value = { x: r.left, y: r.top, w: r.width, h: r.height }

  const t = tooltipRef.value?.getBoundingClientRect()
  if (t && t.width > 0 && t.height > 0) {
    if (Math.abs(t.width - tooltipSize.value.w) > 1 || Math.abs(t.height - tooltipSize.value.h) > 1) {
      tooltipSize.value = { w: t.width, h: t.height }
    }
  }
}

/** Cincin sorot: lubang terang di atas dim gelap 9999px. */
const ringStyle = computed(() => {
  const r = targetRect.value
  if (!r) return {}
  const pad = 6
  return {
    left: `${Math.max(2, r.x - pad)}px`,
    top: `${Math.max(2, r.y - pad)}px`,
    width: `${r.w + pad * 2}px`,
    height: `${r.h + pad * 2}px`,
    border: '2px solid rgba(16, 185, 129, 0.9)',
    boxShadow:
      '0 0 0 3px rgba(16, 185, 129, 0.55), 0 0 0 9999px rgba(17, 24, 39, 0.55)',
  }
})

function clamp(v: number, min: number, max: number): number {
  return Math.min(Math.max(v, min), max)
}

/** Posisi tooltip: desktop dekat target & clamp ke viewport; mobile pita atas/bawah. */
const tooltipStyle = computed(() => {
  const vw = viewport.value.w
  const vh = viewport.value.h
  const th = tooltipSize.value.h

  if (isDesktop.value) {
    const tw = TOOLTIP_W
    const r = targetRect.value
    if (!r) {
      return {
        left: `${Math.max(12, (vw - tw) / 2)}px`,
        top: `${Math.max(40, (vh - th) / 2)}px`,
        width: `${tw}px`,
      }
    }
    const gap = 16
    const pad = 12
    const centerLeft = r.x + r.w / 2 - tw / 2
    const candidates = [
      { left: centerLeft, top: r.y + r.h + gap },            // bawah
      { left: centerLeft, top: r.y - gap - th },             // atas
      { left: r.x + r.w + gap, top: r.y + r.h / 2 - th / 2 }, // kanan
      { left: r.x - gap - tw, top: r.y + r.h / 2 - th / 2 },  // kiri
    ]
    const fits = (c: { left: number; top: number }) =>
      c.left >= pad && c.left + tw <= vw - pad &&
      c.top >= pad && c.top + th <= vh - pad
    const chosen = candidates.find(fits) || candidates[0]
    return {
      left: `${clamp(chosen.left, pad, Math.max(pad, vw - pad - tw))}px`,
      top: `${clamp(chosen.top, pad, Math.max(pad, vh - pad - th))}px`,
      width: `${tw}px`,
    }
  }

  // Mobile: pita atas / bawah — pilih sisi yang TIDAK menutupi target.
  const r = targetRect.value
  const bottomGap = 16
  const topGap = 80 // di bawah topbar sticky h-16
  let placement: 'top' | 'bottom'
  if (!r) {
    placement = 'bottom'
  } else if (r.y + r.h <= vh - th - bottomGap - 8) {
    placement = 'bottom'
  } else if (r.y >= topGap + th + 8) {
    placement = 'top'
  } else {
    placement = r.y + r.h / 2 > vh / 2 ? 'top' : 'bottom'
  }
  return placement === 'bottom'
    ? { left: '12px', right: '12px', bottom: `${bottomGap}px` }
    : { left: '12px', right: '12px', top: `${topGap}px` }
})

// ===================== CTA penutup =====================
const ctaLabel = computed(() =>
  hasCrops.value ? 'Lihat Tugas Perawatan' : 'Tambah Tanaman Pertama',
)
const ctaIcon = computed(() => (hasCrops.value ? ClipboardList : Sprout))

function onCta(): void {
  const to = hasCrops.value ? '/dashboard/tugas' : '/dashboard/tambah'
  tour.closeFinish()
  navigateTo(to)
}

// ===================== Lifecycle =====================
// Integrasi route (sekali pemilik) + auto-open saat deps siap.
watch(
  () => route.path,
  (p, old) => tour.onRouteChange(p, old),
  { immediate: true },
)
watch(
  [tour.isOnboarded, tour.onboardChecked, tour.guideReady, tour.welcomePending, tour.ready],
  () => tour.evaluate(),
)
// Ukur ulang saat langkah/tampilan berubah (posisi target & tooltip baru).
watch([stepIndex, isFinished, isActive], async () => {
  await nextTick()
  measure()
  if (isActive.value) setTimeout(measure, 60)
})

let timer: ReturnType<typeof setInterval> | null = null
let rafPending = false

function onViewportChange(): void {
  if (!isActive.value || rafPending) return
  rafPending = true
  requestAnimationFrame(() => {
    rafPending = false
    measure()
  })
}

onMounted(() => {
  tour.loadTour()
  // Rebut halus selama scroll/resize & transisi elemen (target bisa berubah
  // posisi karena lazy-render widget); hanya saat tur aktif.
  timer = setInterval(() => {
    if (isActive.value) measure()
  }, 150)
  window.addEventListener('scroll', onViewportChange, { passive: true })
  window.addEventListener('resize', onViewportChange, { passive: true })
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
  window.removeEventListener('scroll', onViewportChange)
  window.removeEventListener('resize', onViewportChange)
})
</script>

<template>
  <!-- Tur aktif: spotlight + tooltip, ATAU kartu penutup -->
  <div v-if="isActive">
    <!-- ============ Kartu penutup (setelah Selesai) ============ -->
    <div
      v-if="isFinished"
      data-tour-finish
      class="fixed inset-0 z-[81] bg-gray-900/55 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Tur panduan selesai"
    >
      <div class="bg-white rounded-2xl shadow-xl w-full max-w-md p-6 text-center">
        <div class="w-14 h-14 bg-forest-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
          <CheckCircle2 :size="28" class="text-forest-600" />
        </div>
        <p class="text-base font-bold text-gray-900 leading-relaxed">
          {{ TOUR_FINISH_TITLE }}
        </p>
        <button
          type="button"
          data-tour-cta
          class="mt-5 w-full inline-flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
          @click="onCta"
        >
          <component :is="ctaIcon" :size="16" />
          {{ ctaLabel }}
        </button>
        <button
          type="button"
          class="mt-3 text-sm font-medium text-gray-500 hover:text-gray-700 transition-colors"
          @click="tour.closeFinish()"
        >
          Tutup
        </button>
      </div>
    </div>

    <!-- ============ Mode langkah ============ -->
    <template v-else>
      <!-- Penangkap klik: memblokir interaksi di belakang tur -->
      <div class="fixed inset-0 z-[80]" aria-hidden="true" />

      <!-- Cincin sorot: target terang (lubang), sekitar dim gelap -->
      <div
        v-if="targetRect"
        data-tour-ring
        class="fixed z-[81] pointer-events-none rounded-xl transition-all duration-200"
        :style="ringStyle"
        aria-hidden="true"
      />
      <div
        v-else
        class="fixed inset-0 z-[81] bg-gray-900/55 pointer-events-none"
        aria-hidden="true"
      />

      <!-- Tooltip -->
      <div
        ref="tooltipRef"
        data-tour-tooltip
        class="fixed z-[82] bg-white rounded-2xl shadow-xl border border-gray-200 p-4 select-none max-h-[46vh] overflow-y-auto"
        :style="tooltipStyle"
        role="dialog"
        aria-modal="true"
        :aria-label="currentStep?.title"
      >
        <div class="flex items-start gap-3">
          <div class="w-9 h-9 rounded-xl bg-forest-50 flex items-center justify-center shrink-0">
            <component :is="stepIcon" :size="16" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <h3 class="text-sm font-bold text-gray-900">{{ currentStep?.title }}</h3>
            <p class="text-xs text-gray-600 mt-1 leading-relaxed">
              {{ currentStep?.body }}
            </p>
          </div>
        </div>

        <!-- Navigasi: Lewati | indikator n dari 7 | Sebelumnya, Berikutnya/Selesai -->
        <div class="flex items-center justify-between gap-2 mt-3 pt-3 border-t border-gray-100">
          <button
            type="button"
            class="text-xs font-medium text-gray-400 hover:text-gray-600 px-1.5 py-1 shrink-0"
            @click="tour.skip()"
          >
            Lewati
          </button>
          <span
            class="text-[11px] font-semibold text-gray-400 tabular-nums shrink-0"
            aria-live="polite"
          >
            {{ stepIndex + 1 }} dari {{ TOUR_TOTAL }}
          </span>
          <div class="flex items-center gap-1.5 shrink-0">
            <button
              v-if="stepIndex > 0"
              type="button"
              class="text-xs font-semibold text-gray-600 bg-gray-100 hover:bg-gray-200 rounded-lg px-3 py-1.5 transition-colors"
              @click="tour.prev()"
            >
              Sebelumnya
            </button>
            <button
              type="button"
              class="text-xs font-semibold text-white bg-forest-600 hover:bg-forest-500 rounded-lg px-3 py-1.5 transition-colors"
              @click="isFinalStep ? tour.finish() : tour.next()"
            >
              {{ isFinalStep ? 'Selesai' : 'Berikutnya' }}
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
