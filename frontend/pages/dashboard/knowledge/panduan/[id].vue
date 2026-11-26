<script setup lang="ts">
/**
 * Pengetahuan → Buku Panduan — Detail Tanaman
 * Struktur sesuai spesifikasi:
 *   1. Informasi Tanaman     (dari master_plants)
 *   2. Panduan Penanaman     (plant_tasks, langkah berurutan per fase)
 *   3. Perawatan             (plant_tasks fase perawatan + care_tips)
 *   4. Fase Pertumbuhan      (visual Persiapan → ... → Panen, konsisten
 *                             dengan fase roadmap Tugas/Progress existing)
 * Tanpa data duplikat — semua dari sumber existing.
 */
import {
  ArrowLeft,
  Loader2,
  BookOpen,
  Sprout,
  Sun,
  Droplets,
  Wheat,
  Package,
  Info,
  ListChecks,
  Wrench,
  Lightbulb,
  Clock,
  CalendarDays,
  FlaskConical,
  CloudRain,
  CloudSun,
  Mountain,
  Wallet,
  Ruler,
  ChevronRight,
  ArrowUp,
  CircleAlert,
  Bug,
  Newspaper,
} from '@lucide/vue'
import type { MasterPlant, KnowledgeArticle } from '~/types/database.types'
import type { GuidePhaseGroup, GuideTask } from '~/composables/usePlantGuide'
import { KNOWLEDGE_CATEGORIES } from '~/composables/useKnowledge'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

const route = useRoute()
const plantId = route.params.id as string

const {
  fetchGuidePlant,
  fetchGuideSteps,
  estimatePhaseRanges,
  parseCareTips,
  plantCategoryLabel,
  plantCategoryColor,
  mediaLabel,
} = usePlantGuide()

const plant = ref<MasterPlant | null>(null)
const plantingSteps = ref<GuidePhaseGroup[]>([])
const careItems = ref<GuideTask[]>([])
const relatedArticles = ref<KnowledgeArticle[]>([])
const loading = ref(true)
const notFound = ref(false)

// Artikel terkait via kolom plant_id di knowledge_articles (existing)
const { fetchArticles } = useKnowledge()

// Icon map kategori artikel (nama icon disimpan di KNOWLEDGE_CATEGORIES)
const articleIconMap: Record<string, any> = { Sprout, Droplets, Bug, FlaskConical, Package, Lightbulb }

function getArticleIcon(cat: string) {
  const key = KNOWLEDGE_CATEGORIES[cat as keyof typeof KNOWLEDGE_CATEGORIES]?.icon
  return (key && articleIconMap[key]) || Newspaper
}

// Icon map fase (nama icon disimpan sebagai string di GUIDE_PHASES)
const phaseIconMap: Record<string, any> = { Package, Sprout, Sun, Droplets, Wheat }

function phaseIcon(key: string) {
  return phaseIconMap[key] || Sprout
}

const phaseRanges = computed(() => estimatePhaseRanges(plantingSteps.value, plant.value?.growth_duration_days || 0))

// ---- Navigasi fase: klik node fase (Fase Pertumbuhan) -> scroll halus
// ke konten fase di Panduan Penanaman + highlight sesaat.
const highlightedFase = ref<string | null>(null)
let highlightTimer: ReturnType<typeof setTimeout> | null = null
function scrollToFase(key: string) {
  const el = document.getElementById(`fase-${key}`)
  if (!el) return
  el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  highlightedFase.value = key
  if (highlightTimer) clearTimeout(highlightTimer)
  highlightTimer = setTimeout(() => (highlightedFase.value = null), 2200)
}

