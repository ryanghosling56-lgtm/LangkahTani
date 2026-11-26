<script setup lang="ts">
/**
 * Tugas - Daily task list with a plant selector (dropdown).
 * With 1 plant: its tasks are shown directly.
 * With 2+ plants: a dropdown next to the title picks which plant's
 * tasks (and progress) to display - each plant has its own tasks.
 */
import {
  Loader2,
  CheckCircle2,
  Plus,
  ChevronDown,
  Sprout,
} from '@lucide/vue'
import type { DailyTaskWithMeta } from '~/composables/useDashboard'
import { summarizeDailyTasks } from '~/utils/taskProgress'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Tugas - LangkahTani' })

const client = useSupabaseClient<any>()
const route = useRoute()
const { checkOnboardingStatus } = useOnboardingStatus()
const { crops, todayTasks, loading, loadDashboard, toggleTask, roadmaps, getDayNumber, isRoadmapGenerating } = useDashboard()

const authChecked = ref(false)
const currentUserId = ref<string | null>(null)
const taskSaving = ref<Record<string, boolean>>({})
const selectedCropId = ref<string>('all')

// Keep the selection valid whenever the list of active plants changes
// (e.g. a plant was added/paused on another page).
watch(
  () => crops.value.map(c => c.id).join(','),
  () => {
    const ids = crops.value.map(c => c.id)
    if (ids.length <= 1) {
      selectedCropId.value = 'all'
      return
    }
    if (!ids.includes(selectedCropId.value)) {
      selectedCropId.value = ids[0]
    }
  },
  { immediate: true }
)

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }
  currentUserId.value = session.user.id

  const isOnboarded = await checkOnboardingStatus()
  if (!isOnboarded) { await navigateTo('/onboarding'); return }

  authChecked.value = true
  if (todayTasks.value.length === 0) {
    await loadDashboard(session.user.id)
  }

  // Default to the first plant that still has unfinished tasks today
  // (only relevant when there are multiple plants).
  if (crops.value.length > 1 && !crops.value.some(c => c.id === selectedCropId.value)) {
    const firstPending = crops.value.find(c =>
      todayTasks.value.some(t => t.crop_id === c.id && !t.is_completed)
    )
    selectedCropId.value = (firstPending || crops.value[0]).id
  }

  // Dukungan ?crop=<id> dari shortcut "Lihat Tugas" di halaman Kebun Saya:
  // langsung pilih tanaman tersebut di dropdown (jika ada di daftar aktif).
  const requestedCrop = route.query.crop
  if (typeof requestedCrop === 'string' && crops.value.some(c => c.id === requestedCrop)) {
    selectedCropId.value = requestedCrop
  }

  // Tanaman tanpa roadmap (mis. baru ditambah & user langsung ke sini atau
  // reload browser): picu pembuatan di background. loadDashboard dedupe
  // otomatis dengan refresh background yang mungkin sedang berjalan.
  if (crops.value.some(c => !roadmaps.value[c.id])) {
    loadDashboard(session.user.id, { silent: true })
  }
})

const selectedPlant = computed(() => {
  if (selectedCropId.value === 'all') return null
  return crops.value.find(c => c.id === selectedCropId.value) || null
})

const selectedPlantName = computed(() => {
  return selectedPlant.value?.master_plants?.name || 'Tanaman'
})

// Posisi hari ini di roadmap tanaman terpilih (untuk "Hari ke-X dari Y hari")
const selectedDayInfo = computed(() => {
  const crop = selectedPlant.value
  if (!crop) return null
  const roadmap = roadmaps.value[crop.id]
  const total = roadmap?.total_duration_days || crop.master_plants?.growth_duration_days || null
  return { day: getDayNumber(crop), total }
})

