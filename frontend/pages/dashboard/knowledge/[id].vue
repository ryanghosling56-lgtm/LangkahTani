<script setup lang="ts">
/**
 * Dashboard Knowledge Article Detail - stays within dashboard layout
 */
import {
  ArrowLeft,
  Clock,
  BookOpen,
  Newspaper,
  ChevronRight,
  Loader2,
  Tag,
  Sprout,
  Droplets,
  Bug,
  FlaskConical,
  Package,
  Lightbulb,
} from '@lucide/vue'
import type { KnowledgeArticle } from '~/types/database.types'
import { KNOWLEDGE_CATEGORIES } from '~/composables/useKnowledge'
import { renderContent } from '~/utils/renderContent'

const { showAchievementToasts } = useAchievementToast()

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

const route = useRoute()
const { fetchArticle, fetchRelatedArticles } = useKnowledge()
const { trackReadAndEvaluate } = useArticleReads()

// State
const article = ref<KnowledgeArticle | null>(null)
const relatedArticles = ref<KnowledgeArticle[]>([])
const loading = ref(true)
const notFound = ref(false)

// Icon map
const iconMap: Record<string, any> = {
  Sprout, Droplets, Bug, FlaskConical, Package, Lightbulb,
}

function getCategoryIcon(cat: string) {
  const config = KNOWLEDGE_CATEGORIES[cat as keyof typeof KNOWLEDGE_CATEGORIES]
  return config ? iconMap[config.icon] || BookOpen : BookOpen
}

// Deep-link kompatibel: bila id bukan UUID artikel (mis. 'artikel'/'panduan'),
// biarkan route module menangani — halaman ini hanya utk detail artikel
// Tanggal publikasi
function formatDate(date: string) {
  return new Date(date).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })
}

const backListTo = computed(() => {
  const q = route.query
  const qs = new URLSearchParams()
  if (typeof q.search === 'string' && q.search) qs.set('search', q.search)
  if (typeof q.category === 'string' && q.category) qs.set('category', q.category)
  const s = qs.toString()
  return `/dashboard/knowledge/artikel${s ? `?${s}` : ''}`
})

function readTime(minutes: number) {
  return `${minutes} min baca`
}

function difficultyLabel(d: string) {
  const map: Record<string, string> = { pemula: 'Pemula', menengah: 'Menengah', lanjut: 'Lanjut' }
  return map[d] || d
}



// Load article
onMounted(async () => {
  const id = route.params.id as string
  if (!id || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    // Bukan UUID artikel (mis. rute module lama) → kembali ke daftar
    navigateTo(backListTo.value, { replace: true })
    return
  }

  const result = await fetchArticle(id)
  if (!result) {
    notFound.value = true
  } else {
    article.value = result
    const related = await fetchRelatedArticles(result, 3)
    relatedArticles.value = related
    // Catat sebagai dibaca (idempotent) + evaluasi achievement.
    // Toast celebrasi tampil otomatis bila ada yang baru terbuka.
    // Fire-and-forget: kegagalan tidak mengganggu pembacaan artikel.
    const unlocked = await trackReadAndEvaluate(id)
    showAchievementToasts(unlocked)
  }
  loading.value = false
})

useHead({
  title: computed(() => article.value ? `${article.value.title} - Pengetahuan` : 'Artikel - Pengetahuan'),
})

