<script setup lang="ts">
/**
 * Admin - Plant Form
 * Used by /admin/plants/new and /admin/plants/[id].
 */
import { Loader2, Save, ArrowLeft, AlertCircle } from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'

const props = defineProps<{
  plantId?: string
}>()

const route = useRoute()
// Deep-link dari Kelola Buku Panduan (?from=panduan): kembali ke sana saat simpan/batal
const backLink = computed(() => (route.query.from === 'panduan' ? '/admin/knowledge/panduan' : '/admin/plants'))

const { savePlant, fetchPlantsAdmin, deleteImage, showToast } = useAdmin()

const loading = ref(true)
const saving = ref(false)
const error = ref('')
// Gambar awal saat form dimuat (untuk cleanup file lama di bucket saat diganti)
const originalImageUrl = ref<string | null>(null)

const form = reactive({
  name: '',
  scientific_name: '',
  category: 'sayuran',
  media_tanam: [] as string[],
  estimated_budget_min: 0,
  estimated_budget_max: 0,
  luas_lahan_min: 0,
  luas_lahan_max: 0,
  difficulty: 'mudah',
  growth_duration_days: 30,
  description: '',
  care_tips: '',
  image_url: null as string | null,
  climate_tagsText: '',
  is_active: true,
})

const CATEGORIES = ['sayuran', 'buah', 'rempah', 'bunga', 'jamur']
const MEDIA_OPTIONS = [
  { key: 'pot_polybag', label: 'Pot / Polybag' },
  { key: 'tanah_direct', label: 'Tanah Langsung' },
  { key: 'hidroponik', label: 'Hidroponik' },
]
const DIFFICULTIES = ['mudah', 'sedang', 'sulit']

onMounted(async () => {
  if (props.plantId) {
    const all = await fetchPlantsAdmin()
    const plant = all.find((p: any) => p.id === props.plantId)
    if (plant) {
      form.name = plant.name
      form.scientific_name = plant.scientific_name || ''
      form.category = plant.category
      form.media_tanam = [...plant.media_tanam]
      form.estimated_budget_min = Number(plant.estimated_budget_min) || 0
      form.estimated_budget_max = Number(plant.estimated_budget_max) || 0
      form.luas_lahan_min = Number(plant.luas_lahan_min) || 0
      form.luas_lahan_max = Number(plant.luas_lahan_max) || 0
      form.difficulty = plant.difficulty || 'mudah'
      form.growth_duration_days = plant.growth_duration_days || 30
      form.description = plant.description || ''
      form.care_tips = plant.care_tips || ''
      form.image_url = plant.image_url
      form.climate_tagsText = (plant.climate_tags || []).join(', ')
      form.is_active = (plant as any).is_active !== false
      // Track gambar awal untuk cleanup saat diganti
      originalImageUrl.value = plant.image_url
    } else {
      error.value = 'Tanaman tidak ditemukan'
    }
  }
  loading.value = false
})

function toggleMedia(key: string) {
  const idx = form.media_tanam.indexOf(key)
  if (idx >= 0) {
    form.media_tanam.splice(idx, 1)
  } else {
    form.media_tanam.push(key)
  }
}

