/**
 * LangkahTani - Onboarding Composable
 * Manages onboarding stepper state, plant data, and user crop saving.
 */
import type { MasterPlant, UserCropInsert } from '~/types/database.types'

export type OnboardingStep = 1 | 2 | 3

export interface LocationData {
  latitude: number
  longitude: number
  locationName: string
}

export interface GardenProfile {
  mediaTanam: string
  budget: number
  luasLahan: number
  /** Pengalaman bertani: pemula | menengah | ahli */
  experienceLevel: string
}

export interface OnboardingState {
  step: OnboardingStep
  location: LocationData | null
  profile: GardenProfile
  selectedPlant: MasterPlant | null
  loading: boolean
  saving: boolean
  error: string | null
  plants: MasterPlant[]
  plantsLoading: boolean
  locationLoading: boolean
  locationError: string | null
}

export function useOnboarding() {
  const client = useSupabaseClient<any>()
  const user = useSupabaseUser()

  const step = useState<OnboardingStep>('onboarding-step', () => 1)
  const location = useState<LocationData | null>('onboarding-location', () => null)
  const profile = useState<GardenProfile>('onboarding-profile', () => ({
    mediaTanam: '',
    budget: 0,
    luasLahan: 0,
    experienceLevel: 'pemula',
  }))
  const selectedPlant = useState<MasterPlant | null>('onboarding-plant', () => null)
  const loading = useState<boolean>('onboarding-loading', () => false)
  const saving = useState<boolean>('onboarding-saving', () => false)
  const error = useState<string | null>('onboarding-error', () => null)
  const plants = useState<MasterPlant[]>('onboarding-plants', () => [])
  const plantsLoading = useState<boolean>('onboarding-plants-loading', () => false)
  const locationLoading = useState<boolean>('onboarding-location-loading', () => false)
  const locationError = useState<string | null>('onboarding-location-error', () => null)

  function clearError() {
    error.value = null
    locationError.value = null
  }

  function setStep(newStep: OnboardingStep) {
    clearError()
    step.value = newStep
  }

  function goNext() {
    if (step.value < 3) {
      setStep((step.value + 1) as OnboardingStep)
    }
  }

  function goBack() {
    if (step.value > 1) {
      setStep((step.value - 1) as OnboardingStep)
    }
  }

  // =====================
  // Fetch master plants based on profile filters
  // =====================
  async function fetchPlants() {
    plantsLoading.value = true
    try {
      let query = client.from('master_plants').select('*').eq('is_active', true)

      // Filter by media tanam
      if (profile.value.mediaTanam) {
        query = query.contains('media_tanam', [profile.value.mediaTanam])
      }

      // Filter by budget range (user budget must fit within plant range)
      if (profile.value.budget > 0) {
        query = query
          .lte('estimated_budget_min', profile.value.budget)
          .gte('estimated_budget_max', profile.value.budget)
      }

      // Filter by luas lahan range (user luas must fit within plant range)
      if (profile.value.luasLahan > 0) {
        query = query
          .lte('luas_lahan_min', profile.value.luasLahan)
          .gte('luas_lahan_max', profile.value.luasLahan)
      }

      console.log('[LangkahTani] fetchPlants query:', { media: profile.value.mediaTanam, budget: profile.value.budget, luas: profile.value.luasLahan })

      const { data, error: fetchError } = await query.order('name')

      if (fetchError) {
        console.error('[LangkahTani] fetchPlants error:', fetchError.message)
        error.value = 'Gagal memuat data tanaman.'
        plants.value = []
        return
      }

      plants.value = data || []
    } catch (e) {
      console.error('[LangkahTani] fetchPlants exception:', e)
      error.value = 'Gagal memuat data tanaman.'
      plants.value = []
    } finally {
      plantsLoading.value = false
    }
  }

  // =====================
  // Request browser geolocation
  // =====================
  function requestLocation(): Promise<LocationData | null> {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        locationError.value = 'Browser Anda tidak mendukung geolocation.'
        resolve(null)
        return
      }

      locationLoading.value = true
      locationError.value = null

      navigator.geolocation.getCurrentPosition(
        async (position) => {
          const { latitude, longitude } = position.coords

          // Reverse geocode to get location name
          let locationName = `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`
          try {
            const res = await fetch(
              `https://nominatim.openstreetmap.org/reverse?format=json&lat=${latitude}&lon=${longitude}&accept-language=id`
            )
            const data = await res.json()
            if (data?.address) {
              const addr = data.address
              const parts = [addr.village || addr.suburb || addr.city || addr.town, addr.state || addr.county].filter(Boolean)
              if (parts.length > 0) locationName = parts.join(', ')
            }
          } catch {
            // Ignore geocode errors, use coordinates
          }

          const locData: LocationData = { latitude, longitude, locationName }
          location.value = locData
          locationLoading.value = false
          resolve(locData)
        },
        (err) => {
          locationLoading.value = false
          switch (err.code) {
            case err.PERMISSION_DENIED:
              locationError.value = 'Izin lokasi ditolak. Anda dapat mengisi lokasi secara manual nanti.'
              break
            case err.POSITION_UNAVAILABLE:
              locationError.value = 'Informasi lokasi tidak tersedia.'
              break
            case err.TIMEOUT:
              locationError.value = 'Permintaan lokasi habis waktu. Silakan coba lagi.'
              break
            default:
              locationError.value = 'Gagal mendapatkan lokasi.'
          }
          resolve(null)
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
      )
    })
  }

  // =====================
  // Set location manually (from map picker / search)
  // =====================
  function setManualLocation(latitude: number, longitude: number, locationName: string) {
    locationError.value = null
    location.value = { latitude, longitude, locationName }
  }

  // =====================
  // Save user crop to Supabase
  // =====================
  async function saveUserCrop(): Promise<boolean> {
    if (!selectedPlant.value) {
      error.value = 'Data tidak lengkap untuk menyimpan.'
      return false
    }

    saving.value = true
    clearError()

    try {
      // Get user ID from session (useSupabaseUser may not be hydrated yet)
      const { data: { session } } = await client.auth.getSession()
      const userId = session?.user?.id

      if (!userId) {
        error.value = 'Sesi tidak ditemukan. Silakan login kembali.'
        return false
      }

      // Batasi tanaman aktif (planned/growing/paused) — 'harvested' tidak dihitung.
      // Pada onboarding normal jumlahnya 0, ini hanya pengaman (mis. double-submit).
      const { allowed, activeCount } = await canAddCrop(client, userId)
      if (!allowed && activeCount >= 0) {
        error.value = `Kebun Anda penuh. Maksimal ${MAX_ACTIVE_CROPS} tanaman aktif (saat ini ${activeCount}).`
        return false
      }

      const now = new Date().toISOString()

      // [T31] Apakah ini tanaman PERTAMA user? (sebelum insert — dasar
      // trigger rating "berhasil menambahkan tanaman pertama")
      let isFirstPlant = false
      try {
        const { count } = await client
          .from('user_crops')
          .select('id', { count: 'exact', head: true })
          .eq('user_id', userId)
        isFirstPlant = !count
      } catch { /* deteksi tidak kritis — abaikan */ }

      const cropData: UserCropInsert = {
        user_id: userId,
        plant_id: selectedPlant.value.id,
        media_tanam: profile.value.mediaTanam,
        luas_lahan: profile.value.luasLahan,
        budget: profile.value.budget,
        latitude: location.value?.latitude ?? null,
        longitude: location.value?.longitude ?? null,
        location_name: location.value?.locationName ?? null,
        status: 'growing',
        planted_at: now,
        plant_count: 1,
      }

      const { error: saveError } = await client.from('user_crops').insert(cropData)

      if (saveError) {
        console.error('[LangkahTani] saveUserCrop error:', saveError.message)
        error.value = 'Gagal menyimpan data tanaman. ' + saveError.message
        return false
      }

      // Simpan PROFIL KEBUN ke user_profiles (permanen, dipakai sebagai
      // default "Tambah Tanaman" dan pengalaman user). Upsert karena row
      // profil dibuat otomatis oleh trigger saat signup.
      const { error: profileError } = await client
        .from('user_profiles')
        .update({
          media_tanam: profile.value.mediaTanam,
          budget: profile.value.budget,
          luas_lahan: profile.value.luasLahan,
          garden_latitude: location.value?.latitude ?? null,
          garden_longitude: location.value?.longitude ?? null,
          garden_location_name: location.value?.locationName ?? null,
          experience_level: profile.value.experienceLevel || 'pemula',
        })
        .eq('user_id', userId)
      if (profileError) {
        // Tidak fatal: tanaman sudah tersimpan. Log saja.
        console.error('[LangkahTani] saveUserCrop profile error:', profileError.message)
      }

      // [T31] Tanaman pertama BERHASIL tersimpan di DB -> kandidat ajakan
      // rating (keputusan tampil/cooldown dihitung backend).
      if (isFirstPlant) {
        useRatingFeedback().notifySuccess('first_plant_added').catch(() => {})
      }

      return true
    } catch (e) {
      console.error('[LangkahTani] saveUserCrop exception:', e)
      error.value = 'Gagal menyimpan data tanaman.'
      return false
    } finally {
      saving.value = false
    }
  }

  // =====================
  // Reset onboarding state
  // =====================
  function reset() {
    step.value = 1
    location.value = null
    profile.value = { mediaTanam: '', budget: 0, luasLahan: 0, experienceLevel: 'pemula' }
    selectedPlant.value = null
    plants.value = []
    error.value = null
    locationError.value = null
    loading.value = false
    saving.value = false
  }

  return {
    // State
    step: computed(() => step.value),
    location: computed(() => location.value),
    profile: computed(() => profile.value),
    selectedPlant: computed(() => selectedPlant.value),
    loading: computed(() => loading.value),
    saving: computed(() => saving.value),
    error: computed(() => error.value),
    plants: computed(() => plants.value),
    plantsLoading: computed(() => plantsLoading.value),
    locationLoading: computed(() => locationLoading.value),
    locationError: computed(() => locationError.value),

    // Actions
    setStep,
    goNext,
    goBack,
    fetchPlants,
    requestLocation,
    setManualLocation,
    saveUserCrop,
    clearError,
    reset,

    // Direct setters for profile
    setProfile: (data: Partial<GardenProfile>) => {
      profile.value = { ...profile.value, ...data }
    },
    setSelectedPlant: (plant: MasterPlant | null) => {
      selectedPlant.value = plant
    },
  }
}
