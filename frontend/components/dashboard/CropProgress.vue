<script setup lang="ts">
import { Leaf, MapPin, Calendar, TrendingUp, ChevronRight, Sprout } from '@lucide/vue'
import type { UserCropWithPlant } from '~/composables/useDashboard'
import type { RoadmapData, RoadmapPhase } from '~/types/database.types'

const props = defineProps<{
  crop: UserCropWithPlant
  roadmap: RoadmapData | undefined
  dayNumber: number
}>()

const progress = computed(() => {
  if (!props.roadmap) return 0
  const total = props.roadmap.total_duration_days
  return Math.min(100, Math.round((props.dayNumber / total) * 100))
})

const currentPhase = computed(() => {
  if (!props.roadmap) return null
  for (const phase of props.roadmap.phases) {
    if (props.dayNumber >= phase.start_day && props.dayNumber <= phase.end_day) {
      return phase
    }
  }
  return props.roadmap.phases[0] || null
})

const totalPhases = computed(() => props.roadmap?.phases.length || 0)

const remainingDays = computed(() => {
  if (!props.roadmap) return 0
  return Math.max(0, props.roadmap.total_duration_days - props.dayNumber)
})

const mediaLabel = computed(() => {
  const map: Record<string, string> = {
    pot_polybag: 'Pot / Polybag',
    tanah_direct: 'Tanah Langsung',
    hidroponik: 'Hidroponik',
  }
  return map[props.crop.media_tanam] || props.crop.media_tanam
})
</script>

<template>
  <div class="bg-white rounded-2xl shadow-eco p-4 sm:p-5 border border-gray-100 hover:shadow-eco-md transition-shadow duration-300">
    <div class="flex items-start gap-3">
      <!-- Plant Icon / Image -->
      <div class="relative shrink-0">
        <div
          v-if="!crop.master_plants?.image_url"
          class="w-14 h-14 bg-gradient-to-br from-mint to-forest-100 rounded-2xl flex items-center justify-center shadow-sm"
        >
          <Leaf :size="28" class="text-forest-600" />
        </div>
        <img
          v-else
          :src="crop.master_plants.image_url"
          :alt="crop.master_plants?.name"
          class="w-14 h-14 rounded-2xl object-cover shadow-sm"
        />
        <!-- Phase indicator dot -->
        <div
          v-if="currentPhase"
          class="absolute -bottom-1 -right-1 w-5 h-5 rounded-full flex items-center justify-center text-[8px] font-bold text-white shadow-sm"
          :class="[
            currentPhase.phase <= 2 ? 'bg-amber-400' :
            currentPhase.phase <= 4 ? 'bg-forest-500' :
            'bg-emerald-500'
          ]"
        >
          {{ currentPhase.phase }}
        </div>
      </div>

      <!-- Info -->
      <div class="flex-1 min-w-0">
        <div class="flex items-start justify-between gap-2">
          <div>
            <h3 class="font-bold text-charcoal text-sm">
              {{ crop.master_plants?.name || 'Tanaman' }}
            </h3>
            <p v-if="crop.master_plants?.scientific_name" class="text-[11px] text-slate italic mt-0.5">
              {{ crop.master_plants.scientific_name }}
            </p>
          </div>
          <div class="text-right shrink-0">
            <span class="inline-flex items-center gap-1 text-xs font-bold text-forest-600 bg-mint px-2.5 py-1 rounded-full">
              <Calendar :size="10" />
              Hari {{ dayNumber }}
            </span>
          </div>
        </div>

        <!-- Progress Bar -->
        <div class="mt-3">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] text-slate font-medium">Progress</span>
            <span class="text-[11px] font-bold text-forest-600">{{ progress }}%</span>
          </div>
          <div class="w-full h-2.5 bg-gray-100 rounded-full overflow-hidden">
            <div
              class="h-full rounded-full transition-all duration-700 ease-out bg-gradient-to-r from-forest-600 via-forest-500 to-sage"
              :style="{ width: `${progress}%` }"
            />
          </div>
          <div v-if="remainingDays > 0" class="text-[10px] text-slate mt-1">
            {{ remainingDays }} hari lagi menuju panen
          </div>
        </div>

        <!-- Details Row -->
        <div class="flex flex-wrap items-center gap-2 mt-3">
          <span v-if="crop.media_tanam" class="inline-flex items-center gap-1 text-[10px] text-slate bg-gray-100 px-2 py-0.5 rounded-md font-medium">
            <Sprout :size="9" />
            {{ mediaLabel }}
          </span>
          <span v-if="crop.location_name" class="inline-flex items-center gap-1 text-[10px] text-slate bg-gray-100 px-2 py-0.5 rounded-md font-medium">
            <MapPin :size="9" />
            {{ crop.location_name }}
          </span>
          <span v-if="currentPhase" class="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-md"
            :class="[
              currentPhase.phase <= 2 ? 'bg-amber-50 text-amber-700' :
              currentPhase.phase <= 4 ? 'bg-forest-50 text-forest-700' :
              'bg-emerald-50 text-emerald-700'
            ]"
          >
            <TrendingUp :size="9" />
            {{ currentPhase.name }}
          </span>
        </div>

        <!-- Phase Timeline -->
        <div v-if="totalPhases > 0" class="mt-3">
          <div class="flex items-center gap-0.5">
            <div
              v-for="phase in roadmap?.phases"
              :key="phase.phase"
              class="flex-1 relative group"
            >
              <div
                class="h-2 rounded-full transition-all duration-300 cursor-pointer"
                :class="[
                  dayNumber > phase.end_day
                    ? 'bg-forest-400'
                    : dayNumber >= phase.start_day
                      ? 'bg-gradient-to-r from-forest-500 to-forest-400 ring-2 ring-forest-200'
                      : 'bg-gray-200',
                ]"
              />
              <!-- Tooltip -->
              <div class="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-2 py-1 bg-charcoal text-white text-[9px] rounded-md whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-10">
                {{ phase.name }} (Hari {{ phase.start_day }}-{{ phase.end_day }})
              </div>
            </div>
          </div>
          <!-- Phase labels -->
          <div class="flex items-center justify-between mt-1">
            <span class="text-[9px] text-slate">Persiapan</span>
            <span class="text-[9px] text-slate">Panen</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
