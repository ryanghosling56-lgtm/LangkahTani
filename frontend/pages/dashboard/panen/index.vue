<script setup lang="ts">
/**
 * Panen & Prestasi - Riwayat Panen + Achievement
 * ============================================================
 * Fitur HARVEST (additive — menu baru, layout existing tak disentuh):
 *   Tab 1 "Riwayat" : semua record hasil panen (nama tanaman, tanggal,
 *                     jumlah, satuan, kualitas, foto) + filter sederhana
 *                     (Semua | Bulan Ini | Tahun Ini | per tanaman).
 *   Tab 2 "Prestasi": achievement user (terbuka dari aktivitas REAL —
 *                     dievaluasi backend dari data user_crops/harvest).
 * Riwayat panen TETAP tersedia meski tanaman sudah selesai/dihapus —
 * record historis milik user sendiri.
 */
import {
  Wheat,
  Trophy,
  Loader2,
  CalendarDays,
  Trash2,
  ImageIcon,
  AlertCircle,
  Lock,
  Sprout,
  Leaf,
  Award,
  Medal,
  ShoppingBasket,
  BookOpen,
  ChevronDown,
  X,
} from '@lucide/vue'
import type { HarvestRecord, AchievementItem } from '~/composables/useHarvest'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Panen & Prestasi - LangkahTani' })

const client = useSupabaseClient<any>()
const {
  harvests,
  loading,
  fetchHarvests,
  deleteHarvest,
  fetchAchievements,
  achievements,
  achievementsLoading,
} = useHarvest()
const { fetchReadSummary } = useArticleReads()

const authChecked = ref(false)
const activeTab = ref<'riwayat' | 'prestasi'>('riwayat')

// ---- Progress baca artikel (achievement "Rajin Belajar") ----
// null = backend/tabel belum siap -> panel disembunyikan (fitur additive)
const readSummary = ref<Awaited<ReturnType<typeof fetchReadSummary>>>(null)

// ---- Filter riwayat ----
type FilterKey = 'semua' | 'bulan' | 'tahun' | 'tanaman'
const filter = ref<FilterKey>('semua')
const selectedCropId = ref<string>('')
const deletingId = ref<string | null>(null)

const FILTERS: { key: FilterKey; label: string }[] = [
  { key: 'semua', label: 'Semua' },
  { key: 'bulan', label: 'Bulan Ini' },
  { key: 'tahun', label: 'Tahun Ini' },
]

/** Daftar tanaman unik dari record (untuk filter per tanaman) */
const cropOptions = computed(() => {
  const map = new Map<string, string>()
  for (const h of harvests.value) {
    if (h.user_crop_id && !map.has(h.user_crop_id)) {
      map.set(h.user_crop_id, h.plant_name || 'Tanaman')
    }
  }
  return Array.from(map.entries()).map(([id, name]) => ({ id, name }))
})

const filteredHarvests = computed(() => {
  const now = new Date()
  return harvests.value.filter((h) => {
    const d = new Date(h.harvest_date)
    if (filter.value === 'bulan') {
      return d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear()
    }
    if (filter.value === 'tahun') {
      return d.getFullYear() === now.getFullYear()
    }
    if (filter.value === 'tanaman' && selectedCropId.value) {
      return h.user_crop_id === selectedCropId.value
    }
    return true
  })
})

const activeFilterCount = computed(() => {
  let n = 0
  if (filter.value === 'bulan' || filter.value === 'tahun') n++
  if (filter.value === 'tanaman' && selectedCropId.value) n++
  return n
})

function resetFilters() {
  filter.value = 'semua'
  selectedCropId.value = ''
}

function pickFilter(key: FilterKey) {
  filter.value = key
  if (key !== 'tanaman') selectedCropId.value = ''
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('id-ID', {
    day: 'numeric', month: 'long', year: 'numeric',
  })
}

const qualityStyle: Record<string, string> = {
  baik: 'bg-emerald-100 text-emerald-700',
  cukup: 'bg-amber-100 text-amber-700',
  kurang: 'bg-red-100 text-red-700',
}

async function handleDelete(h: HarvestRecord) {
  if (deletingId.value) return
  if (!confirm(`Hapus catatan panen ${h.plant_name || ''} tanggal ${formatDate(h.harvest_date)}?`)) return
  deletingId.value = h.id
  const ok = await deleteHarvest(h.id)
  deletingId.value = null
}

