<script setup lang="ts">
/**
 * Asisten AI - Plant health scanning with camera and scan history
 */
import {
  Camera,
  Loader2,
  History,
  Eye,
  Sprout,
  AlertTriangle,
  CheckCircle2,
  Upload,
  ImageIcon,
  Clock,
  ChevronDown,
  ChevronUp,
  Leaf,
  Lightbulb,
  Activity,
  Trash2,
  FilterX,
  X,
} from '@lucide/vue'

definePageMeta({
  layout: 'dashboard',
  middleware: [
    'auth',
    // Chat AI terpadu: Scan AI kini menjadi kemampuan di dalam Chat AI.
    // Seluruh logic scan lama dipertahankan di file ini (fallback) +
    // drawer existing; kunjungan ke /dashboard/ai diarahkan ke Chat AI.
    () => navigateTo('/dashboard/chat', { replace: true }),
  ],
})

useHead({ title: 'Asisten AI - LangkahTani' })

const client = useSupabaseClient<any>()
const { checkOnboardingStatus } = useOnboardingStatus()
const { crops, loadDashboard } = useDashboard()

const {
  scanning,
  error: scanError,
  scanResult,
  imageUrl: scanImageUrl,
  showDrawer,
  scanHistory,
  scanPlant,
  resetScan,
  closeDrawer,
  fetchScanHistory,
  deleteScanHistoryItem,
  deleteAllScanHistory,
} = useHealthScan()

const authChecked = ref(false)
const currentUserId = ref<string | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const showHistory = ref(true)
const expandedHistoryItem = ref<number | null>(null)
const showDeleteAllConfirm = ref(false)
const deletingItem = ref<string | null>(null)
const showDeleteItemConfirm = ref(false)
const pendingDeleteIndex = ref<number | null>(null)

function confirmDeleteItem(index: number) {
  pendingDeleteIndex.value = index
  showDeleteItemConfirm.value = true
}

async function handleDeleteItem() {
  if (pendingDeleteIndex.value === null) return
  const scan = scanHistory.value[pendingDeleteIndex.value]
  if (!scan?.id) return
  deletingItem.value = scan.id
  await deleteScanHistoryItem(scan.id)
  deletingItem.value = null
  showDeleteItemConfirm.value = false
  pendingDeleteIndex.value = null
}

function cancelDeleteItem() {
  showDeleteItemConfirm.value = false
  pendingDeleteIndex.value = null
}

async function handleDeleteAll() {
  if (!currentUserId.value) return
  await deleteAllScanHistory(currentUserId.value)
  showDeleteAllConfirm.value = false
}

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }
  currentUserId.value = session.user.id

  const isOnboarded = await checkOnboardingStatus()
  if (!isOnboarded) { await navigateTo('/onboarding'); return }

  authChecked.value = true
  if (crops.value.length === 0) {
    await loadDashboard(session.user.id)
  }
  await fetchScanHistory(session.user.id)
})

function triggerCapture() {
  fileInput.value?.click()
}

const fileError = ref<string | null>(null)

function handleFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !currentUserId.value) return

  fileError.value = null

  // Validate file type
  const validTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']
  if (!validTypes.includes(file.type)) {
    fileError.value = 'Format file tidak didukung. Gunakan JPG, PNG, atau WebP.'
    input.value = ''
    return
  }

  // Validate file size (max 5MB)
  const MAX_SIZE = 5 * 1024 * 1024
  if (file.size > MAX_SIZE) {
    const sizeMB = (file.size / (1024 * 1024)).toFixed(1)
    fileError.value = `Ukuran foto terlalu besar (${sizeMB} MB). Maksimal 5 MB.`
    input.value = ''
    return
  }

  const primaryCrop = crops.value[0]
  scanPlant(file, currentUserId.value, primaryCrop?.id)
  input.value = ''
}

function toggleHistoryItem(index: number) {
  expandedHistoryItem.value = expandedHistoryItem.value === index ? null : index
}

function getHealthColor(health: string): string {
  switch (health) {
    case 'healthy': return 'text-emerald-600 bg-emerald-50 border-emerald-200'
    case 'mild': return 'text-amber-600 bg-amber-50 border-amber-200'
    case 'moderate': return 'text-orange-600 bg-orange-50 border-orange-200'
    case 'severe': return 'text-red-600 bg-red-50 border-red-200'
    default: return 'text-gray-600 bg-gray-50 border-gray-200'
  }
}

