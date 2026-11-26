<script setup lang="ts">
/**
 * Pengetahuan → Buku Panduan Tanaman — Daftar Tanaman
 * Ensiklopedia dari master_plants (data existing, tanpa duplikasi).
 * Fokus visual: foto tanaman, nama, deskripsi singkat, tombol "Lihat Panduan".
 * Search + filter kategori + reset pattern yang sama dengan module Artikel.
 */
import {
  ArrowLeft,
  Search,
  FilterX,
  BookOpen,
  Loader2,
  Sprout,
  Eye,
} from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Buku Panduan Tanaman - Pengetahuan' })

const { fetchGuidePlants, plantCategoryLabel, plantCategoryColor } = usePlantGuide()

const plants = ref<MasterPlant[]>([])
const loading = ref(true)
const searchQuery = ref('')
const selectedCategory = ref<string | null>(null)

// Pagination — pattern sama dengan module Artikel (6/halaman)
const currentPage = ref(1)
const perPage = 6

// Kategori unik dari data tanaman existing (bukan hardcode)
const categories = computed(() => {
  const set = new Map<string, number>()
  for (const p of plants.value) {
    if (p.category) set.set(p.category, (set.get(p.category) || 0) + 1)
  }
  return Array.from(set.entries()).map(([key, count]) => ({ key, count }))
})

const filteredPlants = computed(() => {
  let result = plants.value
  const q = searchQuery.value.trim().toLowerCase()
  if (q) {
    result = result.filter(p =>
      p.name.toLowerCase().includes(q)
      || (p.description || '').toLowerCase().includes(q)
      || (p.scientific_name || '').toLowerCase().includes(q),
    )
  }
  if (selectedCategory.value) {
    result = result.filter(p => p.category === selectedCategory.value)
  }
  return result
})

const paginatedPlants = computed(() => {
  const start = (currentPage.value - 1) * perPage
  return filteredPlants.value.slice(start, start + perPage)
})

const totalPages = computed(() => Math.ceil(filteredPlants.value.length / perPage))

// Ganti filter/cari -> kembali ke halaman pertama
watch(searchQuery, () => {
  currentPage.value = 1
})
watch(selectedCategory, () => {
  currentPage.value = 1
})

