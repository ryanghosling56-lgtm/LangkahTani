<script setup lang="ts">
/**
 * HarvestDialog - Dialog "Panen Sekarang" + "Catat Hasil Panen"
 * ============================================================
 * Fitur HARVEST (additive). Satu dialog, 3 langkah internal:
 *   1. guide  : info tanaman + panduan panen (REUSE fase 'Panen'
 *               dari roadmap existing — tanpa data duplikat)
 *   2. form   : catat hasil (tanggal, jumlah, satuan, kualitas,
 *               catatan, foto opsional ke bucket 'content')
 *   3. done   : sukses + celebrasi achievement yang terbuka
 */
import {
  X,
  Wheat,
  CalendarDays,
  Info,
  Sprout,
  StickyNote,
  ImageIcon,
  Loader2,
  CheckCircle2,
  PartyPopper,
  Trophy,
} from '@lucide/vue'
import type { UserCropWithPlant } from '~/composables/useDashboard'
import { buildHarvestGuide } from '~/composables/useHarvest'

const props = defineProps<{
  show: boolean
  crop: UserCropWithPlant | null
  /** Roadmap crop (untuk panduan panen — fase 'Panen' existing) */
  roadmap: any | null
  dayNumber: number
}>()

const emit = defineEmits<{
  (e: 'close'): void
  /** Dipanggil setelah panen tersimpan (parent refresh data) */
  (e: 'harvested', cropId: string): void
}>()

const {
  saving,
  error,
  createHarvest,
  uploadHarvestPhoto,
  uploadingPhoto,
} = useHarvest()

type Step = 'guide' | 'form' | 'done'
const step = ref<Step>('guide')

// Info tanaman untuk langkah panduan
const plantName = computed(() => props.crop?.master_plants?.name || 'Tanaman')
const plantedAt = computed(() => {
  if (!props.crop?.planted_at) return null
  return new Date(props.crop.planted_at).toLocaleDateString('id-ID', {
    day: 'numeric', month: 'long', year: 'numeric',
  })
})
const currentPhase = computed(() => {
  if (!props.roadmap?.phases) return null
  return (
    props.roadmap.phases.find(
      (p: any) => props.dayNumber >= p.start_day && props.dayNumber <= p.end_day
    ) || null
  )
})
const growthDays = computed(() => props.crop?.master_plants?.growth_duration_days ?? null)

// Panduan dari roadmap EXISTING (fase 'Panen') — tidak ada data duplikat
const guide = computed(() => buildHarvestGuide(props.roadmap, growthDays.value))

// ---- Form catat hasil ----
const today = new Date().toISOString().slice(0, 10)
const form = reactive({
  harvestDate: today,
  quantity: '' as string | number,
  unit: 'kg',
  quality: 'baik',
  notes: '',
})
const UNITS = ['kg', 'g', 'buah', 'ikat']
const QUALITIES = [
  { key: 'baik', label: 'Baik' },
  { key: 'cukup', label: 'Cukup' },
  { key: 'kurang', label: 'Kurang' },
]

const photoUrl = ref<string | null>(null)
const photoInput = ref<HTMLInputElement | null>(null)
const formError = ref('')

function pickPhoto() {
  photoInput.value?.click()
}

async function onPhotoSelected(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const { data: { session } } = await useSupabaseClient<any>().auth.getSession()
  if (!session?.user?.id) return
  const url = await uploadHarvestPhoto(file, session.user.id)
  if (url) photoUrl.value = url
  input.value = ''
}

function removePhoto() {
  photoUrl.value = null
}

const quantityNumber = computed(() => {
  const n = Number(String(form.quantity).replace(',', '.'))
  return Number.isFinite(n) ? n : 0
})

function goForm() {
  formError.value = ''
  step.value = 'form'
}

