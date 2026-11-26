<script setup lang="ts">
/**
 * Pengetahuan — Hub 2 Module
 * 1. 📰 Artikel        → /dashboard/knowledge/artikel
 * 2. 📖 Buku Panduan   → /dashboard/knowledge/panduan
 *
 * Kompatibilitas: deep-link lama dengan query (?search= / ?category=)
 * dari DailyTaskCard & HealthScanDrawer otomatis diteruskan ke module Artikel.
 */
import { Newspaper, BookOpen, ChevronRight, Sprout, FileText } from '@lucide/vue'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Pengetahuan - LangkahTani' })

const route = useRoute()
const client = useSupabaseClient<any>()
const { fetchGuidePlants } = usePlantGuide()

const articleCount = ref<number | null>(null)
const plantCount = ref<number | null>(null)

onMounted(async () => {
  // Forward deep-link lama yang bermuatan filter ke module Artikel.
  // Kasus khusus: search berbentuk UUID = article id dari tombol
  // "Pelajari" di dashboard → langsung buka detailnya.
  const q = route.query
  if (typeof q.search === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(q.search)) {
    await navigateTo(`/dashboard/knowledge/${q.search}`, { replace: true })
    return
  }
  if (q.search || q.category) {
    await navigateTo({ path: '/dashboard/knowledge/artikel', query: route.query }, { replace: true })
    return
  }
  // Statistik ringan untuk kartu module — COUNT saja (head:true), tanpa
  // menarik seluruh baris + kolom content (§3: jangan select data berlebih)
  const [countRes, plants] = await Promise.all([
    client
      .from('knowledge_articles')
      .select('id', { count: 'exact', head: true })
      .eq('status', 'published'),
    fetchGuidePlants(),
  ])
  articleCount.value = countRes.count ?? 0
  plantCount.value = plants.length
})
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-4xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Header -->
      <div class="mb-6">
        <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Pengetahuan</h1>
        <p class="text-sm text-gray-500 mt-1">Pusat informasi & panduan bertani LangkahTani</p>
      </div>

      <!-- Module Cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">

        <!-- Artikel -->
        <NuxtLink
          to="/dashboard/knowledge/artikel"
          class="group bg-white rounded-2xl border border-gray-100 shadow-sm p-6 transition-all duration-200 hover:border-forest-300 hover:shadow-md flex flex-col"
        >
          <div class="w-12 h-12 rounded-2xl bg-forest-50 border border-forest-100 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
            <Newspaper :size="24" class="text-forest-600" />
          </div>
          <h2 class="text-base font-bold text-gray-900 group-hover:text-forest-600 transition-colors mb-1">
            Artikel
          </h2>
          <p class="text-sm text-gray-500 leading-relaxed flex-1">
            Tips perawatan, penyiraman, pemupukan, media tanam, dan pengendalian hama — konten edukasi pertanian praktis.
          </p>
          <div class="flex items-center justify-between mt-4 pt-4 border-t border-gray-50">
            <span class="flex items-center gap-1.5 text-[11px] text-gray-400">
              <FileText :size="12" />
              {{ articleCount === null ? '...' : `${articleCount} artikel terbit` }}
            </span>
            <span class="inline-flex items-center gap-1 text-xs font-semibold text-forest-600">
              Baca
              <ChevronRight :size="14" class="group-hover:translate-x-0.5 transition-transform" />
            </span>
          </div>
        </NuxtLink>

        <!-- Buku Panduan -->
        <NuxtLink
          to="/dashboard/knowledge/panduan"
          class="group bg-white rounded-2xl border border-gray-100 shadow-sm p-6 transition-all duration-200 hover:border-amber-300 hover:shadow-md flex flex-col"
        >
          <div class="w-12 h-12 rounded-2xl bg-amber-50 border border-amber-100 flex items-center justify-center mb-4 group-hover:scale-105 transition-transform">
            <BookOpen :size="24" class="text-amber-600" />
          </div>
          <h2 class="text-base font-bold text-gray-900 group-hover:text-amber-700 transition-colors mb-1">
            Buku Panduan Tanaman
          </h2>
          <p class="text-sm text-gray-500 leading-relaxed flex-1">
            Ensiklopedia lengkap per tanaman: informasi, panduan penanaman langkah demi langkah, perawatan, hingga fase pertumbuhan.
          </p>
          <div class="flex items-center justify-between mt-4 pt-4 border-t border-gray-50">
            <span class="flex items-center gap-1.5 text-[11px] text-gray-400">
              <Sprout :size="12" />
              {{ plantCount === null ? '...' : `${plantCount} tanaman` }}
            </span>
            <span class="inline-flex items-center gap-1 text-xs font-semibold text-amber-700">
              Jelajahi
              <ChevronRight :size="14" class="group-hover:translate-x-0.5 transition-transform" />
            </span>
          </div>
        </NuxtLink>
      </div>

      <!-- Info strip -->
      <div class="mt-6 bg-gradient-to-br from-forest-600 via-forest-500 to-emerald-500 rounded-2xl p-5 text-white">
        <p class="text-sm font-semibold mb-1">Baru di dunia bertani?</p>
        <p class="text-xs text-white/90 leading-relaxed">
          Mulai dari <NuxtLink to="/dashboard/knowledge/artikel" class="underline font-medium hover:text-white text-white">Artikel pemula</NuxtLink>,
          lalu dalami <NuxtLink to="/dashboard/knowledge/panduan" class="underline font-medium hover:text-white text-white">Buku Panduan</NuxtLink>
          untuk tanaman di Kebun Saya. Fase pertumbuhan di panduan sama dengan roadmap tugas Anda.
        </p>
      </div>
    </div>
  </div>
</template>