function scrollTop() {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(loadPlants)

async function loadPlants() {
  loading.value = true
  plants.value = await fetchGuidePlants()
  loading.value = false
}

const activeFilterCount = computed(() => {
  let n = 0
  if (searchQuery.value.trim()) n++
  if (selectedCategory.value) n++
  return n
})

function resetFilters() {
  searchQuery.value = ''
  selectedCategory.value = null
  currentPage.value = 1
}
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-4xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Back -->
      <NuxtLink
        to="/dashboard/knowledge"
        class="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 transition-colors mb-4"
      >
        <ArrowLeft :size="16" />
        Pengetahuan
      </NuxtLink>

      <!-- Header -->
      <div class="mb-6">
        <div class="flex items-center gap-3 mb-1">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Buku Panduan Tanaman</h1>
        </div>
        <p class="text-sm text-gray-500">Ensiklopedia lengkap: informasi, cara menanam, perawatan & fase pertumbuhan</p>
      </div>

      <!-- Search -->
      <div class="relative mb-4">
        <Search :size="16" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari tanaman (nama, deskripsi, nama ilmiah)..."
          class="w-full pl-10 pr-4 py-3 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
        />
      </div>

      <!-- Category Filters -->
      <div v-if="categories.length > 1" class="flex items-center gap-2 mb-4 overflow-x-auto pb-2 -mx-4 px-4">
        <button
          v-for="cat in categories"
          :key="cat.key"
          type="button"
          class="shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border transition-all duration-200"
          :class="selectedCategory === cat.key
            ? `${plantCategoryColor(cat.key)} border-current shadow-sm`
            : 'bg-white text-gray-500 border-gray-200 hover:border-gray-300'"
          @click="selectedCategory = selectedCategory === cat.key ? null : cat.key"
        >
          <Sprout :size="13" />
          {{ plantCategoryLabel(cat.key) }}
          <span class="text-[10px] opacity-60">{{ cat.count }}</span>
        </button>
      </div>

      <!-- Reset filters -->
      <div v-if="activeFilterCount > 0" class="flex items-center justify-between mb-5">
        <p class="text-xs text-gray-500">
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

      <!-- Loading -->
      <div v-if="loading" class="flex items-center justify-center py-16">
        <Loader2 :size="24" class="text-amber-600 animate-spin" />
      </div>

      <!-- Empty -->
      <div v-else-if="filteredPlants.length === 0" class="flex flex-col items-center py-16">
        <div class="w-16 h-16 bg-gray-100 rounded-2xl flex items-center justify-center mb-4">
          <Sprout :size="32" class="text-gray-400" />
        </div>
        <h3 class="text-base font-bold text-gray-900 mb-1">
          {{ plants.length === 0 ? 'Belum ada tanaman' : 'Tidak ada hasil' }}
        </h3>
        <p class="text-sm text-gray-500">
          {{ plants.length === 0 ? 'Daftar tanaman akan muncul di sini.' : 'Coba kata kunci atau filter lain.' }}
        </p>
      </div>

      <!-- Plants Grid -->
      <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div
          v-for="plant in paginatedPlants"
          :key="plant.id"
          class="bg-white rounded-2xl border border-gray-100 shadow-sm transition-all duration-200 hover:border-amber-300 hover:shadow-md group flex flex-col overflow-hidden"
        >
          <!-- Foto tanaman -->
          <div class="relative h-40 bg-gray-100">
            <img
              v-if="plant.image_url"
              :src="plant.image_url"
              :alt="plant.name"
              class="w-full h-full object-cover"
              loading="lazy"
            />
            <div v-else class="w-full h-full bg-gradient-to-br from-amber-50 via-emerald-50 to-forest-50 flex items-center justify-center">
              <Sprout :size="40" class="text-emerald-300" />
            </div>
            <span
              class="absolute top-3 left-3 px-2 py-0.5 rounded-full text-[10px] font-semibold border bg-white/90 backdrop-blur-sm"
              :class="plantCategoryColor(plant.category)"
            >
              {{ plantCategoryLabel(plant.category) }}
            </span>
          </div>

          <!-- Body -->
          <div class="p-5 flex flex-col flex-1">
            <h3 class="text-base font-bold text-gray-900 group-hover:text-amber-700 transition-colors mb-0.5">
              {{ plant.name }}
            </h3>
            <p v-if="plant.scientific_name" class="text-[11px] italic text-gray-400 mb-2">{{ plant.scientific_name }}</p>
            <p class="text-xs text-gray-500 line-clamp-2 leading-relaxed flex-1">
              {{ plant.description || 'Panduan lengkap menanam dan merawat tanaman ini.' }}
            </p>

            <!-- Meta -->
            <div class="flex items-center gap-2 mt-3">
              <span
                v-if="plant.growth_duration_days"
                class="px-2 py-0.5 bg-gray-100 rounded text-[10px] text-gray-500"
              >
                ± {{ plant.growth_duration_days }} hari panen
              </span>
              <span class="px-2 py-0.5 bg-gray-100 rounded text-[10px] text-gray-500 capitalize">
                {{ plant.difficulty }}
              </span>
            </div>

            <!-- CTA -->
            <NuxtLink
              :to="`/dashboard/knowledge/panduan/${plant.id}`"
              class="mt-4 inline-flex items-center justify-center gap-2 w-full px-4 py-2.5 bg-amber-500 text-white text-sm font-semibold rounded-xl hover:bg-amber-600 transition-colors"
            >
              <Eye :size="15" />
              Lihat Panduan
            </NuxtLink>
          </div>
        </div>
      </div>

      <!-- Pagination -->
      <div v-if="totalPages > 1" class="flex items-center justify-center gap-2 mt-6">
        <button
          type="button"
          :disabled="currentPage <= 1"
          class="px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors"
          :class="currentPage <= 1 ? 'bg-gray-50 text-gray-300 border-gray-100 cursor-not-allowed' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50'"
          @click="currentPage--; scrollTop()"
        >
          Sebelumnya
        </button>
        <template v-for="page in totalPages" :key="page">
          <button
            type="button"
            class="w-8 h-8 rounded-lg text-xs font-medium transition-colors"
            :class="currentPage === page
              ? 'bg-forest-600 text-white'
              : 'bg-white text-gray-600 hover:bg-gray-50 border border-gray-200'"
            @click="currentPage = page; scrollTop()"
          >
            {{ page }}
          </button>
        </template>
        <button
          type="button"
          :disabled="currentPage >= totalPages"
          class="px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors"
          :class="currentPage >= totalPages ? 'bg-gray-50 text-gray-300 border-gray-100 cursor-not-allowed' : 'bg-white text-gray-600 border-gray-200 hover:bg-gray-50'"
          @click="currentPage++; scrollTop()"
        >
          Selanjutnya
        </button>
      </div>

      <p class="text-center text-xs text-gray-400 mt-3">
        {{ filteredPlants.length }} tanaman
      </p>
    </div>
  </div>
</template>
