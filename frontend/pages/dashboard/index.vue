<script setup lang="ts">
/**
 * Dashboard - Main authenticated dashboard page.
 * Uses dashboard layout (sidebar + topbar).
 */
import {
  Loader2,
  Sprout,
  Plus,
  AlertCircle,
  ArrowRight,
  ListChecks,
  RefreshCw,
  CheckCircle2,
  Wheat,
  Trophy,
  MessageCircle,
} from '@lucide/vue'
import type { KnowledgeArticle } from '~/types/database.types'
import { isReadyForHarvest } from '~/composables/useHarvest'
import { summarizeDailyTasks } from '~/utils/taskProgress'
import type { HarvestRecord, AchievementItem } from '~/composables/useHarvest'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({
  title: 'Dashboard - LangkahTani',
})

const client = useSupabaseClient<any>()
// CATATAN: checkOnboardingStatus tidak dipakai di halaman ini — status
// onboarding diurus layout dashboard (lihat catatan di onMounted).

// Knowledge composable
const {
  loading: knowledgeLoading,
  fetchArticles,
} = useKnowledge()

const dailyKnowledge = ref<KnowledgeArticle[]>([])

// Dashboard composable
const {
  loading,
  error,
  crops,
  roadmaps,
  todayTasks,
  weather,
  weatherLoading,
  getDayNumber,
  getCurrentPhase,
  loadDashboard,
  ensureRoadmap,
} = useDashboard()

// [T26] Panduan Awal Interaktif: sambutan + checklist (state shared)
const guide = useInitialGuide()
// PENTING (Vue ref unwrap): ref di-dalam-objek TIDAK di-auto-unwrap template,
// jadi `guide.shouldShowWelcome` di template akan selalu truthy (objek ref).
// Ekspos sebagai binding top-level agar `v-if` membaca nilai boolean-nya.
const showWelcome = guide.shouldShowWelcome

// Auth guard
const authChecked = ref(false)
const currentUserId = ref<string | null>(null)

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) {
    await navigateTo('/auth')
    return
  }
  currentUserId.value = session.user.id

  // CATATAN (revisi gerbang onboarding): DULU halaman ini me-redirect ke
  // /onboarding bila onboarding belum selesai. Sekarang TIDAK ada redirect —
  // layout dashboard menampilkan gerbang (menu terkunci + notifikasi
  // lengkapi onboarding) sehingga user yang menekan "Lewati" tetap
  // mendarat di dashboard tanpa terlempar balik.
  //
  // PENTING: halaman ini SENGAJA tidak memanggil checkOnboardingStatus().
  // Layout dashboard sudah memiliki pengecekan itu. Kalau halaman ikut
  // memanggilnya, flag `checking` berubah -> layout menukar <slot> dengan
  // gerbang -> halaman ini ter-unmount SAAT await berjalan -> flag checking
  // macet true ->(osilasi) gerbang tidak pernah hilang.
  authChecked.value = true
  // [T26] Status panduan awal: muat paralel dengan dashboard (dedupe internal,
  // gagal tidak memblokir loadDashboard — sambutan muncul begitu status siap).
  guide.loadGuide()
  await loadDashboard(session.user.id)
  await loadKnowledgeInsights()
  // HARVEST: ringkasan panen/prestasi (non-blocking, gagal = diam)
  loadHarvestSummary()
})

// Load knowledge insights
async function loadKnowledgeInsights() {
  if (!currentUserId.value || !primaryCrop.value) return
  const crop = primaryCrop.value
  try {
    dailyKnowledge.value = await fetchArticles({
      plantId: crop.plant_id,
      limit: 2,
    })
  } catch (e) {
    console.warn('[LangkahTani] Knowledge insight load failed:', e)
    dailyKnowledge.value = []
  }
}

// User name - use shared profile state for auto-update
const { displayName } = useUserProfile()
const userName = computed(() => displayName.value)

// =====================
// HARVEST: info ringan (siap panen / panen terbaru / prestasi terbaru)
// =====================
const { fetchHarvests, fetchAchievements } = useHarvest()
const latestHarvest = ref<HarvestRecord | null>(null)
const latestAchievement = ref<AchievementItem | null>(null)

/** Jumlah tanaman aktif yang sudah masuk masa panen (fase 'Panen' tercapai) */
const readyToHarvestCount = computed(() =>
  crops.value.filter(c => isReadyForHarvest(c, roadmaps.value[c.id], getDayNumber(c))).length
)

