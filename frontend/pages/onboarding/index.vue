<script setup lang="ts">
import { ArrowRight, ArrowLeft, Sprout, CheckCircle, Loader2, MapPinned, X } from '@lucide/vue'

definePageMeta({
  // Revisi: layout khusus tanpa header menu & tanpa footer.
  layout: 'onboarding',
})

useHead({
  title: 'Onboarding - LangkahTani',
})

// Client-side auth check (avoid SSR redirect loop)
const user = useSupabaseUser()
const authChecked = ref(false)

onMounted(() => {
  // Small delay to let Supabase hydrate session from cookie
  const timer = setTimeout(async () => {
    authChecked.value = true
    if (!user.value) {
      navigateTo('/auth')
      return
    }
    // If already onboarded, go to dashboard
    const isOnboarded = await checkOnboardingStatus()
    if (isOnboarded) {
      navigateTo('/dashboard')
    }
  }, 300)
  onUnmounted(() => clearTimeout(timer))
})

const {
  step,
  location,
  profile,
  selectedPlant,
  saving,
  error,
  plants,
  plantsLoading,
  locationLoading,
  locationError,
  setStep,
  goNext,
  goBack,
  fetchPlants,
  requestLocation,
  setManualLocation,
  saveUserCrop,
  clearError,
  setProfile,
  setSelectedPlant,
} = useOnboarding()

const { markOnboarded, checkOnboardingStatus } = useOnboardingStatus()

const router = useRouter()
const showSuccess = ref(false)

// =====================
// Step Navigation
// =====================
const canGoNext = computed(() => {
  switch (step.value) {
    case 1:
      return profile.value.mediaTanam && profile.value.budget > 0 && profile.value.luasLahan > 0
    case 2:
      return !!selectedPlant.value
    default:
      return false
  }
})

async function handleNext() {
  if (step.value === 1) {
    // Fetch plants after garden profile is filled
    await fetchPlants()
  }
  goNext()
}

// =====================
// Location (dipakai step profil kebun)
// =====================
async function handleRequestLocation() {
  await requestLocation()
}

// =====================
// Manual map location picker (Pilih Daerah di Peta)
// =====================
const showMapModal = ref(false)
const mapPicked = ref<{ lat: number | null; lng: number | null; name: string }>({ lat: null, lng: null, name: '' })
const mapSaving = ref(false)

function openMapModal() {
  // Prefill with the current selection so the map opens centered there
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
  // Only reset the name when coordinates actually change (the map re-emits
  // the same coords on mount - keep the previously known location name)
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

  setManualLocation(mapPicked.value.lat, mapPicked.value.lng, name)
  mapSaving.value = false
  showMapModal.value = false
}

// =====================
// Profile
// =====================
function handleUpdateMediaTanam(val: string) {
  setProfile({ mediaTanam: val })
}

function handleUpdateBudget(val: number) {
  setProfile({ budget: val })
}

function handleUpdateLuasLahan(val: number) {
  setProfile({ luasLahan: val })
}

function handleUpdateExperienceLevel(val: string) {
  setProfile({ experienceLevel: val })
}

// =====================
// Plant Selection
// =====================
function handleSelectPlant(plant: any) {
  setSelectedPlant(plant)
}

function handleRefreshPlants() {
  fetchPlants()
}

// =====================
// Save
// =====================
async function handleSave() {
  const success = await saveUserCrop()
  if (success) {
    markOnboarded()
    showSuccess.value = true
    // [T31] Onboarding SELESAI (tanaman pertama sudah tersimpan) ->
    // kandidat ajakan rating; popup menunggu sampai dashboard (pendingOpen)
    useRatingFeedback().notifySuccess('onboarding_completed').catch(() => {})
    // Auto redirect to dashboard after short delay
    setTimeout(() => {
      router.push('/dashboard')
    }, 2000)
  }
}

function handleGoToDashboard() {
  router.push('/dashboard')
}

/**
 * Lewati onboarding (revisi) — hanya tersedia di step 1-2.
 *
 * Step 3 (konfirmasi) TIDAK punya tombol ini: user yang sudah sampai tahap
 * wajib menyelesaikan (mengisi tanaman + konfirmasi) agar tidak ada jalan
 * keluar dari tengah flow.
 *
 * Setelah "Lewati", user mendarat di /dashboard. Menu Dashboard / Kebun /
 * Tugas / Panen tetap TERKUNCI dan menampilkan notifikasi "Lengkapi
 * onboarding dulu" (lihat OnboardingGate di layouts/dashboard.vue) —
 * jadi tidak ada data yang tampil sebelum onboarding benar-benar selesai.
 */
const canSkip = computed(() => step.value < 3)

async function handleSkip() {
  await router.push('/dashboard')
}
</script>