function getHealthIcon(health: string) {
  switch (health) {
    case 'healthy': return CheckCircle2
    case 'mild':
    case 'moderate': return AlertTriangle
    case 'severe': return AlertTriangle
    default: return Eye
  }
}

function getHealthLabel(health: string): string {
  switch (health) {
    case 'healthy': return 'Sehat'
    case 'mild': return 'Ringan'
    case 'moderate': return 'Sedang'
    case 'severe': return 'Parah'
    default: return 'Tidak Diketahui'
  }
}

function getSeverityColor(severity: string): string {
  switch (severity?.toLowerCase()) {
    case 'high': return 'text-red-600 bg-red-50'
    case 'medium': return 'text-amber-600 bg-amber-50'
    case 'low': return 'text-emerald-600 bg-emerald-50'
    default: return 'text-gray-600 bg-gray-50'
  }
}

function getPriorityColor(priority: string): string {
  switch (priority?.toLowerCase()) {
    case 'urgent': return 'text-red-600 bg-red-50'
    case 'high': return 'text-orange-600 bg-orange-50'
    case 'medium': return 'text-amber-600 bg-amber-50'
    case 'low': return 'text-emerald-600 bg-emerald-50'
    default: return 'text-gray-600 bg-gray-50'
  }
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('id-ID', {
    day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

function formatDuration(ms: number | null): string {
  if (!ms) return '-'
  return `${(ms / 1000).toFixed(1)}s`
}

const totalScans = computed(() => scanHistory.value.length)
const healthyScans = computed(() => scanHistory.value.filter(s => s.plantHealth === 'healthy').length)

// =====================
// Filter Riwayat Scan (status kesehatan) + reset
// =====================
const healthFilter = ref<'' | 'healthy' | 'attention'>('')

const healthFilterOptions: { value: '' | 'healthy' | 'attention'; label: string }[] = [
  { value: '', label: 'Semua' },
  { value: 'healthy', label: 'Sehat' },
  { value: 'attention', label: 'Perlu Perhatian' },
]

const filteredHistory = computed(() => {
  if (!healthFilter.value) return scanHistory.value
  return scanHistory.value.filter(s =>
    healthFilter.value === 'healthy'
      ? s.plantHealth === 'healthy'
      : s.plantHealth !== 'healthy'
  )
})

const activeFilterCount = computed(() => (healthFilter.value ? 1 : 0))

function resetFilters() {
  healthFilter.value = ''
  expandedHistoryItem.value = null
}
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-3xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="!authChecked" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat...</p>
        </div>
      </div>

      <!-- Content -->
      <template v-else>
        <!-- Header -->
        <div class="mb-6">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">LangkahTani Vision AI</h1>
          <p class="text-sm text-gray-500 mt-1">Analisis kesehatan tanamanmu dengan AI Vision</p>
        </div>

        <!-- Stats -->
        <div v-if="totalScans > 0" class="grid grid-cols-3 gap-3 mb-4">
          <div class="bg-white rounded-xl border border-gray-100 p-3 text-center shadow-sm">
            <p class="text-lg font-bold text-gray-900">{{ totalScans }}</p>
            <p class="text-[10px] text-gray-500 font-medium">Total Scan</p>
          </div>
          <div class="bg-white rounded-xl border border-gray-100 p-3 text-center shadow-sm">
            <p class="text-lg font-bold text-emerald-600">{{ healthyScans }}</p>
            <p class="text-[10px] text-gray-500 font-medium">Sehat</p>
          </div>
          <div class="bg-white rounded-xl border border-gray-100 p-3 text-center shadow-sm">
            <p class="text-lg font-bold text-amber-600">{{ totalScans - healthyScans }}</p>
            <p class="text-[10px] text-gray-500 font-medium">Perlu Perhatian</p>
          </div>
        </div>

        <!-- Storage Info -->
        <div v-if="totalScans > 0" class="flex items-center justify-between px-1 mb-6">
          <p class="text-[11px] text-gray-400">{{ totalScans }} foto tersimpan (max 20 per akun)</p>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold text-red-600 bg-red-50 border border-red-200 rounded-lg hover:bg-red-100 hover:border-red-300 active:bg-red-200 transition-colors"
            @click.stop="showDeleteAllConfirm = true"
              >
                <Trash2 :size="12" />
                Hapus Semua
              </button>
        </div>

        <!-- Scan Area -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-6">
          <div class="px-5 py-4 border-b border-gray-50">
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-forest-50 rounded-lg flex items-center justify-center">
                <Camera :size="16" class="text-forest-600" />
              </div>
              <h2 class="text-sm font-bold text-gray-900">Scan Tanaman</h2>
            </div>
          </div>

          <div class="p-5">
            <!-- Upload Area -->
            <div
              class="border-2 border-dashed border-gray-200 rounded-2xl p-8 text-center hover:border-forest-400 hover:bg-forest-50/30 transition-all duration-200 cursor-pointer group"
              @click="triggerCapture"
            >
              <input
                ref="fileInput"
                type="file"
                accept="image/*"
                capture="environment"
                class="hidden"
                @change="handleFileChange"
              />

              <div v-if="scanning" class="py-4">
                <Loader2 :size="40" class="text-forest-500 animate-spin mx-auto mb-3" />
                <p class="text-sm font-medium text-gray-700">Menganalisis tanaman...</p>
                <p class="text-xs text-gray-400 mt-1">AI sedang memproses gambar Anda</p>
              </div>

              <div v-else>
                <div class="w-16 h-16 bg-forest-50 rounded-2xl flex items-center justify-center mx-auto mb-4 group-hover:bg-forest-100 transition-colors">
                  <Upload :size="28" class="text-forest-500 group-hover:text-forest-600" />
                </div>
                <p class="text-sm font-semibold text-gray-700 mb-1">Unggah Foto Tanaman</p>
                <p class="text-xs text-gray-400 mb-4">Ambil foto atau pilih dari galeri</p>
                <div class="flex items-center justify-center gap-3">
                  <span class="inline-flex items-center gap-1.5 px-4 py-2 bg-forest-600 text-white text-xs font-semibold rounded-xl hover:bg-forest-500 transition-colors">
                    <Camera :size="14" />
                    Ambil Foto
                  </span>
                  <span class="inline-flex items-center gap-1.5 px-4 py-2 bg-gray-100 text-gray-700 text-xs font-semibold rounded-xl hover:bg-gray-200 transition-colors">
                    <ImageIcon :size="14" />
                    Pilih Galeri
                  </span>
                </div>
                <!-- File error -->
                <div v-if="fileError" class="mt-3 flex items-center gap-2 p-2.5 bg-red-50 border border-red-200 rounded-xl">
                  <AlertTriangle :size="12" class="text-red-500 shrink-0" />
                  <p class="text-xs text-red-700">{{ fileError }}</p>
                </div>
                <!-- Scan error -->
                <div v-if="scanError" class="mt-3 flex items-center gap-2 p-2.5 bg-red-50 border border-red-200 rounded-xl">
                  <AlertTriangle :size="12" class="text-red-500 shrink-0" />
                  <p class="text-xs text-red-700">{{ scanError }}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Scan History -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between border-b border-gray-50 hover:bg-gray-50/50 transition-colors"
            @click="showHistory = !showHistory"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-amber-50 rounded-lg flex items-center justify-center">
                <History :size="16" class="text-amber-600" />
              </div>
              <h2 class="text-sm font-bold text-gray-900">Riwayat Scan</h2>
              <span v-if="scanHistory.length > 0" class="text-[11px] text-gray-400 bg-gray-100 px-2 py-0.5 rounded-full">
                {{ scanHistory.length }}
              </span>
            </div>
            <div class="flex items-center gap-2">
              <button
                v-if="scanHistory.length > 0"
                type="button"
                class="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold text-red-600 bg-red-50 border border-red-200 rounded-lg hover:bg-red-100 hover:border-red-300 active:bg-red-200 transition-colors"
                @click.stop="showDeleteAllConfirm = true"
              >
                <Trash2 :size="12" />
                Hapus Semua
              </button>
              <ChevronDown
                :size="16"
                class="text-gray-400 transition-transform duration-200"
                :class="showHistory ? 'rotate-180' : ''"
              />
            </div>
          </button>

          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[5000px] opacity-100"
            leave-from-class="max-h-[5000px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
            <div v-if="showHistory" class="overflow-hidden">
              <!-- Filter status kesehatan -->
              <div v-if="scanHistory.length > 0" class="px-4 pt-3">
                <div class="flex items-center gap-2 flex-wrap">
                  <button
                    v-for="opt in healthFilterOptions"
                    :key="opt.value"
                    type="button"
                    class="px-3 py-1.5 rounded-xl text-xs font-medium border transition-all duration-200"
                    :class="healthFilter === opt.value
                      ? 'bg-forest-50 text-forest-700 border-forest-300 shadow-sm'
                      : 'bg-white text-gray-500 border-gray-200 hover:border-gray-300'"
                    @click="healthFilter = opt.value"
                  >
                    {{ opt.label }}
                    <span
                      v-if="opt.value !== ''"
                      class="ml-1 text-[10px] font-bold"
                      :class="opt.value === 'healthy' ? 'text-emerald-600' : 'text-amber-600'"
                    >
                      {{ opt.value === 'healthy' ? healthyScans : totalScans - healthyScans }}
                    </span>
                  </button>
                </div>

                <!-- Reset filters (muncul saat ada filter aktif) -->
                <div v-if="activeFilterCount > 0" class="flex items-center justify-between mt-3 mb-1">
                  <p class="text-xs text-gray-500">
                    {{ filteredHistory.length }} riwayat · {{ activeFilterCount }} filter aktif
                  </p>
                  <button
                    type="button"
                    class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-red-600 bg-red-50 border border-red-200 rounded-lg hover:bg-red-100 transition-colors"
                    @click="resetFilters"
                  >
                    <FilterX :size="12" />
                    Reset filter ({{ activeFilterCount }})
                  </button>
                </div>
              </div>

              <!-- Empty (tanpa filter) -->
              <div v-if="scanHistory.length === 0" class="p-8 text-center">
                <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-3">
                  <History :size="24" class="text-gray-400" />
                </div>
                <p class="text-sm font-medium text-gray-700 mb-1">Belum ada riwayat</p>
                <p class="text-xs text-gray-400">Mulai scan tanaman untuk melihat riwayat di sini.</p>
              </div>

              <!-- Empty (karena filter) -->
              <div v-else-if="filteredHistory.length === 0" class="p-8 text-center">
                <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-3">
                  <FilterX :size="24" class="text-gray-400" />
                </div>
                <p class="text-sm font-medium text-gray-700 mb-1">Tidak ada hasil untuk filter ini</p>
                <button
                  type="button"
                  class="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-forest-600 hover:text-forest-500 transition-colors"
                  @click="resetFilters"
                >
                  <FilterX :size="12" />
                  Reset filter
                </button>
              </div>

              <!-- History List -->
              <div v-else class="divide-y divide-gray-50">
                <div
                  v-for="(scan, index) in filteredHistory"
                  :key="scan.createdAt || index"
                  class="hover:bg-gray-50/50 transition-colors"
                >
                  <!-- Main Row (clickable) -->
                  <button
                    type="button"
                    class="w-full flex items-start gap-3 p-4 text-left"
                    @click="toggleHistoryItem(index)"
                  >
                    <!-- Thumbnail -->
                    <div class="w-12 h-12 rounded-xl overflow-hidden bg-gray-100 shrink-0 border border-gray-200">
                      <img
                        v-if="scan.imageUrl"
                        :src="scan.imageUrl"
                        :alt="scan.diagnosis"
                        class="w-full h-full object-cover"
                      />
                      <div v-else class="w-full h-full flex items-center justify-center">
                        <Sprout :size="16" class="text-gray-400" />
                      </div>
                    </div>

                    <!-- Info -->
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2 mb-1">
                        <component
                          :is="getHealthIcon(scan.plantHealth)"
                          :size="12"
                          :class="getHealthColor(scan.plantHealth).split(' ')[0]"
                        />
                        <span
                          class="text-[10px] font-semibold px-1.5 py-0.5 rounded-full border"
                          :class="getHealthColor(scan.plantHealth)"
                        >
                          {{ getHealthLabel(scan.plantHealth) }}
                        </span>
                        <span class="text-[10px] text-gray-400">{{ Math.round(scan.confidence) }}%</span>
                      </div>
                      <p class="text-sm font-medium text-gray-800 line-clamp-2">{{ scan.diagnosis }}</p>
                      <div class="flex items-center gap-2 mt-1">
                        <span class="flex items-center gap-1 text-[10px] text-gray-400">
                          <Clock :size="9" />
                          {{ formatDate(scan.createdAt || '') }}
                        </span>
                        <span v-if="scan.scanDurationMs" class="text-[10px] text-gray-400">
                          {{ formatDuration(scan.scanDurationMs) }}
                        </span>
                      </div>
                    </div>

                    <!-- Expand arrow -->
                    <ChevronDown
                      :size="14"
                      class="text-gray-300 shrink-0 mt-1 transition-transform duration-200"
                      :class="expandedHistoryItem === index ? 'rotate-180' : ''"
                    />
                  </button>

                  <!-- Expanded Detail -->
                  <Transition
                    enter-active-class="transition-all duration-300 ease-out"
                    leave-active-class="transition-all duration-200 ease-in"
                    enter-from-class="max-h-0 opacity-0"
                    enter-to-class="max-h-[1000px] opacity-100"
                    leave-from-class="max-h-[1000px] opacity-100"
                    leave-to-class="max-h-0 opacity-0"
                  >
                    <div v-if="expandedHistoryItem === index" class="overflow-hidden">
                      <div class="px-4 pb-4 space-y-3">
                        <!-- Confidence Bar -->
                        <div>
                          <div class="flex items-center justify-between mb-1">
                            <span class="text-[10px] font-medium text-gray-500">Keyakinan/kebenaran</span>
                            <span class="text-[10px] font-bold text-forest-600">{{ Math.round(scan.confidence) }}%</span>
                          </div>
                          <div class="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
                            <div
                              class="h-full rounded-full transition-all"
                              :class="scan.confidence >= 70 ? 'bg-emerald-500' : scan.confidence >= 40 ? 'bg-amber-500' : 'bg-red-500'"
                              :style="{ width: `${scan.confidence}%` }"
                            />
                          </div>
                        </div>

                        <!-- Detected Issues -->
                        <div v-if="scan.detectedIssues && scan.detectedIssues.length > 0">
                          <div class="flex items-center gap-1.5 mb-2">
                            <AlertTriangle :size="12" class="text-amber-500" />
                            <span class="text-[10px] font-bold text-gray-700 uppercase tracking-wider">Masalah Terdeteksi</span>
                          </div>
                          <div class="space-y-1.5">
                            <div
                              v-for="(issue, i) in scan.detectedIssues"
                              :key="i"
                              class="flex items-start gap-2 p-2 bg-gray-50 rounded-lg"
                            >
                              <div class="w-1.5 h-1.5 rounded-full mt-1.5 shrink-0" :class="getSeverityColor(issue.severity).includes('red') ? 'bg-red-400' : getSeverityColor(issue.severity).includes('amber') ? 'bg-amber-400' : 'bg-emerald-400'" />
                              <div class="flex-1 min-w-0">
                                <p class="text-xs font-medium text-gray-800">{{ issue.issue }}</p>
                                <p v-if="issue.description" class="text-[10px] text-gray-500 mt-0.5">{{ issue.description }}</p>
                              </div>
                              <span
                                v-if="issue.severity"
                                class="text-[9px] font-semibold px-1.5 py-0.5 rounded shrink-0"
                                :class="getSeverityColor(issue.severity)"
                              >
                                {{ issue.severity }}
                              </span>
                            </div>
                          </div>
                        </div>

                        <!-- Recommendations -->
                        <div v-if="scan.recommendations && scan.recommendations.length > 0">
                          <div class="flex items-center gap-1.5 mb-2">
                            <Lightbulb :size="12" class="text-forest-500" />
                            <span class="text-[10px] font-bold text-gray-700 uppercase tracking-wider">Rekomendasi</span>
                          </div>
                          <div class="space-y-1.5">
                            <div
                              v-for="(rec, i) in scan.recommendations"
                              :key="i"
                              class="flex items-start gap-2 p-2 bg-forest-50/50 rounded-lg"
                            >
                              <Leaf :size="10" class="text-forest-500 mt-1 shrink-0" />
                              <div class="flex-1 min-w-0">
                                <p class="text-xs font-medium text-gray-800">{{ rec.action }}</p>
                                <p v-if="rec.detail" class="text-[10px] text-gray-500 mt-0.5">{{ rec.detail }}</p>
                              </div>
                              <span
                                v-if="rec.priority"
                                class="text-[9px] font-semibold px-1.5 py-0.5 rounded shrink-0"
                                :class="getPriorityColor(rec.priority)"
                              >
                                {{ rec.priority }}
                              </span>
                            </div>
                          </div>
                        </div>

                        <!-- No issues -->
                        <div v-if="(!scan.detectedIssues || scan.detectedIssues.length === 0) && (!scan.recommendations || scan.recommendations.length === 0)" class="flex items-center gap-2 p-3 bg-emerald-50 rounded-lg">
                          <CheckCircle2 :size="14" class="text-emerald-500" />
                          <span class="text-xs text-emerald-700 font-medium">Tidak ada masalah terdeteksi</span>
                        </div>

                        <!-- View Knowledge Link -->
                        <div class="flex items-center justify-between">
                          <NuxtLink
                            :to="`/dashboard/knowledge?search=${encodeURIComponent(scan.diagnosis)}`"
                            class="inline-flex items-center gap-1.5 text-[11px] font-medium text-forest-600 hover:text-forest-500 transition-colors"
                          >
                            <Activity :size="12" />
                            Pelajari tentang masalah ini
                          </NuxtLink>
                          <button
                            type="button"
                            class="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold text-red-600 bg-red-50 border border-red-200 rounded-lg hover:bg-red-100 hover:border-red-300 active:bg-red-200 transition-colors"
                            @click.stop="confirmDeleteItem(index)"
                          >
                            <Trash2 :size="12" />
                            Hapus
                          </button>
                        </div>
                      </div>
                    </div>
                  </Transition>
                </div>
              </div>
            </div>
          </Transition>
        </div>
      </template>
    </div>

    <!-- Delete Single Item Confirmation -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="showDeleteItemConfirm"
        class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="cancelDeleteItem"
      >
        <div
          class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
          @click.stop
        >
          <div class="flex items-center gap-3 mb-4">
            <div class="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center shrink-0">
              <Trash2 :size="18" class="text-red-600" />
            </div>
            <div>
              <h3 class="text-sm font-bold text-gray-900">Hapus Riwayat Ini?</h3>
              <p class="text-xs text-gray-500 mt-0.5">Riwayat scan ini akan dihapus permanen.</p>
            </div>
          </div>
          <div class="flex gap-2">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
              @click="cancelDeleteItem"
            >
              Batal
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 px-3 py-1.5 text-[11px] font-semibold text-red-600 bg-red-50 border-red-200 rounded-lg hover:bg-red-100 hover:border-red-300 active:bg-red-200 transition-colors"
              @click.stop="showDeleteAllConfirm = true"
              @click="handleDeleteItem"
            >
              Hapus
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- Delete All Confirmation -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="showDeleteAllConfirm"
        class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="showDeleteAllConfirm = false"
      >
        <div
          class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
          @click.stop
        >
          <div class="flex items-center gap-3 mb-4">
            <div class="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center shrink-0">
              <Trash2 :size="18" class="text-red-600" />
            </div>
            <div>
              <h3 class="text-sm font-bold text-gray-900">Hapus Semua Riwayat?</h3>
              <p class="text-xs text-gray-500 mt-0.5">Semua riwayat scan akan dihapus permanen.</p>
            </div>
          </div>
          <div class="flex gap-2">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
              @click="showDeleteAllConfirm = false"
            >
              Batal
            </button>
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-red-600 text-white text-sm font-semibold rounded-xl hover:bg-red-500 transition-colors"
              @click="handleDeleteAll"
            >
              Hapus Semua
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- Health Scan Drawer -->
    <HealthScanDrawer
      :show="showDrawer"
      :loading="scanning"
      :image-url="scanImageUrl"
      :diagnosis="scanResult?.diagnosis || ''"
      :confidence="scanResult?.confidence || 0"
      :plant-health="scanResult?.plantHealth || 'unknown'"
      :detected-issues="scanResult?.detectedIssues || []"
      :recommendations="scanResult?.recommendations || []"
      :scan-duration-ms="scanResult?.scanDurationMs || null"
      :scan-history="[]"
      @close="closeDrawer"
      @scan-again="triggerCapture"
    />
  </div>
</template>