// SEO untuk share link dari dalam app
useSeoMeta({
  description: computed(() => article.value?.summary || undefined),
  ogTitle: computed(() => article.value?.title || undefined),
  ogDescription: computed(() => article.value?.summary || undefined),
  ogType: 'article',
  ogImage: computed(() => article.value?.image_url || '/images/og-default.png'),
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-3xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="loading" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat artikel...</p>
        </div>
      </div>

      <!-- Not Found -->
      <div v-else-if="notFound" class="flex flex-col items-center justify-center py-24">
        <div class="w-20 h-20 bg-gray-100 rounded-2xl flex items-center justify-center mb-5">
          <Newspaper :size="40" class="text-gray-400" />
        </div>
        <h2 class="text-lg font-bold text-gray-700 mb-1.5">Artikel Tidak Ditemukan</h2>
        <p class="text-sm text-gray-500 mb-6 text-center max-w-sm">
          Artikel yang dicari tidak tersedia atau telah dihapus.
        </p>
        <NuxtLink
          to="/dashboard/knowledge/artikel"
          class="inline-flex items-center gap-2 px-5 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors"
        >
          <ArrowLeft :size="16" />
          Kembali ke Artikel
        </NuxtLink>
      </div>

      <!-- Article -->
      <template v-else-if="article">
        <!-- Back button -->
        <NuxtLink
          :to="backListTo"
          class="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 transition-colors mb-6"
        >
          <ArrowLeft :size="16" />
          Kembali ke Artikel
        </NuxtLink>

        <!-- Header Card -->
        <div class="bg-gradient-to-br from-forest-600 via-forest-500 to-emerald-500 rounded-2xl p-6 text-white mb-6">
          <div class="flex items-center gap-2 mb-3">
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-white/20 backdrop-blur-sm">
              <component :is="getCategoryIcon(article.category)" :size="12" />
              {{ KNOWLEDGE_CATEGORIES[article.category]?.label || article.category }}
            </span>
            <span class="text-[11px] text-white/70">{{ difficultyLabel(article.difficulty || 'pemula') }}</span>
          </div>

          <h1 class="text-xl font-bold leading-tight mb-2">{{ article.title }}</h1>
          <p class="text-sm text-white/80 leading-relaxed">{{ article.summary }}</p>

          <div class="flex items-center gap-4 mt-4 text-xs text-white/60">
            <span class="flex items-center gap-1">
              <Clock :size="12" />
              {{ readTime(article.read_time_minutes || 5) }}
            </span>
            <span>Dipublikasikan {{ formatDate(article.created_at) }}</span>
          </div>
        </div>

        <!-- Article Body -->
        <!-- Gambar artikel jadi COVER kartu konten (bukan blok melayang
             terpisah) — menyatu dengan isi, pola layout blog standar. -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm mb-8 overflow-hidden">
          <img
            v-if="article.image_url"
            :src="article.image_url"
            :alt="article.title"
            loading="lazy"
            decoding="async"
            class="w-full max-h-80 object-cover"
          />
          <div class="p-6">
            <div
              class="max-w-none text-[15px] text-gray-700 [&>*:first-child]:mt-0"
              v-html="renderContent(article.content || '')"
            />

            <!-- Tags (penutup kartu konten) -->
            <div
              v-if="article.tags && article.tags.length > 0"
              class="flex flex-wrap gap-1.5 mt-6 pt-5 border-t border-gray-100"
            >
              <span
                v-for="tag in article.tags"
                :key="tag"
                class="inline-flex items-center gap-1 px-2.5 py-1 bg-gray-100 text-gray-600 text-[11px] font-medium rounded-full"
              >
                <Tag :size="10" />
                {{ tag }}
              </span>
            </div>
          </div>
        </div>

        <!-- Related Articles -->
        <div v-if="relatedArticles.length > 0" class="mb-8">
          <h3 class="text-sm font-bold text-gray-900 uppercase tracking-wider mb-3">Artikel Terkait</h3>
          <div class="space-y-2">
            <NuxtLink
              v-for="related in relatedArticles"
              :key="related.id"
              :to="`/dashboard/knowledge/${related.id}`"
              class="group flex items-center gap-3 bg-white rounded-xl border border-gray-100 p-3 hover:shadow-md hover:border-forest-200 transition-all"
            >
              <!-- Thumbnail seragam (pola sama dgn daftar & panduan) -->
              <div class="w-12 h-12 rounded-lg overflow-hidden shrink-0 bg-gray-100">
                <img
                  v-if="related.image_url"
                  :src="related.image_url"
                  :alt="related.title"
                  class="w-full h-full object-cover"
                  loading="lazy"
                />
                <div v-else class="w-full h-full bg-gradient-to-br from-forest-50 to-emerald-50 flex items-center justify-center">
                  <component
                    :is="getCategoryIcon(related.category)"
                    :size="18"
                    class="text-forest-400"
                  />
                </div>
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-gray-900 group-hover:text-forest-600 transition-colors truncate">
                  {{ related.title }}
                </p>
                <p class="text-[11px] text-gray-500">{{ readTime(related.read_time_minutes || 5) }}</p>
              </div>
              <ChevronRight :size="14" class="text-gray-300 shrink-0" />
            </NuxtLink>
          </div>
        </div>

        <!-- Back button bottom -->
        <NuxtLink
          :to="backListTo"
          class="flex items-center justify-center gap-2 px-4 py-3 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors"
        >
          <ArrowLeft :size="16" />
          Kembali ke Artikel
        </NuxtLink>
      </template>
    </div>
  </div>
</template>