<template>
  <div class="min-h-screen bg-surface">
    <div class="container-eco py-8 sm:py-12">
      <div class="max-w-2xl mx-auto">

        <!-- Loading / Auth Check -->
        <div v-if="!authChecked" class="text-center py-12">
          <Loader2 :size="32" class="text-forest-600 animate-spin mx-auto mb-4" />
          <p class="text-sm text-slate">Memuat...</p>
        </div>

        <!-- Success State -->
        <div v-else-if="showSuccess" class="text-center py-12">
          <div class="w-20 h-20 bg-mint rounded-3xl flex items-center justify-center mx-auto mb-6">
            <CheckCircle :size="40" class="text-forest-600" />
          </div>
          <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Siap Bertani!</h1>
          <p class="text-slate mb-8 max-w-sm mx-auto">
            Rencana tanam Anda sudah tersimpan. Mengalihkan ke dashboard...
          </p>
          <button
            type="button"
            class="inline-flex items-center gap-2 px-7 py-3.5 text-base font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md"
            @click="handleGoToDashboard"
          >
            <Sprout :size="18" />
            Masuk ke Dashboard
          </button>
        </div>

        <!-- Onboarding Flow -->
        <template v-else>
          <!-- Stepper -->
          <OnboardingStepper :current-step="step" />

          <!-- Error Alert -->
          <div
            v-if="error"
            class="mb-6 flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
            role="alert"
          >
            <p class="text-sm text-red-700">{{ error }}</p>
          </div>

          <!-- Step Content -->
          <div class="bg-white rounded-2xl shadow-eco-lg p-6 sm:p-8">

            <!-- Step 1: Garden Profile (lokasi kebun + media + budget + luas + pengalaman) -->
            <StepGardenProfile
              v-if="step === 1"
              :media-tanam="profile.mediaTanam"
              :budget="profile.budget"
              :luas-lahan="profile.luasLahan"
              :experience-level="profile.experienceLevel"
              :location="location"
              :location-loading="locationLoading"
              :location-error="locationError"
              @update:media-tanam="handleUpdateMediaTanam"
              @update:budget="handleUpdateBudget"
              @update:luas-lahan="handleUpdateLuasLahan"
              @update:experience-level="handleUpdateExperienceLevel"
              @request-location="handleRequestLocation"
              @pick-on-map="openMapModal"
            />

            <!-- Step 2: Plant Recommendations -->
            <StepPlantRecommendations
              v-else-if="step === 2"
              :plants="plants"
              :plants-loading="plantsLoading"
              :selected-plant="selectedPlant"
              :media-tanam="profile.mediaTanam"
              :budget="profile.budget"
              :luas-lahan="profile.luasLahan"
              @select="handleSelectPlant"
              @refresh="handleRefreshPlants"
            />

            <!-- Step 3: Confirmation -->
            <StepConfirmation
              v-else-if="step === 3 && selectedPlant"
              :plant="selectedPlant"
              :location="location"
              :media-tanam="profile.mediaTanam"
              :budget="profile.budget"
              :luas-lahan="profile.luasLahan"
              :saving="saving"
              @save="handleSave"
            />
          </div>

          <!-- Navigation Buttons (sticky: selalu terlihat tanpa scroll) -->
          <div
            v-if="step < 3"
            class="sticky bottom-0 z-10 mt-6 -mx-3 px-3 py-3 flex items-center justify-between gap-3 bg-surface/95 backdrop-blur border-t border-gray-200/70 sm:-mx-4 sm:px-4"
          >
            <button
              v-if="step > 1"
              type="button"
              class="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-slate hover:text-charcoal transition-colors duration-200"
              @click="goBack"
            >
              <ArrowLeft :size="16" />
              Kembali
            </button>
            <div v-else />

            <div class="flex items-center gap-2 sm:gap-3">
              <!-- Lewati (hanya step 1-2; step 3 wajib selesai) -->
              <button
                v-if="canSkip"
                type="button"
                class="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-slate hover:text-charcoal hover:bg-gray-100 rounded-xl transition-all duration-200"
                @click="handleSkip"
              >
                Lewati dulu
              </button>

              <button
                type="button"
                :disabled="!canGoNext"
                class="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
                @click="handleNext"
              >
                Selanjutnya
                <ArrowRight :size="16" />
              </button>
            </div>
          </div>

          <!-- Back button for confirmation step -->
          <div v-if="step === 3" class="mt-6">
            <button
              type="button"
              class="inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium text-slate hover:text-charcoal transition-colors duration-200"
              @click="goBack"
            >
              <ArrowLeft :size="16" />
              Kembali
            </button>
          </div>
        </template>
      </div>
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
                <h3 class="text-sm font-bold text-charcoal">Pilih Daerah di Peta</h3>
                <p class="text-xs text-slate mt-0.5">Cari daerah atau klik peta untuk menetapkan lokasi secara manual.</p>
              </div>
            </div>
            <button
              type="button"
              class="w-8 h-8 rounded-lg flex items-center justify-center text-slate hover:bg-gray-100 hover:text-charcoal transition-colors"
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

          <!-- Footer buttons -->
          <div class="flex gap-2 mt-4">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-slate text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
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
