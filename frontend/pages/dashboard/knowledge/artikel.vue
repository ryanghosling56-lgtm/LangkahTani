<script setup lang="ts">
/**
 * Pengetahuan → Artikel — Daftar Artikel
 * Data: knowledge_articles via useKnowledge() (existing, tanpa perubahan API).
 * Menampilkan thumbnail/gambar, judul, kategori, ringkasan, dan tanggal publikasi.
 */
import {
  ArrowLeft,
  Search,
  FilterX,
  ChevronRight,
  Loader2,
  Newspaper,
  Clock,
  Tag,
  CalendarDays,
  Sprout,
  Droplets,
  Bug,
  FlaskConical,
  Package,
  Lightbulb,
  ImageOff,
} from '@lucide/vue'
import type { KnowledgeArticle, KnowledgeCategory } from '~/types/database.types'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Artikel - Pengetahuan' })

const route = useRoute()
const { fetchArticles, loading } = useKnowledge()

const articles = ref<KnowledgeArticle[]>([])
const searchQuery = ref('')
const selectedCategory = ref<KnowledgeCategory | null>(null)
const currentPage = ref(1)
const perPage = 6

const categories: { key: KnowledgeCategory; label: string; icon: any; color: string }[] = [
  { key: 'penanaman', label: 'Penanaman', icon: Sprout, color: 'text-emerald-600' },
  { key: 'perawatan', label: 'Perawatan', icon: Droplets, color: 'text-blue-600' },
  { key: 'hama_penyakit', label: 'Hama & Penyakit', icon: Bug, color: 'text-red-600' },
  { key: 'pemupukan', label: 'Pemupukan', icon: FlaskConical, color: 'text-amber-600' },
  { key: 'panen', label: 'Panen', icon: Package, color: 'text-purple-600' },
  { key: 'tips', label: 'Tips & FAQ', icon: Lightbulb, color: 'text-cyan-600' },
]

const categoryColors: Record<string, string> = {
  penanaman: 'bg-emerald-50 text-emerald-700 border-emerald-100',
  perawatan: 'bg-blue-50 text-blue-700 border-blue-100',
  hama_penyakit: 'bg-red-50 text-red-700 border-red-100',
  pemupukan: 'bg-amber-50 text-amber-700 border-amber-100',
  panen: 'bg-purple-50 text-purple-700 border-purple-100',
  tips: 'bg-cyan-50 text-cyan-700 border-cyan-100',
}

const categoryIconMap: Record<string, any> = {
  penanaman: Sprout,
  perawatan: Droplets,
  hama_penyakit: Bug,
  pemupukan: FlaskConical,
  panen: Package,
  tips: Lightbulb,
}

function getCategoryIcon(cat: string) {
  return categoryIconMap[cat] || Newspaper
}

function formatDate(date: string): string {
  return new Date(date).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}

function formatReadTime(content: string): string {
  const words = content?.split(' ').length || 0
  const minutes = Math.max(1, Math.ceil(words / 200))
  return `${minutes} min baca`
}

onMounted(async () => {
  // Deep-link dari komponen existing (?search=...&category=...)
  const q = route.query
  if (typeof q.search === 'string' && q.search) searchQuery.value = q.search
  if (typeof q.category === 'string' && categories.some(c => c.key === q.category)) {
    selectedCategory.value = q.category as KnowledgeCategory
  }
  await loadArticles()
})

async function loadArticles() {
  const opts: any = {}
  if (selectedCategory.value) opts.category = selectedCategory.value
  if (searchQuery.value) opts.search = searchQuery.value
  articles.value = await fetchArticles(opts)
}

// Debounced search
let searchTimeout: ReturnType<typeof setTimeout> | null = null
function onSearch(value: string) {
  searchQuery.value = value
  if (searchTimeout) clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => {
    currentPage.value = 1
    loadArticles()
  }, 300)
}

function selectCategory(cat: KnowledgeCategory | null) {
  selectedCategory.value = selectedCategory.value === cat ? null : cat
  currentPage.value = 1
  loadArticles()
}

// Jumlah filter aktif untuk tampilan reset (pola sama dengan halaman lain)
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
  loadArticles()
}

// Pagination
const paginatedArticles = computed(() => {
  const start = (currentPage.value - 1) * perPage
  return articles.value.slice(start, start + perPage)
})

const totalPages = computed(() => Math.ceil(articles.value.length / perPage))

