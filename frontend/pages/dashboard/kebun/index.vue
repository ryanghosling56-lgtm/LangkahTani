<script setup lang="ts">
/**
 * Kebun Saya - List of all user crops with progress and health details
 */
import {
  Sprout,
  Leaf,
  Calendar,
  CalendarCheck,
  ChevronDown,
  TrendingUp,
  Info,
  MapPin,
  ArrowRight,
  Loader2,
  AlertCircle,
  Plus,
  ChevronRight,
  ArrowUp,
  Droplets,
  Bug,
  CloudRain,
  Sun,
  Trash2,
  X,
  Pause,
  Play,
  RefreshCw,
  CheckCircle2,
  Wheat,
  Clock,
  BookOpen,
} from '@lucide/vue'
import type { UserCropWithPlant } from '~/composables/useDashboard'
import { isReadyForHarvest, findHarvestPhase, buildHarvestGuide } from '~/composables/useHarvest'
import { stageForGrowth, illustrationFor } from '~/composables/usePlantGrowth'
import { STAGE_LABEL } from '~/utils/plantPhases'
import type { GrowthStage } from '~/utils/plantPhases'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Kebun Saya - LangkahTani' })

const client = useSupabaseClient<any>()
const route = useRoute()
const { checkOnboardingStatus } = useOnboardingStatus()
const { allCrops, roadmaps, loading, getDayNumber, loadAllCrops, setCropStatus, weather, ensureRoadmap, isRoadmapGenerating, loadDashboard, clearTodayTasks } = useDashboard()

const authChecked = ref(false)
const currentUserId = ref<string | null>(null)
const selectedCrop = ref<string | null>(null)
const statusFilter = ref<'aktif' | 'dijeda' | 'panen'>('aktif')
const showDeleteConfirm = ref(false)
const deletingCrop = ref(false)
const showRegenerateConfirm = ref(false)
const regenerating = ref(false)
const statusUpdating = ref<Record<string, boolean>>({})
const feedbackMsg = ref<{ type: 'success' | 'error'; text: string } | null>(null)

let feedbackTimer: ReturnType<typeof setTimeout> | null = null

// =====================
// HARVEST (fitur baru, additive): Panen Sekarang
// =====================
const showHarvestDialog = ref(false)
const harvestingCrop = ref<UserCropWithPlant | null>(null)

/** Tanaman siap dipanen = fase 'Panen' roadmap sudah tercapai (existing) */
function isCropReady(crop: UserCropWithPlant): boolean {
  return isReadyForHarvest(crop, roadmaps.value[crop.id], getDayNumber(crop))
}

const selectedCropReady = computed(() => {
  if (!selectedCropData.value) return false
  return isCropReady(selectedCropData.value)
})

function openHarvestDialog() {
  if (!selectedCropData.value) return
  harvestingCrop.value = selectedCropData.value
  showHarvestDialog.value = true
}

/** Setelah panen tersimpan: refresh data + tutup modal detail (tanaman pindah ke tab Panen) */
async function handleHarvested() {
  selectedCrop.value = null
  showFeedback('success', 'Hasil panen berhasil dicatat! Lihat riwayatnya di menu Panen & Prestasi.')
  if (currentUserId.value) {
    await loadAllCrops(currentUserId.value, { silent: true })
  }
}

function showFeedback(type: 'success' | 'error', text: string) {
  feedbackMsg.value = { type, text }
  if (feedbackTimer) clearTimeout(feedbackTimer)
  feedbackTimer = setTimeout(() => {
    feedbackMsg.value = null
  }, 4000)
}

// =====================
// Visualisasi evolusi pertumbuhan (kartu + modal = SATU sumber data)
// =====================
// Kartu & modal membaca state yang sama dari usePlantGrowth. Kartu tidak
// pernah memicu perubahan fase; ia hanya menampilkan tahap hasil hitungan
// yang sama dengan modal (payload backend bila sudah dimuat, kalau belum
// memakai roadmap frontend + hari ke-N - algoritma yang sama).
const { stateFor: growthStateFor, peekState: growthPeekState, fetchGrowth: fetchCropGrowth } = usePlantGrowth()

function cardGrowth(crop: UserCropWithPlant) {
  // peekState: baca saja (tanpa membuat entri) - aman dipanggil saat render
  return growthPeekState(crop.id)?.data ?? null
}

function cardStage(crop: UserCropWithPlant): GrowthStage {
  const g = cardGrowth(crop)
  const phases = g?.phases?.length
    ? g.phases
    : (roadmaps.value[crop.id]?.phases ?? null)
  return stageForGrowth({
    phases,
    dayNumber: getDayNumber(crop),
    phaseSource: g?.phase_source,
    currentPhase: g?.current_phase,
  })
}

function cardIllustrationPath(crop: UserCropWithPlant): string | null {
  return illustrationFor({
    plantName: crop.master_plants?.name,
    stage: cardStage(crop),
    phaseImages: cardGrowth(crop)?.phase_images ?? null,
  }).path
}

async function handleDeleteCrop() {
  if (!selectedCrop.value || !currentUserId.value) return
  deletingCrop.value = true
  try {
    // Invalidasi cache tugas DULU sebelum hapus - load lama yang sedang
    // berjalan tidak boleh menimpa state dengan snapshot yang masih
    // memuat tanaman yang baru saja dihapus.
    clearTodayTasks()

    // Delete crop (RLS cascade should delete roadmaps, daily_tasks)
    const { error } = await client
      .from('user_crops')
      .delete()
      .eq('id', selectedCrop.value)
      .eq('user_id', currentUserId.value)

    if (error) {
      console.error('[LangkahTani] Delete crop error:', error.message)
      return
    }

    // Also delete related roadmaps
    await client.from('crop_roadmaps').delete().eq('crop_id', selectedCrop.value)
    // Delete related daily tasks
    await client.from('daily_tasks').delete().eq('crop_id', selectedCrop.value)
    // Delete related health scan history (image rows; storage object biarkan)
    await client.from('health_scans').delete().eq('crop_id', selectedCrop.value)

    selectedCrop.value = null
    showDeleteConfirm.value = false
    await loadAllCrops(currentUserId.value, { silent: true })
    // Muat ulang tugas tanaman tersisa (loadDashboard dedupe dgn load lama
    // yang sudah di-invalidate, jadi datanya segar)
    await loadDashboard(currentUserId.value)
  } catch (e) {
    console.error('[LangkahTani] Delete crop error:', e)
  } finally {
    deletingCrop.value = false
  }
}

