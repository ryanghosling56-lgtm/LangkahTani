<script setup lang="ts">
/**
 * Tambah Tanaman - Add a new plant for an already-onboarded user.
 * Fokus pada TANAMAN yang dirawat, bukan profil kebun:
 *   1. Lokasi (opsional, cocokkan musim/dataran)
 *   2. Pilih Tanaman (dari database, dengan pencarian & filter)
 *   3. Detail Tanaman & Konfirmasi (tanggal tanam, jumlah, media tanam,
 *      lokasi tanaman, catatan)
 *
 * Budget / luas lahan / pengalaman TIDAK ditanyakan lagi — itu profil kebun
 * (diisi sekali saat onboarding). Media tanam & lokasi default mengikuti
 * profil kebun dari user_profiles, tetap bisa diubah per tanaman.
 */
import {
  MapPin,
  MapPinned,
  Navigation,
  Loader2,
  Sprout,
  ArrowLeft,
  ArrowRight,
  CheckCircle,
  Leaf,
  Clock,
  CloudSun,
  Mountain,
  X,
  CalendarDays,
  StickyNote,
} from '@lucide/vue'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Tambah Tanaman - LangkahTani' })

const client = useSupabaseClient<any>()
const route = useRoute()
const { checkOnboardingStatus } = useOnboardingStatus()
const {
  step,
  location,
  seasonInfo,
  elevationInfo,
  locationLoading,
  locationError,
  profile,
  plants,
  plantsLoading,
  selectedPlant,
  existingPlantIds,
  cropDetails,
  saving,
  error,
  showSuccess,
  setStep,
  requestLocation,
  setManualLocation,
  setProfile,
  setCropDetails,
  loadGardenProfile,
  fetchPlants,
  saveCrop,
  setSelectedPlant,
  reset,
} = useAddPlant()

const authChecked = ref(false)

// Batas tanaman aktif (harvested tidak dihitung)
const activeCropCount = ref(0)
const cropLimitReached = ref(false)

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }

  const isOnboarded = await checkOnboardingStatus()
  if (!isOnboarded) { await navigateTo('/onboarding'); return }

  await fetchPlants()
  // Muat profil kebun (media/budget/luas + lokasi kebun) sebagai default
  await loadGardenProfile()

  // HARVEST: "Tanam Lagi" dari Kebun Saya — preselect tanaman yang sama
  // (lifecycle BARU; tanaman lama tetap di riwayat. Unik index DB sudah
  // mengizinkan karena harvested tidak dihitung sebagai aktif.)
  const tanamLagiId = route.query.tanamLagi
  if (typeof tanamLagiId === 'string' && tanamLagiId) {
    const plant = plants.value.find(p => p.id === tanamLagiId)
    if (plant) {
      setSelectedPlant(plant)
      setStep(3) // langsung ke detail tanaman (lokasi default = profil kebun)
    }
  }

  // Cek batas tanaman aktif sebelum user mengisi semua step
  const { allowed, activeCount } = await canAddCrop(client, session.user.id)
  activeCropCount.value = activeCount
  cropLimitReached.value = !allowed

  authChecked.value = true
})

onUnmounted(() => reset())

const canGoNext = computed(() => {
  switch (step.value) {
    case 1: return true // location is optional
    case 2: return !!selectedPlant.value
    case 3: return !!cropDetails.value.plantedAt && cropDetails.value.plantCount >= 1 && !!profile.value.mediaTanam
    default: return false
  }
})

async function handleRequestLocation() {
  const ok = await requestLocation()
  if (ok) {
    // Refresh plants so season badges appear
    await fetchPlants()
  }
}

// =====================
// Manual map location picker (Pilih Daerah di Peta)
// =====================
const showMapModal = ref(false)
const mapPicked = ref<{ lat: number | null; lng: number | null; name: string }>({ lat: null, lng: null, name: '' })
const mapSaving = ref(false)
const mapError = ref<string | null>(null)

