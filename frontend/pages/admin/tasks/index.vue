<script setup lang="ts">
/**
 * Admin - Semua Tugas
 * List, filter, delete plant tasks (templates per tahapan).
 */
import {
  Plus,
  ListChecks,
  Loader2,
  Pencil,
  Trash2,
  Timer,
  X,
  BookOpen,
  Wrench,
  GitBranch,
  ChevronDown,
  CheckCircle2,
  Search,
} from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'
import { ADMIN_PHASES } from '~/composables/useAdmin'
import type { PlantTask } from '~/composables/useAdmin'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Kelola Tugas - Admin LangkahTani' })

const { fetchPlantTasksAdmin, fetchPlantsAdmin, deletePlantTask, bulkDeleteRows, showToast } = useAdmin()

const route = useRoute()

const tasks = ref<PlantTask[]>([])
const plants = ref<MasterPlant[]>([])
const loading = ref(true)

// Cakupan tahapan per tanaman (ex-halaman Progress/Tahapan, kini panel di sini)
const coverageOpen = ref(false)
const expandedPlant = ref<string | null>(null)
// Support deep-link ?plant=<id> (dari Kelola Buku Panduan)
const selectedPlant = ref((route.query.plant as string) || '')
const selectedPhase = ref('')
const searchQuery = ref('')
const selectedType = ref('')

const TASK_TYPES = [
  { value: 'manual', label: 'Tugas Manual' },
  { value: 'learn_article', label: 'Belajar Artikel' },
]

let searchTimer: ReturnType<typeof setTimeout> | null = null

function onSearch() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(load, 300)
}

const hasFilter = computed(() =>
  !!(searchQuery.value.trim() || selectedPlant.value || selectedPhase.value || selectedType.value),
)

function resetFilters() {
  searchQuery.value = ''
  selectedPlant.value = ''
  selectedPhase.value = ''
  selectedType.value = ''
  load()
}

const phaseColors: Record<string, string> = {
  persiapan: 'bg-blue-50 text-blue-700 border-blue-100',
  penanaman: 'bg-emerald-50 text-emerald-700 border-emerald-100',
  pertumbuhan: 'bg-amber-50 text-amber-700 border-amber-100',
  perawatan: 'bg-purple-50 text-purple-700 border-purple-100',
  panen: 'bg-orange-50 text-orange-700 border-orange-100',
}

function phaseLabel(key: string) {
  return ADMIN_PHASES.find(p => p.key === key)?.label || key
}

// Delete confirmation
const deleteTarget = ref<PlantTask | null>(null)
const deleting = ref(false)

// Bulk selection
const selectedIds = ref<string[]>([])
const bulkOpen = ref(false)
const bulkDeleting = ref(false)
const selectAllRef = ref<HTMLInputElement | null>(null)

async function load() {
  loading.value = true
  tasks.value = await fetchPlantTasksAdmin({
    plantId: selectedPlant.value || undefined,
    phase: selectedPhase.value || undefined,
    search: searchQuery.value.trim() || undefined,
    taskType: selectedType.value || undefined,
  })
  loading.value = false
  // Prune selection to rows still present after reload
  const ids = new Set(tasks.value.map(t => t.id))
  selectedIds.value = selectedIds.value.filter(id => ids.has(id))
  // Jaga coverage panel tetap segar setelah create/delete
  if (coverageLoaded.value) coverageTasks.value = await fetchPlantTasksAdmin()
}

onMounted(async () => {
  plants.value = await fetchPlantsAdmin()
  await load()
})

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  const ok = await deletePlantTask(deleteTarget.value.id)
  deleting.value = false
  if (ok) {
    showToast('Tugas berhasil dihapus')
    deleteTarget.value = null
    load()
  } else {
    showToast('Gagal menghapus tugas', 'error')
  }
}

const allSelected = computed(() => tasks.value.length > 0 && selectedIds.value.length === tasks.value.length)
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
  else selectedIds.value = tasks.value.map(t => t.id)
}

