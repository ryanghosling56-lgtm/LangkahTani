<script setup lang="ts">
/**
 * PlantAnalysisPanel - Alur "Analisis Tanaman" (AI Vision)
 * ========================================================
 * Layout singkat: Foto Tanaman -> Analisis AI -> Tinjau Hasil -> Simpan.
 *
 *   STEP camera   : pilih foto (kamera/galeri) + tips foto yang baik
 *   STEP preview  : pratinjau foto + pastikan tanaman benar + catatan ops.
 *                   -> "Analisis Sekarang" (foto dikirim ke layanan AI)
 *   STEP analyzing: loading jelas (AI memproses, khas 10-30 detik)
 *   STEP result   : ringkasan kondisi visual, dugaan hama/penyakit,
 *                   dugaan fase (TIDAK otomatis mengubah fase), rekomendasi,
 *                   keterbatasan + aksi: Konfirmasi ke riwayat / Analisis ulang
 *
 * Integritas data yang dijaga:
 *   - Hasil AI = estimasi kualitatif; tidak ada angka terukur palsu.
 *   - Fase aktif TIDAK berubah dari panel ini; saran fase dari AI
 *     hanya Bisa dikonfirmasi lewat alur fase yang sudah ada (emit).
 *   - Fallback semua state: gagal kamera, foto invalid, 429, provider mati,
 *     hasil tidak meyakinkan (needs_better_photo).
 */
import { computed, onMounted, ref, watch } from 'vue'
import {
  Camera,
  Image as ImageIcon,
  Loader2,
  AlertTriangle,
  Sparkles,
  ShieldCheck,
  Info,
  CheckCircle2,
  Bug,
  Leaf,
  RefreshCw,
  X,
  ScanSearch,
} from '@lucide/vue'
import type { RoadmapPhaseLike } from '~/utils/plantPhases'
import { usePlantAnalysis } from '~/composables/usePlantAnalysis'

const props = withDefaults(defineProps<{
  cropId: string
  plantName?: string | null
  /** Fase roadmap tanaman (untuk menghubungkan dugaan fase AI -> alur konfirmasi). */
  phases?: RoadmapPhaseLike[] | null
  currentPhase?: number | null
  currentPhaseName?: string | null
  ageDays?: number | null
}>(), {
  plantName: null,
  phases: null,
  currentPhase: null,
  currentPhaseName: null,
  ageDays: null,
})

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'apply-phase', phase: number): void
}>()

const {
  analysisStep,
  analyzing,
  analysisError,
  analysisNoteSetter,
  photoPreviewUrl,
  hasPhoto,
  activeAnalysis,
  confirmingId,
  pickPhoto,
  runAnalysis,
  confirmAnalysis,
  saveAnalysisNote,
  retrySamePhoto,
  closeFlow,
  openFlow,
} = usePlantAnalysis()

// Input catatan lokal -> dikirim sebagai konteks + user_note
const noteText = ref('')
// Catatan tinjauan hasil (koreksi/konteks user) — disimpan pada PATCH.
const reviewNote = ref('')
const noteSaved = ref(false)

watch(
  () => activeAnalysis.value?.id,
  () => {
    reviewNote.value = activeAnalysis.value?.user_note || ''
    noteSaved.value = false
  },
  { immediate: true },
)

onMounted(() => {
  // keepPhoto + keepResult: buka ulang panel melanjutkan kondisi terakhir
  openFlow(props.cropId, { keepPhoto: true, keepResult: true })
  analysisNoteSetter(noteText.value)
})

watch(() => props.cropId, () => {
  noteText.value = ''
  openFlow(props.cropId)
})

function onPhotoChosen(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  pickPhoto(file)
}

async function startAnalysis() {
  await runAnalysis(props.cropId, noteText.value)
}

async function onConfirmResult() {
  const analysis = activeAnalysis.value
  if (!analysis) return
  await confirmAnalysis(props.cropId, analysis.id, reviewNote.value)
  if (!analysisError.value) noteSaved.value = true
}

