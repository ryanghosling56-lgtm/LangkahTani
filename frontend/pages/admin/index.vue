<script setup lang="ts">
/**
 * Admin - Dashboard
 * Overview stats + recent content.
 */
import {
  BookOpen,
  Sprout,
  ListChecks,
  Settings,
  Users,
  Scissors,
  Activity,
  ArrowRight,
  Loader2,
  RefreshCw,
  Megaphone,
  Crown,
  MessageSquare,
} from '@lucide/vue'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Dashboard Admin - LangkahTani' })

const { fetchStats, showToast } = useAdmin()

const loading = ref(true)
const stats = ref<any>(null)

const statCards = computed(() => [
  {
    label: 'Artikel Pengetahuan',
    value: stats.value?.stats?.articles?.total ?? 0,
    sub: `${stats.value?.stats?.articles?.published ?? 0} terbit • ${stats.value?.stats?.articles?.draft ?? 0} draft`,
    icon: BookOpen,
    color: 'bg-blue-50 text-blue-600',
    href: '/admin/knowledge/artikel',
  },
  {
    label: 'Tanaman',
    value: stats.value?.stats?.plants?.total ?? 0,
    sub: 'master_plants',
    icon: Sprout,
    color: 'bg-emerald-50 text-emerald-600',
    href: '/admin/plants',
  },
  {
    label: 'Tugas Tanaman',
    value: stats.value?.stats?.tasks?.total ?? 0,
    sub: 'Templates per tahapan',
    icon: ListChecks,
    color: 'bg-amber-50 text-amber-600',
    href: '/admin/tasks',
  },
  {
    label: 'Modul Settings',
    value: stats.value?.stats?.settings?.total ?? 0,
    sub: 'Konten pengaturan dinamis',
    icon: Settings,
    color: 'bg-purple-50 text-purple-600',
    href: '/admin/settings',
  },
  {
    label: 'Review & Rating',
    value: stats.value?.stats?.feedback?.total ?? 0,
    sub: `${stats.value?.stats?.feedback?.published ?? 0} dipublikasi • ${stats.value?.stats?.feedback?.pending_review ?? 0} menunggu`,
    icon: MessageSquare,
    color: 'bg-forest-50 text-forest-600',
    href: '/admin/feedback',
  },
])

const secondaryCards = computed(() => [
  {
    label: 'Pengguna',
    value: stats.value?.stats?.users?.total ?? 0,
    sub: `+${stats.value?.stats?.users?.new_7d ?? 0} baru 7 hari`,
    icon: Users,
    color: 'text-gray-500',
    href: '/admin/users',
  },
  {
    label: 'Kebun Aktif',
    value: stats.value?.stats?.crops?.active ?? 0,
    sub: `${stats.value?.stats?.crops?.paused ?? 0} dijeda • ${stats.value?.stats?.crops?.harvested ?? 0} panen`,
    icon: Sprout,
    color: 'text-forest-500',
    href: '/admin/users',
  },
  {
    label: 'Health Scan',
    value: stats.value?.stats?.scans?.total ?? 0,
    sub: `${stats.value?.stats?.scans?.last_7d ?? 0} dalam 7 hari`,
    icon: Activity,
    color: 'text-purple-500',
    href: '/admin',
  },
  {
    label: 'Review & Rating',
    value: stats.value?.stats?.feedback?.total ?? 0,
    sub: `${stats.value?.stats?.feedback?.published ?? 0} publikasi • ${stats.value?.stats?.feedback?.pending_review ?? 0} menunggu`,
    icon: MessageSquare,
    color: 'text-forest-500',
    href: '/admin/feedback',
  },
])

const topPlants = computed(() => stats.value?.top_plants || [])
const latestAnnouncement = computed(() => stats.value?.latest_announcement || null)
const activeAnnouncementCount = computed(() => stats.value?.stats?.announcements?.active ?? 0)

async function loadStats() {
  loading.value = true
  try {
    stats.value = await fetchStats()
    if (!stats.value) {
      showToast('Gagal memuat statistik. Pastikan backend berjalan.', 'error')
    }
  } finally {
    loading.value = false
  }
}

onMounted(loadStats)

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}
</script>

