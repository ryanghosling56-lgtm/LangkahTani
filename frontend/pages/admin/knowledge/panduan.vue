<script setup lang="ts">
/**
 * Admin - Modul Panduan Tanaman
 * Tabel tanaman + kelengkapan panduan (serupa Kelola Artikel): search,
 * filter kategori & kelengkapan, aksi edit info / langkah / preview / hapus,
 * dan bulk delete. Data tetap master_plants + plant_tasks (tanpa CRUD dobel).
 */
import {
  BookMarked,
  Sprout,
  Plus,
  Search,
  Loader2,
  Pencil,
  ListChecks,
  ExternalLink,
  Info,
  Trash2,
  X,
  ImageOff,
  Timer,
} from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'
import { ADMIN_PHASES } from '~/composables/useAdmin'
import type { PlantTask } from '~/composables/useAdmin'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Modul Panduan Tanaman - Admin LangkahTani' })

const { fetchPlantsAdmin, fetchPlantTasksAdmin, deletePlant, bulkDeleteRows, showToast } = useAdmin()

const plants = ref<MasterPlant[]>([])
const tasks = ref<PlantTask[]>([])
const loading = ref(true)
const searchQuery = ref('')
const selectedCategory = ref('')
const selectedCompleteness = ref('') // '' | 'lengkap' | 'sebagian' | 'kosong'

const categories = ['sayuran', 'buah', 'rempah', 'bunga', 'jamur']

const categoryColors: Record<string, string> = {
  sayuran: 'bg-emerald-50 text-emerald-700 border-emerald-100',
  buah: 'bg-orange-50 text-orange-700 border-orange-100',
  rempah: 'bg-amber-50 text-amber-700 border-amber-100',
  bunga: 'bg-pink-50 text-pink-700 border-pink-100',
  jamur: 'bg-gray-100 text-gray-600 border-gray-200',
}

// Delete confirmation
const deleteTarget = ref<MasterPlant | null>(null)
const deleting = ref(false)

// Bulk selection
const selectedIds = ref<string[]>([])
const bulkOpen = ref(false)
const bulkDeleting = ref(false)
const selectAllRef = ref<HTMLInputElement | null>(null)

let searchTimer: ReturnType<typeof setTimeout> | null = null

async function load() {
  loading.value = true
  const [allPlants, allTasks] = await Promise.all([
    fetchPlantsAdmin({
      search: searchQuery.value || undefined,
      category: selectedCategory.value || undefined,
    }),
    fetchPlantTasksAdmin(),
  ])
  // Safety net tampilan (indeks unik DB seharusnya sudah mencegah duplikat)
  const seen = new Set<string>()
  plants.value = allPlants.filter((p) => {
    if (seen.has(p.name)) return false
    seen.add(p.name)
    return true
  })
  tasks.value = allTasks
  loading.value = false
  // Prune selection to rows still present after reload
  const ids = new Set(plants.value.map(p => p.id))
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
  const ok = await deletePlant(deleteTarget.value.id)
  deleting.value = false
  if (ok) {
    showToast('Tanaman berhasil dihapus')
    deleteTarget.value = null
    load()
  } else {
    showToast('Gagal menghapus. Tanaman mungkin sedang dipakai oleh kebun user.', 'error')
  }
}

async function confirmBulkDelete() {
  const count = selectedIds.value.length
  if (!count) return
  bulkDeleting.value = true
  const ok = await bulkDeleteRows('master_plants', selectedIds.value)
  bulkDeleting.value = false
  if (ok) {
    showToast(`${count} tanaman berhasil dihapus`)
    selectedIds.value = []
    bulkOpen.value = false
    load()
  } else {
    showToast('Gagal menghapus. Tanaman terpilih mungkin sedang dipakai oleh kebun user.', 'error')
  }
}

// Status kelengkapan panduan per tanaman
function plantGuide(plantId: string) {
  const plantTasks = tasks.value.filter(t => t.plant_id === plantId && t.is_active)
  const phases = ADMIN_PHASES.map((phase) => {
    const count = plantTasks.filter(t => t.phase === phase.key).length
    return { ...phase, count }
  })
  const total = plantTasks.length
  const covered = phases.filter(p => p.count > 0).length
  return { phases, total, covered }
}

type CompletenessKey = 'lengkap' | 'sebagian' | 'kosong'