async function save() {
  error.value = ''

  if (!form.name.trim()) {
    error.value = 'Nama tanaman wajib diisi'
    return
  }
  if (form.media_tanam.length === 0) {
    error.value = 'Pilih minimal satu media tanam'
    return
  }

  saving.value = true
  try {
    const payload: Partial<MasterPlant> & { is_active?: boolean } = {
      name: form.name.trim(),
      scientific_name: form.scientific_name.trim() || null,
      category: form.category,
      media_tanam: form.media_tanam,
      estimated_budget_min: Math.max(0, Number(form.estimated_budget_min) || 0),
      estimated_budget_max: Math.max(0, Number(form.estimated_budget_max) || 0),
      luas_lahan_min: Math.max(0, Number(form.luas_lahan_min) || 0),
      luas_lahan_max: Math.max(0, Number(form.luas_lahan_max) || 0),
      difficulty: form.difficulty,
      growth_duration_days: Math.max(1, Number(form.growth_duration_days) || 30),
      description: form.description.trim(),
      care_tips: form.care_tips.trim(),
      image_url: form.image_url,
      climate_tags: form.climate_tagsText.split(',').map((t: string) => t.trim()).filter(Boolean),
      is_active: form.is_active,
    }

    const ok = await savePlant(payload, props.plantId)
    if (!ok) {
      error.value = 'Gagal menyimpan tanaman. Pastikan akun Anda berperan admin.'
      return
    }
    // Ganti gambar saat edit: bersihkan file lama di bucket (bukan URL eksternal)
    if (
      props.plantId
      && originalImageUrl.value
      && originalImageUrl.value !== form.image_url
      && originalImageUrl.value.includes('/storage/v1/object/public/content/')
    ) {
      await deleteImage(originalImageUrl.value)
    }
    showToast(props.plantId ? 'Tanaman berhasil diperbarui' : 'Tanaman berhasil dibuat')
    await navigateTo(backLink.value)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-4xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <div class="flex items-center gap-3 mb-6">
      <NuxtLink
        :to="backLink"
        class="w-9 h-9 rounded-lg flex items-center justify-center text-gray-500 hover:bg-gray-100 transition-colors"
        :title="backLink === '/admin/knowledge/panduan' ? 'Kembali ke Buku Panduan' : 'Kembali ke daftar Tanaman'"
      >
        <ArrowLeft :size="18" />
      </NuxtLink>
      <div>
        <h1 class="text-xl font-display font-bold text-gray-900">
          {{ plantId ? 'Edit Tanaman' : 'Tambah Tanaman' }}
        </h1>
        <p class="text-sm text-gray-500">Kelola data tanaman untuk onboarding dan kebun user</p>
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
        <!-- Name -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Nama Tanaman <span class="text-red-500">*</span>
          </label>
          <input
            v-model="form.name"
            type="text"
            placeholder="Contoh: Cabai Rawit"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          />
        </div>

        <!-- Scientific name -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Nama Ilmiah</label>
          <input
            v-model="form.scientific_name"
            type="text"
            placeholder="Contoh: Capsicum frutescens"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          />
        </div>

        <!-- Category -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Kategori</label>
          <select
            v-model="form.category"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option v-for="cat in CATEGORIES" :key="cat" :value="cat" class="capitalize">{{ cat }}</option>
          </select>
        </div>

        <!-- Difficulty -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Tingkat Kesulitan</label>
          <select
            v-model="form.difficulty"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option v-for="d in DIFFICULTIES" :key="d" :value="d" class="capitalize">{{ d }}</option>
          </select>
        </div>

        <!-- Budget min -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Budget Min (Ribu Rp)</label>
          <input
            v-model.number="form.estimated_budget_min"
            type="number"
            min="0"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Budget max -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Budget Max (Ribu Rp)</label>
          <input
            v-model.number="form.estimated_budget_max"
            type="number"
            min="0"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Luas min -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Luas Lahan Min (m2)</label>
          <input
            v-model.number="form.luas_lahan_min"
            type="number"
            min="0"
            step="0.5"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Luas max -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Luas Lahan Max (m2)</label>
          <input
            v-model.number="form.luas_lahan_max"
            type="number"
            min="0"
            step="0.5"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Duration -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Durasi Hingga Panen (hari)</label>
          <input
            v-model.number="form.growth_duration_days"
            type="number"
            min="1"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Climate tags -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Climate Tags</label>
          <input
            v-model="form.climate_tagsText"
            type="text"
            placeholder="cocok_hujan, tahan_kering (koma)"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>
      </div>

      <!-- Media tanam -->
      <div>
        <p class="text-xs font-semibold text-gray-700 mb-2">
          Media Tanam <span class="text-red-500">*</span>
        </p>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="opt in MEDIA_OPTIONS"
            :key="opt.key"
            type="button"
            class="px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors"
            :class="form.media_tanam.includes(opt.key)
              ? 'bg-forest-600 text-white border-forest-600'
              : 'bg-white text-gray-600 border-gray-200 hover:border-forest-300'"
            @click="toggleMedia(opt.key)"
          >
            {{ opt.label }}
          </button>
        </div>
      </div>

      <!-- Status -->
      <label class="flex items-center gap-2.5 cursor-pointer select-none">
        <input
          v-model="form.is_active"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-300 text-forest-600 focus:ring-forest-500"
        />
        <span class="text-sm text-gray-700">Tanaman aktif (tampil untuk user)</span>
      </label>

      <!-- Image -->
      <div>
        <ImageUpload v-model="form.image_url" folder="plants" label="Upload gambar tanaman" />
      </div>

      <!-- Description -->
      <div>
        <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Deskripsi</label>
        <textarea
          v-model="form.description"
          rows="3"
          placeholder="Deskripsi singkat tanaman"
          class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-none"
        />
      </div>

      <!-- Care tips -->
      <div>
        <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Tips Perawatan</label>
        <textarea
          v-model="form.care_tips"
          rows="3"
          placeholder="Tips singkat cara merawat tanaman ini"
          class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-none"
        />
      </div>

      <!-- Actions -->
      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-100">
        <NuxtLink
          :to="backLink"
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
          {{ saving ? 'Menyimpan...' : 'Simpan Tanaman' }}
        </button>
      </div>
    </form>
  </div>
</template>