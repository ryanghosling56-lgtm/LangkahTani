<script setup lang="ts">
/**
 * HealthScanDrawer - Bottom drawer for displaying plant health scan results.
 * Features: scanning animation, step progress, image zoom, health status card.
 */
import {
  X,
  Loader2,
  Shield,
  AlertTriangle,
  CheckCircle2,
  Bug,
  Pill,
  Zap,
  Camera,
  Clock,
  ScanLine,
  Upload,
  Brain,
  Sparkles,
  ZoomIn,
  ChevronLeft,
  ChevronDown,
  BookOpen,
  ChevronRight,
  CloudRain,
} from '@lucide/vue'
import type { DetectedIssue, Recommendation } from '~/types/database.types'
import type { ScanResult } from '~/composables/useHealthScan'

const props = defineProps<{
  show: boolean
  loading: boolean
  imageUrl: string | null
  diagnosis: string
  confidence: number
  plantHealth: string
  detectedIssues: DetectedIssue[]
  recommendations: Recommendation[]
  scanDurationMs: number | null
  scanHistory?: ScanResult[]
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'scan-again'): void
}>()

const showZoom = ref(false)
const currentStep = ref(0)
const showHistory = ref(false)
const expandedRec = ref<number | null>(null)

// Track loading steps
watch(() => props.loading, (val) => {
  if (val) {
    currentStep.value = 0
    setTimeout(() => { currentStep.value = 1 }, 800)
  } else if (props.diagnosis) {
    currentStep.value = 2
  }
})

// Health status config
const healthConfig = computed(() => {
  const map: Record<string, {
    label: string
    color: string
    bgColor: string
    borderColor: string
    gradient: string
    icon: typeof CheckCircle2
  }> = {
    healthy: {
      label: 'Sehat',
      color: 'text-emerald-700',
      bgColor: 'bg-emerald-50',
      borderColor: 'border-emerald-200',
      gradient: 'from-emerald-500 to-green-500',
      icon: CheckCircle2,
    },
    mild_issue: {
      label: 'Masalah Ringan',
      color: 'text-amber-700',
      bgColor: 'bg-amber-50',
      borderColor: 'border-amber-200',
      gradient: 'from-amber-400 to-orange-400',
      icon: AlertTriangle,
    },
    moderate_issue: {
      label: 'Masalah Sedang',
      color: 'text-orange-700',
      bgColor: 'bg-orange-50',
      borderColor: 'border-orange-200',
      gradient: 'from-orange-400 to-red-400',
      icon: AlertTriangle,
    },
    severe_issue: {
      label: 'Masalah Berat',
      color: 'text-red-700',
      bgColor: 'bg-red-50',
      borderColor: 'border-red-200',
      gradient: 'from-red-500 to-rose-600',
      icon: AlertTriangle,
    },
    unknown: {
      label: 'Tidak Diketahui',
      color: 'text-gray-600',
      bgColor: 'bg-gray-50',
      borderColor: 'border-gray-200',
      gradient: 'from-gray-400 to-gray-500',
      icon: Shield,
    },
  }
  return map[props.plantHealth] || map.unknown
})

// Severity config
const severityConfig: Record<string, { label: string; color: string; bgColor: string; icon: string }> = {
  low: { label: 'Rendah', color: 'text-blue-600', bgColor: 'bg-blue-50 border-blue-100', icon: '○' },
  medium: { label: 'Sedang', color: 'text-amber-600', bgColor: 'bg-amber-50 border-amber-100', icon: '◐' },
  high: { label: 'Tinggi', color: 'text-orange-600', bgColor: 'bg-orange-50 border-orange-100', icon: '●' },
  critical: { label: 'Kritis', color: 'text-red-600', bgColor: 'bg-red-50 border-red-100', icon: '◉' },
}

// Priority config
const priorityConfig: Record<string, { label: string; color: string; bgColor: string }> = {
  low: { label: 'Rendah', color: 'text-blue-600', bgColor: 'bg-blue-50 border-blue-100' },
  medium: { label: 'Sedang', color: 'text-amber-600', bgColor: 'bg-amber-50 border-amber-100' },
  high: { label: 'Tinggi', color: 'text-red-600', bgColor: 'bg-red-50 border-red-100' },
}

