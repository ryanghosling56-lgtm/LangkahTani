<script setup lang="ts">
/**
 * Admin - Review & Rating Management
 * ==================================
 * Mengelola feedback, rating, dan komentar pengguna serta memilih ulasan
 * yang layak ditampilkan di landing page.
 *
 * Alur status (dipaksakan backend):
 *   pending --setujui--> approved --publikasikan--> published --sembunyikan--> hidden
 *   status apa pun (kecuali rejected) --tolak--> rejected
 *
 * Admin yang memutuskan ulasan mana yang tampil di landing page; tidak ada
 * checkbox persetujuan dari pengguna.
 */
import {
  MessageSquare,
  Star,
  CheckCircle,
  Loader2,
  Info,
  Flag,
  Eye,
  EyeOff,
  Search,
  AlertCircle,
  RefreshCw,
  X,
} from '@lucide/vue'
import { useAdmin } from '~/composables/useAdmin'

type FeedbackStatus = 'pending' | 'approved' | 'published' | 'hidden' | 'rejected'

interface FeedbackRow {
  id: string
  user_id: string
  display_name: string
  rating: number
  category: string
  comment: string | null
  status: FeedbackStatus
  published_at: string | null
  created_at: string | null
}

interface FeedbackSummary {
  pending: number
  approved: number
  published: number
  hidden: number
  rejected: number
}

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Review & Rating - Admin LangkahTani' })

const { showToast } = useAdmin()
const client = useSupabaseClient()

