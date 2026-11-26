<script setup lang="ts">
/**
 * Admin - Plant Task Form
 * Used by /admin/tasks/new and /admin/tasks/[id].
 * Tugas template per tanaman berdasarkan tahapan progress.
 *
 * Setiap tugas memiliki data SENDIRI untuk:
 *  - Jenis tugas (manual / pelajari artikel)
 *  - Artikel pengetahuan terkait (jika pelajari artikel)
 *  - Alat yang Dibutuhkan (khusus tugas ini)
 *  - Tips (khusus tugas ini)
 */
import { Loader2, Save, ArrowLeft, AlertCircle, Plus, X, Wrench, Lightbulb, BookOpen } from '@lucide/vue'
import type { MasterPlant, KnowledgeArticle } from '~/types/database.types'
import { ADMIN_PHASES } from '~/composables/useAdmin'

const props = defineProps<{
  taskId?: string
  prefillPlantId?: string
  prefillPhase?: string
}>()

const { savePlantTask, fetchPlantTasksAdmin, fetchPlantsAdmin, fetchArticlesAdmin, showToast } = useAdmin()

const loading = ref(true)
const saving = ref(false)
const error = ref('')

const form = reactive({
  plant_id: '',
  phase: 'persiapan',
  title: '',
  description: '',
  task_type: 'manual',
  knowledge_id: '',
  tools: [] as string[],
  tips: [] as string[],
  duration_minutes: 30,
  sort_order: 0,
  is_active: true,
})

const plants = ref<MasterPlant[]>([])
const articles = ref<KnowledgeArticle[]>([])

// Draft inputs untuk menambah item alat/tips
const newTool = ref('')
const newTip = ref('')

onMounted(async () => {
  plants.value = await fetchPlantsAdmin()
  articles.value = await fetchArticlesAdmin({ status: 'published' })

  if (props.prefillPlantId) form.plant_id = props.prefillPlantId
  if (props.prefillPhase) form.phase = props.prefillPhase

  if (props.taskId) {
    const all = await fetchPlantTasksAdmin()
    const task = all.find((t: any) => t.id === props.taskId)
    if (task) {
      form.plant_id = task.plant_id
      form.phase = task.phase
      form.title = task.title
      form.description = task.description || ''
      form.task_type = task.task_type || 'manual'
      form.knowledge_id = task.knowledge_id || ''
      form.tools = Array.isArray(task.tools) ? [...task.tools] : []
      form.tips = Array.isArray(task.tips) ? [...task.tips] : []
      form.duration_minutes = task.duration_minutes || 30
      form.sort_order = task.sort_order || 0
      form.is_active = !!task.is_active
    } else {
      error.value = 'Tugas tidak ditemukan'
    }
  }
  loading.value = false
})

function addTool() {
  const v = newTool.value.trim()
  if (!v) return
  if (!form.tools.includes(v)) form.tools.push(v)
  newTool.value = ''
}

function removeTool(index: number) {
  form.tools.splice(index, 1)
}

function addTip() {
  const v = newTip.value.trim()
  if (!v) return
  if (!form.tips.includes(v)) form.tips.push(v)
  newTip.value = ''
}

function removeTip(index: number) {
  form.tips.splice(index, 1)
}