// Label hari untuk tiap opsi dropdown (mis. "Tomat · Hari 12/60")
function cropDayLabel(cropId: string): string {
  const crop = crops.value.find(c => c.id === cropId)
  if (!crop) return ''
  const roadmap = roadmaps.value[crop.id]
  const total = roadmap?.total_duration_days || crop.master_plants?.growth_duration_days
  return total ? `Hari ${getDayNumber(crop)}/${total}` : `Hari ${getDayNumber(crop)}`
}

const filteredTasks = computed(() => {
  if (selectedCropId.value === 'all') return todayTasks.value
  return todayTasks.value.filter(t => t.crop_id === selectedCropId.value)
})

// Progres tugas: tugas yang dilewati karena cuaca TIDAK menghitung sebagai
// kewajiban (checkbox-nya memang nonaktif), jadi setelah tugas wajib yang
// tersisa dicentang -> langsung 100% dan celebration muncul.
const taskStats = computed(() => summarizeDailyTasks(filteredTasks.value))

// Roadmap/tugas tanaman masih dibuat AI di background? Tampilkan
// "menyiapkan tugas" alih-alih "tidak ada tugas" yang menyesatkan.
const isWaitingForTasks = computed(() => {
  if (filteredTasks.value.length !== 0) return false
  if (selectedCropId.value !== 'all') {
    return isRoadmapGenerating(selectedCropId.value)
  }
  return crops.value.some(c => isRoadmapGenerating(c.id))
})

const waitingLabel = computed(() => {
  return selectedCropId.value !== 'all' ? selectedPlantName.value : 'tanaman Anda'
})

const allCompleted = computed(() => taskStats.value.allDone)

function getStepNumber(taskIndex: number): number {
  let step = 0
  for (let i = 0; i <= taskIndex; i++) {
    if (filteredTasks.value[i] && !filteredTasks.value[i].is_completed && !filteredTasks.value[i].skipped_by_weather) step++
  }
  return step
}

async function handleToggleTask(taskId: string, currentValue: boolean) {
  taskSaving.value[taskId] = true
  await toggleTask(taskId, currentValue)
  taskSaving.value[taskId] = false
}