function openMapModal() {
  mapError.value = null
  // Prefill with current selection so the map opens centered there
  mapPicked.value = {
    lat: location.value?.latitude ?? null,
    lng: location.value?.longitude ?? null,
    name: location.value?.locationName ?? '',
  }
  showMapModal.value = true
}

function closeMapModal() {
  if (mapSaving.value) return
  showMapModal.value = false
}

function onMapLat(val: number | null) {
  // Only reset the name when coordinates actually change (map re-emits same
  // coords on mount - keep the previously known location name in that case)
  if (mapPicked.value.lat !== val) mapPicked.value.name = ''
  mapPicked.value.lat = val
}

function onMapLng(val: number | null) {
  if (mapPicked.value.lng !== val) mapPicked.value.name = ''
  mapPicked.value.lng = val
}

function onMapName(name: string) {
  mapPicked.value.name = name
}

async function useMapLocation() {
  if (mapPicked.value.lat === null || mapPicked.value.lng === null) return
  mapSaving.value = true
  mapError.value = null

  let name = mapPicked.value.name.trim()
  // If the reverse geocode from the map hasn't arrived yet, resolve the name here
  if (!name) {
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=json&lat=${mapPicked.value.lat}&lon=${mapPicked.value.lng}&accept-language=id`
      )
      const data = await res.json()
      if (data?.address) {
        const addr = data.address
        const parts = [
          addr.village || addr.suburb || addr.hamlet || addr.neighbourhood,
          addr.city || addr.town || addr.county,
          addr.state,
        ].filter(Boolean)
        if (parts.length > 0) name = parts.join(', ')
      }
    } catch { /* fall back to coordinates */ }
  }
  if (!name) {
    name = `${mapPicked.value.lat.toFixed(4)}, ${mapPicked.value.lng.toFixed(4)}`
  }

  await setManualLocation(mapPicked.value.lat, mapPicked.value.lng, name)
  await fetchPlants()
  mapSaving.value = false
  showMapModal.value = false
}

function handleSkipLocation() {
  setStep(2)
}

function handleSelectPlant(plant: any) {
  // Toggle: selecting the same plant deselects
  setSelectedPlant(selectedPlant.value?.id === plant.id ? null : plant)
}

// =====================
// Detail tanaman (CropDetailForm events)
// =====================
function handleUpdatePlantedAt(val: string) {
  setCropDetails({ plantedAt: val })
}

function handleUpdatePlantCount(val: number) {
  setCropDetails({ plantCount: val })
}

function handleUpdateNotes(val: string) {
  setCropDetails({ notes: val })
}

function handleUpdateMediaTanam(val: string) {
  setProfile({ mediaTanam: val })
}

function formatDateId(val: string): string {
  if (!val) return '-'
  return new Date(`${val}T08:00:00`).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })
}

async function handleSave() {
  const success = await saveCrop()
  if (success) {
    setTimeout(() => navigateTo('/dashboard/kebun'), 2000)
  }
}

function goToKebun() {
  navigateTo('/dashboard/kebun')
}

const stepperSteps = [
  { num: 1, label: 'Lokasi' },
  { num: 2, label: 'Tanaman' },
  { num: 3, label: 'Detail' },
]
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-2xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading / Auth Check -->
      <div v-if="!authChecked" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat...</p>
        </div>
      </div>

      <!-- Crop Limit Reached -->
      <div v-else-if="cropLimitReached" class="text-center py-16">
        <div class="w-20 h-20 bg-amber-50 rounded-3xl flex items-center justify-center mx-auto mb-6">
          <Sprout :size="40" class="text-amber-500" />
        </div>
        <h1 class="text-2xl font-display font-bold text-gray-900 mb-2">Kebun Anda Penuh</h1>
        <p class="text-sm text-gray-500 mb-1.5 max-w-sm mx-auto">
          Maksimal <strong>{{ MAX_ACTIVE_CROPS }} tanaman aktif</strong> per kebun. Anda sudah menanam {{ activeCropCount }} tanaman.
        </p>
        <p class="text-xs text-gray-400 mb-8 max-w-sm mx-auto">
          Tanaman yang sudah dipanen tidak dihitung — panen atau hapus tanaman yang ada untuk menambah yang baru.
        </p>
        <NuxtLink
          to="/dashboard/kebun"
          class="inline-flex items-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm"
        >
          <Sprout :size="18" />
          Lihat Kebun Saya
        </NuxtLink>
      </div>

      <!-- Success State -->
      <div v-else-if="showSuccess" class="text-center py-16">
        <div class="w-20 h-20 bg-mint rounded-3xl flex items-center justify-center mx-auto mb-6">
          <CheckCircle :size="40" class="text-forest-600" />
        </div>
        <h1 class="text-2xl font-display font-bold text-gray-900 mb-2">
          {{ selectedPlant?.name }} Berhasil Ditambahkan!
        </h1>
        <p class="text-sm text-gray-500 mb-8 max-w-sm mx-auto">
          Rencana tanam sudah tersimpan. Roadmap perawatan dan tugas harian telah dibuat. Mengalihkan ke Kebun Saya...
        </p>
        <button
          type="button"
          class="inline-flex items-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm"
          @click="goToKebun"
        >
          <Sprout :size="18" />
          Lihat Kebun Saya
        </button>
      </div>

      <!-- Flow -->
      <template v-else>
        <!-- Header -->
        <div class="flex items-center justify-between mb-6">
          <div>
            <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Tambah Tanaman</h1>
            <p class="text-sm text-gray-500 mt-1">
              Pilih tanaman baru dan lengkapi detail perawatannya.
            </p>
          </div>
          <NuxtLink
            to="/dashboard/kebun"
            class="text-sm font-medium text-red-600 hover:text-red-700 transition-colors"
          >
            Batal
          </NuxtLink>
        </div>

        <!-- Stepper -->
        <div class="mb-6">
          <div class="relative h-1.5 bg-gray-200 rounded-full mb-4">
            <div
              class="absolute inset-y-0 left-0 bg-forest-500 rounded-full transition-all duration-500 ease-out"
              :style="{ width: `${((step - 1) / (stepperSteps.length - 1)) * 100}%` }"
            />
          </div>
          <div class="flex items-center justify-between">
            <div
              v-for="s in stepperSteps"
              :key="s.num"
              class="flex flex-col items-center gap-1.5"
            >
              <div
                :class="[
                  'w-9 h-9 rounded-full flex items-center justify-center text-sm font-semibold transition-all duration-300',
                  step === s.num
                    ? 'bg-forest-600 text-white shadow-sm ring-4 ring-forest-100'
                    : step > s.num
                      ? 'bg-forest-500 text-white'
                      : 'bg-gray-200 text-gray-500',
                ]"
              >
                <CheckCircle v-if="step > s.num" :size="16" />
                <span v-else>{{ s.num }}</span>
              </div>
              <span
                :class="[
                  'text-xs font-medium transition-colors duration-200 hidden sm:block',
                  step >= s.num ? 'text-forest-600' : 'text-gray-400',
                ]"
              >
                {{ s.label }}
              </span>
            </div>
          </div>
        </div>

        <!-- Error Alert -->
        <div
          v-if="error"
          class="mb-6 flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
          role="alert"
        >
          <p class="text-sm text-red-700">{{ error }}</p>
        </div>

        <!-- Step Content -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 sm:p-8">

          <!-- Step 1: Location matching (opsional) -->
          <div v-if="step === 1" class="space-y-6">
            <div class="text-center">
              <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
                <MapPin :size="28" class="text-forest-600" />
              </div>
              <h2 class="text-xl font-display font-bold text-gray-900 mb-2">Cocokkan dengan Lokasi?</h2>
              <p class="text-sm text-gray-500 max-w-sm mx-auto">
                Deteksi lokasi untuk menampilkan tanaman yang cocok dengan musim dan dataran di daerah Anda. Langkah ini opsional.
              </p>
            </div>

            <!-- Location found -->
            <div v-if="location" class="p-4 bg-mint border border-forest-200 rounded-xl">
              <div class="flex items-start gap-3">
                <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center shrink-0">
                  <MapPin :size="18" class="text-forest-600" />
                </div>
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-gray-900">{{ location.locationName }}</p>
                  <p class="text-xs text-gray-500 mt-0.5">
                    {{ location.latitude.toFixed(4) }}, {{ location.longitude.toFixed(4) }}
                  </p>
                </div>
              </div>
              <!-- Season summary -->
              <div
                v-if="seasonInfo?.season"
                class="mt-3 flex items-start gap-2 p-3 rounded-lg"
                :class="seasonInfo.season === 'hujan' ? 'bg-sky-50 border border-sky-200' : 'bg-amber-50 border border-amber-200'"
              >
                <CloudSun :size="14" class="mt-0.5 shrink-0" :class="seasonInfo.season === 'hujan' ? 'text-sky-600' : 'text-amber-600'" />
                <div>
                  <p class="text-xs font-bold" :class="seasonInfo.season === 'hujan' ? 'text-sky-800' : 'text-amber-800'">
                    {{ seasonInfo.label }}
                  </p>
                  <p class="text-[11px] mt-0.5" :class="seasonInfo.season === 'hujan' ? 'text-sky-600' : 'text-amber-600'">
                    {{ seasonInfo.summary }}
                  </p>
                </div>
              </div>
            </div>

            <!-- Location error -->
            <div v-if="locationError && !location" class="p-4 bg-amber-50 border border-amber-200 rounded-xl">
              <div class="flex items-start gap-3">
                <Navigation :size="18" class="text-amber-600 mt-0.5 shrink-0" />
                <div>
                  <p class="text-sm font-medium text-amber-800">{{ locationError }}</p>
                  <p class="text-xs text-amber-600 mt-1">Anda tetap bisa memilih tanaman secara manual.</p>
                </div>
              </div>
            </div>

            <!-- Actions -->
            <div class="space-y-3">
              <template v-if="!location">
                <button
                  type="button"
                  :disabled="locationLoading"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm disabled:opacity-50"
                  @click="handleRequestLocation"
                >
                  <Loader2 v-if="locationLoading" :size="16" class="animate-spin" />
                  <Navigation v-else :size="16" />
                  {{ locationLoading ? 'Mendeteksi lokasi...' : 'Deteksi Lokasi Saya' }}
                </button>
                <button
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-forest-700 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 transition-all duration-200"
                  @click="openMapModal"
                >
                  <MapPinned :size="16" />
                  Pilih Daerah di Peta
                </button>
                <button
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-medium text-gray-500 hover:text-gray-700 transition-colors"
                  @click="handleSkipLocation"
                >
                  Lewati, langsung pilih tanaman
                  <ArrowRight :size="16" />
                </button>
              </template>
              <template v-else>
                <button
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm"
                  @click="setStep(2)"
                >
                  Lanjut ke Pilih Tanaman
                  <ArrowRight :size="16" />
                </button>
                <button
                  type="button"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-forest-700 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 transition-all duration-200"
                  @click="openMapModal"
                >
                  <MapPinned :size="16" />
                  Pilih Daerah di Peta
                </button>
                <button
                  type="button"
                  :disabled="locationLoading"
                  class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-gray-600 bg-white border-2 border-gray-200 rounded-xl hover:border-gray-300 hover:bg-gray-50 transition-all duration-200 disabled:opacity-50"
                  @click="handleRequestLocation"
                >
                  <Loader2 v-if="locationLoading" :size="16" class="animate-spin" />
                  <Navigation v-else :size="16" />
                  {{ locationLoading ? 'Memperbarui lokasi...' : 'Deteksi Ulang Lokasi' }}
                </button>
              </template>
            </div>
          </div>

          <!-- Step 2: Plant picker -->
          <div v-else-if="step === 2" class="space-y-5">
            <div class="text-center">
              <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
                <Sprout :size="28" class="text-forest-600" />
              </div>
              <h2 class="text-xl font-display font-bold text-gray-900 mb-2">Pilih Tanaman Anda</h2>
              <p class="text-sm text-gray-500 max-w-sm mx-auto">
                Cari dan pilih tanaman yang ingin Anda tanam dari database.
              </p>
            </div>
            <AddPlantPicker
              :plants="plants"
              :plants-loading="plantsLoading"
              :selected-plant="selectedPlant"
              :existing-plant-ids="existingPlantIds"
              :season-info="seasonInfo"
              :elevation-info="elevationInfo"
              @select="handleSelectPlant"
            />
          </div>

          <!-- Step 3: Detail Tanaman + Konfirmasi -->
          <div v-else-if="step === 3 && selectedPlant" class="space-y-6">
            <CropDetailForm
              :plant-name="selectedPlant.name"
              :planted-at="cropDetails.plantedAt"
              :plant-count="cropDetails.plantCount"
              :notes="cropDetails.notes"
              :media-tanam="profile.mediaTanam"
              :location="location"
              :location-loading="locationLoading"
              @update:planted-at="handleUpdatePlantedAt"
              @update:plant-count="handleUpdatePlantCount"
              @update:notes="handleUpdateNotes"
              @update:media-tanam="handleUpdateMediaTanam"
              @pick-on-map="openMapModal"
              @detect-location="handleRequestLocation"
            />

            <!-- Ringkasan Konfirmasi -->
            <div class="pt-2">
              <h3 class="text-xs font-bold text-gray-900 uppercase tracking-wider mb-3">Ringkasan</h3>
              <div class="bg-mint rounded-2xl border border-forest-100 overflow-hidden">
                <div class="p-4 border-b border-forest-100 flex items-center gap-3">
                  <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center">
                    <Leaf :size="20" class="text-forest-600" />
                  </div>
                  <div class="min-w-0">
                    <h4 class="text-sm font-bold text-gray-900">{{ selectedPlant.name }}</h4>
                    <p v-if="selectedPlant.scientific_name" class="text-xs text-gray-500 italic">
                      {{ selectedPlant.scientific_name }}
                    </p>
                  </div>
                </div>
                <div class="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div class="flex items-start gap-2.5">
                    <CalendarDays :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div>
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Tanggal Tanam</p>
                      <p class="text-sm text-gray-800">{{ formatDateId(cropDetails.plantedAt) }}</p>
                    </div>
                  </div>
                  <div class="flex items-start gap-2.5">
                    <Sprout :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div>
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Jumlah</p>
                      <p class="text-sm text-gray-800">{{ cropDetails.plantCount }} tanaman</p>
                    </div>
                  </div>
                  <div class="flex items-start gap-2.5">
                    <MapPin :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div class="min-w-0">
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Lokasi</p>
                      <p class="text-sm text-gray-800 truncate">
                        {{ location ? (location.locationName || 'Lokasi terpilih') : 'Tidak ditentukan' }}
                      </p>
                    </div>
                  </div>
                  <div v-if="selectedPlant.growth_duration_days" class="flex items-start gap-2.5">
                    <Clock :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div>
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Durasi</p>
                      <p class="text-sm text-gray-800">{{ selectedPlant.growth_duration_days }} hari</p>
                    </div>
                  </div>
                  <div v-if="seasonInfo?.season" class="flex items-start gap-2.5">
                    <CloudSun :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div>
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Musim</p>
                      <p class="text-sm text-gray-800">{{ seasonInfo.label }}</p>
                    </div>
                  </div>
                  <div v-if="elevationInfo" class="flex items-start gap-2.5">
                    <Mountain :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div>
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Ketinggian</p>
                      <p class="text-sm text-gray-800">{{ elevationInfo.label }} (±{{ elevationInfo.meters }} mdpl)</p>
                    </div>
                  </div>
                  <div v-if="cropDetails.notes.trim()" class="flex items-start gap-2.5 sm:col-span-2">
                    <StickyNote :size="15" class="text-gray-400 mt-0.5 shrink-0" />
                    <div class="min-w-0">
                      <p class="text-[10px] font-medium text-gray-400 uppercase tracking-wide">Catatan</p>
                      <p class="text-sm text-gray-800 break-words">{{ cropDetails.notes }}</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- CTA -->
            <button
              type="button"
              :disabled="saving || !canGoNext"
              class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm disabled:opacity-50"
              @click="handleSave"
            >
              <Loader2 v-if="saving" :size="16" class="animate-spin" />
              <Sprout v-else :size="16" />
              {{ saving ? 'Menyimpan...' : 'Tambahkan ke Kebun' }}
            </button>
          </div>
        </div>

        <!-- Navigation -->
        <div class="flex items-center justify-between mt-6">
          <button
            v-if="step > 1"
            type="button"
            class="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-gray-500 hover:text-gray-800 transition-colors"
            @click="setStep(step - 1)"
          >
            <ArrowLeft :size="16" />
            Kembali
          </button>
          <div v-else />

          <button
            v-if="step === 1 || step === 2"
            type="button"
            :disabled="!canGoNext"
            class="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            @click="setStep(step + 1)"
          >
            {{ step === 1 ? 'Pilih Tanaman' : 'Lengkapi Detail' }}
            <ArrowRight :size="16" />
          </button>
        </div>
      </template>
    </div>

    <!-- Map Modal: Pilih Daerah di Peta -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="showMapModal"
        class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="closeMapModal"
      >
        <div
          class="bg-white rounded-2xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto p-5"
          @click.stop
        >
          <!-- Header -->
          <div class="flex items-center justify-between mb-4">
            <div class="flex items-center gap-3">
              <div class="w-10 h-10 bg-forest-50 rounded-xl flex items-center justify-center shrink-0">
                <MapPinned :size="18" class="text-forest-600" />
              </div>
              <div>
                <h3 class="text-sm font-bold text-gray-900">Pilih Daerah di Peta</h3>
                <p class="text-xs text-gray-500 mt-0.5">Cari daerah atau klik peta untuk menetapkan lokasi secara manual.</p>
              </div>
            </div>
            <button
              type="button"
              class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
              @click="closeMapModal"
            >
              <X :size="16" />
            </button>
          </div>

          <!-- Map -->
          <ClientOnly>
            <LocationMap
              :latitude="mapPicked.lat"
              :longitude="mapPicked.lng"
              :location-name="mapPicked.name"
              @lat-change="onMapLat"
              @lng-change="onMapLng"
              @name-change="onMapName"
            />
            <template #fallback>
              <div class="h-[320px] bg-gray-100 rounded-xl flex items-center justify-center">
                <Loader2 :size="20" class="text-forest-500 animate-spin" />
              </div>
            </template>
          </ClientOnly>

          <p v-if="mapError" class="mt-3 text-xs text-red-600">{{ mapError }}</p>

          <!-- Footer buttons -->
          <div class="flex gap-2 mt-4">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
              @click="closeMapModal"
            >
              Batal
            </button>
            <button
              type="button"
              :disabled="mapPicked.lat === null || mapPicked.lng === null || mapSaving"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              @click="useMapLocation"
            >
              <Loader2 v-if="mapSaving" :size="14" class="animate-spin" />
              <MapPinned v-else :size="14" />
              {{ mapSaving ? 'Menyimpan...' : 'Gunakan Lokasi Ini' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>