function scrollTop() {
  window.scrollTo({ top: 0, behavior: 'smooth' })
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
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Artikel</h1>
        </div>
        <p class="text-sm text-gray-500">Tips perawatan, pemupukan, hama & penyakit, dan edukasi pertanian lainnya</p>
      </div>

      <!-- Search -->
      <div class="relative mb-4">
        <Search :size="16" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          :value="searchQuery"
          type="text"
          placeholder="Cari artikel..."
          class="w-full pl-10 pr-4 py-3 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          @input="onSearch(($event.target as HTMLInputElement).value)"
        />
      </div>

      <!-- Category Filters -->
      <div class="flex items-center gap-2 mb-4 overflow-x-auto pb-2 -mx-4 px-4">
        <button
          v-for="cat in categories"
          :key="cat.key"
          type="button"
          class="shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border transition-all duration-200"
          :class="selectedCategory === cat.key
            ? `${categoryColors[cat.key]} border-current shadow-sm`
            : 'bg-white text-gray-500 border-gray-200 hover:border-gray-300'"
          @click="selectCategory(cat.key)"
        >
          <component :is="cat.icon" :size="13" />
          {{ cat.label }}
        </button>
      </div>

      <!-- Reset filters -->
      <div v-if="activeFilterCount > 0" class="flex items-center justify-between mb-5">
        <p class="text-xs text-gray-500">
          {{ articles.length }} artikel · {{ activeFilterCount }} filter aktif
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
        <Loader2 :size="24" class="text-forest-600 animate-spin" />
      </div>

      <!-- Empty -->
      <div v-else-if="articles.length === 0" class="flex flex-col items-center py-16">
        <div class="w-16 h-16 bg-gray-100 rounded-2xl flex items-center justify-center mb-4">
          <Newspaper :size="32" class="text-gray-400" />
        </div>
        <h3 class="text-base font-bold text-gray-900 mb-1">Tidak ada artikel</h3>
        <p class="text-sm text-gray-500">Coba kata kunci atau filter lain.</p>
      </div>

      <!-- Articles Grid -->
      <template v-else>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
          <NuxtLink
            v-for="article in paginatedArticles"
            :key="article.id"
            :to="`/dashboard/knowledge/${article.id}`"
            class="bg-white rounded-2xl border border-gray-100 shadow-sm transition-all duration-200 hover:border-forest-300 hover:shadow-md group flex flex-col overflow-hidden"
          >
            <!-- Thumbnail -->
            <div class="relative h-36 bg-gray-100">
              <img
                v-if="article.image_url"
                :src="article.image_url"
                :alt="article.title"
                class="w-full h-full object-cover"
                loading="lazy"
              />
              <div v-else class="w-full h-full bg-gradient-to-br from-forest-50 to-emerald-50 flex items-center justify-center">
                <ImageOff :size="28" class="text-forest-200" />
              </div>
              <!-- Kategori overlay -->
              <span
                class="absolute top-3 left-3 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold border backdrop-blur-sm bg-white/90"
                :class="categoryColors[article.category] || 'bg-gray-50 text-gray-600 border-gray-200'"
              >
                <component :is="getCategoryIcon(article.category)" :size="10" />
                {{ article.category?.replace('_', ' & ') }}
              </span>
              <span v-if="article.is_featured" class="absolute top-3 right-3 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500 text-white shadow-sm">
                Unggulan
              </span>
            </div>

            <!-- Body -->
            <div class="p-5 flex flex-col flex-1">
              <h3 class="text-sm font-bold text-gray-900 group-hover:text-forest-600 transition-colors line-clamp-2 mb-2">
                {{ article.title }}
              </h3>
              <p class="text-xs text-gray-500 line-clamp-2 leading-relaxed flex-1">
                {{ article.summary }}
              </p>

              <!-- Meta: tanggal publikasi + read time -->
              <div class="flex items-center gap-3 mt-3 text-[11px] text-gray-400">
                <span class="flex items-center gap-1">
                  <CalendarDays :size="10" />
                  {{ formatDate(article.created_at) }}
                </span>
                <span class="flex items-center gap-1">
                  <Clock :size="10" />
                  {{ article.read_time_minutes || formatReadTime(article.content || '') }}
                </span>
              </div>

              <!-- Footer -->
              <div class="flex items-center justify-between mt-3 pt-3 border-t border-gray-50">
                <span v-if="article.difficulty" class="px-1.5 py-0.5 bg-gray-100 rounded text-[10px] text-gray-500">
                  {{ article.difficulty }}
                </span>
                <ChevronRight :size="14" class="text-gray-300 group-hover:text-forest-500 group-hover:translate-x-0.5 transition-all ml-auto" />
              </div>

              <!-- Tags -->
              <div v-if="article.tags && article.tags.length > 0" class="flex flex-wrap gap-1 mt-3">
                <span
                  v-for="tag in article.tags.slice(0, 3)"
                  :key="tag"
                  class="inline-flex items-center gap-0.5 text-[10px] text-gray-400 bg-gray-50 px-1.5 py-0.5 rounded"
                >
                  <Tag :size="8" />
                  {{ tag }}
                </span>
              </div>
            </div>
          </NuxtLink>
        </div>

        <!-- Pagination -->
        <div v-if="totalPages > 1" class="flex items-center justify-center gap-2">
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
          {{ articles.length }} artikel
        </p>
      </template>
    </div>
  </div>
</template>