const feedbacks = ref<FeedbackRow[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const expandedId = ref<string | null>(null)

// Filter & pagination state
const statusFilter = ref<'all' | FeedbackStatus>('all')
const ratingFilter = ref<number | null>(null)
const categoryFilter = ref<string | null>(null)
const searchQuery = ref('')
const currentPage = ref(1)
const perPage = ref(20)
const totalItems = ref(0)
const totalPages = ref(1)

// Jumlah seluruh feedback per status (dari server, bukan hanya halaman ini)
const summary = ref<FeedbackSummary>({
  pending: 0,
  approved: 0,
  published: 0,
  hidden: 0,
  rejected: 0,
})

const SUMMARY_CARDS: Array<{ key: keyof FeedbackSummary; label: string; color: string }> = [
  { key: 'pending', label: 'Menunggu', color: 'text-amber-600' },
  { key: 'approved', label: 'Disetujui', color: 'text-forest-600' },
  { key: 'published', label: 'Dipublikasi', color: 'text-emerald-600' },
  { key: 'hidden', label: 'Disembunyikan', color: 'text-gray-500' },
  { key: 'rejected', label: 'Ditolak', color: 'text-red-600' },
]

const STATUS_OPTIONS: Array<{ value: 'all' | FeedbackStatus; label: string }> = [
  { value: 'all', label: 'Semua Status' },
  { value: 'pending', label: 'Menunggu' },
  { value: 'approved', label: 'Disetujui' },
  { value: 'published', label: 'Dipublikasi' },
  { value: 'hidden', label: 'Disembunyikan' },
  { value: 'rejected', label: 'Ditolak' },
]

const RATING_OPTIONS: Array<{ value: number | null; label: string }> = [
  { value: null, label: 'Semua Rating' },
  { value: 1, label: '1 Bintang' },
  { value: 2, label: '2 Bintang' },
  { value: 3, label: '3 Bintang' },
  { value: 4, label: '4 Bintang' },
  { value: 5, label: '5 Bintang' },
]

const CATEGORY_OPTIONS = [
  { value: 'umum', label: 'Umum' },
  { value: 'pujian', label: 'Pujian' },
  { value: 'saran', label: 'Saran' },
  { value: 'keluhan', label: 'Keluhan' },
  { value: 'bug', label: 'Bug' },
]

const hasFilters = computed(
  () =>
    statusFilter.value !== 'all' ||
    ratingFilter.value !== null ||
    categoryFilter.value !== null ||
    !!searchQuery.value.trim(),
)

const STATUS_LABELS: Record<FeedbackStatus, string> = {
  pending: 'Menunggu',
  approved: 'Disetujui',
  published: 'Dipublikasi',
  hidden: 'Disembunyikan',
  rejected: 'Ditolak',
}

const STATUS_CLASSES: Record<FeedbackStatus, string> = {
  pending: 'bg-amber-50 text-amber-700',
  approved: 'bg-forest-50 text-forest-700',
  published: 'bg-emerald-50 text-emerald-700',
  hidden: 'bg-gray-100 text-gray-600',
  rejected: 'bg-red-50 text-red-600',
}

const CATEGORY_CLASSES: Record<string, string> = {
  umum: 'bg-gray-100 text-gray-600',
  pujian: 'bg-emerald-50 text-emerald-700',
  saran: 'bg-amber-50 text-amber-700',
  keluhan: 'bg-red-50 text-red-600',
  bug: 'bg-orange-50 text-orange-700',
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleDateString('id-ID', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

async function authHeaders(): Promise<Record<string, string> | null> {
  const { data } = await client.auth.getSession()
  const token = data.session?.access_token
  return token ? { Authorization: `Bearer ${token}` } : null
}

async function loadFeedbacks() {
  loading.value = true
  error.value = null

  try {
    const headers = await authHeaders()
    if (!headers) {
      error.value = 'Sesi login berakhir. Silakan masuk ulang.'
      feedbacks.value = []
      return
    }

    const config = useRuntimeConfig()
    const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'

    // Hanya kirim filter yang terisi — nilai kosong membuat backend
    // memfilter status='' / gagal mem-parse rating sebagai integer.
    const query: Record<string, string | number> = {
      page: currentPage.value,
      per_page: perPage.value,
    }
    if (statusFilter.value !== 'all') query.status = statusFilter.value
    if (ratingFilter.value !== null) query.rating = ratingFilter.value
    if (categoryFilter.value) query.category = categoryFilter.value
    if (searchQuery.value.trim()) query.search = searchQuery.value.trim()

    const res = await $fetch<{
      success: boolean
      data: FeedbackRow[]
      total: number
      total_pages: number
      summary?: FeedbackSummary
    }>(`${backendUrl}/api/v1/admin/feedback`, { headers, query })

    if (res?.success && Array.isArray(res.data)) {
      feedbacks.value = res.data
      totalItems.value = res.total ?? res.data.length
      totalPages.value = res.total_pages || 1
      if (res.summary) summary.value = { ...summary.value, ...res.summary }
    } else {
      throw new Error('Respons server tidak valid')
    }
  } catch (e: any) {
    console.error('[LangkahTani] Load feedback error:', e)
    error.value =
      e?.data?.detail || e?.response?._data?.detail || e?.message || 'Gagal memuat feedback'
    feedbacks.value = []
  } finally {
    loading.value = false
  }
}

function toggleDetail(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

function resetFilters() {
  statusFilter.value = 'all'
  ratingFilter.value = null
  categoryFilter.value = null
  searchQuery.value = ''
}

function goToPage(page: number) {
  if (page < 1 || page > totalPages.value || page === currentPage.value) return
  currentPage.value = page
  loadFeedbacks()
}

/** PATCH /api/v1/admin/feedback/{id} — status divalidasi juga di backend. */
async function updateStatus(id: string, status: FeedbackStatus): Promise<boolean> {
  try {
    const headers = await authHeaders()
    if (!headers) {
      showToast('Sesi login berakhir. Silakan masuk ulang.', 'error')
      return false
    }

    const config = useRuntimeConfig()
    const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'

    await $fetch(`${backendUrl}/api/v1/admin/feedback/${id}`, {
      method: 'PATCH',
      headers,
      body: { status },
    })
    return true
  } catch (e: any) {
    const detail = e?.data?.detail || e?.response?._data?.detail || e?.message
    showToast(detail || 'Gagal memperbarui status feedback', 'error')
    return false
  }
}

async function approveFeedback(feedback: FeedbackRow) {
  if (!window.confirm(`Setujui ulasan dari ${feedback.display_name || 'pengguna ini'}?`)) return
  if (await updateStatus(feedback.id, 'approved')) {
    showToast('Ulasan disetujui. Kini bisa ditampilkan di landing page.', 'success')
    await loadFeedbacks()
  }
}

async function publishFeedback(feedback: FeedbackRow) {
  const ok = window.confirm(
    `Tampilkan ulasan dari ${feedback.display_name || 'pengguna ini'} di landing page?`,
  )
  if (!ok) return
  if (await updateStatus(feedback.id, 'published')) {
    showToast('Ulasan dipublikasikan ke landing page.', 'success')
    await loadFeedbacks()
  }
}

async function hideFeedback(feedback: FeedbackRow) {
  const ok = window.confirm(
    `Sembunyikan ulasan dari ${feedback.display_name || 'pengguna ini'} dari landing page?`,
  )
  if (!ok) return
  if (await updateStatus(feedback.id, 'hidden')) {
    showToast('Ulasan disembunyikan dari landing page.', 'success')
    await loadFeedbacks()
  }
}

async function rejectFeedback(feedback: FeedbackRow) {
  const ok = window.confirm(
    `Tandai ulasan dari ${feedback.display_name || 'pengguna ini'} sebagai ditolak?`,
  )
  if (!ok) return
  if (await updateStatus(feedback.id, 'rejected')) {
    showToast('Ulasan ditolak.', 'success')
    await loadFeedbacks()
  }
}

// Perubahan filter -> kembali ke halaman 1, lalu muat ulang (debounce agar
// mengetik di kolom pencarian tidak membanjiri backend).
let filterTimer: ReturnType<typeof setTimeout> | null = null
watch([statusFilter, ratingFilter, categoryFilter, searchQuery], () => {
  currentPage.value = 1
  if (filterTimer) clearTimeout(filterTimer)
  filterTimer = setTimeout(loadFeedbacks, 350)
})

onBeforeUnmount(() => {
  if (filterTimer) clearTimeout(filterTimer)
})

onMounted(loadFeedbacks)
</script>

<template>
  <div class="p-4 lg:p-8 max-w-6xl mx-auto">
    <!-- Header -->
    <div class="flex items-start justify-between gap-3 mb-6">
      <div class="min-w-0">
        <h1 class="text-xl lg:text-2xl font-display font-bold text-charcoal flex items-center gap-2">
          <MessageSquare :size="22" class="text-forest-600 shrink-0" />
          Review &amp; Rating
        </h1>
        <p class="text-sm text-gray-500 mt-1 max-w-2xl">
          Kelola feedback pengguna dan pilih ulasan yang tampil di bagian
          "Apa Kata Pengguna?" pada landing page.
        </p>
      </div>
      <button
        type="button"
        class="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-forest-700 bg-forest-50 hover:bg-forest-100 transition-colors shrink-0 disabled:opacity-60"
        :disabled="loading"
        @click="loadFeedbacks"
      >
        <RefreshCw :size="14" :class="loading ? 'animate-spin' : ''" />
        <span class="hidden sm:inline">Muat Ulang</span>
      </button>
    </div>

    <!-- Ringkasan status (seluruh feedback, bukan hanya halaman ini) -->
    <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 sm:gap-3 mb-5">
      <div
        v-for="card in SUMMARY_CARDS"
        :key="card.key"
        class="bg-white rounded-xl border border-gray-100 px-4 py-3"
      >
        <p class="text-xl font-bold leading-none" :class="card.color">
          {{ summary[card.key] }}
        </p>
        <p class="text-[11px] text-gray-500 mt-1.5">{{ card.label }}</p>
      </div>
    </div>

    <!-- Filter bar -->
    <div class="bg-white rounded-2xl border border-gray-100 p-3 sm:p-4 mb-5">
      <div class="flex flex-col lg:flex-row gap-2.5">
        <div class="relative flex-1">
          <Search :size="15" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            id="feedback-search"
            v-model="searchQuery"
            type="search"
            placeholder="Cari nama atau komentar..."
            class="w-full pl-9 pr-3 py-2.5 rounded-xl border border-gray-200 text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
          >
        </div>

        <select
          v-model="statusFilter"
          aria-label="Filter status"
          class="px-3 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
        >
          <option v-for="f in STATUS_OPTIONS" :key="f.value" :value="f.value">
            {{ f.label }}
          </option>
        </select>

        <select
          v-model="ratingFilter"
          aria-label="Filter rating"
          class="px-3 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
        >
          <option v-for="f in RATING_OPTIONS" :key="String(f.value)" :value="f.value">
            {{ f.label }}
          </option>
        </select>

        <select
          v-model="categoryFilter"
          aria-label="Filter kategori"
          class="px-3 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
        >
          <option :value="null">Semua Kategori</option>
          <option v-for="f in CATEGORY_OPTIONS" :key="f.value" :value="f.value">
            {{ f.label }}
          </option>
        </select>

        <button
          v-if="hasFilters"
          type="button"
          class="inline-flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-100 transition-colors shrink-0"
          @click="resetFilters"
        >
          <X :size="15" />
          Reset
        </button>
      </div>

      <div class="flex items-center justify-between gap-3 mt-3">
        <p class="text-xs text-gray-500">
          Menampilkan {{ feedbacks.length }} dari {{ totalItems }} feedback
          <span v-if="hasFilters"> · terfilter</span>
        </p>
        <span v-if="loading && feedbacks.length" class="inline-flex items-center gap-1 text-xs text-forest-600">
          <Loader2 :size="12" class="animate-spin" />
          Memuat...
        </span>
      </div>
    </div>

    <!-- Loading awal -->
    <div v-if="loading && feedbacks.length === 0" class="flex items-center justify-center py-20">
      <Loader2 :size="24" class="text-forest-500 animate-spin" />
    </div>

    <!-- Error -->
    <div
      v-else-if="error"
      class="flex flex-col items-center justify-center py-16 bg-white rounded-2xl border border-red-100"
    >
      <AlertCircle class="w-10 h-10 text-red-400 mb-3" />
      <h3 class="text-base font-bold text-gray-700 mb-1">Gagal memuat feedback</h3>
      <p class="text-sm text-gray-500 mb-4 text-center max-w-md">{{ error }}</p>
      <button
        type="button"
        class="px-4 py-2 bg-forest-600 text-white rounded-xl text-sm font-semibold hover:bg-forest-700 transition-colors"
        @click="loadFeedbacks"
      >
        Coba lagi
      </button>
    </div>

    <!-- Empty state -->
    <div
      v-else-if="feedbacks.length === 0"
      class="flex flex-col items-center justify-center py-20 bg-white rounded-2xl border border-gray-100"
    >
      <div class="w-14 h-14 rounded-2xl bg-forest-50 flex items-center justify-center mb-4">
        <Info :size="24" class="text-forest-500" />
      </div>
      <h3 class="text-base font-bold text-gray-700 mb-1">
        {{ hasFilters ? 'Tidak ada feedback yang cocok' : 'Belum ada feedback' }}
      </h3>
      <p class="text-sm text-gray-500">
        {{ hasFilters ? 'Coba ubah atau reset filter.' : 'Feedback pengguna akan muncul di sini.' }}
      </p>
    </div>

    <!-- Daftar feedback -->
    <div v-else class="bg-white rounded-2xl border border-gray-100 overflow-hidden">
      <article
        v-for="feedback in feedbacks"
        :key="feedback.id"
        class="p-4 sm:p-5 border-b border-gray-100 last:border-b-0"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <p class="text-sm font-semibold text-charcoal truncate">
                {{ feedback.display_name || 'Anonim' }}
              </p>
              <span class="text-[11px] text-gray-400">· {{ formatDate(feedback.created_at) }}</span>
            </div>

            <div class="flex flex-wrap items-center gap-2 mt-1.5">
              <div class="flex gap-0.5" :aria-label="`Rating ${feedback.rating} dari 5`">
                <Star
                  v-for="s in [1, 2, 3, 4, 5]"
                  :key="s"
                  :size="13"
                  :class="s <= feedback.rating ? 'text-mustard-400 fill-mustard-400' : 'text-gray-200 fill-gray-200'"
                />
              </div>
              <span
                class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold capitalize"
                :class="CATEGORY_CLASSES[feedback.category] || CATEGORY_CLASSES.umum"
              >
                {{ feedback.category }}
              </span>
            </div>
          </div>

          <span
            class="inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-semibold shrink-0"
            :class="STATUS_CLASSES[feedback.status]"
          >
            {{ STATUS_LABELS[feedback.status] }}
          </span>
        </div>

        <!-- Komentar -->
        <p
          v-if="feedback.comment"
          class="text-sm text-gray-600 mt-2.5 whitespace-pre-line"
          :class="expandedId === feedback.id ? '' : 'line-clamp-2'"
        >
          {{ feedback.comment }}
        </p>
        <p v-else class="text-sm italic text-gray-400 mt-2.5">Tanpa komentar.</p>

        <!-- Aksi -->
        <div class="flex flex-wrap items-center gap-1.5 mt-3">
          <button
            v-if="feedback.comment && feedback.comment.length > 160"
            type="button"
            class="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold text-forest-700 hover:bg-forest-50 rounded-lg transition-colors"
            @click="toggleDetail(feedback.id)"
          >
            <Eye :size="13" />
            {{ expandedId === feedback.id ? 'Tutup' : 'Selengkapnya' }}
          </button>

          <button
            v-if="feedback.status === 'pending'"
            type="button"
            class="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold bg-forest-50 text-forest-700 hover:bg-forest-100 rounded-lg transition-colors"
            @click="approveFeedback(feedback)"
          >
            <CheckCircle :size="13" />
            Setujui
          </button>

          <button
            v-if="feedback.status === 'approved' && feedback.comment"
            type="button"
            class="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold bg-emerald-50 text-emerald-700 hover:bg-emerald-100 rounded-lg transition-colors"
            title="Tampilkan di landing page"
            @click="publishFeedback(feedback)"
          >
            <Star :size="13" />
            Tampilkan di Landing Page
          </button>

          <button
            v-if="feedback.status === 'published'"
            type="button"
            class="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 rounded-lg transition-colors"
            @click="hideFeedback(feedback)"
          >
            <EyeOff :size="13" />
            Sembunyikan
          </button>

          <button
            v-if="feedback.status !== 'rejected'"
            type="button"
            class="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-semibold bg-red-50 text-red-600 hover:bg-red-100 rounded-lg transition-colors"
            @click="rejectFeedback(feedback)"
          >
            <Flag :size="13" />
            Tolak
          </button>
        </div>
      </article>

      <!-- Pagination -->
      <div
        v-if="totalPages > 1"
        class="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 border-t border-gray-100 text-xs text-gray-500"
      >
        <span>Halaman {{ currentPage }} dari {{ totalPages }}</span>
        <div class="flex gap-1.5">
          <button
            type="button"
            class="px-3 py-1.5 rounded-lg border border-gray-200 font-medium hover:bg-gray-50 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            :disabled="currentPage <= 1"
            @click="goToPage(currentPage - 1)"
          >
            Sebelumnya
          </button>
          <button
            type="button"
            class="px-3 py-1.5 rounded-lg border border-gray-200 font-medium hover:bg-gray-50 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            :disabled="currentPage >= totalPages"
            @click="goToPage(currentPage + 1)"
          >
            Berikutnya
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