onMounted(async () => {
  // Jalankan pengecekan session + onboarding PARALEL dengan fetch data.
  // getSession() dijalankan dulu (butuh userId untuk query), lalu
  // onboarding-check dan loadAllCrops berjalan serentak - akses langsung
  // ke halaman ini jadi jauh lebih cepat.
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }
  currentUserId.value = session.user.id

  const [isOnboarded] = await Promise.all([
    checkOnboardingStatus(),
    loadAllCrops(session.user.id),
  ])

  if (!isOnboarded) { await navigateTo('/onboarding'); return }

  authChecked.value = true

  // Tanaman tanpa roadmap (mis. baru ditambah & roadmap masih dibuat di
  // background, lalu user reload browser): picu pembuatan di sini.
  // loadDashboard dedupe otomatis dengan refresh background yang mungkin
  // sedang berjalan, jadi tidak ada roadmap dobel.
  if (allCrops.value.some(c => !roadmaps.value[c.id] && c.status !== 'harvested')) {
    loadDashboard(session.user.id, { silent: true })
  }

  // Dukungan ?crop=<id> dari link "Tanaman Lainnya" di dashboard:
  // langsung buka detail tanaman tersebut dan pindah ke tab yang sesuai.
  const requestedCrop = route.query.crop
  if (typeof requestedCrop === 'string') {
    const requested = allCrops.value.find(c => c.id === requestedCrop)
    if (requested) {
      selectedCrop.value = requested.id
      statusFilter.value = requested.status === 'paused'
        ? 'dijeda'
        : isCropReady(requested)
          ? 'panen'
          : 'aktif'
    }
  }
})

async function handleTogglePause(crop: UserCropWithPlant) {
  if (!crop.id) return
  statusUpdating.value[crop.id] = true
  const next = crop.status === 'paused' ? 'growing' : 'paused'
  const ok = await setCropStatus(crop.id, next)
  if (ok) {
    // Refresh roadmaps/tasks in case of resume (silent: tanpa fullscreen spinner)
    const { data: { session } } = await client.auth.getSession()
    if (session?.user?.id) {
      await loadAllCrops(session.user.id, { silent: true })
    }
  }
  statusUpdating.value[crop.id] = false
}

/**
 * Regenerate roadmap: hapus roadmap + tugas lama, lalu buat roadmap
 * baru (backend AI, fallback default) supaya data alat/tips per tugas
 * terbaru terpakai. Hari ke-N tetap dihitung dari tanggal tanam.
 */
async function handleRegenerateRoadmap() {
  if (!selectedCrop.value || !currentUserId.value) return
  const crop = allCrops.value.find(c => c.id === selectedCrop.value)
  if (!crop) return

  regenerating.value = true
  try {
    // 1. INVALIDASI DULU: tandai data tugas basi + batalkan load lama yang
    // sedang berjalan, supaya tidak menimpa state dengan snapshot basi
    // (ini penyebab progress/centang tanaman lain "hilang").
    clearTodayTasks()

    // 2. Hapus tugas lama (checklist hari ini ikut direset)
    await client.from('daily_tasks').delete().eq('crop_id', crop.id)
    // 3. Hapus roadmap lama
    await client.from('crop_roadmaps').delete().eq('crop_id', crop.id).eq('user_id', currentUserId.value)

    // 4. Generate roadmap baru (backend AI, fallback default)
    const result = await ensureRoadmap(currentUserId.value, crop)
    if (!result) {
      showFeedback('error', 'Gagal membuat roadmap baru. Coba lagi nanti.')
      return
    }

    // 5. Muat ulang state roadmap + tugas SEMUA tanaman (guard version
    // memastikan hanya load terbaru yang boleh menulis todayTasks)
    await loadAllCrops(currentUserId.value, { silent: true })
    await loadDashboard(currentUserId.value)
    showRegenerateConfirm.value = false
    showFeedback('success', 'Roadmap berhasil diperbarui dengan data tugas terbaru.')
  } catch (e) {
    console.error('[LangkahTani] Regenerate roadmap error:', e)
    showFeedback('error', 'Gagal memperbarui roadmap. Coba lagi nanti.')
  } finally {
    regenerating.value = false
  }
}

function getProgress(crop: UserCropWithPlant): number {
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap) return 0
  const total = roadmap.total_duration_days || 90
  const day = getDayNumber(crop)
  return Math.min(100, Math.round((day / total) * 100))
}

function getCurrentPhaseName(crop: UserCropWithPlant): string {
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap) return '-'
  const day = getDayNumber(crop)
  for (const phase of roadmap.phases) {
    if (day >= phase.start_day && day <= phase.end_day) return phase.name
  }
  return roadmap.phases[roadmap.phases.length - 1]?.name || '-'
}

function getDaysLeft(crop: UserCropWithPlant): number {
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap) return 0
  const total = roadmap.total_duration_days || 90
  return Math.max(0, total - getDayNumber(crop))
}

// =====================
// PRA-PANEN (additive): indikator persiapan sebelum siap panen
// =====================
// Threshold TERDOKUMENTASI (sumber data: fase 'Panen' roadmap existing,
// tanpa mengubah progress existing):
//   Pra-Panen dimulai saat hari tanam >= (start_day fase Panen - 7 hari)
//   ATAU progress >= 85% — mana yang lebih dulu tercapai.
const PRA_PANEN_MARGIN_DAYS = 7
const PRA_PANEN_MIN_PROGRESS = 85

function isPreHarvest(crop: UserCropWithPlant): boolean {
  if (crop.status !== 'growing' && crop.status !== 'planned') return false
  if (isCropReady(crop)) return false
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap?.phases?.length) return false
  const phase = findHarvestPhase(roadmap)
  if (!phase?.start_day) return false
  return (
    getDayNumber(crop) >= phase.start_day - PRA_PANEN_MARGIN_DAYS ||
    getProgress(crop) >= PRA_PANEN_MIN_PROGRESS
  )
}

const preHarvestIds = computed(
  () => new Set(allCrops.value.filter(c => isPreHarvest(c)).map(c => c.id))
)

/**
 * Info persiapan panen — SEMUA dari data existing (roadmap per-tanaman +
 * master_plants). Tanpa data dummy: bagian kosong = tidak ditampilkan.
 */