// Confidence color
const confidenceColor = computed(() => {
  if (props.confidence >= 80) return 'text-emerald-600'
  if (props.confidence >= 60) return 'text-amber-600'
  return 'text-red-500'
})

const confidenceRing = computed(() => {
  if (props.confidence >= 80) return '#10b981'
  if (props.confidence >= 60) return '#f59e0b'
  return '#ef4444'
})

const confidenceLabel = computed(() => {
  if (props.confidence >= 80) return 'Sangat yakin'
  if (props.confidence >= 60) return 'Cukup yakin'
  if (props.confidence >= 40) return 'Kurang yakin'
  return 'Sangat kurang yakin'
})

const confidenceDashoffset = computed(() => {
  const circumference = 2 * Math.PI * 36
  return circumference - (props.confidence / 100) * circumference
})

// Steps config
const steps = [
  { label: 'Upload', icon: Upload },
  { label: 'Analisis', icon: Brain },
  { label: 'Hasil', icon: Sparkles },
]
</script>

<template>
  <!-- Image Zoom Overlay -->
  <Transition
    enter-active-class="transition-all duration-300"
    leave-active-class="transition-all duration-200"
    enter-from-class="opacity-0 scale-95"
    leave-to-class="opacity-0 scale-95"
  >
    <div
      v-if="showZoom && imageUrl"
      class="fixed inset-0 z-[60] bg-black/90 flex items-center justify-center p-4"
      @click="showZoom = false"
    >
      <button
        type="button"
        class="absolute top-4 left-4 w-10 h-10 bg-white/20 backdrop-blur-sm rounded-full flex items-center justify-center text-white hover:bg-white/30 transition-colors"
        @click.stop="showZoom = false"
      >
        <ChevronLeft :size="20" />
      </button>
      <img
        :src="imageUrl"
        alt="Zoom foto tanaman"
        class="max-w-full max-h-full object-contain rounded-lg"
      />
    </div>
  </Transition>

  <!-- Backdrop -->
  <Transition
    enter-active-class="transition-opacity duration-300"
    leave-active-class="transition-opacity duration-200"
    enter-from-class="opacity-0"
    leave-to-class="opacity-0"
  >
    <div
      v-if="show"
      class="fixed inset-0 bg-black/40 backdrop-blur-sm z-50"
      @click="emit('close')"
    />
  </Transition>

  <!-- Drawer -->
  <Transition
    enter-active-class="transition-transform duration-400 ease-out"
    leave-active-class="transition-transform duration-300 ease-in"
    enter-from-class="translate-y-full"
    enter-to-class="translate-y-0"
    leave-from-class="translate-y-0"
    leave-to-class="translate-y-full"
  >
    <div
      v-if="show"
      class="fixed bottom-0 left-0 right-0 z-50 max-h-[90vh] overflow-hidden"
    >
      <div class="bg-white rounded-t-3xl shadow-2xl overflow-hidden">
        <!-- Handle bar -->
        <div class="flex justify-center pt-3 pb-2">
          <div class="w-10 h-1 bg-gray-300 rounded-full" />
        </div>

        <!-- Header -->
        <div class="flex items-center justify-between px-5 pb-4 border-b border-gray-100">
          <div class="flex items-center gap-3">
            <div
              class="w-10 h-10 rounded-xl flex items-center justify-center bg-gradient-to-br"
              :class="healthConfig.gradient"
            >
              <Shield :size="20" class="text-white" />
            </div>
            <div>
              <h3 class="text-base font-bold text-gray-900">Hasil Analisis</h3>
              <p class="text-[11px] text-gray-500">LangkahTani Vision AI</p>
            </div>
          </div>
          <button
            type="button"
            class="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center text-gray-500 hover:bg-gray-200 transition-colors"
            @click="emit('close')"
          >
            <X :size="16" />
          </button>
        </div>

        <!-- Content -->
        <div class="overflow-y-auto max-h-[calc(90vh-140px)] px-5 pb-6">

          <!-- Loading State with Scanning Animation -->
          <div v-if="loading" class="py-8">
            <!-- Step Progress -->
            <div class="flex items-center justify-center gap-2 mb-8">
              <template v-for="(step, i) in steps" :key="i">
                <div class="flex items-center gap-2">
                  <div
                    class="w-8 h-8 rounded-full flex items-center justify-center transition-all duration-500"
                    :class="[
                      currentStep >= i
                        ? 'bg-gradient-to-br from-emerald-500 to-green-500 text-white shadow-lg shadow-emerald-200'
                        : 'bg-gray-100 text-gray-400'
                    ]"
                  >
                    <component :is="step.icon" :size="14" />
                  </div>
                  <span
                    class="text-xs font-medium transition-colors duration-300"
                    :class="currentStep >= i ? 'text-emerald-600' : 'text-gray-400'"
                  >
                    {{ step.label }}
                  </span>
                </div>
                <div
                  v-if="i < steps.length - 1"
                  class="w-8 h-0.5 rounded-full transition-colors duration-500"
                  :class="currentStep > i ? 'bg-emerald-400' : 'bg-gray-200'"
                />
              </template>
            </div>

            <!-- Scanning Animation -->
            <div v-if="imageUrl" class="relative mx-auto w-48 h-48 rounded-2xl overflow-hidden mb-6">
              <img :src="imageUrl" alt="Scanning..." class="w-full h-full object-cover" />
              <!-- Scanning line -->
              <div class="absolute inset-0">
                <div class="scan-line absolute left-0 right-0 h-1 bg-gradient-to-r from-transparent via-emerald-400 to-transparent" />
              </div>
              <!-- Scanning overlay -->
              <div class="absolute inset-0 bg-emerald-500/10" />
              <!-- Corner brackets -->
              <div class="absolute top-3 left-3 w-6 h-6 border-t-2 border-l-2 border-emerald-400 rounded-tl-lg" />
              <div class="absolute top-3 right-3 w-6 h-6 border-t-2 border-r-2 border-emerald-400 rounded-tr-lg" />
              <div class="absolute bottom-3 left-3 w-6 h-6 border-b-2 border-l-2 border-emerald-400 rounded-bl-lg" />
              <div class="absolute bottom-3 right-3 w-6 h-6 border-b-2 border-r-2 border-emerald-400 rounded-br-lg" />
            </div>

            <div v-else class="w-16 h-16 bg-emerald-50 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Loader2 :size="32" class="text-emerald-500 animate-spin" />
            </div>

            <div class="text-center">
              <p class="text-sm font-bold text-gray-900 mb-1">
                {{ currentStep === 0 ? 'Mengupload foto...' : 'Menganalisis tanaman...' }}
              </p>
              <p class="text-xs text-gray-500">
                {{ currentStep === 0 ? 'Menyiapkan gambar untuk dianalisis' : 'LangkahTani Vision sedang memeriksa kondisi tanaman' }}
              </p>
            </div>
          </div>

          <!-- Result -->
          <template v-else>
            <!-- Image preview + Diagnosis -->
            <div class="mt-4 flex gap-4">
              <!-- Image with zoom -->
              <button
                type="button"
                class="relative w-20 h-20 rounded-2xl overflow-hidden shrink-0 border-2 border-gray-100 group"
                @click="showZoom = true"
              >
                <img :src="imageUrl || undefined" alt="Foto tanaman" class="w-full h-full object-cover" />
                <div class="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-colors flex items-center justify-center">
                  <ZoomIn :size="16" class="text-white opacity-0 group-hover:opacity-100 transition-opacity" />
                </div>
              </button>

              <!-- Diagnosis + Health Status -->
              <div class="flex-1 min-w-0">
                <div class="flex items-start gap-2 mb-2">
                  <component
                    :is="healthConfig.icon"
                    :size="18"
                    :class="healthConfig.color"
                    class="shrink-0 mt-0.5"
                  />
                  <div>
                    <span
                      class="inline-flex px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wide border"
                      :class="[healthConfig.bgColor, healthConfig.color, healthConfig.borderColor]"
                    >
                      {{ healthConfig.label }}
                    </span>
                    <p class="text-sm font-semibold text-gray-900 mt-1.5 leading-snug">
                      {{ diagnosis }}
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <!-- Confidence Score Card -->
            <div class="mt-4 rounded-2xl p-4 border"
              :class="[
                confidence >= 80 ? 'bg-emerald-50/50 border-emerald-100' :
                confidence >= 60 ? 'bg-amber-50/50 border-amber-100' :
                'bg-red-50/50 border-red-100'
              ]"
            >
              <div class="flex items-center gap-4">
                <!-- Animated circle gauge -->
                <div class="relative w-20 h-20 shrink-0">
                  <svg class="w-20 h-20 -rotate-90" viewBox="0 0 80 80">
                    <circle cx="40" cy="40" r="36" :stroke="confidenceRing + '20'" stroke-width="6" fill="none" />
                    <circle
                      cx="40"
                      cy="40"
                      r="36"
                      :stroke="confidenceRing"
                      stroke-width="6"
                      fill="none"
                      stroke-linecap="round"
                      class="transition-all duration-1000 ease-out"
                      :stroke-dasharray="2 * Math.PI * 36"
                      :stroke-dashoffset="confidenceDashoffset"
                    />
                  </svg>
                  <div class="absolute inset-0 flex items-center justify-center">
                    <span class="text-lg font-bold" :class="confidenceColor">
                      {{ Math.round(confidence) }}%
                    </span>
                  </div>
                </div>

                <div>
                  <p class="text-sm font-bold text-gray-900">Skor Keyakinan</p>
                  <p class="text-xs mt-0.5" :class="confidenceColor">
                    {{ confidenceLabel }}
                  </p>
                  <div v-if="scanDurationMs" class="flex items-center gap-1 mt-2 text-[11px] text-gray-500">
                    <CloudRain :size="10" />
                    <span>Analysis By LangkahTani Vision AI</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Detected Issues -->
            <div v-if="detectedIssues.length > 0" class="mt-5">
              <div class="flex items-center gap-2 mb-3">
                <div class="w-6 h-6 bg-orange-100 rounded-lg flex items-center justify-center">
                  <Bug :size="12" class="text-orange-600" />
                </div>
                <h4 class="text-xs font-bold text-gray-900 uppercase tracking-wider">Masalah Terdeteksi</h4>
                <span class="px-1.5 py-0.5 bg-orange-100 text-orange-600 text-[10px] font-bold rounded-full">
                  {{ detectedIssues.length }}
                </span>
              </div>
              <div class="space-y-2">
                <div
                  v-for="(issue, i) in detectedIssues"
                  :key="i"
                  class="bg-white border rounded-xl p-3.5 shadow-sm hover:shadow-md transition-shadow"
                  :class="severityConfig[issue.severity]?.bgColor || 'border-gray-100'"
                >
                  <div class="flex items-start justify-between gap-2">
                    <div class="flex items-start gap-2.5">
                      <span class="text-sm mt-0.5">{{ severityConfig[issue.severity]?.icon || '○' }}</span>
                      <div>
                        <p class="text-sm font-semibold text-gray-900">{{ issue.issue }}</p>
                        <p class="text-xs text-gray-600 mt-1 leading-relaxed">{{ issue.description }}</p>
                      </div>
                    </div>
                    <span
                      class="shrink-0 px-2 py-0.5 rounded-full text-[9px] font-bold uppercase border"
                      :class="severityConfig[issue.severity]?.bgColor || 'bg-gray-50 border-gray-100'"
                      :style="{ color: severityConfig[issue.severity]?.color ? undefined : '#6b7280' }"
                    >
                      {{ severityConfig[issue.severity]?.label || issue.severity }}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Knowledge Links for Detected Issues -->
            <div v-if="detectedIssues.length > 0" class="mt-4">
              <NuxtLink
                :to="`/dashboard/knowledge?search=${encodeURIComponent(detectedIssues[0]?.issue || 'hama penyakit')}&category=hama_penyakit`"
                class="flex items-center gap-3 p-3 bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 rounded-xl hover:border-amber-300 transition-all group"
              >
                <div class="w-9 h-9 bg-amber-100 rounded-xl flex items-center justify-center">
                  <BookOpen :size="18" class="text-amber-600" />
                </div>
                <div class="flex-1">
                  <p class="text-sm font-semibold text-amber-700 group-hover:text-amber-800">Pelajari tentang masalah ini</p>
                  <p class="text-xs text-amber-500">Panduan lengkap gejala, pencegahan, dan penanganan</p>
                </div>
                <ChevronRight :size="16" class="text-amber-400 group-hover:text-amber-600 group-hover:translate-x-0.5 transition-all" />
              </NuxtLink>
            </div>

            <!-- Recommendations -->
            <div v-if="recommendations.length > 0" class="mt-5">
              <div class="flex items-center gap-2 mb-3">
                <div class="w-6 h-6 bg-emerald-100 rounded-lg flex items-center justify-center">
                  <Pill :size="12" class="text-emerald-600" />
                </div>
                <h4 class="text-xs font-bold text-gray-900 uppercase tracking-wider">Penyelesaian</h4>
              </div>

              <!-- Primary Recommendation (Top Priority) -->
              <div
                v-if="recommendations[0]"
                class="bg-gradient-to-br from-emerald-50 to-green-50 border border-emerald-200 rounded-2xl p-4 mb-3"
              >
                <div class="flex items-center gap-2 mb-2">
                  <div class="w-6 h-6 bg-emerald-500 rounded-full flex items-center justify-center">
                    <Zap :size="12" class="text-white" />
                  </div>
                  <span class="text-[10px] font-bold text-emerald-700 uppercase tracking-wide">Penyelesaian Utama</span>
                </div>
                <p class="text-sm font-bold text-emerald-900">{{ recommendations[0].action }}</p>
                <p class="text-xs text-emerald-700 mt-1.5 leading-relaxed">{{ recommendations[0].description }}</p>
              </div>

              <!-- Other Recommendations (Expandable) -->
              <template v-if="recommendations.length > 1">
                <p class="text-[11px] font-medium text-gray-500 mb-2">Rekomendasi lainnya:</p>
                <div class="space-y-1.5">
                  <div
                    v-for="(rec, i) in recommendations.slice(1)"
                    :key="i + 1"
                    class="bg-white border border-gray-100 rounded-xl overflow-hidden"
                  >
                    <button
                      type="button"
                      class="w-full flex items-center gap-3 p-3 text-left hover:bg-gray-50/50 transition-colors"
                      @click="expandedRec === i + 1 ? expandedRec = null : expandedRec = i + 1"
                    >
                      <div
                        class="w-6 h-6 rounded-lg flex items-center justify-center shrink-0"
                        :class="[
                          rec.priority === 'high' ? 'bg-red-100' :
                          rec.priority === 'medium' ? 'bg-amber-100' : 'bg-blue-100'
                        ]"
                      >
                        <Zap :size="10"
                          :class="[
                            rec.priority === 'high' ? 'text-red-600' :
                            rec.priority === 'medium' ? 'text-amber-600' : 'text-blue-600'
                          ]"
                        />
                      </div>
                      <div class="flex-1 min-w-0">
                        <p class="text-xs font-semibold text-gray-900">{{ rec.action }}</p>
                      </div>
                      <span
                        class="shrink-0 px-2 py-0.5 rounded-full text-[9px] font-bold uppercase border"
                        :class="priorityConfig[rec.priority]?.bgColor || 'bg-gray-50 border-gray-100'"
                      >
                        {{ priorityConfig[rec.priority]?.label || rec.priority }}
                      </span>
                      <ChevronDown
                        :size="12"
                        class="text-gray-400 shrink-0 transition-transform duration-200"
                        :class="expandedRec === i + 1 ? 'rotate-180' : ''"
                      />
                    </button>
                    <Transition
                      enter-active-class="transition-all duration-200 ease-out"
                      leave-active-class="transition-all duration-150 ease-in"
                      enter-from-class="max-h-0 opacity-0"
                      enter-to-class="max-h-40 opacity-100"
                      leave-from-class="max-h-40 opacity-100"
                      leave-to-class="max-h-0 opacity-0"
                    >
                      <div v-if="expandedRec === i + 1" class="overflow-hidden">
                        <div class="px-3 pb-3 pt-0">
                          <p class="text-xs text-gray-600 leading-relaxed pl-9">{{ rec.description }}</p>
                        </div>
                      </div>
                    </Transition>
                  </div>
                </div>
              </template>
            </div>

            <!-- No Issues Found -->
            <div
              v-if="detectedIssues.length === 0 && plantHealth === 'healthy'"
              class="mt-5 bg-emerald-50 border border-emerald-100 rounded-2xl p-5 text-center"
            >
              <div class="w-12 h-12 bg-emerald-100 rounded-full flex items-center justify-center mx-auto mb-3">
                <CheckCircle2 :size="24" class="text-emerald-600" />
              </div>
              <p class="text-sm font-bold text-emerald-800">Tanaman Terlihat Sehat</p>
              <p class="text-xs text-emerald-600 mt-1">Tidak ada masalah signifikan yang terdeteksi</p>
            </div>

            <!-- Scan History -->
            <div v-if="scanHistory && scanHistory.length > 0" class="mt-6">
              <button
                type="button"
                class="w-full flex items-center justify-between px-4 py-3 bg-gray-50 rounded-xl hover:bg-gray-100 transition-colors"
                @click="showHistory = !showHistory"
              >
                <div class="flex items-center gap-2">
                  <Clock :size="14" class="text-gray-500" />
                  <span class="text-sm font-semibold text-gray-700">Riwayat Scan</span>
                  <span class="px-1.5 py-0.5 bg-gray-200 text-gray-600 text-[10px] font-bold rounded-full">
                    {{ scanHistory.length }}
                  </span>
                </div>
                <ChevronDown
                  :size="16"
                  class="text-gray-400 transition-transform duration-200"
                  :class="showHistory ? 'rotate-180' : ''"
                />
              </button>

              <Transition
                enter-active-class="transition-all duration-300 ease-out"
                leave-active-class="transition-all duration-200 ease-in"
                enter-from-class="opacity-0 max-h-0"
                enter-to-class="opacity-100 max-h-96"
                leave-from-class="opacity-100 max-h-96"
                leave-to-class="opacity-0 max-h-0"
              >
                <div v-if="showHistory" class="mt-2 space-y-2 overflow-hidden">
                  <div
                    v-for="(scan, i) in scanHistory.slice(0, 5)"
                    :key="i"
                    class="flex items-center gap-3 p-3 bg-white border border-gray-100 rounded-xl shadow-sm"
                  >
                    <div v-if="scan.imageUrl" class="w-10 h-10 rounded-lg overflow-hidden shrink-0">
                      <img :src="scan.imageUrl" alt="" class="w-full h-full object-cover" />
                    </div>
                    <div class="flex-1 min-w-0">
                      <p class="text-xs font-semibold text-gray-900 truncate">{{ scan.diagnosis }}</p>
                      <div class="flex items-center gap-2 mt-0.5">
                        <span
                          class="text-[10px] font-bold px-1.5 py-0.5 rounded-full"
                          :class="[
                            scan.plantHealth === 'healthy' ? 'bg-emerald-100 text-emerald-700' :
                            scan.plantHealth === 'severe_issue' ? 'bg-red-100 text-red-700' :
                            'bg-amber-100 text-amber-700'
                          ]"
                        >
                          {{ Math.round(scan.confidence) }}%
                        </span>
                        <span v-if="scan.createdAt" class="text-[10px] text-gray-400">
                          {{ new Date(scan.createdAt).toLocaleDateString('id-ID', { day: 'numeric', month: 'short' }) }}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
              </Transition>
            </div>

            <!-- Action Buttons -->
            <div class="mt-6 flex gap-3">
              <button
                type="button"
                class="flex-1 flex items-center justify-center gap-2 px-4 py-3.5 bg-gradient-to-r from-emerald-600 to-green-500 text-white text-sm font-semibold rounded-xl shadow-lg shadow-emerald-200 hover:shadow-xl hover:scale-[1.02] active:scale-[0.98] transition-all"
                @click="emit('scan-again')"
              >
                <Camera :size="16" />
                Scan Lagi
              </button>
              <button
                type="button"
                class="px-4 py-3.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
                @click="emit('close')"
              >
                Tutup
              </button>
            </div>
          </template>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
@keyframes scan-line {
  0% { top: 0; }
  100% { top: 100%; }
}

.scan-line {
  animation: scan-line 2s ease-in-out infinite;
}
</style>