async function submitHarvest() {
  formError.value = ''
  if (!props.crop) return
  if (!form.harvestDate) { formError.value = 'Tanggal panen wajib diisi'; return }
  if (quantityNumber.value <= 0) { formError.value = 'Jumlah hasil panen harus lebih dari 0'; return }

  const { record, unlocked } = await createHarvest({
    userCropId: props.crop.id,
    harvestDate: form.harvestDate,
    quantity: quantityNumber.value,
    unit: form.unit,
    quality: form.quality,
    notes: form.notes.trim() || undefined,
    photoUrl: photoUrl.value,
  })

  if (!record) {
    formError.value = error.value || 'Gagal mencatat hasil panen'
    return
  }

  unlockedNow.value = unlocked
  step.value = 'done'
}

// Achievement yang baru terbuka (langkah done)
const unlockedNow = ref<any[]>([])

function finish() {
  const cropId = props.crop?.id
  resetState()
  emit('close')
  if (cropId) emit('harvested', cropId)
}

function resetState() {
  step.value = 'guide'
  form.harvestDate = new Date().toISOString().slice(0, 10)
  form.quantity = ''
  form.unit = 'kg'
  form.quality = 'baik'
  form.notes = ''
  photoUrl.value = null
  formError.value = ''
  unlockedNow.value = []
}

