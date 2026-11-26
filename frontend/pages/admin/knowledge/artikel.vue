<script setup lang="ts">
/**
 * Admin - Kelola Artikel
 * List, search, filter, delete knowledge articles.
 * Bagian module Artikel dari hub Kelola Pengetahuan.
 */
import {
  Plus,
  Search,
  BookOpen,
  Loader2,
  Pencil,
  Trash2,
  Clock,
  X,
  ImageOff,
} from '@lucide/vue'
import type { KnowledgeArticle } from '~/types/database.types'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Kelola Artikel - Admin LangkahTani' })

const { fetchArticlesAdmin, deleteArticle, bulkDeleteRows, showToast } = useAdmin()

const articles = ref<KnowledgeArticle[]>([])
const loading = ref(true)
const searchQuery = ref('')
const selectedCategory = ref('')
const selectedStatus = ref('')

const categories = ['penanaman', 'perawatan', 'hama_penyakit', 'pemupukan', 'panen', 'tips']

// Delete confirmation
const deleteTarget = ref<KnowledgeArticle | null>(null)
const deleting = ref(false)

// Bulk selection
const selectedIds = ref<string[]>([])
const bulkOpen = ref(false)
const bulkDeleting = ref(false)
const selectAllRef = ref<HTMLInputElement | null>(null)

let searchTimer: ReturnType<typeof setTimeout> | null = null

async function load() {
  loading.value = true
  articles.value = await fetchArticlesAdmin({
    search: searchQuery.value || undefined,
    category: selectedCategory.value || undefined,
    status: selectedStatus.value || undefined,
  })
  loading.value = false
  // Prune selection to rows still present after reload
  const ids = new Set(articles.value.map(a => a.id))
  selectedIds.value = selectedIds.value.filter(id => ids.has(id))
}

onMounted(load)

function onSearch() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(load, 300)
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  const ok = await deleteArticle(deleteTarget.value.id)
  deleting.value = false
  if (ok) {
    showToast('Artikel berhasil dihapus')
    deleteTarget.value = null
    load()
  } else {
    showToast('Gagal menghapus artikel', 'error')
  }
}

const filteredCount = computed(() => articles.value.length)

const allSelected = computed(() => articles.value.length > 0 && selectedIds.value.length === articles.value.length)
const someSelected = computed(() => selectedIds.value.length > 0 && !allSelected.value)

watch(someSelected, (v) => {
  if (selectAllRef.value) selectAllRef.value.indeterminate = v
})

function toggleOne(id: string) {
  if (selectedIds.value.includes(id)) {
    selectedIds.value = selectedIds.value.filter(x => x !== id)
  } else {
    selectedIds.value = [...selectedIds.value, id]
  }
}

function toggleAll() {
  if (allSelected.value) selectedIds.value = []
  else selectedIds.value = articles.value.map(a => a.id)
}

async function confirmBulkDelete() {
  const count = selectedIds.value.length
  if (!count) return
  bulkDeleting.value = true
  const ok = await bulkDeleteRows('knowledge_articles', selectedIds.value)
  bulkDeleting.value = false
  if (ok) {
    showToast(`${count} artikel berhasil dihapus`)
    selectedIds.value = []
    bulkOpen.value = false
    load()
  } else {
    showToast('Gagal menghapus artikel terpilih', 'error')
  }
}

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}

// Judul artikel di tabel = preview ke halaman detail user-side
function articlePreviewLink(id: string) {
  return `/dashboard/knowledge/${id}`
}
</script>