function getPreHarvestInfo(crop: UserCropWithPlant) {
  const roadmap = roadmaps.value[crop.id]
  const harvestPhase = findHarvestPhase(roadmap)
  // Fase 'Pra-Panen' roadmap (jika template menyediakannya) = tugas persiapan
  const prepPhase = roadmap?.phases?.find((p: any) => p.name === 'Pra-Panen') || null
  return {
    progress: getProgress(crop),
    phaseName: getCurrentPhaseName(crop),
    harvestStartDay: harvestPhase?.start_day ?? null,
    // Tugas persiapan panen (per-tanaman, tanpa cross-task data)
    prepTasks: (prepPhase?.tasks ?? harvestPhase?.tasks ?? []).slice(0, 4),
    prepTips: (prepPhase?.tips ?? []).slice(0, 2),
    // Ciri tanaman siap panen (tips fase Panen existing)
    readySigns: (harvestPhase?.tips ?? []).slice(0, 3),
    // Panduan panen (fase Panen — reuse, tanpa duplikasi data)
    guide: buildHarvestGuide(roadmap, crop.master_plants?.growth_duration_days),
  }
}

const selectedCropData = computed(() => {
  if (!selectedCrop.value) return null
  return allCrops.value.find(c => c.id === selectedCrop.value) || null
})

const isHarvested = computed(() => selectedCropData.value?.status === 'harvested')

// Caption status khusus untuk chip di hero modal (null = tidak ada status khusus)
const modalStatusCaption = computed(() => {
  const crop = selectedCropData.value
  if (!crop) return null
  if (isHarvested.value) return 'Selesai'
  if (selectedCropReady.value) return 'Siap Dipanen'
  if (preHarvestIds.value.has(crop.id)) return 'Pra-Panen'
  return null
})

// Tab filter:
//   Aktif  = growing/planned yang BELUM siap panen (termasuk indikator Pra-Panen)
//   Dijeda = paused
//   Panen  = SIAP dipanen (fase 'Panen' roadmap tercapai, status masih aktif,
//            belum dicatat) — tab AKSI, bukan riwayat. Riwayat panen tetap di
//            menu Panen & Prestasi. Tanaman 'harvested' = selesai → riwayat.
const cropsByTab = computed(() => ({
  aktif: allCrops.value.filter(c =>
    (c.status === 'growing' || c.status === 'planned') && !isCropReady(c)
  ),
  dijeda: allCrops.value.filter(c => c.status === 'paused'),
  panen: allCrops.value.filter(c =>
    (c.status === 'growing' || c.status === 'planned') && isCropReady(c)
  ),
}))

const filteredCrops = computed(() => cropsByTab.value[statusFilter.value])

// Prefetch data pertumbuhan untuk kartu yang tampil, supaya fase terkonfirmasi
// pengguna & referensi aset fase ikut terlihat di kartu (bukan hanya modal).
// Probe satu tanaman dulu: kalau layanan belum siap (mis. migrasi database
// terbaru belum dijalankan), sisanya dilewati - kartu tetap memakai estimasi
// roadmap frontend, tidak ada kegagalan berantai.
const growthPrefetchedIds = new Set<string>()
let growthServiceAvailable = true

async function prefetchGrowthForCards() {
  if (!growthServiceAvailable) return
  const crops = filteredCrops.value.filter(
    c => !growthPrefetchedIds.has(c.id) && !growthStateFor(c.id).data,
  )
  if (!crops.length) return
  crops.forEach(c => growthPrefetchedIds.add(c.id))

  const probe = await fetchCropGrowth(crops[0].id, { silent: true })
  if (!probe) {
    growthServiceAvailable = false
    return
  }

  // Sisanya paralel dgn batas 4 agar tidak membebani rate limit backend
  const CONCURRENCY = 4
  let next = 1
  await Promise.all(Array.from({ length: CONCURRENCY }, async () => {
    while (next < crops.length) {
      const crop = crops[next++]
      await fetchCropGrowth(crop.id, { silent: true })
    }
  }))
}

watch(filteredCrops, () => { prefetchGrowthForCards() }, { immediate: true })

const activeCount = computed(() => cropsByTab.value.aktif.length)
const pausedCount = computed(() => cropsByTab.value.dijeda.length)
const harvestedCount = computed(() => cropsByTab.value.panen.length)

const tabs = computed(() => [
  { key: 'aktif' as const, label: 'Aktif', icon: Sprout, count: activeCount.value },
  { key: 'dijeda' as const, label: 'Dijeda', icon: Pause, count: pausedCount.value },
  { key: 'panen' as const, label: 'Panen', icon: Wheat, count: harvestedCount.value },
])

const tabEmptyState = computed(() => {
  if (statusFilter.value === 'dijeda') {
    return {
      title: 'Tidak Ada Tanaman Dijeda',
      desc: 'Tanaman yang dijeda akan muncul di sini. Progress berhenti sementara selama dijeda.',
    }
  }
  if (statusFilter.value === 'panen') {
    return {
      title: 'Belum Ada Tanaman Siap Panen',
      desc: 'Tanaman yang mencapai 100% progress akan otomatis masuk ke tab Panen. Riwayat hasil panen tersimpan di menu Panen & Prestasi.',
    }
  }
  return {
    title: 'Tidak Ada Tanaman Aktif',
    desc: 'Mulai perjalanan bertani Anda dengan menambahkan tanaman baru.',
  }
})

// Tutup panel detail jika tanaman terpilih tidak ada di tab yang aktif
watch(statusFilter, () => {
  if (selectedCrop.value && !filteredCrops.value.some(c => c.id === selectedCrop.value)) {
    selectedCrop.value = null
  }
})

// Kunci scroll halaman di belakang saat modal detail terbuka
watch(selectedCropData, (v) => {
  if (import.meta.client) document.body.style.overflow = v ? 'hidden' : ''
})
onUnmounted(() => {
  if (import.meta.client) document.body.style.overflow = ''
})

const selectedCropRoadmap = computed(() => {
  if (!selectedCrop.value) return null
  return roadmaps.value[selectedCrop.value] || null
})

function getPhaseList(crop: UserCropWithPlant) {
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap) return []
  return roadmap.phases.map(p => ({
    ...p,
    isActive: getDayNumber(crop) >= p.start_day && getDayNumber(crop) <= p.end_day,
    isPast: getDayNumber(crop) > p.end_day,
    isFuture: getDayNumber(crop) < p.start_day,
  }))
}

