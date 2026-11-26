<script setup lang="ts">
import { Sprout, Clock, Wallet, Ruler, CheckCircle, Loader2, SearchX, CloudSun, Mountain, FilterX } from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'
import type { SeasonInfo, ElevationInfo } from '~/composables/useAddPlant'

const props = defineProps<{
  plants: MasterPlant[]
  plantsLoading: boolean
  selectedPlant: MasterPlant | null
  existingPlantIds: string[]
  seasonInfo: SeasonInfo | null
  elevationInfo: ElevationInfo | null
}>()

const emit = defineEmits<{
  (e: 'select', plant: MasterPlant): void
}>()

// Filter states
const searchQuery = ref('')
const difficultyFilter = ref('')
const categoryFilter = ref('')
const elevationFilter = ref('')
const showMatchedOnly = ref(false)

// Opsi dataran (nilai tag sama dengan migration 023)
const elevationOptions = [
  { value: 'dataran_rendah', label: 'Dataran Rendah' },
  { value: 'dataran_sedang', label: 'Dataran Sedang' },
  { value: 'dataran_tinggi', label: 'Dataran Tinggi' },
]

// Jumlah filter aktif (pencarian + 3 dropdown) untuk tampilan reset
const activeFilterCount = computed(() => {
  let n = 0
  if (searchQuery.value.trim()) n++
  if (categoryFilter.value) n++
  if (difficultyFilter.value) n++
  if (elevationFilter.value) n++
  return n
})

function resetFilters() {
  searchQuery.value = ''
  categoryFilter.value = ''
  difficultyFilter.value = ''
  elevationFilter.value = ''
  // showMatchedOnly sengaja tidak direset - itu preferensi lokasi, bukan filter teks
}

const categories = computed(() => {
  const set = new Set(props.plants.map(p => p.category).filter(Boolean))
  return Array.from(set)
})

const difficulties = computed(() => {
  const set = new Set(props.plants.map(p => p.difficulty).filter(Boolean))
  return Array.from(set)
})

function isSeasonMatch(plant: MasterPlant): boolean {
  const season = props.seasonInfo?.season
  if (!season || !plant.climate_tags) return false
  return season === 'hujan'
    ? plant.climate_tags.includes('cocok_hujan')
    : plant.climate_tags.includes('tahan_kering')
}

// Cocok dataran: tanaman tanpa elevation_tags dianggap adaptif
function isElevationMatch(plant: MasterPlant): boolean {
  const band = props.elevationInfo?.band
  if (!band || !plant.elevation_tags || plant.elevation_tags.length === 0) return true
  return plant.elevation_tags.includes(`dataran_${band}`)
}

function isMatched(plant: MasterPlant): boolean {
  return isSeasonMatch(plant) && isElevationMatch(plant)
}

const filteredPlants = computed(() => {
  let result = props.plants

  if (showMatchedOnly.value && props.seasonInfo?.season) {
    result = result.filter(isMatched)
  }

  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(
      p => p.name.toLowerCase().includes(q) ||
        (p.scientific_name && p.scientific_name.toLowerCase().includes(q))
    )
  }

  if (difficultyFilter.value) {
    result = result.filter(p => p.difficulty === difficultyFilter.value)
  }

  if (categoryFilter.value) {
    result = result.filter(p => p.category === categoryFilter.value)
  }

  // Filter dataran: tampilkan tanaman dengan tag band terpilih.
  // Tanaman tanpa elevation_tags dianggap adaptif - cocok di semua dataran.
  if (elevationFilter.value) {
    result = result.filter(p =>
      !p.elevation_tags || p.elevation_tags.length === 0 || p.elevation_tags.includes(elevationFilter.value)
    )
  }

  // Urutan: skor kecocokan tertinggi dulu (musim + dataran = 2,
  // salah satu = 1, tidak ada = 0)
  if (props.seasonInfo?.season || props.elevationInfo) {
    const sorted = [...result].sort((a, b) => {
      const scoreA = (isSeasonMatch(a) ? 1 : 0) + (isElevationMatch(a) ? 1 : 0)
      const scoreB = (isSeasonMatch(b) ? 1 : 0) + (isElevationMatch(b) ? 1 : 0)
      return scoreB - scoreA
    })
    result = sorted
  }

  return result
})