function completenessKey(plantId: string): CompletenessKey {
  const g = plantGuide(plantId)
  if (g.total === 0) return 'kosong'
  if (g.covered === ADMIN_PHASES.length) return 'lengkap'
  return 'sebagian'
}

const completenessMeta: Record<CompletenessKey, { text: string; cls: string }> = {
  lengkap: { text: 'Lengkap', cls: 'bg-emerald-50 text-emerald-700 border-emerald-100' },
  sebagian: { text: 'Sebagian', cls: 'bg-amber-50 text-amber-700 border-amber-100' },
  kosong: { text: 'Belum ada panduan', cls: 'bg-gray-100 text-gray-500 border-gray-200' },
}

// Filter kelengkapan diterapkan client-side (dihitung dari template tugas)
const filteredPlants = computed(() => {
  if (!selectedCompleteness.value) return plants.value
  return plants.value.filter(p => completenessKey(p.id) === selectedCompleteness.value)
})

const filteredCount = computed(() => filteredPlants.value.length)

const allSelected = computed(() => filteredPlants.value.length > 0 && selectedIds.value.length === filteredPlants.value.length)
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
  else selectedIds.value = filteredPlants.value.map(p => p.id)
}

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}
</script>

<template>
  <div class="max-w-6xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <PageHeader title="Modul Panduan Tanaman" subtitle="Ensiklopedia per tanaman: informasi, langkah penanaman per fase, dan perawatan">
      <template #action>
        <NuxtLink
          to="/admin/plants/new?from=panduan"
          class="flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors"
        >
          <Plus :size="15" />
          Tambah Tanaman
        </NuxtLink>
      </template>
    </PageHeader>

    <!-- Cara kerja -->
    <div class="flex items-start gap-3 px-4 py-3.5 bg-blue-50 border border-blue-100 rounded-2xl mb-5">
      <Info :size="16" class="text-blue-500 shrink-0 mt-0.5" />
      <p class="text-xs text-blue-800 leading-relaxed">
        Konten panduan tersusun otomatis: <span class="font-semibold">Informasi &amp; Perawatan</span> dari
        <NuxtLink to="/admin/plants" class="underline font-semibold">data tanaman</NuxtLink>,
        <span class="font-semibold">langkah per fase</span> dari
        <NuxtLink to="/admin/tasks" class="underline font-semibold">Template Tugas</NuxtLink>
        (sumber yang sama dengan roadmap user).
      </p>
    </div>

    <!-- Filters -->
    <div class="flex flex-col sm:flex-row gap-3 mb-5">
      <div class="relative flex-1">
        <Search :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          v-model="searchQuery"
          placeholder="Cari nama tanaman atau nama ilmiah..."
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
        <option v-for="cat in categories" :key="cat" :value="cat" class="capitalize">{{ cat }}</option>
      </select>
      <select
        v-model="selectedCompleteness"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
      >
        <option value="">Semua Kelengkapan</option>
        <option value="lengkap">Lengkap</option>
        <option value="sebagian">Sebagian</option>
        <option value="kosong">Belum ada panduan</option>
      </select>
    </div>

    <!-- Bulk actions -->
    <div
      v-if="selectedIds.length > 0"
      class="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 bg-forest-600 text-white rounded-2xl mb-4"
    >
      <p class="text-sm font-semibold">
        {{ selectedIds.length }} tanaman dipilih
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
    <div v-else-if="filteredPlants.length === 0" class="bg-white rounded-2xl border border-gray-100 shadow-sm py-16 text-center">
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
        <BookMarked :size="26" class="text-gray-400" />
      </div>
      <h3 class="text-base font-bold text-gray-900 mb-1">Tidak ada tanaman</h3>
      <p class="text-sm text-gray-500">Coba ubah kata kunci atau filter, atau tambahkan tanaman baru.</p>
    </div>

    <!-- Table -->
    <div v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[760px] text-left">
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
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tanaman</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Kategori</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Kelengkapan</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Durasi</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tanggal</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-50">
            <tr v-for="plant in filteredPlants" :key="plant.id" class="hover:bg-gray-50/60 transition-colors">
              <td class="px-4 py-3.5">
                <input
                  type="checkbox"
                  :checked="selectedIds.includes(plant.id)"
                  class="w-4 h-4 accent-forest-600 cursor-pointer rounded"
                  @change="toggleOne(plant.id)"
                />
              </td>
              <td class="px-5 py-3.5">
                <div class="flex items-center gap-3 min-w-0">
                  <div v-if="plant.image_url" class="w-10 h-10 rounded-lg overflow-hidden shrink-0 bg-gray-100">
                    <img :src="plant.image_url" alt="" class="w-full h-full object-cover" loading="lazy" />
                  </div>
                  <div v-else class="w-10 h-10 rounded-lg bg-gradient-to-br from-forest-50 to-emerald-50 flex items-center justify-center shrink-0">
                    <ImageOff :size="14" class="text-forest-300" />
                  </div>
                  <div class="min-w-0">
                    <p class="text-sm font-semibold text-gray-900 truncate max-w-[240px]">{{ plant.name }}</p>
                    <p class="text-[11px] text-gray-400 italic truncate max-w-[240px]">{{ plant.scientific_name || '—' }}</p>
                  </div>
                </div>
              </td>
              <td class="px-5 py-3.5">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold border capitalize" :class="categoryColors[plant.category] || 'bg-gray-50 text-gray-600 border-gray-200'">
                  {{ plant.category }}
                </span>
              </td>
              <td class="px-5 py-3.5">
                <span
                  class="px-2 py-0.5 rounded-full text-[10px] font-semibold border"
                  :class="completenessMeta[completenessKey(plant.id)].cls"
                  :title="`${plantGuide(plant.id).covered}/${ADMIN_PHASES.length} fase terisi — ${plantGuide(plant.id).total} langkah tugas`"
                >
                  {{ completenessMeta[completenessKey(plant.id)].text }}
                </span>
                <div class="flex flex-wrap gap-1 mt-1.5" :title="`${plantGuide(plant.id).total} langkah tugas`">
                  <span
                    v-for="phase in plantGuide(plant.id).phases"
                    :key="phase.key"
                    class="w-1.5 h-1.5 rounded-full"
                    :class="phase.count > 0 ? 'bg-forest-500' : 'bg-gray-200'"
                    :title="`${phase.label}: ${phase.count} tugas`"
                  />
                </div>
              </td>
              <td class="px-5 py-3.5">
                <span class="flex items-center gap-1 text-xs text-gray-500">
                  <Timer :size="12" />
                  {{ plant.growth_duration_days || '-' }} hari
                </span>
              </td>
              <td class="px-5 py-3.5 text-xs text-gray-500">{{ formatDate(plant.created_at) }}</td>
              <td class="px-5 py-3.5">
                <div class="flex items-center justify-end gap-1.5">
                  <NuxtLink
                    :to="`/admin/plants/${plant.id}?from=panduan`"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-forest-50 hover:text-forest-600 transition-colors"
                    title="Edit informasi & perawatan tanaman"
                  >
                    <Pencil :size="14" />
                  </NuxtLink>
                  <NuxtLink
                    :to="`/admin/tasks?plant=${plant.id}`"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-forest-50 hover:text-forest-600 transition-colors"
                    :title="`Kelola ${plantGuide(plant.id).total} langkah tugas`"
                  >
                    <ListChecks :size="14" />
                  </NuxtLink>
                  <NuxtLink
                    :to="`/dashboard/knowledge/panduan/${plant.id}`"
                    target="_blank"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-forest-50 hover:text-forest-600 transition-colors"
                    title="Preview halaman user"
                  >
                    <ExternalLink :size="14" />
                  </NuxtLink>
                  <button
                    type="button"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-red-50 hover:text-red-600 transition-colors"
                    title="Hapus"
                    @click="deleteTarget = plant"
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
        {{ filteredCount }} tanaman
      </div>
    </div>

    <!-- Delete confirmation -->
    <ConfirmDialog
      :open="!!deleteTarget"
      title="Hapus Tanaman?"
      :message="`Tanaman '${deleteTarget?.name}' akan dihapus permanen beserta panduannya. Jika sudah dipakai oleh kebun user, penghapusan akan gagal.`"
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />

    <!-- Bulk delete confirmation -->
    <ConfirmDialog
      :open="bulkOpen"
      title="Hapus Tanaman Terpilih?"
      :message="`${selectedIds.length} tanaman akan dihapus permanen. Tanaman yang sudah dipakai oleh kebun user akan gagal dihapus.`"
      :loading="bulkDeleting"
      @confirm="confirmBulkDelete"
      @cancel="bulkOpen = false"
    />
  </div>
</template>
