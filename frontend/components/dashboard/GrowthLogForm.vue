<script setup lang="ts">
/**
 * GrowthLogForm - Form catatan / pengukuran pertumbuhan
 * =====================================================
 * Menangkap semua field wajib & opsional sesuai kontrak backend
 * (backend/app/schemas/growth.py):
 *   tinggi (cm), jumlah daun, lebar kanop/diameter batang + tipe pengukuran,
 *   volume siram + frekuensi, jenis/dosis pupuk, kondisi fisik, warna daun,
 *   gejala hama/penyakit (symptoms), deskripsi/catatan, tanggal catatan,
 *   foto dokumentasi opsional (opsional: konfirmasi fase).
 *
 * Integritas data:
 *   - Field angkos dibiarkan kosong (kirim null), BUKAN 0, agar "belum dicatat"
 *     tetap terbedakan dari "memang nol".
 *   - Validasi klien (rentang + batas teks) mengikuti limit Pydantic backend;
 *     backend memvalidasi ulang, jadi ini UX saja - bukan keamanan.
 *   - Foto diunggah ke Supabase Storage (bucket `content/folder growth-logs/`),
 *     hanya URL yang disimpan ke DB - tidak ada base64/blob di database.
 */
import { computed, reactive, ref, watch } from 'vue'
import type { GrowthLog, GrowthLogInput } from '~/types/growth'

const props = withDefaults(defineProps<{
  cropId: string
  plantName?: string | null
  /** Fase aktif saat ini (untuk opsi konfirmasi fase). */
  phaseNumber?: number | null
  phaseName?: string | null
  /** Bila diisi, mode edit (memuat nilai awal). */
  existing?: GrowthLog | null
  saving?: boolean
}>(), {
  existing: null,
  saving: false,
  phaseNumber: null,
  phaseName: null,
})

const emit = defineEmits<{
  (e: 'submit', payload: GrowthLogInput): Promise<void> | void
  (e: 'cancel'): void
}>()

const client = useSupabaseClient<any>()
const { uploadLogPhoto, deleteLogPhoto, uploadingPhoto, photoError: photoErrorText } = usePlantGrowth()

const today = () => new Date().toISOString().slice(0, 10)

const form = reactive({
  recorded_at: today(),
  height_cm: '',
  leaf_count: '',
  canopy_width_cm: '',
  canopy_measure_type: 'canopy_width' as 'canopy_width' | 'stem_diameter',
  watering_volume_ml: '',
  watering_frequency: '',
  fertilizer_type: '',
  fertilizer_dose: '',
  condition_status: '',
  leaf_color: '',
  symptoms: '',
  description: '',
  photo_url: '',
  confirm_phase: false,
})

const isEdit = computed(() => Boolean(props.existing?.id))

// Muat nilai awal saat mode edit
watch(
  () => props.existing,
  (log) => {
    if (!log) return
    form.recorded_at = (log.recorded_at || '').slice(0, 10) || today()
    form.height_cm = log.height_cm != null ? String(log.height_cm) : ''
    form.leaf_count = log.leaf_count != null ? String(log.leaf_count) : ''
    form.canopy_width_cm = log.canopy_width_cm != null ? String(log.canopy_width_cm) : ''
    form.canopy_measure_type = log.canopy_measure_type === 'stem_diameter'
      ? 'stem_diameter'
      : 'canopy_width'
    form.watering_volume_ml = log.watering_volume_ml != null ? String(log.watering_volume_ml) : ''
    form.watering_frequency = log.watering_frequency || ''
    form.fertilizer_type = log.fertilizer_type || ''
    form.fertilizer_dose = log.fertilizer_dose || ''
    form.condition_status = log.condition_status || ''
    form.leaf_color = log.leaf_color || ''
    form.symptoms = log.symptoms || ''
    form.description = log.description || ''
    form.photo_url = log.photo_url || ''
    form.confirm_phase = false
  },
  { immediate: true },
)