async function onSaveReviewNote() {
  const analysis = activeAnalysis.value
  if (!analysis) return
  await saveAnalysisNote(props.cropId, analysis.id, reviewNote.value)
  if (!analysisError.value) noteSaved.value = true
}

const noteDirty = computed(() =>
  (reviewNote.value.trim() || '') !== (activeAnalysis.value?.user_note || ''),
)

/** Warna bar keyakinan: aman (hijau) vs perlu kehati-hatian (amber). */
function needsWarn(result: { photo_quality?: string; confidence?: number }): boolean {
  return result.photo_quality === 'poor' || (result.confidence ?? 0) < 40
}

// ---- Tampilan label Indonesia ----
const CONDITION_LABEL: Record<string, string> = {
  healthy: 'Sehat',
  mild_issue: 'Ada masalah ringan',
  moderate_issue: 'Masalah sedang',
  severe_issue: 'Kondisi buruk',
  uncertain: 'Perlu pemeriksaan lanjut',
}
const KIND_LABEL: Record<string, string> = {
  hama: 'Hama',
  penyakit: 'Penyakit',
  defisiensi: 'Defisiensi nutrisi',
  lainnya: 'Lainnya',
}
const LIKELIHOOD_LABEL: Record<string, string> = {
  low: 'kemungkinan rendah',
  medium: 'cukup mungkin',
  high: 'sangat mungkin',
}
const PRIORITY_LABEL: Record<string, string> = {
  high: 'Penting',
  medium: 'Disarankan',
  low: 'Opsional',
}

const CONDITION_COLOR: Record<string, string> = {
  healthy: 'bg-forest-50 text-forest-700 border-forest-200',
  mild_issue: 'bg-amber-50 text-amber-700 border-amber-200',
  moderate_issue: 'bg-orange-50 text-orange-700 border-orange-200',
  severe_issue: 'bg-red-50 text-red-700 border-red-200',
  uncertain: 'bg-gray-50 text-gray-600 border-gray-200',
}

const result = computed(() => activeAnalysis.value?.result || null)
const matchLabel = computed(() => {
  const m = result.value?.plant_detected?.matches_selected_crop
  if (m === 'yes') return `Sesuai ${props.plantName || 'tanaman pilihan'}`
  if (m === 'partial') return `Kemungkinan ${props.plantName || 'tanaman pilihan'}`
  if (m === 'no') return `Terlihat bukan ${props.plantName || 'tanaman pilihan'}`
  return 'Identitas tidak pasti'
})

/** Dugaan fase AI -> fase roadmap yang NAMA-nya cocok (bukan angka tebakan). */
const matchedPhase = computed(() => {
  const estName = result.value?.phase_estimate?.phase_name
  if (!estName || !props.phases?.length) return null
  const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]/g, '').trim()
  const target = norm(estName)
  return props.phases.find(p => norm(p.name || '') === target) || null
})

/** Saran fase hanya DITERUS kalau didukung bukti (bukan foto buram + yakin). */
const canSuggestPhase = computed(() => {
  if (!matchedPhase.value || !result.value) return false
  if (result.value.plant_detected?.matches_selected_crop === 'no') return false
  if (result.value.needs_better_photo) return false
  return (result.value.confidence ?? 0) >= 60
})

const analysis = computed(() => activeAnalysis.value)
</script>

