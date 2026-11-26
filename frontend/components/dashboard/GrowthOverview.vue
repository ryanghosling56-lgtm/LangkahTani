<script setup lang="ts">
/**
 * GrowthOverview - Main dashboard component showing plant progress,
 * current stage, next milestone, and related knowledge.
 */
import { computed } from 'vue'
import {
  Target,
  Calendar,
  BookOpen,
  ChevronRight,
  TrendingUp,
  RefreshCw,
  Loader2,
  ChevronDown,
} from '@lucide/vue'
import type { UserCropWithPlant } from '~/composables/useDashboard'
import type { RoadmapData, KnowledgeArticle } from '~/types/database.types'

interface Props {
  crop: UserCropWithPlant
  roadmap: RoadmapData | null
  dayNumber: number
  knowledge?: KnowledgeArticle[]
  regenerating?: boolean
  // Tanaman lain yang bisa dilihat (menampilkan selector jika > 1)
  plants?: UserCropWithPlant[]
  selectedCropId?: string
}

const props = withDefaults(defineProps<Props>(), {
  knowledge: () => [],
  regenerating: false,
  plants: () => [],
  selectedCropId: '',
})

const emit = defineEmits<{
  (e: 'regenerate'): void
  (e: 'select-plant', id: string): void
}>()

// Compute progress percentage
const progress = computed(() => {
  if (!props.roadmap) return 0
  const total = props.roadmap.total_duration_days || 90
  return Math.min(100, Math.round((props.dayNumber / total) * 100))
})

// Current phase
const currentPhase = computed(() => {
  if (!props.roadmap) return null
  for (const phase of props.roadmap.phases) {
    if (props.dayNumber >= phase.start_day && props.dayNumber <= phase.end_day) {
      return phase
    }
  }
  return props.roadmap.phases[props.roadmap.phases.length - 1] || null
})

// Next phase (milestone)
const nextPhase = computed(() => {
  if (!props.roadmap || !currentPhase.value) return null
  const currentIdx = props.roadmap.phases.findIndex(p => p.phase === currentPhase.value!.phase)
  if (currentIdx < props.roadmap.phases.length - 1) {
    return props.roadmap.phases[currentIdx + 1]
  }
  return null
})

// Days until next milestone
const daysUntilMilestone = computed(() => {
  if (!nextPhase.value) return null
  return Math.max(0, nextPhase.value.start_day - props.dayNumber)
})

// Progress menuju milestone berikutnya:
// seberapa jauh hari sekarang (dayNumber) dibanding hari mulai fase berikutnya,
// dihitung DARI awal fase saat ini (bukan dari hari ke-1 roadmap).
const milestoneProgress = computed(() => {
  if (!nextPhase.value || !currentPhase.value) return 0
  const phaseStart = currentPhase.value.start_day
  const phaseTarget = nextPhase.value.start_day
  if (phaseTarget <= phaseStart) return 100
  const pct = Math.round(((props.dayNumber - phaseStart) / (phaseTarget - phaseStart)) * 100)
  return Math.min(100, Math.max(0, pct))
})

// Related knowledge for current phase
const phaseKnowledge = computed(() => {
  if (props.knowledge.length > 0) return props.knowledge[0]
  return null
})
</script>