const errors = ref<Record<string, string>>({})
const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const CONDITION_OPTIONS = [
  'Sangat sehat',
  'Sehat',
  'Cukup sehat',
  'Kurang sehat',
  'Stres',
  'Sakit',
]
const LEAF_COLOR_OPTIONS = [
  'Hijau tua',
  'Hijau segar',
  'Hijau muda',
  'Kuning',
  'Kecoklatan',
  'Berbintik',
]

/** Konversi string kosong -> null (bukan 0). */
function numOrNull(raw: string): number | null {
  const t = raw.trim()
  if (t === '') return null
  const n = Number(t)
  return Number.isFinite(n) ? n : null
}

function validate(): boolean {
  const e: Record<string, string> = {}

  if (!form.recorded_at) e.recorded_at = 'Tanggal catatan wajib diisi.'

  // Rentang = limit Pydantic backend (ge/le)
  const check = (key: string, raw: string, min: number, max: number, label: string) => {
    const t = raw.trim()
    if (t === '') return
    const n = Number(t)
    if (!Number.isFinite(n)) e[key] = `${label} harus berupa angka.`
    else if (n < min || n > max) e[key] = `${label} harus antara ${min}–${max}.`
  }
  check('height_cm', form.height_cm, 0, 100000, 'Tinggi')
  check('leaf_count', form.leaf_count, 0, 100000, 'Jumlah daun')
  check('canopy_width_cm', form.canopy_width_cm, 0, 100000, 'Lebar kanop')
  check('watering_volume_ml', form.watering_volume_ml, 0, 1000000, 'Volume penyiraman')

  // Panjang teks = max_length backend
  const limit = (key: string, val: string, max: number, label: string) => {
    if (val.trim().length > max) e[key] = `${label} maksimal ${max} karakter.`
  }
  limit('watering_frequency', form.watering_frequency, 120, 'Frekuensi penyiraman')
  limit('fertilizer_type', form.fertilizer_type, 120, 'Jenis pupuk')
  limit('fertilizer_dose', form.fertilizer_dose, 120, 'Dosis pupuk')
  limit('condition_status', form.condition_status, 60, 'Kondisi fisik')
  limit('leaf_color', form.leaf_color, 60, 'Warna daun')
  limit('symptoms', form.symptoms, 1000, 'Gejala hama/penyakit')
  limit('description', form.description, 2000, 'Deskripsi')

  errors.value = e
  return Object.keys(e).length === 0
}

async function currentUserId(): Promise<string | null> {
  try {
    const { data } = await client.auth.getUser()
    return data.user?.id ?? null
  } catch {
    return null
  }
}

async function onPickPhoto(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  delete errors.value.photo
  if (!file.type.startsWith('image/')) {
    errors.value.photo = 'File harus berupa gambar.'
    return
  }
  uploading.value = true
  try {
    const userId = await currentUserId()
    if (!userId) {
      errors.value.photo = 'Sesi tidak ditemukan. Silakan login ulang.'
      return
    }
    const url = await uploadLogPhoto(file, userId)
    if (url) form.photo_url = url
    else errors.value.photo = photoErrorText.value || 'Gagal mengunggah foto.'
  } finally {
    uploading.value = false
    if (input.value) input.value = ''
  }
}

async function removePhoto() {
  const old = form.photo_url
  form.photo_url = ''
  if (old) {
    try {
      await deleteLogPhoto(old)
    } catch {
      /* penghapusan storage gagal tidak memblokir form */
    }
  }
}

async function submit() {
  if (!validate()) return
  const payload: GrowthLogInput = {
    recorded_at: form.recorded_at,
    height_cm: numOrNull(form.height_cm),
    leaf_count: numOrNull(form.leaf_count),
    canopy_width_cm: numOrNull(form.canopy_width_cm),
    canopy_measure_type: form.canopy_width_cm.trim()
      ? form.canopy_measure_type
      : null,
    watering_volume_ml: numOrNull(form.watering_volume_ml),
    watering_frequency: form.watering_frequency.trim() || null,
    fertilizer_type: form.fertilizer_type.trim() || null,
    fertilizer_dose: form.fertilizer_dose.trim() || null,
    condition_status: form.condition_status.trim() || null,
    leaf_color: form.leaf_color.trim() || null,
    symptoms: form.symptoms.trim() || null,
    description: form.description.trim() || null,
    photo_url: form.photo_url || null,
  }
  if (!isEdit.value) payload.confirm_phase = form.confirm_phase
  await emit('submit', payload)
}

