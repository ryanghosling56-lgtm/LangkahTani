<script setup lang="ts">
/**
 * Knowledge Article Detail - Clean single-page article view.
 */
import {
  ArrowLeft,
  Clock,
  BookOpen,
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
import { renderContent } from '~/utils/renderContent'
import { KNOWLEDGE_CATEGORIES } from '~/composables/useKnowledge'

const { showAchievementToasts } = useAchievementToast()

definePageMeta({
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

function readTime(minutes: number) {
  return `${minutes} min baca`
}

function difficultyLabel(d: string) {
  const map: Record<string, string> = { pemula: 'Pemula', menengah: 'Menengah', lanjut: 'Lanjut' }
  return map[d] || d
}

function formatDate(date: string) {
  return new Date(date).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })
}

// Load article
onMounted(async () => {
  const id = route.params.id as string
  if (!id) {
    notFound.value = true
    loading.value = false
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
  title: computed(() => article.value ? `${article.value.title} - LangkahTani` : 'Artikel - LangkahTani'),
})

// SEO: summary artikel menjadi meta description, gambar artikel (jika ada)
// menjadi og:image — fallback ke og-default.png dari app.vue bila kosong.
useSeoMeta({
  description: computed(() => article.value?.summary || undefined),
  ogTitle: computed(() => article.value?.title || undefined),
  ogDescription: computed(() => article.value?.summary || undefined),
  ogType: 'article',
  ogImage: computed(() => article.value?.image_url || '/images/og-default.png'),
  twitterCard: 'summary_large_image',
  twitterTitle: computed(() => article.value?.title || undefined),
  twitterDescription: computed(() => article.value?.summary || undefined),
})
</script>

<template>
  <div class="min-h-screen bg-gray-50">
    <!-- Loading -->
    <div v-if="loading" class="min-h-screen flex items-center justify-center">
      <div class="text-center">
        <Loader2 :size="32" class="text-emerald-500 animate-spin mx-auto mb-3" />
        <p class="text-sm text-gray-500">Memuat artikel...</p>
      </div>
    </div>

    <!-- Not Found -->
    <div v-else-if="notFound" class="min-h-screen flex items-center justify-center">
      <div class="text-center px-6">
        <BookOpen :size="48" class="text-gray-300 mx-auto mb-4" />
        <h2 class="text-lg font-bold text-gray-700 mb-2">Artikel Tidak Ditemukan</h2>
        <p class="text-sm text-gray-500 mb-4">Artikel yang dicari tidak tersedia atau telah dihapus.</p>
        <NuxtLink
          to="/dashboard/knowledge"
          class="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white text-sm font-medium rounded-xl hover:bg-emerald-700 transition-colors"
        >
          <ArrowLeft :size="16" />
          Kembali ke Pusat Pengetahuan
        </NuxtLink>
      </div>
    </div>

    <!-- Article -->
    <template v-else-if="article">
      <!-- Header -->
      <div class="bg-gradient-to-br from-emerald-700 via-emerald-600 to-green-600 text-white">
        <div class="max-w-3xl mx-auto px-4 pt-4 pb-6">
          <NuxtLink
            to="/dashboard/knowledge"
            class="inline-flex items-center gap-1.5 text-emerald-100 text-sm mb-4 hover:text-white transition-colors"
          >
            <ArrowLeft :size="16" />
            Pusat Pengetahuan
          </NuxtLink>

          <div class="flex items-center gap-2 mb-3">
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold bg-white/20 backdrop-blur-sm">
              <component :is="getCategoryIcon(article.category)" :size="12" />
              {{ KNOWLEDGE_CATEGORIES[article.category]?.label || article.category }}
            </span>
            <span class="text-[11px] text-emerald-200">{{ difficultyLabel(article.difficulty) }}</span>
          </div>

          <h1 class="text-xl font-bold leading-tight mb-2">{{ article.title }}</h1>
          <p class="text-sm text-emerald-100 leading-relaxed">{{ article.summary }}</p>

          <div class="flex items-center gap-4 mt-4 text-xs text-emerald-200">
            <span class="flex items-center gap-1">
              <Clock :size="12" />
              {{ readTime(article.read_time_minutes) }}
            </span>
            <span>{{ formatDate(article.created_at) }}</span>
          </div>
        </div>
      </div>

      <!-- Content -->
      <div class="max-w-3xl mx-auto px-4 py-6">
        <!-- Tags -->
        <div v-if="article.tags.length > 0" class="flex flex-wrap gap-1.5 mb-6">
          <span
            v-for="tag in article.tags"
            :key="tag"
            class="inline-flex items-center gap-1 px-2.5 py-1 bg-gray-100 text-gray-600 text-[11px] font-medium rounded-full"
          >
            <Tag :size="10" />
            {{ tag }}
          </span>
        </div>

        <!-- Article Body -->
        <!-- Gambar artikel jadi COVER kartu konten (pola sama dengan
             detail dashboard) — menyatu dengan isi, bukan blok terpisah. -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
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
              v-html="renderContent(article.content)"
            />
          </div>
        </div>

        <!-- Related Articles -->
        <div v-if="relatedArticles.length > 0" class="mt-8">
          <h3 class="text-sm font-bold text-gray-900 uppercase tracking-wider mb-3">Artikel Terkait</h3>
          <div class="space-y-2">
            <NuxtLink
              v-for="related in relatedArticles"
              :key="related.id"
              :to="`/knowledge/${related.id}`"
              class="group flex items-center gap-3 bg-white rounded-xl border border-gray-100 p-3 hover:shadow-md hover:border-emerald-200 transition-all"
            >
              <!-- Thumbnail seragam (pola sama dgn dashboard & panduan) -->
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
                <p class="text-sm font-semibold text-gray-900 group-hover:text-emerald-600 transition-colors truncate">
                  {{ related.title }}
                </p>
                <p class="text-[11px] text-gray-500">{{ readTime(related.read_time_minutes) }}</p>
              </div>
              <ChevronRight :size="14" class="text-gray-300 shrink-0" />
            </NuxtLink>
          </div>
        </div>

        <!-- Back -->
        <div class="mt-8">
          <NuxtLink
            to="/dashboard/knowledge"
            class="flex items-center justify-center gap-2 px-4 py-3 bg-emerald-600 text-white text-sm font-semibold rounded-xl hover:bg-emerald-700 transition-colors"
          >
            <ArrowLeft :size="16" />
            Kembali ke Pusat Pengetahuan
          </NuxtLink>
        </div>
      </div>
    </template>
  </div>
</template>