// Confetti
const CONFETTI_COLORS = ['#22C55E', '#3B82F6', '#F59E0B', '#EC4899', '#8B5CF6', '#06B6D4']
function getConfettiStyle(index: number) {
  const color = CONFETTI_COLORS[index % CONFETTI_COLORS.length]
  const left = 5 + (index * 4.5) % 90
  const top = 10 + (index * 7) % 60
  const delay = (index * 50) % 800
  const duration = 2000 + (index * 100) % 1500
  const size = 4 + (index % 4)
  return {
    left: `${left}%`, top: `${top}%`,
    width: `${size}px`, height: `${size}px`,
    backgroundColor: color,
    borderRadius: index % 2 === 0 ? '50%' : '2px',
    animationDelay: `${delay}ms`,
    animationDuration: `${duration}ms`,
  }
}
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-3xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="!authChecked || loading" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat tugas...</p>
        </div>
      </div>

      <!-- Content -->
      <template v-else>
        <!-- Header -->
        <div class="mb-6">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
            <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Tugas Hari Ini</h1>

            <!-- Plant dropdown (only when there are 2+ active plants) -->
            <div v-if="crops.length > 1" class="relative inline-flex">
              <select
                v-model="selectedCropId"
                aria-label="Pilih tanaman"
                class="appearance-none pl-3 pr-9 py-2 rounded-full border text-sm font-semibold cursor-pointer transition-colors focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400 bg-forest-50 border-forest-200 text-forest-700"
              >
                <option v-for="crop in crops" :key="crop.id" :value="crop.id">
                  {{ crop.master_plants?.name || 'Tanaman' }}
                </option>
              </select>
              <ChevronDown :size="15" class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-forest-500" />
            </div>

            <!-- Single plant indicator -->
            <span
              v-else-if="crops.length === 1"
              class="inline-flex items-center gap-1.5 pl-2 pr-3 py-1.5 rounded-full border text-sm font-semibold bg-forest-50 border-forest-200 text-forest-700"
            >
              <Sprout :size="13" class="text-forest-600 shrink-0" />
              {{ crops[0].master_plants?.name || 'Tanaman' }}
            </span>
          </div>
          <p class="text-sm text-gray-500 mt-2">
            <template v-if="crops.length === 0">
              Belum ada tanaman aktif
            </template>
            <template v-else-if="crops.length > 1">
              {{ crops.length }} tanaman aktif
              <span class="text-gray-400">•</span>
              {{ selectedPlantName }}
              <template v-if="selectedDayInfo">
                <span class="text-gray-400">•</span>
                Hari ke-{{ selectedDayInfo.day }}
                <span v-if="selectedDayInfo.total" class="text-gray-400">dari {{ selectedDayInfo.total }} hari</span>
              </template>
            </template>
            <template v-else>
              <!-- Semua tugas wajib habis: hari ini memang tidak ada yang
                   harus dikerjakan (mis. penyiraman dilewati karena hujan) -->
              <template v-if="taskStats.total > 0 && taskStats.required === 0">
                Semua tugas dilewati (hujan)
              </template>
              <template v-else>
                {{ taskStats.done }} dari {{ taskStats.required }} selesai
              </template>
              <template v-if="taskStats.skipped > 0 && taskStats.required > 0">
                <span class="text-gray-400">•</span>
                {{ taskStats.skipped }} dilewati (hujan)
              </template>
              <template v-if="selectedDayInfo">
                <span class="text-gray-400">•</span>
                Hari ke-{{ selectedDayInfo.day }}
                <span v-if="selectedDayInfo.total" class="text-gray-400">dari {{ selectedDayInfo.total }} hari roadmap</span>
              </template>
            </template>
          </p>
        </div>

        <!-- Progress bar (of the selected plant) -->
        <div class="mb-6">
          <div class="flex items-center justify-between mb-2">
            <span class="text-xs font-medium text-gray-500">
              Progress
              <template v-if="crops.length > 1"> • {{ selectedPlantName }}</template>
              <template v-if="taskStats.skipped > 0">
                <span class="text-gray-400"> • </span>{{ taskStats.skipped }} tugas dilewati (hujan)
              </template>
              <template v-if="selectedDayInfo">
                <span class="text-gray-400"> • Hari {{ selectedDayInfo.day }}{{ selectedDayInfo.total ? `/${selectedDayInfo.total}` : '' }}</span>
              </template>
            </span>
            <span class="text-xs font-bold text-forest-600">
              {{ taskStats.percent }}%
            </span>
          </div>
          <div class="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              class="h-full rounded-full transition-all duration-700 ease-out"
              :class="allCompleted ? 'bg-emerald-500' : 'bg-forest-500'"
              :style="{ width: `${taskStats.percent}%` }"
            />
          </div>
        </div>

        <!-- All completed celebration -->
        <Transition
          enter-active-class="transition-all duration-500 ease-out"
          leave-active-class="transition-all duration-300 ease-in"
          enter-from-class="opacity-0 scale-95"
          enter-to-class="opacity-100 scale-100"
        >
          <div
            v-if="allCompleted"
            class="relative bg-emerald-50 border border-emerald-200 rounded-xl p-5 flex items-center gap-3 mb-4 overflow-hidden"
          >
            <div class="absolute inset-0 pointer-events-none">
              <div v-for="i in 20" :key="i" class="absolute celebration-confetti" :style="getConfettiStyle(i)" />
            </div>
            <div class="relative z-10 flex items-center gap-3 w-full">
              <div class="w-12 h-12 bg-emerald-500 rounded-xl flex items-center justify-center shrink-0">
                <CheckCircle2 :size="24" class="text-white" />
              </div>
              <div class="flex-1">
                <p class="text-sm font-bold text-emerald-800">
                  {{ crops.length > 1 ? `${selectedPlantName}: semua tugas selesai!` : 'Semua tugas selesai!' }}
                </p>
                <p class="text-xs text-emerald-600 mt-0.5">
                  {{ crops.length > 1 ? 'Kerja bagus! Pilih tanaman lain untuk melanjutkan progress-nya.' : 'Kerja bagus hari ini. Kembali lah besok untuk melanjutkan progress.' }}
                </p>
              </div>
            </div>
          </div>
        </Transition>

        <!-- Empty State -->
        <div v-if="filteredTasks.length === 0" class="flex flex-col items-center py-16">
          <!-- Roadmap/tugas masih dibuat di background: skeleton kartu tugas -->
          <template v-if="isWaitingForTasks">
            <div class="w-full space-y-3 text-left">
              <div
                v-for="i in 3"
                :key="i"
                class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 flex items-start gap-3"
              >
                <!-- Ilustrasi + konektor -->
                <div class="flex flex-col items-center gap-1.5 shrink-0">
                  <div class="w-12 h-12 rounded-2xl bg-gray-100 animate-pulse" />
                  <div v-if="i < 3" class="w-0.5 h-3 bg-gray-100 rounded-full" />
                </div>
                <!-- Konten -->
                <div class="flex-1 min-w-0 space-y-2.5">
                  <div class="h-5 w-20 rounded-full bg-gray-100 animate-pulse" :style="{ animationDelay: `${i * 150}ms` }" />
                  <div class="h-4 rounded bg-gray-100 animate-pulse" :style="{ width: `${88 - i * 12}%`, animationDelay: `${i * 150}ms` }" />
                  <div class="flex gap-2">
                    <div class="h-4 w-16 rounded-md bg-gray-100 animate-pulse" :style="{ animationDelay: `${i * 150 + 75}ms` }" />
                    <div class="h-4 w-24 rounded-md bg-gray-100 animate-pulse" :style="{ animationDelay: `${i * 150 + 75}ms` }" />
                  </div>
                </div>
                <!-- Checkbox -->
                <div class="w-7 h-7 rounded-xl bg-gray-100 shrink-0 animate-pulse" :style="{ animationDelay: `${i * 150}ms` }" />
              </div>
            </div>
            <p class="text-sm font-medium text-gray-600 mt-6">Menyiapkan tugas {{ waitingLabel }}...</p>
            <p class="text-xs text-gray-400 mt-1 text-center max-w-xs">
              Roadmap & tugas sedang di generate. Daftar ini akan terisi otomatis, mohon tunggu sebentar.
            </p>
          </template>
          <template v-else>
            <div class="w-16 h-16 bg-forest-50 rounded-2xl flex items-center justify-center mb-4">
              <CheckCircle2 :size="32" class="text-forest-500" />
            </div>
            <h3 class="text-base font-bold text-gray-900 mb-1">Tidak ada tugas</h3>
            <p class="text-sm text-gray-500">
              {{ crops.length > 1 && selectedCropId !== 'all' ? `Belum ada tugas untuk ${selectedPlantName} hari ini.` : 'Semua tugas sudah selesai atau belum ada tugas hari ini.' }}
            </p>
          </template>
        </div>

        <!-- Task list -->
        <template v-else>
          <div class="space-y-2">
            <DailyTaskCard
              v-for="(task, index) in filteredTasks"
              :key="task.id"
              :task="task"
              :saving="taskSaving[task.id] || false"
              :step-number="getStepNumber(index)"
              @toggle="handleToggleTask"
            />
          </div>
        </template>
      </template>
    </div>
  </div>
</template>

<style scoped>
.celebration-confetti {
  opacity: 0;
  animation: confetti-fall linear forwards;
}
@keyframes confetti-fall {
  0% { opacity: 1; transform: translateY(-15px) rotate(0deg) scale(1); }
  50% { opacity: 1; }
  100% { opacity: 0; transform: translateY(30px) rotate(720deg) scale(0.3); }
}
</style>