async function save() {
  error.value = ''

  if (!form.plant_id) {
    error.value = 'Pilih tanaman terlebih dahulu'
    return
  }
  if (!form.title.trim()) {
    error.value = 'Judul tugas wajib diisi'
    return
  }
  if (form.task_type === 'learn_article' && !form.knowledge_id) {
    error.value = 'Pilih artikel pengetahuan yang terkait untuk jenis tugas "Pelajari Artikel"'
    return
  }

  saving.value = true
  try {
    const payload = {
      plant_id: form.plant_id,
      phase: form.phase,
      title: form.title.trim(),
      description: form.description.trim() || null,
      task_type: form.task_type,
      knowledge_id: form.task_type === 'learn_article' ? form.knowledge_id || null : null,
      tools: form.task_type === 'learn_article' ? [] : form.tools,
      tips: form.tips,
      duration_minutes: Math.max(1, Number(form.duration_minutes) || 30),
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
    }

    const ok = await savePlantTask(payload, props.taskId)
    if (!ok) {
      error.value = 'Gagal menyimpan tugas. Pastikan akun Anda berperan admin.'
      return
    }
    showToast(props.taskId ? 'Tugas berhasil diperbarui' : 'Tugas berhasil dibuat')
    await navigateTo('/admin/tasks')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-3xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <div class="flex items-center gap-3 mb-6">
      <NuxtLink
        to="/admin/tasks"
        class="w-9 h-9 rounded-lg flex items-center justify-center text-gray-500 hover:bg-gray-100 transition-colors"
      >
        <ArrowLeft :size="18" />
      </NuxtLink>
      <div>
        <h1 class="text-xl font-display font-bold text-gray-900">
          {{ taskId ? 'Edit Tugas' : 'Tambah Tugas' }}
        </h1>
        <p class="text-sm text-gray-500">Tugas template per tanaman berdasarkan tahapan</p>
      </div>
    </div>

    <div v-if="loading" class="flex items-center justify-center py-24">
      <Loader2 :size="24" class="text-forest-600 animate-spin" />
    </div>

    <form v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 space-y-5" @submit.prevent="save">
      <div
        v-if="error"
        class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
        role="alert"
      >
        <AlertCircle :size="16" class="text-red-500 mt-0.5 shrink-0" />
        <p class="text-sm text-red-700">{{ error }}</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
        <!-- Plant -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Tanaman <span class="text-red-500">*</span>
          </label>
          <select
            v-model="form.plant_id"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option value="">Pilih tanaman...</option>
            <option v-for="plant in plants" :key="plant.id" :value="plant.id">{{ plant.name }}</option>
          </select>
        </div>

        <!-- Phase -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Tahapan <span class="text-red-500">*</span>
          </label>
          <select
            v-model="form.phase"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option v-for="phase in ADMIN_PHASES" :key="phase.key" :value="phase.key">{{ phase.label }}</option>
          </select>
        </div>

        <!-- Title -->
        <div class="md:col-span-2">
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Judul Tugas <span class="text-red-500">*</span>
          </label>
          <input
            v-model="form.title"
            type="text"
            placeholder="Contoh: Siram tanaman pagi hari"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          />
        </div>

        <!-- Task type -->
        <div class="md:col-span-2">
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Jenis Tugas</label>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <button
              type="button"
              class="flex items-center gap-2.5 px-4 py-3 rounded-xl border-2 text-left transition-all"
              :class="form.task_type === 'manual'
                ? 'border-forest-500 bg-forest-50'
                : 'border-gray-200 bg-white hover:border-gray-300'"
              @click="form.task_type = 'manual'"
            >
              <div class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" :class="form.task_type === 'manual' ? 'bg-forest-600 text-white' : 'bg-gray-100 text-gray-500'">
                <Wrench :size="15" />
              </div>
              <div class="min-w-0">
                <p class="text-sm font-semibold text-gray-900">Tugas Tindakan</p>
                <p class="text-[11px] text-gray-500">Praktik langsung, misal menyiram atau memupuk</p>
              </div>
            </button>
            <button
              type="button"
              class="flex items-center gap-2.5 px-4 py-3 rounded-xl border-2 text-left transition-all"
              :class="form.task_type === 'learn_article'
                ? 'border-forest-500 bg-forest-50'
                : 'border-gray-200 bg-white hover:border-gray-300'"
              @click="form.task_type = 'learn_article'"
            >
              <div class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" :class="form.task_type === 'learn_article' ? 'bg-forest-600 text-white' : 'bg-gray-100 text-gray-500'">
                <BookOpen :size="15" />
              </div>
              <div class="min-w-0">
                <p class="text-sm font-semibold text-gray-900">Pelajari Artikel</p>
                <p class="text-[11px] text-gray-500">Membaca panduan/pengetahuan, tanpa alat</p>
              </div>
            </button>
          </div>
        </div>

        <!-- Knowledge article (only for learn_article) -->
        <div v-if="form.task_type === 'learn_article'" class="md:col-span-2">
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Artikel Pengetahuan Terkait <span class="text-red-500">*</span>
          </label>
          <select
            v-model="form.knowledge_id"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option value="">Pilih artikel...</option>
            <option v-for="article in articles" :key="article.id" :value="article.id">{{ article.title }}</option>
          </select>
          <p class="text-[11px] text-gray-400 mt-1.5">
            Saat user membuka tugas ini, mereka akan diarahkan ke artikel ini.
          </p>
        </div>

        <!-- Duration -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Durasi (menit)</label>
          <input
            v-model.number="form.duration_minutes"
            type="number"
            min="1"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Sort order -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Urutan</label>
          <input
            v-model.number="form.sort_order"
            type="number"
            min="0"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>
      </div>

      <!-- Description -->
      <div>
        <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Deskripsi / Instruksi</label>
        <textarea
          v-model="form.description"
          rows="3"
          placeholder="Instruksi detail cara mengerjakan tugas ini"
          class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-none"
        />
      </div>

      <!-- Tools (only for manual tasks) -->
      <div v-if="form.task_type !== 'learn_article'">
        <div class="flex items-center gap-1.5 mb-2">
          <Wrench :size="14" class="text-amber-500" />
          <label class="text-xs font-semibold text-gray-700">Alat yang Dibutuhkan</label>
          <span class="text-[11px] text-gray-400">(khusus tugas ini)</span>
        </div>

        <div class="flex flex-wrap gap-1.5 mb-2.5">
          <span
            v-for="(tool, i) in form.tools"
            :key="i"
            class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-700 font-medium"
          >
            {{ tool }}
            <button
              type="button"
              class="text-amber-400 hover:text-red-500 transition-colors"
              :aria-label="`Hapus alat ${tool}`"
              @click="removeTool(i)"
            >
              <X :size="12" />
            </button>
          </span>
          <span v-if="form.tools.length === 0" class="text-xs text-gray-400 py-1.5">
            Belum ada alat. Tambahkan di bawah.
          </span>
        </div>

        <div class="flex gap-2">
          <input
            v-model="newTool"
            type="text"
            placeholder="Contoh: Gembor, cangkul kecil, gunting tanaman"
            class="flex-1 px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
            @keyup.enter.prevent="addTool"
          />
          <button
            type="button"
            class="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl text-sm font-semibold bg-amber-500 text-white hover:bg-amber-600 transition-colors"
            @click="addTool"
          >
            <Plus :size="14" />
            Tambah
          </button>
        </div>
      </div>

      <!-- Tips -->
      <div>
        <div class="flex items-center gap-1.5 mb-2">
          <Lightbulb :size="14" class="text-emerald-500" />
          <label class="text-xs font-semibold text-gray-700">Tips</label>
          <span class="text-[11px] text-gray-400">(khusus tugas ini)</span>
        </div>

        <div class="space-y-1.5 mb-2.5">
          <p
            v-for="(tip, i) in form.tips"
            :key="i"
            class="flex items-start gap-2 text-xs text-slate bg-emerald-50/60 border-l-2 border-emerald-300 py-1.5 pl-3 pr-2 rounded-r-lg"
          >
            <span class="flex-1">{{ tip }}</span>
            <button
              type="button"
              class="text-emerald-400 hover:text-red-500 transition-colors shrink-0"
              :aria-label="`Hapus tips ${tip}`"
              @click="removeTip(i)"
            >
              <X :size="12" />
            </button>
          </p>
          <p v-if="form.tips.length === 0" class="text-xs text-gray-400 py-1">
            Belum ada tips. Tambahkan di bawah.
          </p>
        </div>

        <div class="flex gap-2">
          <input
            v-model="newTip"
            type="text"
            placeholder="Contoh: Siram di pagi hari agar air tidak cepat menguap"
            class="flex-1 px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
            @keyup.enter.prevent="addTip"
          />
          <button
            type="button"
            class="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl text-sm font-semibold bg-emerald-500 text-white hover:bg-emerald-600 transition-colors"
            @click="addTip"
          >
            <Plus :size="14" />
            Tambah
          </button>
        </div>
      </div>

      <!-- Active -->
      <label class="flex items-center gap-2.5 cursor-pointer select-none">
        <input
          v-model="form.is_active"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-300 text-forest-600 focus:ring-forest-500"
        />
        <span class="text-sm text-gray-700">Tugas aktif (digunakan untuk progres tanaman)</span>
      </label>

      <!-- Actions -->
      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-100">
        <NuxtLink
          to="/admin/tasks"
          class="px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
        >
          Batal
        </NuxtLink>
        <button
          type="submit"
          :disabled="saving"
          class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
        >
          <Loader2 v-if="saving" :size="14" class="animate-spin" />
          <Save v-else :size="14" />
          {{ saving ? 'Menyimpan...' : 'Simpan Tugas' }}
        </button>
      </div>
    </form>
  </div>
</template>