// ---- Navigasi dua arah Timeline Fase (modal detail) ↔ Timeline Mini (kartu):
// klik fase di Timeline Fase -> scroll + highlight fase terkait di kartu;
// klik segmen Timeline Mini di kartu -> scroll + highlight baris fase di modal.
const highlightedCardPhase = ref<number | null>(null)
let cardPhaseTimer: ReturnType<typeof setTimeout> | null = null
const highlightedModalPhase = ref<number | null>(null)
let modalPhaseTimer: ReturnType<typeof setTimeout> | null = null

function currentPhaseNumber(crop: UserCropWithPlant): number {
  const roadmap = roadmaps.value[crop.id]
  if (!roadmap) return 1
  const day = getDayNumber(crop)
  for (const p of roadmap.phases) {
    if (day >= p.start_day && day <= p.end_day) return p.phase
  }
  return roadmap.phases[0]?.phase || 1
}

function gotoCardPhase(cropId: string, phase: number) {
  // Tutup modal dengan halus, lalu scroll ke fase terkait di kartu tanaman
  selectedCrop.value = null
  nextTick(() => {
    setTimeout(() => {
      const el = document.getElementById(`card-phase-${cropId}-${phase}`)
      if (!el) return
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      highlightedCardPhase.value = phase
      if (cardPhaseTimer) clearTimeout(cardPhaseTimer)
      cardPhaseTimer = setTimeout(() => (highlightedCardPhase.value = null), 2200)
    }, 60)
  })
}

function closeModalToCard() {
  // Panah ↑ di modal: kembali ke kartu tanaman (sorot fase saat ini)
  if (!selectedCropData.value) return
  const cropId = selectedCropData.value.id
  const phase = currentPhaseNumber(selectedCropData.value)
  gotoCardPhase(cropId, phase)
}