const matchedCount = computed(() => props.plants.filter(isMatched).length)

function formatBudget(val: number): string {
  return new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(val)
}

function difficultyColor(d: string): string {
  switch (d?.toLowerCase()) {
    case 'mudah': return 'success'
    case 'sedang': return 'warning'
    case 'sulit': return 'danger'
    default: return 'default'
  }
}
</script>

<template>
  <div class="space-y-5">
    <!-- Season banner -->
    <div
      v-if="seasonInfo?.season"
      class="flex items-start gap-3 p-4 rounded-xl border"
      :class="seasonInfo.season === 'hujan' ? 'bg-sky-50 border-sky-200' : 'bg-amber-50 border-amber-200'"
    >
      <div
        class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0"
        :class="seasonInfo.season === 'hujan' ? 'bg-sky-100 text-sky-600' : 'bg-amber-100 text-amber-600'"
      >
        <CloudSun :size="18" />
      </div>
      <div class="min-w-0">
        <p class="text-sm font-bold" :class="seasonInfo.season === 'hujan' ? 'text-sky-800' : 'text-amber-800'">
          {{ seasonInfo.label }} di lokasi Anda
        </p>
        <p class="text-xs mt-0.5" :class="seasonInfo.season === 'hujan' ? 'text-sky-600' : 'text-amber-600'">
          {{ seasonInfo.summary }}. Tanaman yang cocok ditandai dan diurutkan paling atas.
        </p>
        <p v-if="elevationInfo" class="text-xs mt-1.5 flex items-center gap-1 font-semibold text-teal-700">
          <Mountain :size="12" class="shrink-0" />
          {{ elevationInfo.label }} · ±{{ elevationInfo.meters }} mdpl
        </p>
      </div>
    </div>

    <!-- Filters -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <div class="relative col-span-2 sm:col-span-1">
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari tanaman..."
          class="w-full rounded-xl border-2 border-gray-200 bg-white pl-4 pr-10 py-2.5 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
        />
        <SearchX :size="16" class="absolute right-3 top-1/2 -translate-y-1/2 text-slate" />
      </div>
      <select
        v-model="categoryFilter"
        class="rounded-xl border-2 border-gray-200 bg-white px-4 py-2.5 text-sm text-charcoal transition-all duration-200 focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
      >
        <option value="">Semua Kategori</option>
        <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
      </select>
      <select
        v-model="difficultyFilter"
        class="rounded-xl border-2 border-gray-200 bg-white px-4 py-2.5 text-sm text-charcoal transition-all duration-200 focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
      >
        <option value="">Semua Tingkat</option>
        <option v-for="d in difficulties" :key="d" :value="d">{{ d }}</option>
      </select>
      <select
        v-model="elevationFilter"
        class="rounded-xl border-2 border-gray-200 bg-white px-4 py-2.5 text-sm text-charcoal transition-all duration-200 focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
      >
        <option value="">Semua Dataran</option>
        <option v-for="opt in elevationOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
      </select>
    </div>

    <!-- Reset filters (muncul saat ada filter aktif) -->
    <div v-if="activeFilterCount > 0" class="flex items-center justify-between -mt-2">
      <p class="text-xs text-slate">
        {{ filteredPlants.length }} tanaman · {{ activeFilterCount }} filter aktif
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

    <!-- Match-only toggle -->
    <button
      v-if="seasonInfo?.season && matchedCount > 0"
      type="button"
      class="flex items-center gap-2 text-sm font-medium transition-colors"
      :class="showMatchedOnly ? 'text-forest-600' : 'text-gray-500 hover:text-gray-700'"
      @click="showMatchedOnly = !showMatchedOnly"
    >
      <span
        class="w-4 h-4 rounded border-2 flex items-center justify-center transition-colors"
        :class="showMatchedOnly ? 'bg-forest-600 border-forest-600' : 'border-gray-300'"
      >
        <CheckCircle v-if="showMatchedOnly" :size="11" class="text-white" />
      </span>
      Hanya yang cocok ({{ matchedCount }})
    </button>

    <!-- Loading -->
    <div v-if="plantsLoading" class="flex flex-col items-center justify-center py-12">
      <Loader2 :size="32" class="text-forest-600 animate-spin mb-3" />
      <p class="text-sm text-slate">Memuat tanaman...</p>
    </div>

    <!-- Empty State -->
    <div v-else-if="filteredPlants.length === 0" class="flex flex-col items-center justify-center py-12 text-center">
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mb-3">
        <SearchX :size="24" class="text-slate" />
      </div>
      <p class="text-sm font-medium text-charcoal mb-1">Tidak ada tanaman ditemukan</p>
      <p class="text-xs text-slate max-w-xs">
        Coba ubah filter atau pencarian Anda.
      </p>
    </div>

    <!-- Plant Cards -->
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <button
        v-for="plant in filteredPlants"
        :key="plant.id"
        type="button"
        :disabled="existingPlantIds.includes(plant.id)"
        :class="[
          'flex flex-col p-4 rounded-xl border-2 transition-all duration-200 text-left',
          selectedPlant?.id === plant.id
            ? 'border-forest-500 bg-forest-50 ring-2 ring-forest-100 shadow-eco-md'
            : 'border-gray-200 hover:border-gray-300 bg-white hover:shadow-eco',
          existingPlantIds.includes(plant.id) ? 'opacity-50 cursor-not-allowed hover:border-gray-200 hover:shadow-none' : '',
        ]"
        @click="!existingPlantIds.includes(plant.id) && emit('select', plant)"
      >
        <div class="flex items-start justify-between gap-2 mb-2">
          <div class="min-w-0">
            <h3 class="text-sm font-bold text-charcoal truncate">{{ plant.name }}</h3>
            <p v-if="plant.scientific_name" class="text-xs text-slate italic truncate">
              {{ plant.scientific_name }}
            </p>
          </div>
          <CheckCircle v-if="selectedPlant?.id === plant.id" :size="18" class="text-forest-600 shrink-0" />
        </div>

        <!-- Badges -->
        <div class="flex flex-wrap gap-1.5 mb-2">
          <span
            v-if="seasonInfo?.season && isSeasonMatch(plant)"
            class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
            :class="seasonInfo.season === 'hujan' ? 'bg-sky-100 text-sky-700' : 'bg-amber-100 text-amber-700'"
          >
            <CloudSun :size="10" class="mr-1" />
            {{ seasonInfo.season === 'hujan' ? 'Cocok musim hujan' : 'Tahan musim kemarau' }}
          </span>
          <span
            v-if="elevationInfo && isElevationMatch(plant) && (plant.elevation_tags?.length ?? 0) > 0"
            class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-teal-100 text-teal-700"
          >
            <Mountain :size="10" class="mr-1" />
            Cocok {{ elevationInfo.label.toLowerCase() }}
          </span>
          <span
            v-if="existingPlantIds.includes(plant.id)"
            class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-forest-100 text-forest-700"
          >
            <CheckCircle :size="10" />
            Sudah aktif di kebun
          </span>
          <span
            v-for="media in plant.media_tanam"
            :key="media"
            class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-700"
          >
            {{ media }}
          </span>
          <span
            v-if="plant.difficulty"
            :class="[
              'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium',
              difficultyColor(plant.difficulty) === 'success' ? 'bg-mint text-forest-600' :
              difficultyColor(plant.difficulty) === 'warning' ? 'bg-amber-50 text-amber-700' :
              difficultyColor(plant.difficulty) === 'danger' ? 'bg-red-50 text-red-700' :
              'bg-gray-100 text-gray-700',
            ]"
          >
            {{ plant.difficulty }}
          </span>
        </div>

        <p v-if="plant.description" class="text-xs text-slate line-clamp-2 mb-2">
          {{ plant.description }}
        </p>

        <div class="flex items-center gap-3 mt-auto pt-2 border-t border-gray-100">
          <div class="flex items-center gap-1 text-xs text-slate">
            <Wallet :size="12" />
            <span>{{ formatBudget(plant.estimated_budget_min) }}</span>
          </div>
          <div class="flex items-center gap-1 text-xs text-slate">
            <Ruler :size="12" />
            <span>{{ plant.luas_lahan_min }}-{{ plant.luas_lahan_max }} m2</span>
          </div>
          <div v-if="plant.growth_duration_days" class="flex items-center gap-1 text-xs text-slate">
            <Clock :size="12" />
            <span>{{ plant.growth_duration_days }} hari</span>
          </div>
        </div>
      </button>
    </div>
  </div>
</template>