<template>
  <section
    class="rounded-2xl border border-forest-100 bg-white shadow-sm"
    aria-label="Analisis Tanaman dengan AI"
  >
    <!-- ============================
         STEP: pilih foto
         ============================ -->
    <div v-if="analysisStep === 'camera'" class="p-5">
      <div class="flex items-center justify-between gap-3 mb-3">
        <h3 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
          <ScanSearch :size="16" class="text-forest-600" />
          Foto Tanaman
        </h3>
        <button
          type="button"
          class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-gray-600 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
          aria-label="Tutup panel analisis"
          @click="emit('close'); closeFlow()"
        >
          <X :size="16" />
        </button>
      </div>

      <div
        class="rounded-xl border-2 border-dashed border-forest-100 bg-mint-light/30
               px-4 py-8 text-center"
      >
        <div class="w-12 h-12 mx-auto rounded-2xl bg-white shadow-sm flex items-center justify-center mb-3">
          <Camera :size="22" class="text-forest-600" />
        </div>
        <p class="text-sm font-semibold text-charcoal">
          Potret tanamanmu sekarang
        </p>
        <p class="text-xs text-slate mt-1 max-w-xs mx-auto">
          Tanaman utuh dalam bingkai, cahaya cukup, fokus ke daun / batang /
          bunga yang ingin diperiksa.
        </p>

        <div class="mt-4 flex flex-wrap items-center justify-center gap-2">
          <label
            class="inline-flex items-center gap-1.5 rounded-xl bg-forest-600 px-4 py-2.5
                   text-xs font-bold text-white shadow-sm hover:bg-forest-500
                   transition-colors cursor-pointer focus-within:outline-none
                   focus-within:ring-2 focus-within:ring-forest-300"
          >
            <Camera :size="14" />
            Buka Kamera
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              class="sr-only"
              aria-label="Ambil foto tanaman dengan kamera"
              @change="onPhotoChosen"
            >
          </label>
          <label
            class="inline-flex items-center gap-1.5 rounded-xl bg-white border border-gray-200
                   px-4 py-2.5 text-xs font-bold text-gray-700 hover:bg-gray-50
                   transition-colors cursor-pointer focus-within:outline-none
                   focus-within:ring-2 focus-within:ring-forest-300"
          >
            <ImageIcon :size="14" />
            Pilih Foto
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              class="sr-only"
              aria-label="Pilih foto tanaman dari perangkat"
              @change="onPhotoChosen"
            >
          </label>
        </div>
      </div>

      <p class="mt-3 text-[11px] text-gray-400 flex items-start gap-1.5">
        <Info :size="12" class="mt-0.5 shrink-0" />
        Foto akan dikirim ke layanan AI (Gemini) untuk dianalisis, lalu tersimpan
        hanya di akunmu beserta hasilnya.
      </p>

      <p
        v-if="analysisError"
        class="mt-2 flex items-start gap-1.5 rounded-xl border border-red-200 bg-red-50
               px-3 py-2 text-xs text-red-700"
        role="alert"
      >
        <AlertTriangle :size="13" class="mt-0.5 shrink-0" />
        {{ analysisError }}
      </p>
    </div>

    <!-- ============================
         STEP: pratinjau + konteks
         ============================ -->
    <div v-else-if="analysisStep === 'preview'" class="p-5">
      <div class="flex items-center justify-between gap-3 mb-3">
        <h3 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
          <ScanSearch :size="16" class="text-forest-600" />
          Cek Foto & Tanaman
        </h3>
        <button
          type="button"
          class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-gray-600 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
          aria-label="Batal analisis"
          @click="emit('close'); closeFlow()"
        >
          <X :size="16" />
        </button>
      </div>

      <!-- Pratinjau: tanpa crop/rotate, cukup fit-contain agar tidak terdistorsi -->
      <div class="rounded-xl overflow-hidden bg-gray-50 border border-gray-100">
        <img
          v-if="photoPreviewUrl"
          :src="photoPreviewUrl"
          alt="Pratinjau foto tanaman yang akan dianalisis"
          class="max-h-64 w-full object-contain"
        >
      </div>

      <p class="mt-2.5 text-xs text-slate">
        Tanaman yang diperiksa:
        <strong class="text-charcoal">{{ plantName || '-' }}</strong>
        <template v-if="ageDays != null"> · hari ke-{{ ageDays }}</template>
      </p>

      <label class="block mt-3">
        <span class="text-[11px] font-bold uppercase tracking-wide text-gray-400">
          Catatan untuk analisis (opsional)
        </span>
        <textarea
          v-model="noteText"
          maxlength="500"
          rows="2"
          placeholder="Misal: daun menguning sejak minggu lalu, tanam di polybag atas"
          class="mt-1 w-full rounded-lg border border-gray-200 px-3 py-2 text-xs
                 focus:outline-none focus:ring-2 focus:ring-forest-200"
        />
      </label>

      <p class="mt-2 text-[11px] text-gray-400 flex items-start gap-1.5">
        <ShieldCheck :size="12" class="mt-0.5 shrink-0" />
        Foto dikirim ke layanan AI (Gemini) untuk dianalisis — bukan diagnosis
        pasti; hasilnya estimasi dari ciri visual.
      </p>

      <p
        v-if="analysisError"
        class="mt-2 flex items-start gap-1.5 rounded-xl border border-red-200 bg-red-50
               px-3 py-2 text-xs text-red-700"
        role="alert"
      >
        <AlertTriangle :size="13" class="mt-0.5 shrink-0" />
        {{ analysisError }}
      </p>

      <div class="mt-4 flex flex-col-reverse sm:flex-row gap-2">
        <button
          type="button"
          class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                 bg-white border border-gray-200 px-4 py-2.5 text-xs font-bold
                 text-gray-700 hover:bg-gray-50 transition-colors"
          @click="retrySamePhoto"
        >
          <ImageIcon :size="14" />
          Ganti Foto
        </button>
        <button
          type="button"
          class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                 bg-forest-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm
                 hover:bg-forest-500 transition-colors disabled:opacity-60"
          :disabled="analyzing || !hasPhoto"
          @click="startAnalysis"
        >
          <Sparkles :size="14" />
          Analisis Sekarang
        </button>
      </div>
    </div>

    <!-- ============================
         STEP: loading analisis
         ============================ -->
    <div v-else-if="analysisStep === 'analyzing'" class="p-8 text-center">
      <div class="w-12 h-12 mx-auto rounded-2xl bg-forest-50 flex items-center justify-center mb-3">
        <Loader2 :size="22" class="text-forest-600 animate-spin" />
      </div>
      <p class="text-sm font-bold text-charcoal">AI sedang menganalisis foto…</p>
      <p class="text-xs text-slate mt-1 max-w-xs mx-auto">
        Biasanya 10–30 detik. Kamu boleh menutup panel ini; hasil tetap muncul
        di Riwayat Analisis setelah selesai.
      </p>
      <div class="mt-4">
        <button
          type="button"
          class="rounded-xl bg-white border border-gray-200 px-4 py-2 text-xs font-bold
                 text-gray-600 hover:bg-gray-50 transition-colors"
          data-testid="cancel-analyzing"
          @click="emit('close')"
        >
          Tutup
        </button>
      </div>
    </div>

    <!-- ============================
         STEP: hasil (tinjau -> konfirmasi)
         ============================ -->
    <div v-else class="p-5">
      <div class="flex items-center justify-between gap-3 mb-3">
        <h3 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
          <ScanSearch :size="16" class="text-forest-600" />
          Hasil Analisis AI
        </h3>
        <button
          type="button"
          class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-gray-600 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
          aria-label="Tutup panel analisis"
          @click="emit('close'); closeFlow()"
        >
          <X :size="16" />
        </button>
      </div>

      <template v-if="analysis && result">
        <!-- Foto + identitas + kondisi -->
        <div class="flex gap-3">
          <img
            :src="analysis.photo_url"
            :alt="`Foto yang dianalisis (${plantName || 'tanaman'})`"
            class="w-20 h-20 rounded-xl object-cover border border-gray-100 shrink-0"
            loading="lazy"
          >
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-bold"
                :class="CONDITION_COLOR[result.overall_condition] || CONDITION_COLOR.uncertain"
              >
                {{ CONDITION_LABEL[result.overall_condition] || 'Perlu pemeriksaan lanjut' }}
              </span>
              <span class="inline-flex items-center rounded-full border border-gray-200 bg-gray-50 px-2 py-0.5 text-[10px] font-bold text-gray-600">
                {{ matchLabel }}
              </span>
              <span
                v-if="analysis.is_confirmed"
                class="inline-flex items-center gap-1 rounded-full bg-forest-600 text-white px-2 py-0.5 text-[10px] font-bold"
              >
                <CheckCircle2 :size="10" />
                Terkonfirmasi
              </span>
            </div>

            <!-- Indikator keyakinan (bar visual, bukan data terukur user) -->
            <div class="mt-2">
              <div class="flex items-center justify-between text-[10px] text-gray-400 font-bold mb-0.5">
                <span>Keyakinan analisis</span>
                <span class="text-forest-600 font-bold">{{ result.confidence ?? 0 }}%</span>
              </div>
              <div class="h-1.5 w-full max-w-[220px] rounded-full bg-gray-100 overflow-hidden">
                <div
                  class="h-full rounded-full transition-all duration-700 ease-out"
                  :class="needsWarn(result) ? 'bg-amber-400' : 'bg-forest-500'"
                  :style="{ width: `${Math.max(3, Math.min(100, result.confidence ?? 0))}%` }"
                />
              </div>
            </div>

            <p class="mt-1.5 text-xs text-slate leading-snug">{{ result.headline }}</p>
          </div>
        </div>

        <!-- Foto kurang mendukung: minta ulang, jangan paksa kesimpulan -->
        <div
          v-if="result.needs_better_photo"
          class="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5"
          role="alert"
        >
          <Camera :size="14" class="text-amber-600 mt-0.5 shrink-0" />
          <p class="text-[11px] text-amber-800 leading-snug">
            Kualitas foto kurang mendukung ({{ result.photo_quality === 'poor' ? 'buram/gelap/terlalu jauh' : 'cukup saja' }}).
            Hasil di bawah <strong>jangan dipakai sebagai dasar keputusan</strong> —
            coba foto ulang dari jarak lebih dekat dengan cahaya cukup.
          </p>
        </div>

        <!-- Temuan visual -->
        <div class="mt-4 grid gap-2 sm:grid-cols-3">
          <div class="rounded-xl bg-mint-light/40 border border-forest-100 px-3 py-2.5">
            <p class="text-[10px] font-bold uppercase tracking-wide text-forest-700 mb-1 flex items-center gap-1">
              <Leaf :size="11" /> Daun
            </p>
            <p class="text-[11px] text-charcoal leading-snug">
              {{ result.visual_findings.leaves || 'Tidak terlihat jelas' }}
            </p>
          </div>
          <div class="rounded-xl bg-mint-light/40 border border-forest-100 px-3 py-2.5">
            <p class="text-[10px] font-bold uppercase tracking-wide text-forest-700 mb-1 flex items-center gap-1">
              <Leaf :size="11" /> Batang
            </p>
            <p class="text-[11px] text-charcoal leading-snug">
              {{ result.visual_findings.stem || 'Tidak terlihat jelas' }}
            </p>
          </div>
          <div class="rounded-xl bg-mint-light/40 border border-forest-100 px-3 py-2.5">
            <p class="text-[10px] font-bold uppercase tracking-wide text-forest-700 mb-1 flex items-center gap-1">
              <Leaf :size="11" /> Bunga / buah
            </p>
            <p class="text-[11px] text-charcoal leading-snug">
              {{ result.visual_findings.flowers_fruits || 'Belum ada / tidak terlihat' }}
            </p>
          </div>
        </div>
        <ul
          v-if="result.visual_findings.other?.length"
          class="mt-2 space-y-1"
        >
          <li
            v-for="(obsItem, i) in result.visual_findings.other"
            :key="`obs-${i}`"
            class="text-[11px] text-slate flex items-start gap-1.5"
          >
            <span class="w-1.5 h-1.5 rounded-full bg-slate/40 mt-1.5 shrink-0" />
            {{ obsItem }}
          </li>
        </ul>

        <!-- Dugaan hama/penyakit -->
        <div v-if="result.issues?.length" class="mt-4">
          <p class="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1.5 flex items-center gap-1.5">
            <Bug :size="12" /> Dugaan hama / masalah
          </p>
          <div class="space-y-2">
            <div
              v-for="(issue, i) in result.issues"
              :key="`issue-${i}`"
              class="rounded-xl border border-amber-100 bg-amber-50/60 px-3 py-2.5"
            >
              <p class="text-xs font-bold text-charcoal leading-snug">
                {{ issue.name }}
                <span class="ml-1 text-[10px] font-semibold text-amber-700">
                  ({{ KIND_LABEL[issue.kind] || issue.kind }} · {{ LIKELIHOOD_LABEL[issue.likelihood] || issue.likelihood }})
                </span>
              </p>
              <ul v-if="issue.visual_signs?.length" class="mt-1 space-y-0.5">
                <li
                  v-for="(sign, j) in issue.visual_signs"
                  :key="`sign-${j}`"
                  class="text-[11px] text-slate"
                >
                  · {{ sign }}
                </li>
              </ul>
            </div>
          </div>
          <p class="mt-1.5 text-[10px] text-gray-400">
            Dugaan dari satu foto saja — bukan diagnosis pasti. Konfirmasi dengan
            pemeriksaan langsung.
          </p>
        </div>

        <!-- Dugaan fase (TIDAK mengubah fase aktif otomatis) -->
        <div
          v-if="result.phase_estimate?.phase_name"
          class="mt-4 rounded-xl border border-forest-200 bg-mint-light/60 px-3.5 py-3"
        >
          <p class="text-[10px] font-bold uppercase tracking-wider text-forest-700 mb-1">
            Estimasi fase dari ciri visual
          </p>
          <p class="text-xs text-charcoal">
            Terlihat seperti fase <strong>{{ result.phase_estimate.phase_name }}</strong>
            <template v-if="analysis.phase_estimate_name && analysis.phase_estimate_name !== matchedPhase?.name">
              (nama ini tidak persis ada di roadmap tanamanmu)
            </template>
          </p>
          <ul v-if="result.phase_estimate.visual_signs?.length" class="mt-1 space-y-0.5">
            <li
              v-for="(sign, i) in result.phase_estimate.visual_signs"
              :key="`pesign-${i}`"
              class="text-[11px] text-slate"
            >
              · {{ sign }}
            </li>
          </ul>
          <div v-if="canSuggestPhase && matchedPhase" class="mt-2.5">
            <button
              v-if="matchedPhase.phase !== props.currentPhase"
              type="button"
              class="inline-flex items-center gap-1.5 rounded-full bg-forest-600 px-3 py-1.5
                     text-[11px] font-bold text-white hover:bg-forest-700 transition-colors
                     focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
              @click="emit('apply-phase', matchedPhase.phase)"
            >
              <CheckCircle2 :size="12" />
              Fase ini sesuai? Konfirmasi di timeline
            </button>
            <p v-else class="text-[11px] text-forest-700 font-semibold">
              Sudah sama dengan fase aktif tanamanmu.
            </p>
            <p class="mt-1 text-[10px] text-gray-500">
              Konfirmasi fase masih butuh kelanjutan kamu di timeline fase —
              tidak berubah otomatis dari hasil AI.
            </p>
          </div>
          <p v-else class="mt-2 text-[11px] text-gray-500 leading-snug">
            Bukti belum cukup untuk mengubah fase aktif (foto kurang mendukung /
            keyakinan rendah / identitas tidak cocok).
          </p>
        </div>

        <!-- Rekomendasi -->
        <div v-if="result.recommendations?.length" class="mt-4">
          <p class="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1.5">
            Rekomendasi perawatan
          </p>
          <ol class="space-y-1.5">
            <li
              v-for="(rec, i) in result.recommendations"
              :key="`rec-${i}`"
              class="flex items-start gap-2 text-[11px] text-charcoal"
            >
              <span
                class="mt-px inline-flex shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-bold"
                :class="rec.priority === 'high'
                  ? 'bg-red-50 text-red-700 border border-red-100'
                  : rec.priority === 'medium'
                    ? 'bg-amber-50 text-amber-700 border border-amber-100'
                    : 'bg-gray-50 text-gray-500 border border-gray-100'"
              >
                {{ PRIORITY_LABEL[rec.priority] || rec.priority }}
              </span>
              <span>
                <strong>{{ rec.action }}</strong>
                <span v-if="rec.description" class="text-slate"> — {{ rec.description }}</span>
              </span>
            </li>
          </ol>
        </div>

        <!-- Keterbatasan -->
        <ul v-if="result.limitations?.length" class="mt-3 space-y-1">
          <li
            v-for="(lim, i) in result.limitations"
            :key="`lim-${i}`"
            class="text-[10px] text-gray-400 flex items-start gap-1.5"
          >
            <Info :size="10" class="mt-0.5 shrink-0" />
            {{ lim }}
          </li>
        </ul>

        <!-- Meta -->
        <p class="mt-2 text-[10px] text-gray-300">
          {{ analysis.model_used || 'model AI' }}
          <template v-if="analysis.analysis_duration_ms">
            · {{ (analysis.analysis_duration_ms / 1000).toFixed(1) }}s
          </template>
          · hasil tersimpan sebagai riwayat analisis
          {{ analysis.is_confirmed ? 'terkonfirmasi' : '(belum dikonfirmasi)' }}
        </p>

        <!-- Catatan tinjauan user: konteks/koreksi yang disimpan bersama hasil -->
        <label class="mt-3 block">
          <span class="text-[10px] font-bold uppercase tracking-wide text-gray-400">
            Catatan tinjauan (opsional)
          </span>
          <textarea
            v-model="reviewNote"
            maxlength="500"
            rows="2"
            data-testid="analysis-review-note"
            placeholder="Misal: bagian bawah daun juga ada bercak — tidak terlihat di foto"
            class="mt-1 w-full rounded-lg border border-gray-200 px-3 py-2 text-xs
                   focus:outline-none focus:ring-2 focus:ring-forest-200"
          />
          <span class="mt-1 block text-[10px] text-gray-400">
            <template v-if="noteSaved">Catatan tersimpan.</template>
            <template v-else>Ini catatan Anda, bukan hasil AI. Tidak mengubah pengukuran manual.</template>
          </span>
        </label>

        <!-- Error umum pada tahap hasil (mis. gagal konfirmasi) -->
        <p
          v-if="analysisError"
          class="mt-2 flex items-start gap-1.5 rounded-xl border border-red-200 bg-red-50
                 px-3 py-2 text-xs text-red-700"
          role="alert"
        >
          <AlertTriangle :size="13" class="mt-0.5 shrink-0" />
          {{ analysisError }}
        </p>

        <!-- Aksi hasil -->
        <div class="mt-4 flex flex-col-reverse sm:flex-row gap-2">
          <button
            type="button"
            class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                   bg-white border border-gray-200 px-4 py-2.5 text-xs font-bold
                   text-gray-700 hover:bg-gray-50 transition-colors"
            @click="retrySamePhoto()"
          >
            <RefreshCw :size="14" />
            Analisis Ulang
          </button>
          <button
            v-if="analysis.is_confirmed && noteDirty"
            type="button"
            class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                   bg-white border border-forest-200 px-4 py-2.5 text-xs font-bold
                   text-forest-700 hover:bg-forest-50 transition-colors disabled:opacity-60"
            :disabled="confirmingId === analysis.id"
            @click="onSaveReviewNote"
          >
            <Loader2 v-if="confirmingId === analysis.id" :size="14" class="animate-spin" />
            <CheckCircle2 v-else :size="14" />
            Simpan Catatan
          </button>
          <button
            v-if="!analysis.is_confirmed"
            type="button"
            class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                   bg-forest-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm
                   hover:bg-forest-500 transition-colors disabled:opacity-60"
            :disabled="confirmingId === analysis.id"
            @click="onConfirmResult"
          >
            <Loader2 v-if="confirmingId === analysis.id" :size="14" class="animate-spin" />
            <CheckCircle2 v-else :size="14" />
            Konfirmasi &amp; Simpan ke Riwayat
          </button>
          <button
            v-else
            type="button"
            class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl
                   bg-forest-50 border border-forest-200 px-4 py-2.5 text-xs font-bold
                   text-forest-700 hover:bg-forest-100 transition-colors"
            @click="emit('close'); closeFlow()"
          >
            <CheckCircle2 :size="14" />
            Selesai
          </button>
        </div>
      </template>
    </div>
  </section>
</template>
