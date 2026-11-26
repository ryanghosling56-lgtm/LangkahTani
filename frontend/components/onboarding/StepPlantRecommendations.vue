
<script setup lang="ts">
import { Sprout, Clock, Wallet, Ruler, CheckCircle, Loader2, SearchX } from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'

const props = defineProps<{
  plants: MasterPlant[]
  plantsLoading: boolean
  selectedPlant: MasterPlant | null
  mediaTanam: string
  budget: number
  luasLahan: number
}>()

const emit = defineEmits<{
  (e: 'select', plant: MasterPlant): void
  (e: 'refresh'): void
}>()

// Filter states
const searchQuery = ref('')
const difficultyFilter = ref('')

const filteredPlants = computed(() => {
  let result = props.plants

  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        (p.scientific_name && p.scientific_name.toLowerCase().includes(q))
    )
  }

  if (difficultyFilter.value) {
    result = result.filter((p) => p.difficulty === difficultyFilter.value)
  }

  return result
})

const difficulties = computed(() => {
  const set = new Set(props.plants.map((p) => p.difficulty).filter(Boolean))
  return Array.from(set)
})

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
    <div class="text-center">
      <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
        <Sprout :size="28" class="text-forest-600" />
      </div>
      <h2 class="text-xl font-display font-bold text-charcoal mb-2">Pilih Tanaman Anda</h2>
      <p class="text-sm text-slate max-w-sm mx-auto">
        Berikut rekomendasi tanaman yang sesuai dengan profil kebun Anda.
      </p>
    </div>

    <!-- Filters -->
    <div class="flex flex-col sm:flex-row gap-3">
      <div class="relative flex-1">
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari tanaman..."
          class="w-full rounded-xl border-2 border-gray-200 bg-white pl-4 pr-10 py-2.5 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
        />
        <SearchX :size="16" class="absolute right-3 top-1/2 -translate-y-1/2 text-slate" />
      </div>
      <select
        v-model="difficultyFilter"
        class="rounded-xl border-2 border-gray-200 bg-white px-4 py-2.5 text-sm text-charcoal transition-all duration-200 focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
      >
        <option value="">Semua Tingkat</option>
        <option v-for="d in difficulties" :key="d" :value="d">{{ d }}</option>
      </select>
    </div>

    <!-- Loading -->
    <div v-if="plantsLoading" class="flex flex-col items-center justify-center py-12">
      <Loader2 :size="32" class="text-forest-600 animate-spin mb-3" />
      <p class="text-sm text-slate">Memuat rekomendasi tanaman...</p>
    </div>

    <!-- Empty State -->
    <div
      v-else-if="filteredPlants.length === 0"
      class="flex flex-col items-center justify-center py-12 text-center"
    >
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mb-3">
        <SearchX :size="24" class="text-slate" />
      </div>
      <p class="text-sm font-medium text-charcoal mb-1">Tidak ada tanaman ditemukan</p>
      <p class="text-xs text-slate max-w-xs">
        Coba ubah filter atau criteria pencarian Anda.
      </p>
    </div>

    <!-- Plant Cards -->
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <button
        v-for="plant in filteredPlants"
        :key="plant.id"
        type="button"
        :class="[
          'flex flex-col p-4 rounded-xl border-2 transition-all duration-200 text-left',
          selectedPlant?.id === plant.id
            ? 'border-forest-500 bg-forest-50 ring-2 ring-forest-100 shadow-eco-md'
            : 'border-gray-200 hover:border-gray-300 bg-white hover:shadow-eco',
        ]"
        @click="emit('select', plant)"
      >
        <div class="flex items-start justify-between gap-2 mb-2">
          <div class="min-w-0">
            <h3 class="text-sm font-bold text-charcoal truncate">{{ plant.name }}</h3>
            <p v-if="plant.scientific_name" class="text-xs text-slate italic truncate">
              {{ plant.scientific_name }}
            </p>
          </div>
          <CheckCircle
            v-if="selectedPlant?.id === plant.id"
            :size="18"
            class="text-forest-600 shrink-0"
          />
        </div>

        <div class="flex flex-wrap gap-1.5 mb-2">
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