async function confirmBulkDelete() {
  const count = selectedIds.value.length
  if (!count) return
  bulkDeleting.value = true
  const ok = await bulkDeleteRows('plant_tasks', selectedIds.value)
  bulkDeleting.value = false
  if (ok) {
    showToast(`${count} tugas berhasil dihapus`)
    selectedIds.value = []
    bulkOpen.value = false
    load()
  } else {
    showToast('Gagal menghapus tugas terpilih', 'error')
  }
}

// =====================
// Cakupan tahapan per tanaman (ex-halaman Progress/Tahapan)
// Pakai data TANPA filter tabel (lazy-load saat panel dibuka)
// =====================
const coverageTasks = ref<PlantTask[]>([])
const coverageLoaded = ref(false)
const coverageLoading = ref(false)

const coverage = computed(() => {
  return plants.value.map((plant) => {
    const plantTasks = coverageTasks.value.filter(t => t.plant_id === plant.id && t.is_active)
    const phases = ADMIN_PHASES.map((phase) => {
      const items = plantTasks.filter(t => t.phase === phase.key)
      return { ...phase, count: items.length }
    })
    const total = plantTasks.length
    const covered = phases.filter(p => p.count > 0).length
    return { plant, phases, total, covered }
  })
})

async function toggleCoveragePanel() {
  coverageOpen.value = !coverageOpen.value
  if (coverageOpen.value && !coverageLoaded.value) {
    coverageLoading.value = true
    coverageTasks.value = await fetchPlantTasksAdmin()
    coverageLoaded.value = true
    coverageLoading.value = false
  }
}

function toggleCoverage(plantId: string) {
  expandedPlant.value = expandedPlant.value === plantId ? null : plantId
}
</script>