<template>
  <div class="max-w-6xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Dashboard Admin</h1>
        <p class="text-sm text-gray-500 mt-1">Ringkasan konten dan aktivitas LangkahTani</p>
      </div>
      <button
        type="button"
        class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium text-forest-600 bg-forest-50 hover:bg-forest-100 transition-colors"
        @click="loadStats"
      >
        <RefreshCw :size="13" :class="loading ? 'animate-spin' : ''" />
        Muat Ulang
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-24">
      <Loader2 :size="26" class="text-forest-600 animate-spin" />
    </div>

    <template v-else>
      <!-- Primary stat cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <NuxtLink
          v-for="card in statCards"
          :key="card.label"
          :to="card.href"
          class="bg-white rounded-2xl border border-gray-100 p-5 shadow-sm hover:shadow-md hover:border-forest-200 transition-all group"
        >
          <div class="flex items-start justify-between">
            <div class="w-10 h-10 rounded-xl flex items-center justify-center" :class="card.color">
              <component :is="card.icon" :size="20" />
            </div>
            <ArrowRight :size="15" class="text-gray-300 group-hover:text-forest-500 group-hover:translate-x-0.5 transition-all" />
          </div>
          <p class="text-2xl font-display font-bold text-gray-900 mt-3">{{ card.value }}</p>
          <p class="text-sm font-semibold text-gray-700">{{ card.label }}</p>
          <p class="text-[11px] text-gray-400 mt-0.5">{{ card.sub }}</p>
        </NuxtLink>
      </div>

      <!-- Secondary stats (link ke halaman terkait) -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
        <NuxtLink
          v-for="card in secondaryCards"
          :key="card.label"
          :to="card.href"
          class="bg-white rounded-2xl border border-gray-100 p-4 shadow-sm flex items-center gap-3 hover:border-forest-200 hover:shadow-md transition-all group"
        >
          <div class="w-9 h-9 rounded-xl bg-gray-50 flex items-center justify-center shrink-0">
            <component :is="card.icon" :size="17" :class="card.color" />
          </div>
          <div class="flex-1 min-w-0">
            <p class="text-lg font-display font-bold text-gray-900 leading-tight">{{ card.value }}</p>
            <p class="text-[11px] text-gray-500 font-medium">{{ card.label }}</p>
            <p class="text-[10px] text-gray-400">{{ card.sub }}</p>
          </div>
          <ArrowRight :size="13" class="text-gray-300 group-hover:text-forest-500 transition-colors shrink-0" />
        </NuxtLink>
      </div>

      <!-- Announcement status + Top plants row -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-8">
        <!-- Status pengumuman -->
        <NuxtLink
          to="/admin/announcements"
          class="rounded-2xl border p-4 shadow-sm transition-all hover:shadow-md group flex items-center gap-3"
          :class="activeAnnouncementCount > 0
            ? 'bg-amber-50 border-amber-200'
            : 'bg-white border-gray-100 hover:border-forest-200'"
        >
          <div
            class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0"
            :class="activeAnnouncementCount > 0 ? 'bg-amber-100 text-amber-600' : 'bg-gray-100 text-gray-400'"
          >
            <Megaphone :size="17" />
          </div>
          <div class="flex-1 min-w-0">
            <p class="text-sm font-bold" :class="activeAnnouncementCount > 0 ? 'text-amber-800' : 'text-gray-700'">
              {{ activeAnnouncementCount > 0
                ? `${activeAnnouncementCount} pengumuman aktif tampil di user`
                : 'Tidak ada pengumuman aktif' }}
            </p>
            <p v-if="latestAnnouncement" class="text-[11px] text-amber-700/80 truncate mt-0.5">
              "{{ latestAnnouncement.title }}" - {{ latestAnnouncement.type }}
            </p>
            <p v-else class="text-[11px] text-gray-400 mt-0.5">Kirim maintenance/info lewat Notifikasi Manual</p>
          </div>
          <ArrowRight :size="13" class="text-amber-400 group-hover:translate-x-0.5 transition-all shrink-0" />
        </NuxtLink>

        <!-- Top plants -->
        <div class="bg-white rounded-2xl border border-gray-100 p-4 shadow-sm">
          <div class="flex items-center justify-between mb-2.5">
            <div class="flex items-center gap-2">
              <Crown :size="15" class="text-amber-500" />
              <p class="text-xs font-bold text-gray-700">Tanaman Terpopuler</p>
            </div>
            <NuxtLink to="/admin/plants" class="text-[11px] font-medium text-forest-600 hover:text-forest-500">Kelola</NuxtLink>
          </div>
          <div v-if="topPlants.length === 0" class="py-3 text-center text-[11px] text-gray-400">
            Belum ada data penanaman
          </div>
          <div v-else class="space-y-1.5">
            <div
              v-for="(tp, i) in topPlants.slice(0, 4)"
              :key="tp.plant_id"
              class="flex items-center gap-2"
            >
              <span class="w-5 text-[10px] font-bold text-gray-400">#{{ Number(i) + 1 }}</span>
              <span class="flex-1 text-xs font-medium text-gray-700 truncate">{{ tp.name }}</span>
              <div class="w-16 h-1.5 bg-gray-100 rounded-full overflow-hidden shrink-0">
                <div
                  class="h-full bg-forest-400 rounded-full"
                  :style="{ width: `${Math.round((tp.count / topPlants[0].count) * 100)}%` }"
                />
              </div>
              <span class="text-[10px] font-semibold text-forest-600 w-8 text-right">{{ tp.count }}x</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Recent content -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <!-- Recent articles -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <div class="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
            <h2 class="text-sm font-bold text-gray-900">Artikel Terbaru</h2>
            <NuxtLink to="/admin/knowledge/artikel" class="text-xs font-medium text-forest-600 hover:text-forest-500">
              Lihat semua
            </NuxtLink>
          </div>
          <div class="divide-y divide-gray-50">
            <div v-if="stats?.recent?.articles?.length === 0" class="px-5 py-8 text-center text-sm text-gray-400">
              Belum ada artikel
            </div>
            <NuxtLink
              v-for="article in stats?.recent?.articles || []"
              :key="article.id"
              :to="`/admin/knowledge/${article.id}`"
              class="px-5 py-3 flex items-center gap-3 hover:bg-gray-50 transition-colors"
            >
              <div class="w-8 h-8 rounded-lg bg-blue-50 flex items-center justify-center shrink-0">
                <BookOpen :size="14" class="text-blue-600" />
              </div>
          <div class="flex-1 min-w-0">
            <p class="text-sm font-medium text-gray-800 truncate">{{ article.title }}</p>
            <p class="text-[11px] text-gray-400 capitalize">{{ article.category?.replace('_', ' & ') }} • {{ formatDate(article.created_at) }}</p>
          </div>
              <span
                class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold"
                :class="article.status === 'published' ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-500'"
              >
                {{ article.status === 'published' ? 'Terbit' : 'Draft' }}
              </span>
            </NuxtLink>
          </div>
        </div>

        <!-- Recent plants -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <div class="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
            <h2 class="text-sm font-bold text-gray-900">Tanaman Terbaru</h2>
            <NuxtLink to="/admin/plants" class="text-xs font-medium text-forest-600 hover:text-forest-500">
              Lihat semua
            </NuxtLink>
          </div>
          <div class="divide-y divide-gray-50">
            <div v-if="stats?.recent?.plants?.length === 0" class="px-5 py-8 text-center text-sm text-gray-400">
              Belum ada tanaman
            </div>
            <NuxtLink
              v-for="plant in stats?.recent?.plants || []"
              :key="plant.id"
              :to="`/admin/plants/${plant.id}`"
              class="px-5 py-3 flex items-center gap-3 hover:bg-gray-50 transition-colors"
            >
              <div class="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center shrink-0">
                <Sprout :size="14" class="text-emerald-600" />
              </div>
              <div class="flex-1 min-w-0">
                <p class="text-sm font-medium text-gray-800 truncate">{{ plant.name }}</p>
                <p class="text-[11px] text-gray-400 capitalize">{{ plant.category }} • {{ formatDate(plant.created_at) }}</p>
              </div>
              <span
                class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold"
                :class="plant.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-500'"
              >
                {{ plant.is_active ? 'Aktif' : 'Nonaktif' }}
              </span>
            </NuxtLink>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>