<template>
  <div class="bg-white rounded-2xl border border-gray-100 overflow-hidden shadow-sm">
    <!-- Header -->
    <div class="px-5 py-4 border-b border-gray-50">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <div class="w-8 h-8 bg-forest-50 rounded-lg flex items-center justify-center shrink-0">
            <TrendingUp :size="16" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <h2 class="text-sm font-bold text-gray-900">Growth Overview</h2>

            <!-- Plant selector (2+ tanaman aktif) -->
            <div v-if="plants.length > 1" class="relative mt-1 inline-flex">
              <select
                :value="selectedCropId || crop.id"
                aria-label="Pilih tanaman untuk Growth Overview"
                class="appearance-none pl-2 pr-6 py-0.5 rounded-lg border text-[11px] font-semibold cursor-pointer transition-colors focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400 bg-forest-50 border-forest-200 text-forest-700 max-w-[180px] truncate"
                @change="emit('select-plant', ($event.target as HTMLSelectElement).value)"
              >
                <option v-for="p in plants" :key="p.id" :value="p.id">
                  {{ p.master_plants?.name || 'Tanaman' }}
                </option>
              </select>
              <ChevronDown :size="11" class="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 text-forest-500" />
            </div>
          </div>
        </div>

        <!-- Regenerate roadmap -->
        <button
          type="button"
          :disabled="regenerating"
          class="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-forest-700 bg-forest-50 border border-forest-200 hover:bg-forest-100 transition-colors disabled:opacity-50"
          title="Perbarui roadmap dengan data tugas terbaru"
          @click="emit('regenerate')"
        >
          <Loader2 v-if="regenerating" :size="12" class="animate-spin" />
          <RefreshCw v-else :size="12" />
          {{ regenerating ? 'Memperbarui...' : 'Perbarui Roadmap' }}
        </button>
      </div>
    </div>

    <!-- Content -->
    <div class="p-5">
      <!-- Plant name -->
      <p class="text-base font-bold text-gray-900 mb-4">
        {{ crop.master_plants?.name || 'Tanaman' }}
      </p>

      <div class="flex gap-6">
        <!-- Left: Plant Visual -->
        <div class="shrink-0">
          <PlantGrowthVisual :progress="progress" :size="100" />
        </div>

        <!-- Right: Info -->
        <div class="flex-1 min-w-0">
          <!-- Progress -->
          <div class="mb-4">
            <div class="flex items-baseline gap-2 mb-1.5">
              <span class="text-2xl font-bold text-forest-600">{{ progress }}%</span>
              <span class="text-xs text-gray-500">Pertumbuhan</span>
            </div>
            <!-- Progress bar -->
            <div class="w-full h-2 bg-gray-100 rounded-full overflow-hidden">
              <div
                class="h-full bg-gradient-to-r from-forest-500 to-emerald-400 rounded-full transition-all duration-700 ease-out"
                :style="{ width: `${progress}%` }"
              />
            </div>
          </div>

          <!-- Current Stage -->
          <div class="flex items-center gap-2 mb-3">
            <span class="text-xs text-gray-500">Tahap:</span>
            <span class="text-xs font-semibold text-forest-700 bg-forest-50 px-2 py-0.5 rounded-full">
              {{ currentPhase?.name || '-' }}
            </span>
          </div>

          <!-- Day counter -->
          <div class="flex items-center gap-1.5 text-xs text-gray-500">
            <Calendar :size="12" />
            <span>Hari ke-{{ dayNumber }} dari {{ roadmap?.total_duration_days || '-' }}</span>
          </div>
        </div>
      </div>

      <!-- Next Milestone -->
      <div v-if="nextPhase" class="mt-5 p-4 bg-gray-50 rounded-xl">
        <div class="flex items-center gap-2 mb-2">
          <Target :size="14" class="text-amber-500" />
          <span class="text-xs font-bold text-gray-700">Milestone Berikutnya</span>
        </div>
        <p class="text-sm font-semibold text-gray-900 mb-2">{{ nextPhase.name }}</p>

        <!-- Milestone progress -->
        <div class="flex items-center gap-3">
          <div class="flex-1 h-1.5 bg-gray-200 rounded-full overflow-hidden">
            <div
              class="h-full bg-amber-400 rounded-full transition-all duration-500"
              :style="{ width: `${milestoneProgress}%` }"
            />
          </div>
          <span class="text-[11px] text-gray-500 whitespace-nowrap">
            {{ daysUntilMilestone }} hari lagi
          </span>
        </div>
      </div>

      <!-- Knowledge Link -->
      <div v-if="phaseKnowledge" class="mt-4">
        <NuxtLink            :to="`/dashboard/knowledge/${phaseKnowledge.id}`"
          class="flex items-center gap-3 p-3 bg-forest-50 rounded-xl hover:bg-forest-100 transition-colors group"
        >
          <div class="w-8 h-8 bg-forest-100 rounded-lg flex items-center justify-center shrink-0 group-hover:bg-forest-200 transition-colors">
            <BookOpen :size="14" class="text-forest-600" />
          </div>
          <div class="flex-1 min-w-0">
            <!-- line-clamp-2, BUKAN truncate: truncate = nowrap -> judul panjang
                 membuat min-content > viewport mobile -> layout melebar & zoom-out.
                 line-clamp tetap memotong 2 baris + ellipsis. -->
            <p class="text-xs font-medium text-forest-700 line-clamp-2">{{ phaseKnowledge.title }}</p>
            <p class="text-[10px] text-forest-500">Panduan tahap ini</p>
          </div>
          <ChevronRight :size="14" class="text-forest-400 shrink-0" />
        </NuxtLink>
      </div>
    </div>
  </div>
</template>