async function loadHarvestSummary() {
  try {
    const [harvests, achievements] = await Promise.all([
      fetchHarvests({ limit: 1 }),
      fetchAchievements(),
    ])
    latestHarvest.value = harvests[0] || null
    const unlocked = achievements.filter(a => a.unlocked)
    latestAchievement.value = unlocked.length
      ? unlocked.reduce((latest, a) =>
          (a.unlocked_at && latest.unlocked_at && a.unlocked_at > latest.unlocked_at) || !latest.unlocked_at ? a : latest
        )
      : null
  } catch (e) {
    console.warn('[LangkahTani] Harvest summary load failed:', e)
  }
}

// Greeting
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 11) return 'Selamat Pagi'
  if (hour < 15) return 'Selamat Siang'
  if (hour < 18) return 'Selamat Sore'
  return 'Selamat Malam'
})

// Today's date
const todayFormatted = computed(() => {
  const now = new Date()
  return now.toLocaleDateString('id-ID', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
})

// Selected crop for Growth Overview (default: first active plant)
const selectedCropId = ref('')

watch(
  () => crops.value.map(c => c.id).join(','),
  () => {
    const ids = crops.value.map(c => c.id)
    if (ids.length === 0) {
      selectedCropId.value = ''
      return
    }
    if (!ids.includes(selectedCropId.value)) selectedCropId.value = ids[0]
  },
  { immediate: true }
)

// Primary crop (selected plant, or first active as fallback)
const primaryCrop = computed(() => {
  if (crops.value.length === 0) return null
  return crops.value.find(c => c.id === selectedCropId.value) || crops.value[0]
})
const primaryRoadmap = computed(() => primaryCrop.value ? roadmaps.value[primaryCrop.value.id] : null)

// Current phase of the selected plant (drives per-plant insight)
const primaryPhase = computed(() => {
  if (!primaryRoadmap.value || !primaryCrop.value) return null
  return getCurrentPhase(primaryRoadmap.value, getDayNumber(primaryCrop.value))
})

// Today's rain status for insight context
const weatherCondition = computed(() => {
  if (!weather.value) return ''
  const today = new Date().toISOString().split('T')[0]
  const dw = weather.value.daily.find(d => d.date === today)
  if (!dw) return ''
  return (dw.precipitation_sum > 0.5 || dw.precipitation_probability > 50) ? 'hujan' : 'tidak hujan'
})

function handleSelectPlant(id: string) {
  selectedCropId.value = id
  loadKnowledgeInsights()
}

// Task stats for summary display
// Tugas yang dilewati cuaca bukan kewajiban -> tidak menahan progres
// (sumber perhitungan sama dengan halaman Tugas).
const taskStats = computed(() => summarizeDailyTasks(todayTasks.value))

// Regenerate roadmap
const regenerating = ref(false)
const showRegenerateConfirm = ref(false)
const feedbackMsg = ref<{ type: 'success' | 'error'; text: string } | null>(null)
let feedbackTimer: ReturnType<typeof setTimeout> | null = null

function showFeedback(type: 'success' | 'error', text: string) {
  feedbackMsg.value = { type, text }
  if (feedbackTimer) clearTimeout(feedbackTimer)
  feedbackTimer = setTimeout(() => {
    feedbackMsg.value = null
  }, 4000)
}

async function handleRegenerateRoadmap() {
  if (!currentUserId.value || !primaryCrop.value) return
  regenerating.value = true
  try {
    // 1. Hapus tugas lama (checklist hari ini ikut direset)
    await client.from('daily_tasks').delete().eq('crop_id', primaryCrop.value.id)
    // 2. Hapus roadmap lama
    await client.from('crop_roadmaps').delete().eq('crop_id', primaryCrop.value.id).eq('user_id', currentUserId.value)

    // 3. Generate roadmap baru (backend AI, fallback default)
    const result = await ensureRoadmap(currentUserId.value, primaryCrop.value)
    if (!result) {
      showFeedback('error', 'Gagal membuat roadmap baru. Coba lagi nanti.')
      return
    }

    // 4. Muat ulang seluruh data dashboard (crops, roadmap, tugas)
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
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-4xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="!authChecked || loading" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat dashboard...</p>
        </div>
      </div>

      <!-- Error -->
      <div v-else-if="error" class="flex items-start gap-3 p-4 bg-red-50 border border-red-200 rounded-xl mb-6">
        <AlertCircle :size="18" class="text-red-500 mt-0.5 shrink-0" />
        <div class="flex-1">
          <p class="text-sm text-red-700 font-medium">{{ error }}</p>
          <button
            type="button"
            class="mt-2 text-sm font-medium text-red-600 hover:text-red-500 underline"
            @click="currentUserId && loadDashboard(currentUserId)"
          >
            Coba Lagi
          </button>
        </div>
      </div>

      <!-- Empty State -->
      <div v-else-if="crops.length === 0" class="flex flex-col items-center justify-center py-24">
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

      <!-- Main Content -->
      <template v-else>
        <!-- Greeting -->
        <div class="mb-6 lg:mb-8">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">
            {{ greeting }}, <span class="text-forest-600">{{ userName }}</span>
          </h1>
          <p class="text-sm text-gray-500 mt-1">{{ todayFormatted }}</p>
        </div>

        <!-- [T26] Panduan Awal: checklist 4 langkah, progres otomatis dari
             data aktual (kartu tambahan; konten dashboard di bawah tetap utuh) -->
        <InitialGuideChecklist class="mb-6" />

        <!-- Desktop: 2-column grid -->
        <div class="space-y-6 lg:space-y-0 lg:grid lg:grid-cols-5 lg:gap-6">

          <!-- Left Column (3 cols) -->
          <div class="lg:col-span-3 space-y-6">

            <!-- Growth Overview -->
            <!-- data-tour="growth": target Tur Panduan (T27) — wrapper
                 netral (tidak mengubah layout; kotak kosong saat tanaman
                 tidak ada) -->
            <div data-tour="growth">
              <GrowthOverview
                v-if="primaryCrop"
                :crop="primaryCrop"
                :roadmap="primaryRoadmap"
                :day-number="getDayNumber(primaryCrop)"
                :knowledge="dailyKnowledge"
                :regenerating="regenerating"
                :plants="crops"
                :selected-crop-id="selectedCropId || primaryCrop.id"
                @regenerate="showRegenerateConfirm = true"
                @select-plant="handleSelectPlant"
              />
            </div>

            <!-- Feedback banner -->
            <div
              v-if="feedbackMsg"
              class="flex items-start gap-2 p-3 rounded-xl border"
              :class="feedbackMsg.type === 'success'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
                : 'bg-red-50 border-red-200 text-red-700'"
              role="status"
            >
              <CheckCircle2 v-if="feedbackMsg.type === 'success'" :size="16" class="mt-0.5 shrink-0" />
              <AlertCircle v-else :size="16" class="mt-0.5 shrink-0" />
              <p class="text-sm">{{ feedbackMsg.text }}</p>
            </div>

            <!-- Quick Actions -->
            <div class="bg-white rounded-xl border border-gray-100 p-4 shadow-sm">
              <h3 class="text-xs font-bold text-gray-900 uppercase tracking-wider mb-3">Aksi Cepat</h3>
              <div class="grid grid-cols-2 lg:grid-cols-4 gap-2">
                <AppTooltip label="Artikel & Buku Panduan Tanaman" side="bottom">
                  <NuxtLink
                    to="/dashboard/knowledge"
                    data-tour="nav-pengetahuan"
                    class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl hover:bg-forest-50 hover:text-forest-600 transition-colors group"
                  >
                    <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center border border-gray-100 group-hover:border-forest-200 transition-colors">
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-500 group-hover:text-forest-500"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>
                    </div>
                    <span class="text-xs font-medium text-gray-700 group-hover:text-forest-600">Pengetahuan</span>
                  </NuxtLink>
                </AppTooltip>
                <AppTooltip label="Kelola tanaman & pantau progress" side="bottom">
                  <NuxtLink
                    to="/dashboard/kebun"
                    class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl hover:bg-forest-50 hover:text-forest-600 transition-colors group"
                  >
                    <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center border border-gray-100 group-hover:border-forest-200 transition-colors">
                      <Sprout :size="14" class="text-gray-500 group-hover:text-forest-500" />
                    </div>
                    <span class="text-xs font-medium text-gray-700 group-hover:text-forest-600">Kebun Saya</span>
                  </NuxtLink>
                </AppTooltip>
                <AppTooltip label="Lihat & selesaikan tugas tanaman" side="bottom">
                  <NuxtLink
                    to="/dashboard/tugas"
                    class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl hover:bg-forest-50 hover:text-forest-600 transition-colors group"
                  >
                    <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center border border-gray-100 group-hover:border-forest-200 transition-colors">
                      <ListChecks :size="14" class="text-gray-500 group-hover:text-forest-500" />
                    </div>
                    <span class="text-xs font-medium text-gray-700 group-hover:text-forest-600">Tugas</span>
                  </NuxtLink>
                </AppTooltip>
                <AppTooltip label="Tanya asisten AI & analisis foto tanaman" side="bottom">
                  <NuxtLink
                    to="/dashboard/chat"
                    data-tour="nav-chat"
                    class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl hover:bg-forest-50 hover:text-forest-600 transition-colors group"
                  >
                    <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center border border-gray-100 group-hover:border-forest-200 transition-colors">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-500 group-hover:text-forest-500"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>
                    </div>
                    <span class="text-xs font-medium text-gray-700 group-hover:text-forest-600">Chat AI</span>
                  </NuxtLink>
                </AppTooltip>
              </div>
            </div>

            <!-- HARVEST: Ringkasan panen & prestasi (info ringan, komponen existing tetap).
                 FLEX (bukan grid 3 kolom): kartu yang tampak selalu melebar penuh
                 merata — dulu 1 kartu sendirian hanya mengisi 1/3 lebar karena
                 grid tetap memesan 3 kolom. -->
            <div v-if="readyToHarvestCount > 0 || latestHarvest || latestAchievement" class="flex flex-col md:flex-row gap-4 items-stretch">
              <!-- Siap panen -->
              <NuxtLink
                v-if="readyToHarvestCount > 0"
                to="/dashboard/kebun"
                class="md:flex-1 flex items-center gap-3 bg-amber-50 border border-amber-200 rounded-xl p-4 hover:border-amber-300 transition-colors group min-w-0"
              >
                <div class="w-10 h-10 bg-amber-400 rounded-xl flex items-center justify-center shrink-0">
                  <Wheat :size="20" class="text-white" />
                </div>
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-bold text-amber-800">{{ readyToHarvestCount }} Tanaman Siap Panen</p>
                  <p class="text-[11px] text-amber-600 group-hover:text-amber-700 transition-colors">Buka Kebun Saya untuk panen</p>
                </div>
                <ArrowRight :size="14" class="text-amber-400 shrink-0" />
              </NuxtLink>

              <!-- Panen terbaru -->
              <NuxtLink
                v-if="latestHarvest"
                to="/dashboard/panen"
                class="md:flex-1 flex items-center gap-3 bg-white border border-gray-100 rounded-xl p-4 shadow-sm hover:border-forest-200 transition-colors group min-w-0"
              >
                <div class="w-10 h-10 bg-forest-50 rounded-xl flex items-center justify-center shrink-0">
                  <Wheat :size="20" class="text-forest-600" />
                </div>
                <div class="flex-1 min-w-0">
                  <p class="text-[10px] text-gray-400 uppercase font-semibold">Panen Terbaru</p>
                  <p class="text-sm font-bold text-gray-900 truncate">
                    {{ latestHarvest.plant_name || 'Tanaman' }} • {{ Number(latestHarvest.quantity).toLocaleString('id-ID', { maximumFractionDigits: 1 }) }} {{ latestHarvest.unit }}
                  </p>
                </div>
                <ArrowRight :size="14" class="text-gray-300 shrink-0" />
              </NuxtLink>

              <!-- Prestasi terbaru -->
              <NuxtLink
                v-if="latestAchievement"
                to="/dashboard/panen"
                class="md:flex-1 flex items-center gap-3 bg-gradient-to-br from-amber-50 to-yellow-50 border border-amber-200 rounded-xl p-4 hover:border-amber-300 transition-colors group min-w-0"
              >
                <div class="w-10 h-10 bg-gradient-to-br from-amber-400 to-yellow-500 rounded-xl flex items-center justify-center shrink-0">
                  <Trophy :size="18" class="text-white" />
                </div>
                <div class="flex-1 min-w-0">
                  <p class="text-[10px] text-amber-700 uppercase font-semibold">🎉 Prestasi Terbaru</p>
                  <p class="text-sm font-bold text-gray-900 truncate" :title="latestAchievement.name">{{ latestAchievement.name }}</p>
                  <p v-if="latestAchievement.unlocked_at" class="text-[10px] text-amber-600">
                    {{ new Date(latestAchievement.unlocked_at).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' }) }}
                  </p>
                </div>
                <ArrowRight :size="14" class="text-amber-400 shrink-0" />
              </NuxtLink>
            </div>

            <!-- Task Summary + Related Crops (FLEX, bukan grid tetap):
                 kartu yang tampak selalu melebar penuh merata — dulu kalau
                 salah satu kartu tidak tampil (mis. hanya 1 tanaman ->
                 "Tanaman Lainnya" hilang), kartu sisanya hanya mengisi
                 setengah lebar. Mobile tetap menumpuk penuh. -->
            <div class="flex flex-col md:flex-row gap-4 items-stretch">
              <!-- Task Summary Quick Card -->
              <NuxtLink
                v-if="taskStats.total > 0"
                to="/dashboard/tugas"
                class="md:flex-1 block bg-white rounded-xl border border-gray-100 p-4 shadow-sm hover:border-forest-200 hover:shadow-md transition-all group min-w-0"
              >
                <div class="flex items-center justify-between mb-2">
                  <div class="flex items-center gap-2">
                    <div class="w-7 h-7 bg-forest-50 rounded-lg flex items-center justify-center">
                      <ListChecks :size="14" class="text-forest-600" />
                    </div>
                    <h3 class="text-xs font-bold text-gray-900">Tugas Hari Ini</h3>
                  </div>
                  <span class="text-[11px] font-semibold text-forest-600 bg-forest-50 px-2 py-0.5 rounded-full">
                    {{ taskStats.required > 0 ? `${taskStats.done}/${taskStats.required}` : 'Selesai' }}
                  </span>
                </div>
                <div class="w-full h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    class="h-full bg-forest-500 rounded-full transition-all duration-500"
                    :style="{ width: `${taskStats.percent}%` }"
                  />
                </div>
                <p class="text-[11px] text-gray-400 mt-2 group-hover:text-forest-500 transition-colors">Lihat semua tugas</p>
              </NuxtLink>

              <!-- Related Crops -->
              <div v-if="crops.length > 1" class="md:flex-1 min-w-0 bg-white rounded-xl border border-gray-100 p-4 shadow-sm">
                <h3 class="text-xs font-bold text-gray-900 uppercase tracking-wider mb-3">Tanaman Lainnya</h3>
                <div class="space-y-2">
                  <NuxtLink
                    v-for="crop in crops.slice(1, 4)"
                    :key="crop.id"
                    :to="`/dashboard/kebun?crop=${crop.id}`"
                    class="flex items-center gap-3 p-2.5 rounded-xl hover:bg-gray-50 transition-colors group"
                  >
                    <div class="w-8 h-8 bg-forest-50 rounded-lg flex items-center justify-center">
                      <Sprout :size="14" class="text-forest-600" />
                    </div>
                    <div class="flex-1 min-w-0">
                      <p class="text-xs font-semibold text-gray-900 truncate group-hover:text-forest-600 transition-colors">
                        {{ crop.master_plants?.name || 'Tanaman' }}
                      </p>
                      <p class="text-[10px] text-gray-500">Hari ke-{{ getDayNumber(crop) }}</p>
                    </div>
                    <ArrowRight :size="12" class="text-gray-300 shrink-0" />
                  </NuxtLink>
                </div>
              </div>
            </div>

          </div>

          <!-- Right Column (2 cols) - Sidebar widgets -->
          <!-- data-tour="weather": target Tur Panduan (T27) — memayuki
               widget Cuaca + Insight dalam satu sorotan langkah -->
          <div data-tour="weather" class="lg:col-span-2 space-y-6">

            <!-- Weather -->
            <WeatherWidget :weather="weather" :loading="weatherLoading" />

            <!-- Insight -->
            <DailyKnowledgeInsight
              :knowledge="dailyKnowledge"
              :loading="knowledgeLoading"
              :crop-name="primaryCrop?.master_plants?.name"
              :phase="primaryPhase"
              :weather-condition="weatherCondition"
              @learn-more="(id) => navigateTo(`/dashboard/knowledge?search=${id}`)"
            />

          </div>
        </div>
      </template>
    </div>

    <!-- [T26] Sambutan Panduan Awal (sekali pasca-onboarding; state di Supabase) -->
    <InitialWelcomeModal v-if="authChecked && showWelcome" />

    <!-- FAB Chat AI (pengganti Camera FAB — analisis foto kini di Chat AI).
         Diposisikan kanan-bawah via CSS murni (bukan class AppTooltip yang
         hanya inline-flex) agar TIDAK muncul di tengah/tumpang-tindih kartu
         saat viewport sempit — always pojok kanan bawah. -->
    <div v-if="authChecked" class="fixed bottom-6 right-6 z-40">
      <AppTooltip
        label="Tanya asisten AI & analisis foto"
        side="left"
      >
        <NuxtLink
          to="/dashboard/chat"
          aria-label="Buka Chat AI"
          class="w-14 h-14 rounded-full bg-forest-600 text-white flex items-center justify-center shadow-lg shadow-forest-600/30 hover:bg-forest-700 hover:scale-105 active:scale-95 transition-all"
        >
          <MessageCircle :size="24" />
        </NuxtLink>
      </AppTooltip>
    </div>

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
            Tanaman: <strong>{{ primaryCrop?.master_plants?.name }}</strong>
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
  </div>
</template>