<template>
  <div class="max-w-6xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <PageHeader title="Kelola Tugas" subtitle="Tugas template per tanaman berdasarkan tahapan progress">
      <template #action>
        <NuxtLink
          :to="selectedPlant ? `/admin/tasks/new?plant=${selectedPlant}` : '/admin/tasks/new'"
          class="flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors"
        >
          <Plus :size="15" />
          Tambah Tugas
        </NuxtLink>
      </template>
    </PageHeader>

    <!-- Coverage toggle -->
    <button
      type="button"
      class="w-full flex items-center justify-between gap-3 px-4 sm:px-5 py-3.5 bg-white border border-gray-100 rounded-2xl shadow-sm hover:border-forest-200 transition-colors mb-4"
      @click="toggleCoveragePanel"
    >
      <span class="flex items-center gap-2.5">
        <span class="w-8 h-8 rounded-lg bg-gray-50 flex items-center justify-center">
          <GitBranch :size="15" class="text-forest-600" />
        </span>
        <span class="text-left">
          <span class="block text-sm font-bold text-gray-900">Cakupan Tahapan per Tanaman</span>
          <span class="block text-[11px] text-gray-400">Fase mana yang sudah/kurang lengkap — klik tanaman untuk tambah tugas di fase kosong</span>
        </span>
      </span>
      <ChevronDown :size="16" class="text-gray-400 transition-transform" :class="coverageOpen ? 'rotate-180' : ''" />
    </button>

    <!-- Coverage panel (collapsed by default) -->
    <div v-if="coverageOpen" class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 sm:p-5 mb-5">
      <div v-if="coverageLoading" class="flex items-center justify-center py-10">
        <Loader2 :size="20" class="text-forest-600 animate-spin" />
      </div>
      <div v-else class="space-y-2.5">
        <div
          v-for="group in coverage"
          :key="group.plant.id"
          class="border border-gray-100 rounded-xl overflow-hidden"
        >
          <!-- Plant row (click = expand) -->
          <button
            type="button"
            class="w-full flex items-center gap-3 px-3.5 py-3 hover:bg-gray-50/70 transition-colors text-left"
            @click="toggleCoverage(group.plant.id)"
          >
            <div v-if="group.plant.image_url" class="w-8 h-8 rounded-lg overflow-hidden shrink-0 bg-gray-100">
              <img :src="group.plant.image_url" alt="" class="w-full h-full object-cover" />
            </div>
            <div v-else class="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center shrink-0">
              <GitBranch :size="13" class="text-emerald-600" />
            </div>
            <div class="flex-1 min-w-0">
              <p class="text-xs font-bold text-gray-900 truncate">{{ group.plant.name }}</p>
              <p class="text-[10px] text-gray-400">{{ group.total }} tugas • {{ group.covered }}/{{ ADMIN_PHASES.length }} fase terisi</p>
            </div>
            <div class="w-20 h-1.5 bg-gray-100 rounded-full overflow-hidden shrink-0">
              <div
                class="h-full rounded-full transition-all"
                :class="group.covered === ADMIN_PHASES.length ? 'bg-forest-500' : 'bg-amber-400'"
                :style="{ width: `${Math.round((group.covered / ADMIN_PHASES.length) * 100)}%` }"
              />
            </div>
            <ChevronDown :size="14" class="text-gray-400 transition-transform" :class="expandedPlant === group.plant.id ? 'rotate-180' : ''" />
          </button>

          <!-- Phase chips (expanded) -->
          <div v-if="expandedPlant === group.plant.id" class="px-3.5 pb-3.5 pt-1 border-t border-gray-50">
            <div class="flex flex-wrap gap-1.5 mt-2">
              <NuxtLink
                v-for="phase in group.phases"
                :key="phase.key"
                :to="`/admin/tasks/new?plant=${group.plant.id}&phase=${phase.key}`"
                class="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[10px] font-semibold border transition-colors"
                :class="phase.count > 0 ? phaseColors[phase.key] : 'bg-white text-gray-400 border-gray-200 hover:border-gray-300'"
                :title="`${phase.count} tugas — klik untuk tambah`"
              >
                <CheckCircle2 v-if="phase.count > 0" :size="11" />
                <Plus v-else :size="11" />
                {{ phase.label }}
                <span class="opacity-70">({{ phase.count }})</span>
              </NuxtLink>
            </div>
            <p v-if="group.total === 0" class="text-[10px] text-gray-400 mt-2">
              Belum ada tugas untuk tanaman ini — klik chip fase untuk membuat tugas pertama.
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Filters -->
    <div class="flex flex-col sm:flex-row flex-wrap gap-3 mb-5">
      <div class="relative flex-1 min-w-[200px]">
        <Search :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari judul atau deskripsi tugas..."
          class="w-full pl-10 pr-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          @input="onSearch"
        />
      </div>
      <select
        v-model="selectedPlant"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        @change="load"
      >
        <option value="">Semua Tanaman</option>
        <option v-for="plant in plants" :key="plant.id" :value="plant.id">{{ plant.name }}</option>
      </select>
      <select
        v-model="selectedPhase"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        @change="load"
      >
        <option value="">Semua Tahapan</option>
        <option v-for="phase in ADMIN_PHASES" :key="phase.key" :value="phase.key">{{ phase.label }}</option>
      </select>
      <select
        v-model="selectedType"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        @change="load"
      >
        <option value="">Semua Tipe</option>
        <option v-for="t in TASK_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
      </select>
    </div>

    <!-- Bulk actions -->
    <div
      v-if="selectedIds.length > 0"
      class="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 bg-forest-600 text-white rounded-2xl mb-4"
    >
      <p class="text-sm font-semibold">
        {{ selectedIds.length }} tugas dipilih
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
    <div v-else-if="tasks.length === 0" class="bg-white rounded-2xl border border-gray-100 shadow-sm py-16 text-center">
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
        <ListChecks :size="26" class="text-gray-400" />
      </div>
      <h3 class="text-base font-bold text-gray-900 mb-1">
        {{ hasFilter ? 'Tidak ada tugas yang cocok' : 'Tidak ada tugas' }}
      </h3>
      <p class="text-sm text-gray-500">
        {{ hasFilter ? 'Coba ubah kata kunci atau filter.' : 'Buat tugas template untuk tanaman dan tahapan tertentu.' }}
      </p>
      <button
        v-if="hasFilter"
        type="button"
        class="mt-3 text-xs font-semibold text-forest-700 hover:underline"
        @click="resetFilters"
      >
        Reset filter
      </button>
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
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tugas</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tanaman</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Tahapan</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Durasi</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider">Urutan</th>
              <th class="px-5 py-3 text-[11px] font-bold text-gray-500 uppercase tracking-wider text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-50">
            <tr v-for="task in tasks" :key="task.id" class="hover:bg-gray-50/60 transition-colors">
              <td class="px-4 py-3.5">
                <input
                  type="checkbox"
                  :checked="selectedIds.includes(task.id)"
                  class="w-4 h-4 accent-forest-600 cursor-pointer rounded"
                  @change="toggleOne(task.id)"
                />
              </td>
              <td class="px-5 py-3.5">
                <div class="flex items-center gap-2">
                  <p class="text-sm font-semibold text-gray-900">{{ task.title }}</p>
                  <span
                    v-if="task.task_type === 'learn_article'"
                    class="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-100"
                  >
                    <BookOpen :size="10" />
                    Artikel
                  </span>
                  <span
                    v-else-if="Array.isArray(task.tools) && task.tools.length > 0"
                    class="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-50 text-amber-700 border border-amber-100"
                  >
                    <Wrench :size="10" />
                    {{ task.tools.length }} alat
                  </span>
                </div>
                <p v-if="task.description" class="text-[11px] text-gray-400 truncate max-w-[300px] mt-0.5">
                  {{ task.description }}
                </p>
              </td>
              <td class="px-5 py-3.5 text-xs text-gray-600">{{ task.master_plants?.name || '-' }}</td>
              <td class="px-5 py-3.5">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold border capitalize" :class="phaseColors[task.phase] || 'bg-gray-50 text-gray-600 border-gray-200'">
                  {{ phaseLabel(task.phase) }}
                </span>
              </td>
              <td class="px-5 py-3.5">
                <span class="flex items-center gap-1 text-xs text-gray-500">
                  <Timer :size="12" />
                  {{ task.duration_minutes }} mnt
                </span>
              </td>
              <td class="px-5 py-3.5 text-xs text-gray-500">{{ task.sort_order }}</td>
              <td class="px-5 py-3.5">
                <div class="flex items-center justify-end gap-1.5">
                  <NuxtLink
                    :to="`/admin/tasks/${task.id}`"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-forest-50 hover:text-forest-600 transition-colors"
                    title="Edit"
                  >
                    <Pencil :size="14" />
                  </NuxtLink>
                  <button
                    type="button"
                    class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-500 hover:bg-red-50 hover:text-red-600 transition-colors"
                    title="Hapus"
                    @click="deleteTarget = task"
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
        {{ tasks.length }} tugas{{ hasFilter ? ' (terfilter)' : '' }}
      </div>
    </div>

    <!-- Delete confirmation -->
    <ConfirmDialog
      :open="!!deleteTarget"
      title="Hapus Tugas?"
      :message="`Tugas '${deleteTarget?.title}' akan dihapus permanen.`"
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="deleteTarget = null"
    />

    <!-- Bulk delete confirmation -->
    <ConfirmDialog
      :open="bulkOpen"
      title="Hapus Tugas Terpilih?"
      :message="`${selectedIds.length} tugas akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.`"
      :loading="bulkDeleting"
      @confirm="confirmBulkDelete"
      @cancel="bulkOpen = false"
    />
  </div>
</template>