watch(() => props.show, (v) => {
  if (v) resetState()
})
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="show && crop"
        class="fixed inset-0 z-[60] bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="emit('close')"
      >
        <div
          class="bg-white rounded-2xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto"
          @click.stop
        >
          <!-- ============ LANGKAH 1: PANDUAN ============ -->
          <div v-if="step === 'guide'">
            <!-- Header hijau -->
            <div class="bg-gradient-to-br from-forest-600 to-emerald-600 p-5 rounded-t-2xl relative">
              <button
                type="button"
                class="absolute top-4 right-4 w-8 h-8 rounded-lg flex items-center justify-center text-white/80 hover:bg-white/10 transition-colors"
                @click="emit('close')"
              >
                <X :size="18" />
              </button>
              <div class="flex items-center gap-3">
                <div class="w-12 h-12 bg-white/15 rounded-xl flex items-center justify-center shrink-0">
                  <Wheat :size="24" class="text-amber-300" />
                </div>
                <div class="min-w-0">
                  <p class="text-[11px] font-semibold text-emerald-100 uppercase tracking-wider">Panen Sekarang</p>
                  <h3 class="text-lg font-display font-bold text-white truncate">{{ plantName }}</h3>
                </div>
              </div>
            </div>

            <div class="p-5 space-y-4">
              <!-- Info tanaman -->
              <div class="bg-gray-50 rounded-xl p-3.5 space-y-2 text-sm">
                <div class="flex items-center justify-between gap-3">
                  <span class="text-gray-500 text-xs">Tanggal Mulai Tanam</span>
                  <span class="font-semibold text-gray-800 text-xs flex items-center gap-1">
                    <CalendarDays :size="12" class="text-forest-600" />
                    {{ plantedAt || '-' }}
                  </span>
                </div>
                <div class="flex items-center justify-between gap-3">
                  <span class="text-gray-500 text-xs">Hari ke-</span>
                  <span class="font-semibold text-gray-800 text-xs">{{ dayNumber }}</span>
                </div>
                <div class="flex items-center justify-between gap-3">
                  <span class="text-gray-500 text-xs">Tahapan Saat Ini</span>
                  <span class="font-semibold text-gray-800 text-xs">{{ currentPhase?.name || '-' }}</span>
                </div>
                <div v-if="growthDays" class="flex items-center justify-between gap-3">
                  <span class="text-gray-500 text-xs">Estimasi Masa Panen</span>
                  <span class="font-semibold text-gray-800 text-xs">± {{ growthDays }} hari</span>
                </div>
              </div>

              <!-- Panduan panen (dari roadmap existing) -->
              <div>
                <h4 class="flex items-center gap-1.5 text-xs font-bold text-gray-900 uppercase tracking-wider mb-2">
                  <Info :size="13" class="text-forest-600" />
                  Panduan Panen
                </h4>
                <div v-if="guide.tasks.length" class="space-y-1.5 mb-3">
                  <div
                    v-for="(t, i) in guide.tasks"
                    :key="i"
                    class="flex items-start gap-2 text-sm text-gray-700"
                  >
                    <span class="w-4 h-4 mt-0.5 rounded-full bg-forest-100 text-forest-700 flex items-center justify-center text-[9px] font-bold shrink-0">{{ i + 1 }}</span>
                    {{ t }}
                  </div>
                </div>

                <div v-if="guide.tools.length" class="flex flex-wrap gap-1.5 mb-3">
                  <span
                    v-for="(tool, i) in guide.tools"
                    :key="i"
                    class="inline-flex items-center gap-1 px-2 py-1 bg-mint text-forest-600 border border-forest-200 rounded-lg text-[11px] font-medium"
                  >
                    🧰 {{ tool }}
                  </span>
                </div>

                <div v-if="guide.tips.length" class="bg-amber-50 border border-amber-100 rounded-xl p-3 space-y-1.5">
                  <p
                    v-for="(tip, i) in guide.tips"
                    :key="i"
                    class="text-xs text-amber-800"
                  >
                    💡 {{ tip }}
                  </p>
                </div>
              </div>

              <button
                type="button"
                class="w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-sm"
                @click="goForm"
              >
                <Wheat :size="16" />
                Lanjut: Catat Hasil Panen
              </button>
            </div>
          </div>

          <!-- ============ LANGKAH 2: FORM CATAT ============ -->
          <div v-else-if="step === 'form'">
            <div class="p-5">
              <div class="flex items-center justify-between mb-4">
                <div class="flex items-center gap-2.5">
                  <div class="w-9 h-9 bg-forest-50 rounded-xl flex items-center justify-center shrink-0">
                    <Wheat :size="18" class="text-forest-600" />
                  </div>
                  <div>
                    <h3 class="text-sm font-bold text-gray-900">Catat Hasil Panen</h3>
                    <p class="text-xs text-gray-500">{{ plantName }}</p>
                  </div>
                </div>
                <button
                  type="button"
                  class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:bg-gray-100 transition-colors"
                  @click="emit('close')"
                >
                  <X :size="18" />
                </button>
              </div>

              <div class="space-y-4">
                <!-- Tanggal panen -->
                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
                    Tanggal Panen <span class="text-red-500">*</span>
                  </label>
                  <input
                    v-model="form.harvestDate"
                    type="date"
                    :max="today"
                    class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
                  />
                </div>

                <!-- Jumlah + satuan -->
                <div class="grid grid-cols-2 gap-3">
                  <div>
                    <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
                      Jumlah <span class="text-red-500">*</span>
                    </label>
                    <input
                      v-model="form.quantity"
                      type="text"
                      inputmode="decimal"
                      placeholder="cth: 3.5"
                      class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
                    />
                  </div>
                  <div>
                    <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Satuan</label>
                    <select
                      v-model="form.unit"
                      class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                    >
                      <option v-for="u in UNITS" :key="u" :value="u">{{ u }}</option>
                    </select>
                  </div>
                </div>

                <!-- Kualitas -->
                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Kualitas Hasil</label>
                  <div class="grid grid-cols-3 gap-2">
                    <button
                      v-for="q in QUALITIES"
                      :key="q.key"
                      type="button"
                      class="px-3 py-2.5 rounded-xl text-sm font-semibold border transition-colors"
                      :class="
                        form.quality === q.key
                          ? 'bg-forest-600 border-forest-600 text-white'
                          : 'bg-white border-gray-200 text-gray-700 hover:border-forest-300'
                      "
                      @click="form.quality = q.key"
                    >
                      {{ q.label }}
                    </button>
                  </div>
                </div>

                <!-- Catatan -->
                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Catatan (opsional)</label>
                  <div class="relative">
                    <StickyNote :size="14" class="absolute left-3 top-3.5 text-gray-400" />
                    <textarea
                      v-model="form.notes"
                      rows="2"
                      maxlength="2000"
                      placeholder="cth: Panen pertama, hasil memuaskan"
                      class="w-full pl-9 pr-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-none"
                    />
                  </div>
                </div>

                <!-- Foto -->
                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Foto Hasil Panen (opsional)</label>
                  <div v-if="photoUrl" class="relative rounded-xl overflow-hidden border border-gray-200">
                    <img :src="photoUrl" alt="Foto panen" class="w-full max-h-48 object-cover" />
                    <button
                      type="button"
                      class="absolute top-2 right-2 w-7 h-7 bg-black/50 rounded-lg flex items-center justify-center text-white hover:bg-black/70 transition-colors"
                      @click="removePhoto"
                    >
                      <X :size="14" />
                    </button>
                  </div>
                  <button
                    v-else
                    type="button"
                    :disabled="uploadingPhoto"
                    class="w-full flex items-center justify-center gap-2 px-3.5 py-3 border border-dashed border-gray-300 rounded-xl text-sm text-gray-500 hover:border-forest-400 hover:text-forest-600 transition-colors disabled:opacity-60"
                    @click="pickPhoto"
                  >
                    <Loader2 v-if="uploadingPhoto" :size="15" class="animate-spin" />
                    <ImageIcon v-else :size="15" />
                    {{ uploadingPhoto ? 'Mengunggah...' : 'Pilih Foto (maks 5MB)' }}
                  </button>
                  <input
                    ref="photoInput"
                    type="file"
                    accept="image/jpeg,image/png,image/webp,image/gif"
                    class="hidden"
                    @change="onPhotoSelected"
                  />
                </div>

                <!-- Error -->
                <div
                  v-if="formError"
                  class="text-xs text-red-600 bg-red-50 border border-red-200 rounded-xl px-3 py-2"
                >
                  {{ formError }}
                </div>

                <!-- Actions -->
                <div class="flex gap-2 pt-1">
                  <button
                    type="button"
                    class="px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
                    @click="step = 'guide'"
                  >
                    Kembali
                  </button>
                  <button
                    type="button"
                    :disabled="saving || uploadingPhoto"
                    class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-forest-600 hover:bg-forest-500 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
                    @click="submitHarvest"
                  >
                    <Loader2 v-if="saving" :size="15" class="animate-spin" />
                    <CheckCircle2 v-else :size="15" />
                    {{ saving ? 'Menyimpan...' : 'Simpan Hasil Panen' }}
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- ============ LANGKAH 3: SUKSES ============ -->
          <div v-else class="p-6 text-center">
            <div class="w-16 h-16 mx-auto bg-emerald-100 rounded-full flex items-center justify-center mb-4">
              <PartyPopper :size="30" class="text-emerald-600" />
            </div>
            <h3 class="text-lg font-display font-bold text-gray-900">Panen Tercatat! 🌾</h3>
            <p class="text-sm text-gray-500 mt-1">
              Hasil panen {{ plantName }} sudah masuk riwayat.
            </p>
            <div class="mt-3 inline-flex items-center gap-2 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-2">
              <span class="text-2xl font-bold text-emerald-700">{{ quantityNumber }}</span>
              <span class="text-sm font-semibold text-emerald-700">{{ form.unit }}</span>
              <span class="text-xs text-emerald-600">• kualitas {{ form.quality }}</span>
            </div>

            <!-- Achievement yang terbuka -->
            <div v-if="unlockedNow.length" class="mt-5 space-y-2">
              <div
                v-for="a in unlockedNow"
                :key="a.id"
                class="flex items-center gap-3 p-3 bg-amber-50 border border-amber-200 rounded-xl text-left"
              >
                <div class="w-10 h-10 bg-gradient-to-br from-amber-400 to-yellow-500 rounded-xl flex items-center justify-center shrink-0">
                  <Trophy :size="18" class="text-white" />
                </div>
                <div class="min-w-0">
                  <p class="text-[10px] font-bold text-amber-700 uppercase tracking-wider">🎉 Achievement Terbuka!</p>
                  <p class="text-sm font-bold text-gray-900 truncate">{{ a.name }}</p>
                  <p class="text-xs text-gray-500 truncate">{{ a.description }}</p>
                </div>
              </div>
            </div>

            <button
              type="button"
              class="mt-5 w-full flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors"
              @click="finish"
            >
              <Sprout :size="15" />
              Selesai
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