// ---- Achievement: ikon dinamis dari nama ikon di master ----
const ICON_MAP: Record<string, any> = {
  Sprout, Award, Wheat, ShoppingBasket, Leaf, Medal, BookOpen, Trophy,
}

function achievementIcon(icon: string) {
  return ICON_MAP[icon] || Award
}

// Total statistik ringkas
const totalQuantity = computed(() =>
  filteredHarvests.value.reduce((sum, h) => sum + Number(h.quantity || 0), 0)
)
const unlockedCount = computed(() => achievements.value.filter(a => a.unlocked).length)

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }

  const [isOnboarded, , , summary] = await Promise.all([
    useOnboardingStatus().checkOnboardingStatus(),
    fetchHarvests(),
    fetchAchievements(),
    fetchReadSummary(),
  ])
  readSummary.value = summary
  if (!isOnboarded) { await navigateTo('/onboarding'); return }
  authChecked.value = true
})
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-5xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading awal -->
      <div v-if="loading && !authChecked" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat panen & prestasi...</p>
        </div>
      </div>

      <template v-else>
        <!-- Header -->
        <div class="mb-6">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Panen & Prestasi</h1>
          <p class="text-sm text-gray-500 mt-1">
            Riwayat hasil panen dan pencapaian perjalanan bertani Anda
          </p>
        </div>

        <!-- Tabs -->
        <div
          class="inline-flex items-center gap-1 p-1 bg-gray-100 rounded-xl mb-5"
          role="tablist"
          aria-label="Tab panen dan prestasi"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'riwayat'"
            class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-all"
            :class="activeTab === 'riwayat' ? 'bg-white text-forest-700 shadow-sm' : 'text-gray-500 hover:text-gray-700'"
            @click="activeTab = 'riwayat'"
          >
            <Wheat :size="14" />
            Riwayat Panen
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'prestasi'"
            class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold transition-all"
            :class="activeTab === 'prestasi' ? 'bg-white text-forest-700 shadow-sm' : 'text-gray-500 hover:text-gray-700'"
            @click="activeTab = 'prestasi'"
          >
            <Trophy :size="14" />
            Prestasi
            <span
              class="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-bold"
              :class="activeTab === 'prestasi' ? 'bg-amber-100 text-amber-700' : 'bg-gray-200 text-gray-500'"
            >
              {{ unlockedCount }}
            </span>
          </button>
        </div>

        <!-- ==================== TAB RIWAYAT ==================== -->
        <div v-if="activeTab === 'riwayat'">
          <!-- Filter bar -->
          <div class="flex items-center gap-2 flex-wrap mb-4">
            <button
              v-for="f in FILTERS"
              :key="f.key"
              type="button"
              class="px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors"
              :class="filter === f.key
                ? 'bg-forest-600 border-forest-600 text-white'
                : 'bg-white border-gray-200 text-gray-600 hover:border-forest-300'"
              @click="pickFilter(f.key)"
            >
              {{ f.label }}
            </button>

            <!-- Filter per tanaman -->
            <div v-if="cropOptions.length > 0" class="relative">
              <select
                v-model="selectedCropId"
                class="appearance-none pl-3 pr-8 py-1.5 rounded-lg text-xs font-semibold border bg-white transition-colors focus:outline-none focus:ring-2 focus:ring-forest-500"
                :class="filter === 'tanaman' && selectedCropId
                  ? 'border-forest-600 text-forest-700'
                  : 'border-gray-200 text-gray-600'"
                @change="filter = 'tanaman'"
              >
                <option value="">Semua Tanaman</option>
                <option v-for="opt in cropOptions" :key="opt.id" :value="opt.id">
                  {{ opt.name }}
                </option>
              </select>
              <ChevronDown :size="12" class="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none" />
            </div>

            <!-- Reset filter (aktif saat filter digabung) -->
            <button
              v-if="activeFilterCount > 0"
              type="button"
              class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold text-red-600 bg-red-50 border border-red-200 hover:bg-red-100 transition-colors"
              @click="resetFilters"
            >
              <X :size="12" />
              Reset ({{ activeFilterCount }})
            </button>
          </div>

          <!-- Statistik ringkas -->
          <div v-if="filteredHarvests.length > 0" class="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-5">
            <div class="bg-white rounded-xl border border-gray-100 p-3.5 shadow-sm">
              <p class="text-[10px] text-gray-400 uppercase font-semibold">Total Panen</p>
              <p class="text-xl font-bold text-forest-700 mt-0.5">{{ filteredHarvests.length }}</p>
            </div>
            <div class="bg-white rounded-xl border border-gray-100 p-3.5 shadow-sm">
              <p class="text-[10px] text-gray-400 uppercase font-semibold">Total Hasil</p>
              <p class="text-xl font-bold text-forest-700 mt-0.5">
                {{ totalQuantity.toLocaleString('id-ID', { maximumFractionDigits: 1 }) }}
                <span class="text-xs font-semibold text-gray-400">unit</span>
              </p>
            </div>
            <div class="bg-white rounded-xl border border-gray-100 p-3.5 shadow-sm col-span-2 sm:col-span-1">
              <p class="text-[10px] text-gray-400 uppercase font-semibold">Jenis Tanaman</p>
              <p class="text-xl font-bold text-forest-700 mt-0.5">{{ cropOptions.length }}</p>
            </div>
          </div>

          <!-- Loading -->
          <div v-if="loading" class="flex items-center justify-center py-16">
            <Loader2 :size="22" class="text-forest-600 animate-spin" />
          </div>

          <!-- Empty -->
          <div v-else-if="filteredHarvests.length === 0" class="flex flex-col items-center justify-center py-16">
            <div class="w-16 h-16 bg-forest-50 rounded-2xl flex items-center justify-center mb-4">
              <Wheat :size="28" class="text-forest-400" />
            </div>
            <h3 class="text-sm font-bold text-gray-700 mb-1">
              {{ activeFilterCount > 0 ? 'Tidak Ada Hasil untuk Filter Ini' : 'Belum Ada Riwayat Panen' }}
            </h3>
            <p class="text-xs text-gray-500 text-center max-w-xs">
              {{
                activeFilterCount > 0
                  ? 'Coba ubah atau reset filter untuk melihat catatan panen lainnya.'
                  : 'Saat tanaman Anda siap, buka Kebun Saya dan pilih \"Panen Sekarang\" untuk mencatat hasilnya.'
              }}
            </p>
          </div>

          <!-- List record -->
          <div v-else class="space-y-3">
            <div
              v-for="h in filteredHarvests"
              :key="h.id"
              class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden"
            >
              <div class="flex items-stretch">
                <!-- Foto (jika ada) -->
                <div class="w-24 sm:w-32 shrink-0 bg-forest-50">
                  <img
                    v-if="h.photo_url"
                    :src="h.photo_url"
                    :alt="`Hasil panen ${h.plant_name || ''}`"
                    loading="lazy"
                    class="w-full h-full object-cover"
                  />
                  <div v-else class="w-full h-full flex items-center justify-center">
                    <ImageIcon :size="22" class="text-forest-300" />
                  </div>
                </div>

                <!-- Info -->
                <div class="flex-1 min-w-0 p-3.5">
                  <div class="flex items-start justify-between gap-2">
                    <div class="min-w-0">
                      <p class="text-sm font-bold text-gray-900 truncate">
                        {{ h.plant_name || 'Tanaman' }}
                      </p>
                      <p class="text-[11px] text-gray-400 flex items-center gap-1 mt-0.5">
                        <CalendarDays :size="11" />
                        {{ formatDate(h.harvest_date) }}
                      </p>
                    </div>
                    <span
                      class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold shrink-0"
                      :class="qualityStyle[h.quality] || 'bg-gray-100 text-gray-600'"
                    >
                      {{ h.quality }}
                    </span>
                  </div>

                  <div class="flex items-center gap-2 mt-2">
                    <span class="text-lg font-bold text-forest-700">
                      {{ Number(h.quantity).toLocaleString('id-ID', { maximumFractionDigits: 1 }) }}
                    </span>
                    <span class="text-xs font-semibold text-gray-500">{{ h.unit }}</span>
                  </div>

                  <p v-if="h.notes" class="text-xs text-gray-500 mt-1.5 line-clamp-2">{{ h.notes }}</p>

                  <div class="flex items-center justify-between mt-2">
                    <p v-if="h.planted_at" class="text-[10px] text-gray-400">
                      Tanam: {{ formatDate(h.planted_at) }}
                    </p>
                    <div class="ml-auto flex items-center gap-1.5">
                      <!-- Tanam Lagi: lifecycle BARU via flow Tambah Tanaman existing
                           (preselect jenis tanaman), tanaman lama tetap di riwayat -->
                      <NuxtLink
                        v-if="h.plant_id"
                        :to="`/dashboard/tambah?tanamLagi=${h.plant_id}`"
                        class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-forest-700 bg-forest-50 border border-forest-200 hover:bg-forest-100 transition-colors"
                        title="Tanam jenis ini lagi (lifecycle baru)"
                      >
                        <Sprout :size="11" />
                        Tanam Lagi
                      </NuxtLink>
                      <button
                        type="button"
                        :disabled="deletingId === h.id"
                        class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-red-600 bg-red-50 border border-red-200 hover:bg-red-100 transition-colors disabled:opacity-50"
                        title="Hapus catatan panen ini"
                        @click="handleDelete(h)"
                      >
                        <Loader2 v-if="deletingId === h.id" :size="11" class="animate-spin" />
                        <Trash2 v-else :size="11" />
                        Hapus
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- ==================== TAB PRESTASI ==================== -->
        <div v-else>
          <!-- Progress baca artikel (Rajin Belajar) — sembunyi bila backend belum siap -->
          <div
            v-if="readSummary && readSummary.next_target > 0"
            class="mb-3 rounded-2xl border border-forest-100 bg-gradient-to-br from-forest-50 to-emerald-50 p-4"
          >
            <div class="flex items-center justify-between gap-3 mb-2">
              <p class="text-sm font-bold text-forest-800 flex items-center gap-1.5">
                <BookOpen :size="15" />
                Rajin Belajar
              </p>
              <p class="text-xs font-semibold text-forest-700">
                {{ readSummary.total }}/{{ readSummary.next_target }} artikel dibaca
              </p>
            </div>
            <div class="h-2 rounded-full bg-white/70 overflow-hidden">
              <div
                class="h-full rounded-full bg-gradient-to-r from-forest-500 to-emerald-500 transition-all"
                :style="{ width: Math.min(100, (readSummary.total / readSummary.next_target) * 100) + '%' }"
              />
            </div>
            <p class="text-[11px] text-forest-600 mt-2">
              Baca {{ readSummary.next_target - readSummary.total }} artikel pengetahuan lagi untuk membuka achievement ini.
            </p>
          </div>

          <div v-if="achievementsLoading" class="flex items-center justify-center py-16">
            <Loader2 :size="22" class="text-forest-600 animate-spin" />
          </div>

          <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div
              v-for="a in achievements"
              :key="a.id"
              class="rounded-2xl border p-4 transition-all relative overflow-hidden"
              :class="a.unlocked
                ? 'bg-gradient-to-br from-amber-50 to-yellow-50 border-amber-200'
                : 'bg-gray-50 border-gray-100'"
            >
              <div class="flex items-start gap-3">
                <!-- Ikon achievement -->
                <div
                  class="w-12 h-12 rounded-xl flex items-center justify-center shrink-0"
                  :class="a.unlocked
                    ? 'bg-gradient-to-br from-amber-400 to-yellow-500 shadow-sm'
                    : 'bg-gray-200'"
                >
                  <component
                    :is="achievementIcon(a.icon)"
                    :size="22"
                    :class="a.unlocked ? 'text-white' : 'text-gray-400'"
                  />
                </div>
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-1.5">
                    <p
                      class="text-sm font-bold truncate"
                      :class="a.unlocked ? 'text-gray-900' : 'text-gray-500'"
                    >
                      {{ a.name }}
                    </p>
                    <Lock v-if="!a.unlocked" :size="12" class="text-gray-400 shrink-0" />
                  </div>
                  <p class="text-xs mt-0.5" :class="a.unlocked ? 'text-gray-600' : 'text-gray-400'">
                    {{ a.description }}
                  </p>
                  <p
                    v-if="a.unlocked && a.unlocked_at"
                    class="text-[10px] font-semibold text-amber-700 mt-1.5"
                  >
                    🎉 Terbuka {{ formatDate(a.unlocked_at) }}
                  </p>
                  <p v-else-if="!a.unlocked" class="text-[10px] text-gray-400 mt-1.5">
                    Target: {{ a.target }} {{ a.condition_type === 'harvest_count' ? 'panen' : a.condition_type === 'active_crops' ? 'tanaman aktif' : a.condition_type === 'articles_read' ? 'artikel dibaca' : 'kali' }}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>