function scrollToGrowthFlow() {
  document
    .getElementById('fase-pertumbuhan-flow')
    ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

const careTipsBullets = computed(() => parseCareTips(plant.value?.care_tips || null))

const climateLabels: Record<string, { label: string; icon: any }> = {
  cocok_hujan: { label: 'Cocok Musim Hujan', icon: CloudRain },
  tahan_kering: { label: 'Tahan Kekeringan', icon: CloudSun },
}

const elevationLabels: Record<string, string> = {
  dataran_rendah: 'Dataran Rendah',
  dataran_sedang: 'Dataran Sedang',
  dataran_tinggi: 'Dataran Tinggi',
}

function formatBudget(min: number, max: number): string {
  const fmt = (n: number) => n >= 1000 ? `Rp${(n / 1000).toLocaleString('id-ID')}rb` : `Rp${n.toLocaleString('id-ID')}`
  return `${fmt(min)} – ${fmt(max)}`
}

onMounted(async () => {
  if (!plantId) {
    notFound.value = true
    loading.value = false
    return
  }
  plant.value = await fetchGuidePlant(plantId)
  if (!plant.value) {
    notFound.value = true
    loading.value = false
    return
  }
  const [steps, arts] = await Promise.all([
    fetchGuideSteps(plantId, plant.value?.name),
    fetchArticles({ plantId }),
  ])
  plantingSteps.value = steps.plantingSteps
  careItems.value = steps.careItems
  relatedArticles.value = arts
  loading.value = false
})

useHead({
  title: computed(() => plant.value ? `${plant.value.name} - Buku Panduan` : 'Buku Panduan - Pengetahuan'),
})

// SEO untuk share link dari dalam app: deskripsi dari info tanaman
useSeoMeta({
  description: computed(() => plant.value?.description
    || `Panduan lengkap menanam ${plant.value?.name || 'tanaman'}: tahapan, perawatan, dan tugas harian.`),
  ogTitle: computed(() => plant.value ? `${plant.value.name} - Buku Panduan LangkahTani` : undefined),
  ogDescription: computed(() => plant.value?.description || undefined),
  ogType: 'article',
  ogImage: computed(() => plant.value?.image_url || '/images/og-default.png'),
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-3xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="loading" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-amber-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-amber-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat panduan...</p>
        </div>
      </div>

      <!-- Not Found -->
      <div v-else-if="notFound" class="flex flex-col items-center justify-center py-24">
        <div class="w-20 h-20 bg-gray-100 rounded-2xl flex items-center justify-center mb-5">
          <BookOpen :size="40" class="text-gray-400" />
        </div>
        <h2 class="text-lg font-bold text-gray-700 mb-1.5">Tanaman Tidak Ditemukan</h2>
        <p class="text-sm text-gray-500 mb-6 text-center max-w-sm">
          Panduan tanaman yang dicari tidak tersedia.
        </p>
        <NuxtLink
          to="/dashboard/knowledge/panduan"
          class="inline-flex items-center gap-2 px-5 py-2.5 bg-amber-500 text-white text-sm font-semibold rounded-xl hover:bg-amber-600 transition-colors"
        >
          <ArrowLeft :size="16" />
          Kembali ke Buku Panduan
        </NuxtLink>
      </div>

      <!-- Content -->
      <template v-else-if="plant">
        <!-- Back -->
        <NuxtLink
          to="/dashboard/knowledge/panduan"
          class="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-900 transition-colors mb-4"
        >
          <ArrowLeft :size="16" />
          Buku Panduan
        </NuxtLink>

        <!-- ============ HERO: Foto + Nama ============ -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-6">
          <div class="relative h-48 sm:h-56 bg-gray-100">
            <img
              v-if="plant.image_url"
              :src="plant.image_url"
              :alt="plant.name"
              class="w-full h-full object-cover"
            />
            <div v-else class="w-full h-full bg-gradient-to-br from-amber-50 via-emerald-50 to-forest-50 flex items-center justify-center">
              <Sprout :size="56" class="text-emerald-300" />
            </div>
            <span
              class="absolute top-3 left-3 px-2.5 py-1 rounded-full text-[10px] font-semibold border bg-white/90 backdrop-blur-sm"
              :class="plantCategoryColor(plant.category)"
            >
              {{ plantCategoryLabel(plant.category) }}
            </span>
          </div>
          <div class="p-5 sm:p-6">
            <h1 class="text-xl sm:text-2xl font-display font-bold text-gray-900">{{ plant.name }}</h1>
            <p v-if="plant.scientific_name" class="text-sm italic text-gray-400 mt-0.5">{{ plant.scientific_name }}</p>
            <div class="flex flex-wrap items-center gap-2 mt-3">
              <span v-if="plant.growth_duration_days" class="inline-flex items-center gap-1 px-2.5 py-1 bg-forest-50 text-forest-700 border border-forest-100 rounded-full text-[11px] font-medium">
                <CalendarDays :size="11" />
                ± {{ plant.growth_duration_days }} hari panen
              </span>
              <span class="px-2.5 py-1 bg-gray-100 rounded-full text-[11px] font-medium text-gray-600 capitalize">
                {{ plant.difficulty }}
              </span>
            </div>
          </div>
        </div>

        <!-- ============ 1. INFORMASI TANAMAN ============ -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 sm:p-6 mb-6">
          <h2 class="flex items-center gap-2 text-base font-bold text-gray-900 mb-4">
            <span class="w-8 h-8 rounded-lg bg-forest-50 border border-forest-100 flex items-center justify-center">
              <Info :size="16" class="text-forest-600" />
            </span>
            Informasi Tanaman
          </h2>

          <p class="text-sm text-gray-600 leading-relaxed mb-5">
            {{ plant.description || 'Belum ada deskripsi untuk tanaman ini.' }}
          </p>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Sprout :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Jenis</p>
                <p class="text-sm text-gray-800 font-semibold">{{ plantCategoryLabel(plant.category) }}</p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <CalendarDays :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Masa Pertumbuhan</p>
                <p class="text-sm text-gray-800 font-semibold">
                  {{ plant.growth_duration_days ? `± ${plant.growth_duration_days} hari sampai panen` : '—' }}
                </p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Wrench :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Media yang Cocok</p>
                <p class="text-sm text-gray-800 font-semibold">
                  {{ plant.media_tanam?.length ? plant.media_tanam.map(mediaLabel).join(', ') : '—' }}
                </p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Droplets :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Kebutuhan Air</p>
                <p class="text-sm text-gray-800 font-semibold">
                  {{ (plant.climate_tags || []).includes('tahan_kering') ? 'Tahan kondisi kering' : 'Penyiraman rutin' }}
                </p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Sun :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Kebutuhan Cahaya</p>
                <p class="text-sm text-gray-800 font-semibold">Matahari cukup (di lokasi terbuka)</p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Mountain :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Dataran Cocok</p>
                <p class="text-sm text-gray-800 font-semibold">
                  {{ (plant.elevation_tags || []).length
                    ? (plant.elevation_tags || []).map(t => elevationLabels[t] || t).join(', ')
                    : 'Semua dataran' }}
                </p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Wallet :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Estimasi Budget</p>
                <p class="text-sm text-gray-800 font-semibold">{{ formatBudget(plant.estimated_budget_min, plant.estimated_budget_max) }}</p>
              </div>
            </div>
            <div class="flex items-start gap-2.5 p-3 bg-gray-50 rounded-xl">
              <Ruler :size="15" class="text-forest-600 mt-0.5 shrink-0" />
              <div>
                <p class="text-[11px] text-gray-400 font-medium">Luas Lahan</p>
                <p class="text-sm text-gray-800 font-semibold">{{ plant.luas_lahan_min }} – {{ plant.luas_lahan_max }} m²</p>
              </div>
            </div>
          </div>

          <!-- Iklim -->
          <div v-if="(plant.climate_tags || []).length" class="flex flex-wrap gap-2 mt-4">
            <span
              v-for="tag in plant.climate_tags"
              :key="tag"
              class="inline-flex items-center gap-1 px-2.5 py-1 bg-blue-50 text-blue-700 border border-blue-100 rounded-full text-[11px] font-medium"
            >
              <component :is="climateLabels[tag]?.icon || CloudSun" :size="11" />
              {{ climateLabels[tag]?.label || tag }}
            </span>
          </div>
        </div>

        <!-- ============ 2. PANDUAN PENANAMAN ============ -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 sm:p-6 mb-6">
          <h2 class="flex items-center gap-2 text-base font-bold text-gray-900 mb-1">
            <span class="w-8 h-8 rounded-lg bg-amber-50 border border-amber-100 flex items-center justify-center">
              <ListChecks :size="16" class="text-amber-600" />
            </span>
            Panduan Penanaman
          </h2>
          <p class="text-xs text-gray-400 mb-5 ml-10">Ikuti langkah berurutan dari persiapan hingga panen</p>

          <!-- Empty template -->
          <div v-if="plantingSteps.length === 0" class="flex items-start gap-2.5 p-4 bg-amber-50 border border-amber-100 rounded-xl">
            <CircleAlert :size="16" class="text-amber-600 mt-0.5 shrink-0" />
            <p class="text-xs text-amber-800 leading-relaxed">
              Panduan langkah demi langkah untuk tanaman ini segera hadir. Sementara itu, ikuti tips perawatan di bawah.
            </p>
          </div>

          <!-- Timeline per fase (anchor utk navigasi dari Fase Pertumbuhan) -->
          <div v-else class="space-y-6">
            <div
              v-for="(group, gi) in phaseRanges"
              :id="`fase-${group.key}`"
              :key="group.key"
              class="relative scroll-mt-28 transition-colors rounded-xl"
              :class="highlightedFase === group.key ? 'bg-forest-50/70 ring-2 ring-forest-200 -mx-2 px-2' : ''"
            >
              <!-- Fase header (panah kecil = kembali ke visual Fase Pertumbuhan) -->
              <div class="flex items-center gap-2.5 mb-3 pt-1">
                <span class="w-8 h-8 rounded-lg bg-forest-600 text-white flex items-center justify-center text-xs font-bold shrink-0">
                  {{ gi + 1 }}
                </span>
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-bold text-gray-900 flex items-center gap-1.5">
                    <component :is="phaseIcon(group.key)" :size="14" class="text-forest-600" />
                    {{ group.label }}
                  </p>
                  <p v-if="group.startDay" class="text-[11px] text-gray-400">
                    Hari {{ group.startDay }}{{ group.endDay && group.endDay !== group.startDay ? `–${group.endDay}` : '' }}
                  </p>
                </div>
              </div>

              <!-- Langkah dalam fase -->
              <div class="ml-[15px] pl-6 border-l-2 border-gray-100 space-y-3">
                <div
                  v-for="(task, ti) in group.tasks"
                  :key="`${group.key}-${ti}`"
                  class="relative"
                >
                  <span class="absolute -left-[31px] top-1.5 w-3 h-3 rounded-full bg-forest-200 border-2 border-white" />
                  <div class="bg-gray-50 rounded-xl p-3.5">
                    <div class="flex items-start justify-between gap-2">
                      <p class="text-sm font-semibold text-gray-900">{{ task.title }}</p>
                      <span v-if="task.duration_minutes" class="inline-flex items-center gap-1 shrink-0 px-1.5 py-0.5 bg-white rounded text-[10px] text-gray-500 border border-gray-100">
                        <Clock :size="9" />
                        {{ task.duration_minutes }} mnt
                      </span>
                    </div>
                    <p v-if="task.description" class="text-xs text-gray-500 leading-relaxed mt-1">{{ task.description }}</p>

                    <div v-if="task.tools && task.tools.length > 0" class="flex flex-wrap gap-1.5 mt-2">
                      <span
                        v-for="tool in task.tools"
                        :key="tool"
                        class="inline-flex items-center gap-1 px-2 py-0.5 bg-white border border-gray-100 rounded text-[10px] text-gray-500"
                      >
                        <Wrench :size="8" />
                        {{ tool }}
                      </span>
                    </div>

                    <div v-if="task.tips && task.tips.length > 0" class="mt-2.5 space-y-1.5">
                      <div
                        v-for="tip in task.tips"
                        :key="tip"
                        class="flex items-start gap-1.5 p-2 bg-amber-50 border border-amber-100 rounded-lg"
                      >
                        <Lightbulb :size="11" class="text-amber-600 mt-0.5 shrink-0" />
                        <p class="text-[11px] text-amber-800 leading-relaxed">{{ tip }}</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- ============ 3. PERAWATAN ============ -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 sm:p-6 mb-6">
          <h2 class="flex items-center gap-2 text-base font-bold text-gray-900 mb-1">
            <span class="w-8 h-8 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center">
              <Droplets :size="16" class="text-blue-600" />
            </span>
            Perawatan
          </h2>
          <p class="text-xs text-gray-400 mb-5 ml-10">Rutinitas agar tanaman tetap sehat sampai panen</p>

          <!-- Item perawatan dari plant_tasks -->
          <div v-if="careItems.length > 0" class="space-y-2.5 mb-4">
            <div
              v-for="(item, i) in careItems"
              :key="`care-${i}`"
              class="flex items-start gap-3 p-3.5 bg-blue-50/50 border border-blue-50 rounded-xl"
            >
              <span class="w-6 h-6 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center text-[10px] font-bold shrink-0 mt-0.5">
                {{ i + 1 }}
              </span>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-gray-900">{{ item.title }}</p>
                <p v-if="item.description" class="text-xs text-gray-500 leading-relaxed mt-0.5">{{ item.description }}</p>
                <div v-if="item.tips && item.tips.length > 0" class="mt-2 space-y-1">
                  <p v-for="tip in item.tips" :key="tip" class="flex items-start gap-1.5 text-[11px] text-gray-500">
                    <Lightbulb :size="10" class="text-amber-500 mt-0.5 shrink-0" />
                    {{ tip }}
                  </p>
                </div>
              </div>
            </div>
          </div>

          <!-- Tips ringkas dari care_tips -->
          <div v-if="careTipsBullets.length > 0">
            <p class="text-[11px] font-semibold text-gray-400 uppercase tracking-wider mb-2">Tips Singkat</p>
            <ul class="space-y-1.5">
              <li v-for="(tip, i) in careTipsBullets" :key="`tip-${i}`" class="flex items-start gap-2 text-xs text-gray-600 leading-relaxed">
                <span class="w-1.5 h-1.5 rounded-full bg-forest-400 mt-1.5 shrink-0" />
                {{ tip }}
              </li>
            </ul>
          </div>

          <div v-if="careItems.length === 0 && careTipsBullets.length === 0" class="text-xs text-gray-400">
            Belum ada informasi perawatan khusus untuk tanaman ini.
          </div>
        </div>

        <!-- ============ 4. FASE PERTUMBUHAN ============ -->
        <div id="fase-pertumbuhan-flow" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 sm:p-6 mb-6 scroll-mt-28">
          <h2 class="flex items-center gap-2 text-base font-bold text-gray-900 mb-1">
            <span class="w-8 h-8 rounded-lg bg-purple-50 border border-purple-100 flex items-center justify-center">
              <Sun :size="16" class="text-purple-600" />
            </span>
            Fase Pertumbuhan
          </h2>
          <p class="text-xs text-gray-400 mb-5 ml-10">Alur fase yang sama dengan roadmap tugas di Kebun Saya</p>

          <!-- Visual flow: Persiapan → ... → Panen (node bisa diklik ->
               langsung melompat ke langkah fase tersebut di atas) -->
          <div class="flex items-stretch gap-1.5 overflow-x-auto pb-2 -mx-1 px-1">
            <template v-for="(group, i) in phaseRanges" :key="group.key">
              <button
                type="button"
                class="flex flex-col items-center text-center min-w-[76px] flex-1 group/fase cursor-pointer rounded-xl py-1 -my-1 transition-colors hover:bg-forest-50/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
                :title="`Lihat langkah fase ${group.label}`"
                @click="scrollToFase(group.key)"
              >
                <div
                  class="w-11 h-11 rounded-full border-2 flex items-center justify-center mb-1.5 transition-all group-hover/fase:scale-110"
                  :class="[
                    group.tasks.length > 0
                      ? 'bg-forest-50 border-forest-300 text-forest-600 group-hover/fase:border-forest-500'
                      : 'bg-gray-50 border-gray-200 text-gray-300 group-hover/fase:border-gray-400',
                    highlightedFase === group.key ? 'ring-2 ring-forest-300 ring-offset-1' : '',
                  ]"
                >
                  <component :is="phaseIcon(group.key)" :size="18" />
                </div>
                <p class="text-[11px] font-bold leading-tight transition-colors" :class="highlightedFase === group.key ? 'text-forest-700' : 'text-gray-700 group-hover/fase:text-forest-600'">{{ group.label }}</p>
                <p v-if="group.startDay" class="text-[9px] text-gray-400 mt-0.5 whitespace-nowrap">
                  H{{ group.startDay }}{{ group.endDay && group.endDay !== group.startDay ? `–${group.endDay}` : '' }}
                </p>
              </button>
              <div v-if="i < phaseRanges.length - 1" class="flex items-center pt-5 shrink-0">
                <ChevronRight :size="14" class="text-gray-300" />
              </div>
            </template>
          </div>

          <div v-if="plant.growth_duration_days" class="flex items-center gap-2 mt-3 p-3 bg-forest-50 border border-forest-100 rounded-xl">
            <FlaskConical :size="14" class="text-forest-600 shrink-0" />
            <p class="text-[11px] text-forest-800 leading-relaxed">
              Total ± <strong>{{ plant.growth_duration_days }} hari</strong> dari tanam sampai panen. Saat tanaman ini ada di Kebun Saya, tugas harian mengikuti fase-fase di atas.
            </p>
          </div>
        </div>

        <!-- ============ ARTIKEL TERKAIT (plant_id di knowledge_articles) ============ -->
        <div v-if="relatedArticles.length > 0" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 sm:p-6 mb-6">
          <h2 class="flex items-center gap-2 text-base font-bold text-gray-900 mb-1">
            <span class="w-8 h-8 rounded-lg bg-forest-50 border border-forest-100 flex items-center justify-center">
              <Newspaper :size="16" class="text-forest-600" />
            </span>
            Artikel Terkait
          </h2>
          <p class="text-xs text-gray-400 mb-4 ml-10">Bacaan praktis seputar tanaman {{ plant.name }}</p>

          <div class="space-y-2">
            <NuxtLink
              v-for="art in relatedArticles"
              :key="art.id"
              :to="`/dashboard/knowledge/${art.id}`"
              class="group flex items-center gap-3 bg-white rounded-xl border border-gray-100 p-3 hover:shadow-md hover:border-forest-200 transition-all"
            >
              <!-- Thumbnail kecil -->
              <div class="w-12 h-12 rounded-lg overflow-hidden shrink-0 bg-gray-100">
                <img
                  v-if="art.image_url"
                  :src="art.image_url"
                  :alt="art.title"
                  class="w-full h-full object-cover"
                  loading="lazy"
                />
                <div v-else class="w-full h-full bg-gradient-to-br from-forest-50 to-emerald-50 flex items-center justify-center">
                  <component :is="getArticleIcon(art.category)" :size="18" class="text-forest-400" />
                </div>
              </div>

              <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-gray-900 group-hover:text-forest-600 transition-colors line-clamp-1">
                  {{ art.title }}
                </p>
                <p class="text-[11px] text-gray-500 line-clamp-1 mt-0.5">{{ art.summary }}</p>
                <span
                  class="inline-flex items-center gap-1 mt-1 px-1.5 py-0.5 rounded text-[9px] font-medium border"
                  :class="KNOWLEDGE_CATEGORIES[art.category]?.bgColor || 'bg-gray-50 text-gray-500 border-gray-200'"
                >
                  {{ KNOWLEDGE_CATEGORIES[art.category]?.label || art.category }}
                </span>
              </div>
              <ChevronRight :size="14" class="text-gray-300 shrink-0 group-hover:text-forest-500 group-hover:translate-x-0.5 transition-all" />
            </NuxtLink>
          </div>
        </div>

        <!-- CTA tanam -->
        <NuxtLink
          to="/dashboard/tambah"
          class="flex items-center justify-center gap-2 px-4 py-3 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors"
        >
          <Sprout :size="16" />
          Tanam {{ plant.name }} di Kebun Saya
        </NuxtLink>
      </template>
    </div>
  </div>
</template>