const fieldErr = (k: string) => errors.value[k]
</script>

<template>
  <form class="space-y-4" novalidate @submit.prevent="submit">
    <header class="flex items-center justify-between gap-3">
      <div>
        <h4 class="text-sm font-bold text-charcoal">
          {{ isEdit ? 'Ubah catatan pertumbuhan' : 'Catat pertumbuhan' }}
        </h4>
        <p class="text-[11px] text-slate mt-0.5">
          Isi hanya yang Anda ukur sendiri. Kolom kosong tetap berarti "belum dicatat".
        </p>
      </div>
      <button
        type="button"
        class="text-gray-400 hover:text-charcoal transition-colors"
        aria-label="Tutup form"
        @click="emit('cancel')"
      >
        <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2.5" stroke-linecap="round">
          <path d="M18 6 6 18M6 6l12 12"/>
        </svg>
      </button>
    </header>

    <!-- Tanggal -->
    <div>
      <label class="block text-xs font-bold text-charcoal mb-1" for="gl-date">
        Tanggal catatan <span class="text-red-500">*</span>
      </label>
      <input
        id="gl-date"
        v-model="form.recorded_at"
        type="date"
        class="w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2"
        :class="fieldErr('recorded_at')
          ? 'border-red-300 focus:ring-red-200'
          : 'border-gray-200 focus:ring-forest-200'"
      >
      <p v-if="fieldErr('recorded_at')" class="text-[11px] text-red-500 mt-1">
        {{ fieldErr('recorded_at') }}
      </p>
    </div>

    <!-- Pengukuran inti -->
    <div class="grid grid-cols-2 sm:grid-cols-3 gap-3">
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-height">
          Tinggi (cm)
        </label>
        <input
          id="gl-height"
          v-model="form.height_cm"
          type="number" inputmode="decimal" min="0" max="100000" step="0.1"
          placeholder="mis. 12.5"
          class="w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2"
          :class="fieldErr('height_cm') ? 'border-red-300 focus:ring-red-200' : 'border-gray-200 focus:ring-forest-200'"
        >
        <p v-if="fieldErr('height_cm')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('height_cm') }}</p>
      </div>

      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-leaves">
          Jumlah daun
        </label>
        <input
          id="gl-leaves"
          v-model="form.leaf_count"
          type="number" inputmode="numeric" min="0" max="100000" step="1"
          placeholder="mis. 8"
          class="w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2"
          :class="fieldErr('leaf_count') ? 'border-red-300 focus:ring-red-200' : 'border-gray-200 focus:ring-forest-200'"
        >
        <p v-if="fieldErr('leaf_count')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('leaf_count') }}</p>
      </div>

      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-canopy">
          Lebar kanop / diameter batang (cm)
        </label>
        <input
          id="gl-canopy"
          v-model="form.canopy_width_cm"
          type="number" inputmode="decimal" min="0" max="100000" step="0.1"
          placeholder="mis. 15"
          class="w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2"
          :class="fieldErr('canopy_width_cm') ? 'border-red-300 focus:ring-red-200' : 'border-gray-200 focus:ring-forest-200'"
        >
        <p v-if="fieldErr('canopy_width_cm')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('canopy_width_cm') }}</p>
      </div>

      <div v-if="form.canopy_width_cm.trim()" class="sm:col-span-1">
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-cmtype">
          Tipe pengukuran
        </label>
        <select id="gl-cmtype" v-model="form.canopy_measure_type"
                class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                       focus:outline-none focus:ring-2 focus:ring-forest-200 bg-white">
          <option value="canopy_width">Lebar kanop</option>
          <option value="stem_diameter">Diameter batang</option>
        </select>
      </div>
    </div>

    <!-- Perawatan -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-water">
          Volume penyiraman (ml)
        </label>
        <input
          id="gl-water"
          v-model="form.watering_volume_ml"
          type="number" inputmode="numeric" min="0" max="1000000" step="1"
          placeholder="mis. 250"
          class="w-full rounded-xl border px-3 py-2 text-sm focus:outline-none focus:ring-2"
          :class="fieldErr('watering_volume_ml') ? 'border-red-300 focus:ring-red-200' : 'border-gray-200 focus:ring-forest-200'"
        >
        <p v-if="fieldErr('watering_volume_ml')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('watering_volume_ml') }}
        </p>
      </div>
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-freq">
          Frekuensi penyiraman
        </label>
        <input
          id="gl-freq"
          v-model="form.watering_frequency"
          type="text" maxlength="120"
          placeholder="mis. 1x sehari"
          class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                 focus:outline-none focus:ring-2 focus:ring-forest-200"
        >
        <p v-if="fieldErr('watering_frequency')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('watering_frequency') }}
        </p>
      </div>
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-ftype">
          Jenis pupuk
        </label>
        <input
          id="gl-ftype"
          v-model="form.fertilizer_type"
          type="text" maxlength="120"
          placeholder="mis. NPK 16-16-16"
          class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                 focus:outline-none focus:ring-2 focus:ring-forest-200"
        >
        <p v-if="fieldErr('fertilizer_type')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('fertilizer_type') }}
        </p>
      </div>
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-fdose">
          Dosis pupuk
        </label>
        <input
          id="gl-fdose"
          v-model="form.fertilizer_dose"
          type="text" maxlength="120"
          placeholder="mis. 5 g / liter air"
          class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                 focus:outline-none focus:ring-2 focus:ring-forest-200"
        >
        <p v-if="fieldErr('fertilizer_dose')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('fertilizer_dose') }}
        </p>
      </div>
    </div>

    <!-- Kondisi -->
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-cond">
          Kondisi fisik
        </label>
        <select id="gl-cond" v-model="form.condition_status"
                class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                       focus:outline-none focus:ring-2 focus:ring-forest-200 bg-white">
          <option value="">— pilih —</option>
          <option v-for="c in CONDITION_OPTIONS" :key="c" :value="c">{{ c }}</option>
        </select>
        <p v-if="fieldErr('condition_status')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('condition_status') }}
        </p>
      </div>
      <div>
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-color">
          Warna daun
        </label>
        <select id="gl-color" v-model="form.leaf_color"
                class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                       focus:outline-none focus:ring-2 focus:ring-forest-200 bg-white">
          <option value="">— pilih —</option>
          <option v-for="c in LEAF_COLOR_OPTIONS" :key="c" :value="c">{{ c }}</option>
        </select>
        <p v-if="fieldErr('leaf_color')" class="text-[11px] text-red-500 mt-1">
          {{ fieldErr('leaf_color') }}
        </p>
      </div>
      <div class="sm:col-span-2">
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-pest">
          Gejala hama / penyakit
        </label>
        <textarea
          id="gl-pest"
          v-model="form.symptoms"
          rows="2" maxlength="1000"
          placeholder="mis. daun berlubang kecil, ada rayap di media"
          class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                 focus:outline-none focus:ring-2 focus:ring-forest-200 resize-y"
        />
        <p v-if="fieldErr('symptoms')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('symptoms') }}</p>
      </div>
      <div class="sm:col-span-2">
        <label class="block text-xs font-bold text-charcoal mb-1" for="gl-desc">
          Deskripsi / catatan bebas
        </label>
        <textarea
          id="gl-desc"
          v-model="form.description"
          rows="3" maxlength="2000"
          placeholder="mis. daun mulai melebar, batang kokoh, muncul kuncup bunga kecil"
          class="w-full rounded-xl border border-gray-200 px-3 py-2 text-sm
                 focus:outline-none focus:ring-2 focus:ring-forest-200 resize-y"
        />
        <p v-if="fieldErr('description')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('description') }}</p>
      </div>
    </div>

    <!-- Foto dokumentasi (opsional) -->
    <div>
      <span class="block text-xs font-bold text-charcoal mb-1">
        Foto dokumentasi <span class="font-normal text-slate">(opsional)</span>
      </span>
      <div class="flex items-start gap-3">
        <div
          v-if="form.photo_url"
          class="relative w-20 h-20 rounded-xl overflow-hidden border border-forest-100 bg-mint-light shrink-0"
        >
          <NuxtImg
            :src="form.photo_url"
            :width="160" :height="160"
            format="webp" quality="80"
            fit="cover"
            alt="Foto dokumentasi catatan"
            class="w-full h-full object-cover"
          />
          <button
            type="button"
            class="absolute top-0.5 right-0.5 w-5 h-5 rounded-full bg-black/55 text-white
                   flex items-center justify-center hover:bg-black/80"
            aria-label="Hapus foto"
            @click="removePhoto"
          >
            <svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="3" stroke-linecap="round">
              <path d="M18 6 6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <div class="flex-1">
          <input
            ref="fileInput"
            type="file"
            accept="image/jpeg,image/png,image/webp,image/gif"
            class="hidden"
            @change="onPickPhoto"
          >
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-full border border-forest-200
                   text-forest-700 text-xs font-bold px-3.5 py-2 hover:bg-mint-light transition-colors
                   disabled:opacity-60"
            :disabled="uploading || uploadingPhoto"
            @click="fileInput?.click()"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
              <circle cx="12" cy="13" r="4"/>
            </svg>
            {{ uploading || uploadingPhoto ? 'Mengunggah…' : form.photo_url ? 'Ganti foto' : 'Unggah foto' }}
          </button>
          <p class="text-[10px] text-gray-400 mt-1">
            JPG/PNG/WEBP/GIF, maks 5 MB. Tersimpan di Supabase Storage, bukan di database.
          </p>
          <p v-if="fieldErr('photo')" class="text-[11px] text-red-500 mt-1">{{ fieldErr('photo') }}</p>
        </div>
      </div>
    </div>

    <!-- Konfirmasi fase (hanya saat menambah, bukan edit) -->
    <label
      v-if="!isEdit && phaseNumber"
      class="flex items-start gap-2.5 rounded-2xl border border-forest-100 bg-mint-light/50 p-3 cursor-pointer"
    >
      <input
        v-model="form.confirm_phase"
        type="checkbox"
        class="mt-0.5 w-4 h-4 rounded border-gray-300 text-forest-600 focus:ring-forest-300"
      >
      <span class="text-xs text-charcoal leading-snug">
        Konfirmasi fase saat ini: <strong>{{ phaseName || `Fase ${phaseNumber}` }}</strong>
        <span class="block text-[10px] text-slate mt-0.5">
          Centang bila Anda yakin tanaman benar berada di fase ini - status berubah dari
          "Estimasi sistem" menjadi "Dikonfirmasi pengguna". Tanpa centang, fase tetap
          mengikuti estimasi sistem.
        </span>
      </span>
    </label>

    <!-- Aksi -->
    <div class="flex items-center justify-end gap-2 pt-1">
      <button
        type="button"
        class="rounded-full px-4 py-2 text-xs font-bold text-slate hover:bg-gray-100 transition-colors"
        @click="emit('cancel')"
      >
        Batal
      </button>
      <button
        type="submit"
        class="rounded-full bg-forest-600 hover:bg-forest-700 text-white text-xs font-bold
               px-5 py-2 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
        :disabled="saving || uploading"
      >
        {{ saving ? 'Menyimpan…' : isEdit ? 'Simpan perubahan' : 'Simpan catatan' }}
      </button>
    </div>
  </form>
</template>