<template>
  <div class="max-w-6xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <PageHeader title="Modul Artikel" subtitle="Konten edukasi & informasi praktis pertanian">
      <template #action>
        <NuxtLink
          to="/admin/knowledge/new"
          class="flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors"
        >
          <Plus :size="15" />
          Tambah Artikel
        </NuxtLink>
      </template>
    </PageHeader>

    <!-- Filters -->
    <div class="flex flex-col sm:flex-row gap-3 mb-5">
      <div class="relative flex-1">
        <Search :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          v-model="searchQuery"
          placeholder="Cari judul atau ringkasan..."
          class="w-full pl-10 pr-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          @input="onSearch"
        />
      </div>
      <select
        v-model="selectedCategory"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        @change="load"
      >
        <option value="">Semua Kategori</option>
        <option v-for="cat in categories" :key="cat" :value="cat" class="capitalize">
          {{ cat.replace('_', ' & ') }}
        </option>
      </select>
      <select
        v-model="selectedStatus"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        @change="load"
      >
        <option value="">Semua Status</option>
        <option value="published">Published</option>
        <option value="draft">Draft</option>
      </select>
    </div>

    <!-- Bulk actions -->
    <div
      v-if="selectedIds.length > 0"
      class="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 bg-forest-600 text-white rounded-2xl mb-4"
    >
      <p class="text-sm font-semibold">
        {{ selectedIds.length }} artikel dipilih
      </p>
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white/90 hover:bg-white/10 transition-colors"
          @click="selectedIds = []"
        >
          <X :size="14" />
          Batal
        </button>
        <button
          type="button"
          class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-white text-red-600 hover:bg-red-50 transition-colors"
          @click="bulkOpen = true"
        >
          <Trash2 :size="14" />
          Hapus Terpilih
        </button>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-24">
      <Loader2 :size="24" class="text-forest-600 animate-spin" />
    </div>

    <!-- Empty -->
    <div v-else-if="articles.length === 0" class="bg-white rounded-2xl border border-gray-100 shadow-sm py-16 text-center">
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
        <BookOpen :size="26" class="text-gray-400" />
      </div>
      <h3 class="text-base font-bold text-gray-900 mb-1">Tidak ada artikel</h3>
      <p class="text-sm text-gray-500">Coba ubah kata kunci atau filter, atau buat artikel baru.</p>
    </div>

    <!-- Table -->
    <div v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[720px] text-left">
          <thead>
            <tr class="border-b border-gray-100 bg-gray-50/50">
              <th class="px-4 py-3 w-10">
                <input
                  ref="selectAllRef"
                  type="checkbox"
                  :checked="allSelected"
                  class="w-4 h-4 accent-forest-600 cursor-pointer rounded"
                  @change="toggleAll"
                />
              </th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Judul</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Kategori</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Status</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tanggal</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-50">
            <tr v-for="article in articles" :key="article.id" class="hover:bg-gray-50/60 transition-colors">
              <td class="px-4 py-3.5">
                <input
                  type="checkbox"
                  :checked="selectedIds.includes(article.id)"
                  class="w-4 h-4 accent-forest-600 cursor-pointer rounded"
                  @change="toggleOne(article.id)"
                />
              </td>
              <td class="px-5 py-3.5">
                <div class="flex items-center gap-3 min-w-0">
                  <div v-if="article.image_url" class="w-10 h-10 rounded-lg overflow-hidden shrink-0 bg-gray-100">
                    <img :src="article.image_url" alt="" class="w-full h-full object-cover" loading="lazy" />
                  </div>
                  <!-- Placeholder seragam: gradient hijau + ImageOff (sama dgn daftar dashboard) -->
                  <div v-else class="w-10 h-10 rounded-lg bg-gradient-to-br from-forest-50 to-emerald-50 flex items-center justify-center shrink-0">
                    <ImageOff :size="14" class="text-forest-300" />
                  </div>
                  <div class="min-w-0">
                    <NuxtLink
                      :to="articlePreviewLink(article.id)"
                      target="_blank"
                      class="text-sm font-semibold text-gray-900 hover:text-forest-600 truncate max-w-[280px] block"
                      :title="`Preview: ${article.title}`"
                    >{{ article.title }}</NuxtLink>
                    <p class="text-[11px] text-gray-400 flex items-center gap-1 mt-0.5">
                      <Clock :size="10" />
                      {{ article.read_time_minutes }} min baca
                    </p>
                  </div>
                </div>
              </td>
              <td class="px-5 py-3.5">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-blue-50 text-blue-700 border border-blue-100 capitalize">
                  {{ article.category.replace('_', ' & ') }}
                </span>
              </td>
              <td class="px-5 py-3.5">
                <span
                  class="px-2 py-0.5 rounded-full text-[10px] font-semibold"
                  :class="article.status === 'published' ? 'bg-emerald-50 text-emerald-700 border border-emerald-100' : 'bg-gray-100 text-gray-500 border border-gray-200'"
                >
                  {{ article.status === 'published' ? 'Terbit' : 'Draft' }}
                </span>
              </td>
              <td class="px-5 py-3.5 text-xs text-gray-500">{{ formatDate(article.created_at) }}</td>
              <td class="px-5 py-3.5">
                <div class="flex items-center justify-end gap-1.5">
                  <NuxtLink
                    :to="`/admin/knowledge/${article.id}`"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-forest-50 hover:text-forest-600 transition-colors"
                    title="Edit"
                  >
                    <Pencil :size="14" />
                  </NuxtLink>
                  <button
                    type="button"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-red-50 hover:text-red-600 transition-colors"
                    title="Hapus"
                    @click="deleteTarget = article"
                  >
                    <Trash2 :size="14" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="px-5 py-3 border-t border-gray-100 text-xs text-gray-400">
        {{ filteredCount }} artikel
      </div>
    </div>

    <!-- Delete confirmation -->
    <ConfirmDialog
      :open="!!deleteTarget"
      title="Hapus Artikel?"
      :message="`Artikel '${deleteTarget?.title}' akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.`"
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />

    <!-- Bulk delete confirmation -->
    <ConfirmDialog
      :open="bulkOpen"
      title="Hapus Artikel Terpilih?"
      :message="`${selectedIds.length} artikel akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.`"
      :loading="bulkDeleting"
      @confirm="confirmBulkDelete"
      @cancel="bulkOpen = false"
    />
  </div>
</template>