function gotoModalPhase(phase: number) {
  // Buka modal detail tanaman ini lalu scroll + sorot baris fase di Timeline Fase
  nextTick(() => {
    setTimeout(() => {
      const el = document.getElementById(`modal-phase-${phase}`)
      if (!el) return
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
      highlightedModalPhase.value = phase
      if (modalPhaseTimer) clearTimeout(modalPhaseTimer)
      modalPhaseTimer = setTimeout(() => (highlightedModalPhase.value = null), 2200)
    }, 60)
  })
}
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-5xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="!authChecked || loading" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat kebun Anda...</p>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="allCrops.length === 0" class="flex flex-col items-center justify-center py-24">
        <div class="w-20 h-20 bg-forest-50 rounded-2xl flex items-center justify-center mb-5">
          <Sprout :size="40" class="text-forest-600" />
        </div>
        <h2 class="text-lg font-bold text-gray-900 mb-1.5">Belum Ada Tanaman</h2>
        <p class="text-sm text-gray-500 mb-6 text-center max-w-sm">
          Mulai perjalanan bertani Anda dengan memilih tanaman pertama.
        </p>
        <NuxtLink
          to="/onboarding"
          class="inline-flex items-center gap-2 px-6 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
        >
          <Plus :size="16" />
          Mulai Tanam
        </NuxtLink>
      </div>

      <!-- Content -->
      <template v-else>
        <!-- Header -->
        <div class="flex items-center justify-between mb-6">
          <div>
            <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Kebun Saya</h1>
            <p class="text-sm text-gray-500 mt-1">
              {{ activeCount }} tanaman aktif
              <span v-if="pausedCount > 0" class="text-gray-400">• {{ pausedCount }} dijeda</span>
              <span v-if="harvestedCount > 0" class="text-gray-400">• {{ harvestedCount }} siap panen</span>
            </p>
          </div>
          <NuxtLink
            to="/dashboard/tambah"
            class="inline-flex items-center gap-2 px-4 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
          >
            <Plus :size="16" />
            Tambah Tanaman
          </NuxtLink>
        </div>

        <!-- Filter Tabs -->
        <div
          class="inline-flex items-center gap-1 p-1 bg-gray-100 rounded-xl mb-5 max-w-full overflow-x-auto"
          role="tablist"
          aria-label="Filter tanaman"
        >
          <button
            v-for="tab in tabs"
            :key="tab.key"
            type="button"
            role="tab"
            :aria-selected="statusFilter === tab.key"
            class="flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-semibold whitespace-nowrap transition-all"
            :class="statusFilter === tab.key
              ? 'bg-white text-forest-700 shadow-sm'
              : 'text-gray-500 hover:text-gray-700'"
            @click="statusFilter = tab.key"
          >
            <component :is="tab.icon" :size="14" />
            {{ tab.label }}
            <span
              class="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-bold"
              :class="statusFilter === tab.key ? 'bg-forest-100 text-forest-700' : 'bg-gray-200 text-gray-500'"
            >
              {{ tab.count }}
            </span>
          </button>
        </div>

        <!-- Crop Grid (desktop) / List (mobile) -->
        <div v-if="filteredCrops.length > 0" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
          <button
            v-for="crop in filteredCrops"
            :key="crop.id"
            type="button"
            class="bg-white rounded-2xl border border-gray-100 p-5 text-left transition-all duration-200 hover:border-forest-300 hover:shadow-md shadow-sm group"
            :class="selectedCrop === crop.id ? 'border-forest-400 ring-2 ring-forest-100 shadow-md' : ''"
            @click="selectedCrop = selectedCrop === crop.id ? null : crop.id"
          >
            <!-- Top: Plant icon + name -->
            <div class="flex items-start justify-between mb-4">
              <div class="flex items-center gap-3">
                <!-- Ilustrasi tahap aktif (sumber fase sama dgn modal detail) -->
                <div class="w-12 h-12 bg-gradient-to-br from-forest-50 to-mint rounded-xl flex items-center justify-center border border-forest-100 overflow-hidden">
                  <PlantStageIllustration
                    :stage="cardStage(crop)"
                    :plant-name="crop.master_plants?.name"
                    :category="crop.master_plants?.category"
                    :image-path="cardIllustrationPath(crop)"
                    :size="40"
                    :animated="false"
                    :title="`${crop.master_plants?.name || 'Tanaman'} — tahap ${STAGE_LABEL[cardStage(crop)] || cardStage(crop)}`"
                  />
                </div>
                <div>
                  <div class="flex items-center gap-2">
                    <p class="text-sm font-bold text-gray-900 group-hover:text-forest-600 transition-colors">
                      {{ crop.master_plants?.name || 'Tanaman' }}
                    </p>
                    <span
                      v-if="crop.status === 'paused'"
                      class="inline-flex items-center px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-gray-100 text-gray-500"
                    >
                      Dijeda
                    </span>
                    <span
                      v-else-if="isCropReady(crop)"
                      class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-700"
                    >
                      <Wheat :size="10" />
                      Siap Dipanen
                    </span>
                    <span
                      v-else-if="crop.status === 'harvested'"
                      class="inline-flex items-center px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-700"
                    >
                      Selesai
                    </span>
                  </div>
                  <p v-if="crop.master_plants?.scientific_name" class="text-[11px] text-gray-400 italic">
                    {{ crop.master_plants.scientific_name }}
                  </p>
                </div>
              </div>
              <ChevronRight :size="16" class="text-gray-300 group-hover:text-forest-500 transition-colors mt-1" />
            </div>

            <!-- Progress bar (fase = klik untuk sorot di modal detail) -->
            <div :id="`card-phase-${crop.id}-${roadmaps[crop.id] ? currentPhaseNumber(crop) : 'x'}`" class="mb-3">
              <template v-if="roadmaps[crop.id]">
                <div class="flex items-center justify-between mb-1">
                  <span
                    class="text-[11px] font-semibold"
                    :class="crop.status === 'paused' ? 'text-gray-400' : 'text-forest-600'"
                  >
                    {{ getProgress(crop) }}%
                  </span>
                  <span class="text-[11px] text-gray-400">
                    {{ crop.status === 'paused' ? 'Progress dijeda' : `Hari ke-${getDayNumber(crop)}` }}
                  </span>
                </div>
                <div
                  class="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden transition-all"
                  :class="highlightedCardPhase === currentPhaseNumber(crop) ? 'ring-2 ring-forest-300 ring-offset-1 rounded-full' : ''"
                >
                  <div
                    class="h-full rounded-full transition-all duration-700"
                    :class="crop.status === 'paused' ? 'bg-gray-300' : 'bg-gradient-to-r from-forest-500 to-emerald-400'"
                    :style="{ width: `${getProgress(crop)}%` }"
                  />
                </div>
              </template>
              <template v-else>
                <div class="flex items-center justify-between mb-1">
                  <div class="h-3.5 w-8 rounded bg-gray-100 animate-pulse" />
                  <span class="text-[11px] text-gray-400">
                    Hari ke-{{ getDayNumber(crop) }}
                  </span>
                </div>
                <div class="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div class="h-full w-1/3 rounded-full bg-gray-200 animate-pulse" />
                </div>
              </template>
            </div>

            <!-- Phase + Days left (badge fase = buka detail + sorot fase itu) -->
            <div v-if="roadmaps[crop.id]" class="flex items-center gap-2 flex-wrap">
              <span
                v-if="isCropReady(crop)"
                class="inline-flex items-center gap-1 text-[11px] font-bold text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full"
              >
                <Wheat :size="10" />
                Siap Panen
              </span>
              <button
                v-else
                type="button"
                class="inline-flex items-center gap-1 text-[11px] font-medium text-forest-700 bg-forest-50 px-2 py-0.5 rounded-full hover:bg-forest-100 transition-colors"
                title="Buka detail & lihat timeline fase"
                @click.stop="gotoModalPhase(currentPhaseNumber(crop))"
              >
                <Leaf :size="10" />
                {{ getCurrentPhaseName(crop) }}
              </button>
              <span class="text-[11px] text-gray-400">
                {{ crop.status === 'harvested' ? 'Progress selesai' : (getDaysLeft(crop) > 0 ? `${getDaysLeft(crop)} hari lagi` : 'Siap dipanen hari ini') }}
              </span>
            </div>

            <!-- PRA-PANEN: indikator persiapan (additive) -->
            <div
              v-if="roadmaps[crop.id] && preHarvestIds.has(crop.id)"
              class="mt-3 rounded-xl border border-amber-200 bg-gradient-to-br from-amber-50 to-yellow-50 p-3"
            >
              <p class="text-xs font-bold text-amber-800 flex items-center gap-1.5">
                <Clock :size="12" />
                Tanamanmu mendekati masa panen
              </p>
              <p class="text-[11px] text-amber-700 mt-1">
                Perkiraan {{ getDaysLeft(crop) }} hari lagi — siapkan alat panen & periksa kematangan.
              </p>
            </div>
            <!-- Skeleton: roadmap sedang dibuat di background (hanya saat roadmap BELUM ada) -->
            <div v-else-if="!roadmaps[crop.id] && isRoadmapGenerating(crop.id)" class="flex items-center gap-2">
              <div class="h-5 w-36 rounded-full bg-forest-50 animate-pulse" />
              <div class="h-4 w-16 rounded-full bg-gray-100 animate-pulse" />
            </div>
            <!-- Status menunggu: hanya saat roadmap benar-benar belum tersedia.
                 Roadmap sudah ada & bukan pra-panen -> tidak ada indikator tambahan. -->
            <div v-else-if="!roadmaps[crop.id]" class="flex items-center gap-2">
              <span class="text-[11px] text-gray-400 italic">Menyiapkan roadmap...</span>
            </div>
          </button>
        </div>

        <!-- Tab empty state -->
        <div v-else class="flex flex-col items-center justify-center py-16 mb-6">
          <div class="w-16 h-16 bg-gray-50 rounded-2xl flex items-center justify-center mb-4">
            <Sprout :size="28" class="text-gray-300" />
          </div>
          <h3 class="text-sm font-bold text-gray-700 mb-1">{{ tabEmptyState.title }}</h3>
          <p class="text-xs text-gray-500 text-center max-w-xs">{{ tabEmptyState.desc }}</p>
        </div>

        <!-- Detail Modal (popup di tengah layar saat tanaman dipilih) -->
        <Transition
          enter-active-class="transition-opacity duration-200"
          leave-active-class="transition-opacity duration-150"
          enter-from-class="opacity-0"
          leave-to-class="opacity-0"
        >
          <div
            v-if="selectedCropData"
            class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
            @click="selectedCrop = null"
          >
            <div
              class="bg-white rounded-2xl shadow-xl max-w-xl w-full max-h-[85vh] overflow-y-auto"
              @click.stop
            >
            <!-- Detail Header (sticky: tetap terlihat saat konten di-scroll) -->
            <div class="sticky top-0 z-20 rounded-t-2xl bg-white/95 backdrop-blur px-5 py-4 border-b border-gray-100 flex items-center justify-between">
              <div>
                <h3 class="text-base font-bold text-gray-900">{{ selectedCropData.master_plants?.name }}</h3>
                <p v-if="selectedCropData.master_plants?.scientific_name" class="text-xs text-gray-400 italic mt-0.5">
                  {{ selectedCropData.master_plants.scientific_name }}
                </p>
              </div>
              <button
                type="button"
                class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
                @click="selectedCrop = null"
              >
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
              </button>
            </div>

            <div class="p-5">
              <!-- Feedback banner -->
              <div
                v-if="feedbackMsg"
                class="flex items-start gap-2 p-3 rounded-xl border mb-5"
                :class="feedbackMsg.type === 'success'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                  : 'bg-red-50 border-red-200 text-red-700'"
                role="status"
              >
                <CheckCircle2 v-if="feedbackMsg.type === 'success'" :size="16" class="mt-0.5 shrink-0" />
                <AlertCircle v-else :size="16" class="mt-0.5 shrink-0" />
                <p class="text-sm">{{ feedbackMsg.text }}</p>
              </div>

              <!-- Visualisasi Progress & Evolusi Pertumbuhan (T30):
                   hero interaktif (ilustrasi + animasi + slider pratinjau
                   fase) lalu detail progress tanaman (fase, metrik, riwayat).
                   Sumber data fase/ilustrasi sama dengan kartu di atas. -->
              <PlantProgressDetail
                :crop-id="selectedCropData.id"
                :plant-name="selectedCropData.master_plants?.name ?? null"
                :scientific-name="selectedCropData.master_plants?.scientific_name ?? null"
                :category="selectedCropData.master_plants?.category ?? null"
                :care-tips="selectedCropData.master_plants?.care_tips ?? null"
                :phases="selectedCropRoadmap?.phases ?? null"
                :day-number="getDayNumber(selectedCropData)"
                :current-phase="roadmaps[selectedCropData.id] ? currentPhaseNumber(selectedCropData) : null"
                :harvested="isHarvested"
                :progress-percent="getProgress(selectedCropData)"
                :days-left="getDaysLeft(selectedCropData)"
                :status-caption="modalStatusCaption"
                @feedback="showFeedback($event.type, $event.text)"
              />

              <!-- PRA-PANEN: persiapan sebelum panen (additive; semua data dari roadmap existing) -->
              <div
                v-if="!isHarvested && preHarvestIds.has(selectedCropData.id)"
                class="mb-6 rounded-2xl border border-amber-200 bg-gradient-to-br from-amber-50 to-yellow-50 p-4"
              >
                <div class="flex items-center gap-2 mb-1">
                  <Clock :size="15" class="text-amber-600" />
                  <p class="text-sm font-bold text-amber-800">Pra-Panen — Tanamanmu mendekati masa panen</p>
                </div>
                <p class="text-xs text-amber-700">
                  Perkiraan {{ getDaysLeft(selectedCropData) }} hari lagi menuju masa panen<template v-if="getPreHarvestInfo(selectedCropData).harvestStartDay"> (sekitar hari ke-{{ getPreHarvestInfo(selectedCropData).harvestStartDay }})</template>.
                </p>

                <!-- Tugas persiapan panen (fase Pra-Panen/Pasen roadmap tanaman ini) -->
                <div v-if="getPreHarvestInfo(selectedCropData).prepTasks.length" class="mt-3">
                  <p class="text-[11px] font-bold text-amber-800 uppercase tracking-wide mb-1.5">Persiapan Panen</p>
                  <ul class="space-y-1">
                    <li
                      v-for="(t, i) in getPreHarvestInfo(selectedCropData).prepTasks"
                      :key="i"
                      class="text-xs text-amber-700 flex items-start gap-1.5"
                    >
                      <CheckCircle2 :size="12" class="mt-0.5 shrink-0" />
                      {{ t }}
                    </li>
                  </ul>
                </div>

                <!-- Ciri tanaman siap panen (tips fase Panen existing) -->
                <div v-if="getPreHarvestInfo(selectedCropData).readySigns.length" class="mt-3">
                  <p class="text-[11px] font-bold text-amber-800 uppercase tracking-wide mb-1.5">Ciri Siap Panen</p>
                  <ul class="space-y-1">
                    <li
                      v-for="(t, i) in getPreHarvestInfo(selectedCropData).readySigns"
                      :key="i"
                      class="text-xs text-amber-700 flex items-start gap-1.5"
                    >
                      <Wheat :size="12" class="mt-0.5 shrink-0" />
                      {{ t }}
                    </li>
                  </ul>
                </div>

                <!-- Panduan panen: Buku Panduan Tanaman existing (tanpa duplikasi) -->
                <NuxtLink
                  v-if="selectedCropData.master_plants?.id"
                  :to="`/dashboard/knowledge/panduan/${selectedCropData.master_plants.id}`"
                  class="mt-3 inline-flex items-center gap-1.5 text-xs font-bold text-forest-700 hover:text-forest-600 transition-colors"
                >
                  <BookOpen :size="13" />
                  Pelajari Panduan Panen
                  <ArrowRight :size="12" />
                </NuxtLink>
              </div>

              <!-- Detail Tanaman (terlipat - progressive disclosure) -->
              <details class="group rounded-2xl border border-gray-100 bg-white">
                <summary class="flex cursor-pointer select-none list-none items-center justify-between gap-3 px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest-300 [&::-webkit-details-marker]:hidden">
                  <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
                    <Info :size="15" class="text-gray-400" />
                    Detail Tanaman
                  </h4>
                  <ChevronDown :size="16" class="text-gray-400 transition-transform group-open:rotate-180" />
                </summary>
                <div class="px-4 pb-4 space-y-3">
                  <div class="flex items-center gap-3 text-sm">
                    <div class="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                      <MapPin :size="14" class="text-gray-500" />
                    </div>
                    <div>
                      <p class="text-xs text-gray-400">Media Tanam</p>
                      <p class="text-sm font-medium text-gray-700">{{ selectedCropData.media_tanam || '-' }}</p>
                    </div>
                  </div>
                  <div class="flex items-center gap-3 text-sm">
                    <div class="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                      <Calendar :size="14" class="text-gray-500" />
                    </div>
                    <div>
                      <p class="text-xs text-gray-400">Tanggal Tanam</p>
                      <p class="text-sm font-medium text-gray-700">
                        {{ selectedCropData.planted_at ? new Date(selectedCropData.planted_at).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' }) : '-' }}
                      </p>
                    </div>
                  </div>
                  <div v-if="selectedCropData.master_plants?.growth_duration_days" class="flex items-center gap-3 text-sm">
                    <div class="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                      <TrendingUp :size="14" class="text-gray-500" />
                    </div>
                    <div>
                      <p class="text-xs text-gray-400">Durasi Pertumbuhan</p>
                      <p class="text-sm font-medium text-gray-700">{{ selectedCropData.master_plants.growth_duration_days }} hari</p>
                    </div>
                  </div>
                </div>
              </details>

              <!-- Timeline Fase lengkap (terlipat - trigger kartu tanaman tetap ada) -->
              <details v-if="selectedCropRoadmap" class="group rounded-2xl border border-gray-100 bg-white">
                <summary class="flex cursor-pointer select-none list-none items-center justify-between gap-3 px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest-300 [&::-webkit-details-marker]:hidden">
                  <h4 class="text-sm font-bold text-charcoal flex items-center gap-1.5">
                    <Clock :size="15" class="text-forest-500" />
                    Timeline Fase
                  </h4>
                  <ChevronDown :size="16" class="text-gray-400 transition-transform group-open:rotate-180" />
                </summary>
                <div class="px-4 pb-4">
                  <div class="mb-2 flex justify-end">
                    <button
                      type="button"
                      class="inline-flex items-center gap-1 rounded-full bg-forest-50 px-2.5 py-1 text-[11px] font-bold text-forest-700 hover:bg-forest-100 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
                      title="Kembali ke kartu tanaman"
                      aria-label="Kembali ke kartu tanaman"
                      @click="closeModalToCard"
                    >
                      <ArrowUp :size="12" />
                      Kembali ke kartu
                    </button>
                  </div>
                  <div class="space-y-2">
                  <button
                    v-for="phase in getPhaseList(selectedCropData)"
                    :id="`modal-phase-${phase.phase}`"
                    :key="phase.phase"
                    type="button"
                    class="w-full flex items-center gap-3 text-left rounded-xl px-2 py-1.5 -mx-2 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
                    :class="[
                      highlightedModalPhase === phase.phase ? 'bg-forest-50 ring-2 ring-forest-200' : 'hover:bg-gray-50',
                    ]"
                    :title="`Sorot fase ${phase.name} di kartu tanaman`"
                    @click="gotoCardPhase(selectedCropData.id, phase.phase)"
                  >
                    <!-- Indicator -->
                    <div class="flex flex-col items-center shrink-0">
                      <div
                        class="w-3 h-3 rounded-full border-2 transition-colors"
                        :class="[
                          phase.isActive ? 'bg-forest-500 border-forest-500 shadow-sm shadow-forest-200' :
                          phase.isPast ? 'bg-gray-300 border-gray-300' :
                          'bg-white border-gray-300'
                        ]"
                      />
                      <div v-if="phase.phase < selectedCropRoadmap.phases.length" class="w-0.5 h-6 bg-gray-200 mt-1" />
                    </div>

                    <!-- Content -->
                    <div class="flex-1 min-w-0">
                      <div class="flex items-center gap-2">
                        <p
                          class="text-sm font-medium"
                          :class="phase.isActive ? 'text-forest-700' : phase.isPast ? 'text-gray-400' : 'text-gray-600'"
                        >
                          {{ phase.name }}
                        </p>
                        <span
                          v-if="phase.isActive"
                          class="text-[10px] font-bold text-forest-600 bg-forest-50 px-1.5 py-0.5 rounded-full"
                        >
                          Saat Ini
                        </span>
                      </div>
                      <p class="text-[11px] text-gray-400 mt-0.5">
                        Hari {{ phase.start_day }}-{{ phase.end_day }} ({{ phase.duration_days }} hari)
                      </p>
                    </div>
                    <ChevronRight :size="14" class="text-gray-300 shrink-0" />
                  </button>
                  </div>
                </div>
              </details>
              <!-- Pause / Resume + Regenerate + Delete -->
              <div class="mt-6 pt-5 border-t border-gray-100 space-y-2">
                <!-- Sudah panen: badge sukses + Tanam Lagi (riwayat tanaman tetap ada) -->
                <div
                  v-if="isHarvested"
                  class="space-y-2"
                >
                  <div class="flex items-center gap-3 p-4 bg-emerald-50 border border-emerald-200 rounded-xl">
                    <div class="w-10 h-10 bg-emerald-500 rounded-xl flex items-center justify-center shrink-0">
                      <CheckCircle2 :size="20" class="text-white" />
                    </div>
                    <div>
                      <p class="text-sm font-bold text-emerald-800">Tanaman ini sudah dipanen</p>
                      <p class="text-xs text-emerald-600 mt-0.5">
                        Progress selesai 100%. Riwayat panen tersimpan di menu Panen & Prestasi.
                      </p>
                    </div>
                  </div>
                  <!-- Tanam Lagi: lifecycle BARU, tanaman lama tetap di riwayat -->
                  <NuxtLink
                    :to="`/dashboard/tambah?tanamLagi=${selectedCropData.master_plants?.id || ''}`"
                    class="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
                  >
                    <Sprout :size="16" />
                    Tanam Lagi
                  </NuxtLink>
                </div>
                <template v-else>
                <!-- HARVEST: Panen Sekarang (fase Panen tercapai, status aktif) -->
                <button
                  v-if="selectedCropReady"
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-amber-500 rounded-xl hover:bg-amber-600 transition-colors shadow-sm"
                  @click="openHarvestDialog"
                >
                  <Wheat :size="16" />
                  Panen Sekarang
                </button>
                <!-- Shortcut ke Tugas tanaman ini (hanya tanaman aktif; tugas page hanya menampilkan growing/planned) -->
                <NuxtLink
                  v-if="selectedCropData.status === 'growing' || selectedCropData.status === 'planned'"
                  :to="`/dashboard/tugas?crop=${selectedCropData.id}`"
                  class="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
                >
                  <CalendarCheck :size="16" />
                  Lihat Tugas Hari Ini
                </NuxtLink>
                <!-- Aksi sekunder: lebih ringkas (grid 2 kolom) -->
                <div class="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    :disabled="statusUpdating[selectedCropData.id]"
                    class="flex items-center justify-center gap-1.5 px-2 py-2.5 text-[11px] font-bold rounded-xl transition-colors disabled:opacity-50"
                    :class="
                      selectedCropData.status === 'paused'
                        ? 'text-forest-700 bg-forest-50 border border-forest-200 hover:bg-forest-100'
                        : 'text-gray-700 bg-gray-50 border border-gray-200 hover:bg-gray-100'
                    "
                    :title="selectedCropData.status === 'paused' ? 'Lanjutkan perhitungan hari tanaman ini' : 'Jeda perhitungan hari tanaman ini'"
                    @click="handleTogglePause(selectedCropData)"
                  >
                    <Loader2 v-if="statusUpdating[selectedCropData.id]" :size="14" class="animate-spin" />
                    <Play v-else-if="selectedCropData.status === 'paused'" :size="14" />
                    <Pause v-else :size="14" />
                    {{ selectedCropData.status === 'paused' ? 'Lanjutkan' : 'Jeda' }}
                  </button>
                  <button
                    type="button"
                    :disabled="regenerating"
                    class="flex items-center justify-center gap-1.5 px-2 py-2.5 text-[11px] font-bold text-forest-700 bg-forest-50 border border-forest-200 rounded-xl hover:bg-forest-100 transition-colors disabled:opacity-50"
                    title="Perbarui roadmap tanaman ini"
                    @click="showRegenerateConfirm = true"
                  >
                    <Loader2 v-if="regenerating" :size="14" class="animate-spin" />
                    <RefreshCw v-else :size="14" />
                    Roadmap
                  </button>
                </div>
                </template>
                <button
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-medium text-red-600 bg-red-50 border border-red-200 rounded-xl hover:bg-red-100 hover:border-red-300 transition-colors"
                  @click="showDeleteConfirm = true"
                >
                  <Trash2 :size="14" />
                  Hapus Tanaman Ini
                </button>
              </div>
            </div>
            </div>
          </div>
        </Transition>

        <!-- Regenerate Roadmap Confirmation Dialog -->
        <Transition
          enter-active-class="transition-opacity duration-200"
          leave-active-class="transition-opacity duration-150"
          enter-from-class="opacity-0"
          leave-to-class="opacity-0"
        >
          <div
            v-if="showRegenerateConfirm"
            class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
            @click="showRegenerateConfirm = false"
          >
            <div
              class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
              @click.stop
            >
              <div class="flex items-center gap-3 mb-4">
                <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center shrink-0">
                  <RefreshCw :size="18" class="text-forest-600" />
                </div>
                <div>
                  <h3 class="text-sm font-bold text-gray-900">Perbarui Roadmap?</h3>
                  <p class="text-xs text-gray-500 mt-0.5">Roadmap baru akan dibuat ulang.</p>
                </div>
              </div>
              <div class="bg-amber-50 border border-amber-200 rounded-xl p-3 mb-4">
                <p class="text-xs text-amber-700 leading-relaxed">
                  <strong>Peringatan:</strong> Roadmap lama akan diganti dengan versi terbaru (termasuk data alat dan tips per tugas). Checklist tugas hari ini akan direset, tetapi hari ke- dan progress tetap dihitung dari tanggal tanam.
                </p>
              </div>
              <p class="text-xs text-gray-600 mb-4">
                Tanaman: <strong>{{ selectedCropData?.master_plants?.name }}</strong>
              </p>
              <div class="flex gap-2">
                <button
                  type="button"
                  class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
                  @click="showRegenerateConfirm = false"
                >
                  Batal
                </button>
                <button
                  type="button"
                  :disabled="regenerating"
                  class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50"
                  @click="handleRegenerateRoadmap"
                >
                  <Loader2 v-if="regenerating" :size="14" class="animate-spin" />
                  <RefreshCw v-else :size="14" />
                  {{ regenerating ? 'Memperbarui...' : 'Ya, Perbarui' }}
                </button>
              </div>
            </div>
          </div>
        </Transition>

        <!-- Delete Confirmation Dialog -->
        <Transition
          enter-active-class="transition-opacity duration-200"
          leave-active-class="transition-opacity duration-150"
          enter-from-class="opacity-0"
          leave-to-class="opacity-0"
        >
          <div
            v-if="showDeleteConfirm"
            class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
            @click="showDeleteConfirm = false"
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
                  <h3 class="text-sm font-bold text-gray-900">Hapus Tanaman?</h3>
                  <p class="text-xs text-gray-500 mt-0.5">Tindakan ini tidak dapat dibatalkan.</p>
                </div>
              </div>
              <div class="bg-red-50 border border-red-200 rounded-xl p-3 mb-4">
                <p class="text-xs text-red-700 leading-relaxed">
                  <strong>Peringatan:</strong> Menghapus tanaman akan menghilangkan semua progress yang sudah dibuat, termasuk tugas harian, roadmap pertumbuhan, dan riwayat scan kesehatan.
                </p>
              </div>
              <p class="text-xs text-gray-600 mb-4">
                Tanaman: <strong>{{ selectedCropData?.master_plants?.name }}</strong>
              </p>
              <div class="flex gap-2">
                <button
                  type="button"
                  class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
                  @click="showDeleteConfirm = false"
                >
                  Batal
                </button>
                <button
                  type="button"
                  :disabled="deletingCrop"
                  class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-red-600 text-white text-sm font-semibold rounded-xl hover:bg-red-500 transition-colors disabled:opacity-50"
                  @click="handleDeleteCrop"
                >
                  <Loader2 v-if="deletingCrop" :size="14" class="animate-spin" />
                  <Trash2 v-else :size="14" />
                  {{ deletingCrop ? 'Menghapus...' : 'Ya, Hapus' }}
                </button>
              </div>
            </div>
          </div>
        </Transition>

        <!-- HARVEST: Dialog Panen Sekarang + Catat Hasil (fitur additive) -->
        <HarvestDialog
          :show="showHarvestDialog"
          :crop="harvestingCrop"
          :roadmap="harvestingCrop ? roadmaps[harvestingCrop.id] : null"
          :day-number="harvestingCrop ? getDayNumber(harvestingCrop) : 0"
          @close="showHarvestDialog = false"
          @harvested="handleHarvested"
        />
      </template>
    </div>
  </div>
</template>
