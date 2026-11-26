/**
 * LangkahTani - Tambah Tanaman Composable
 * Alur fokus ke TANAMAN yang dirawat: lokasi/musim (opsional), pilih tanaman,
 * lalu detail tanaman (tanggal tanam, jumlah, media, lokasi, catatan).
 *
 * Profil kebun (budget, luas lahan, pengalaman) TIDAK lagi ditanyakan di sini —
 * nilainya diambil dari profil kebun yang tersimpan saat onboarding (user_profiles)
 * sebagai default kolom database.
 */
import type { MasterPlant, UserCropInsert } from '~/types/database.types'

export interface LocationData {
  latitude: number
  longitude: number
  locationName: string
}

/** Detail tanaman yang diisi user di langkah terakhir */
export interface CropDetails {
  /** Tanggal mulai tanam (YYYY-MM-DD); default hari ini */
  plantedAt: string
  /** Jumlah tanaman/bibit yang ditanam */
  plantCount: number
  /** Catatan tanaman (opsional) */
  notes: string
}

export interface SeasonInfo {
  season: 'hujan' | 'kemarau' | null
  label: string
  summary: string
}

/** Klasifikasi dataran berdasar elevasi (mdpl) */
export type ElevationBand = 'rendah' | 'sedang' | 'tinggi'

export interface ElevationInfo {
  meters: number
  band: ElevationBand
  label: string
}

export interface GardenProfile {
  mediaTanam: string
  budget: number
  luasLahan: number
}  // Guard module-level: hanya satu insert user_crops yang boleh berjalan
  // bersamaan di seluruh sesi (mencegah dobel-klik cepat membuat 2 crop).
  let cropInsertInFlight = false

  export function useAddPlant() {
  const client = useSupabaseClient<any>()
  const { showCropLimitToast } = useCropLimitToast()

  // Flow state
  const step = useState<number>('add-plant-step', () => 1)
  const location = useState<LocationData | null>('add-plant-location', () => null)
  const seasonInfo = useState<SeasonInfo | null>('add-plant-season', () => null)
  const elevationInfo = useState<ElevationInfo | null>('add-plant-elevation', () => null)
  const locationLoading = useState<boolean>('add-plant-location-loading', () => false)
  const locationError = useState<string | null>('add-plant-location-error', () => null)

  // Garden profile - BUKA pertanyaan user lagi. Nilainya diambil dari profil
  // kebun (user_profiles, diisi saat onboarding) sebagai default kolom DB.
  const profile = useState<GardenProfile>('add-plant-profile', () => ({
    mediaTanam: '',
    budget: 0,
    luasLahan: 0,
  }))
  /** True setelah profil kebun berhasil dimuat dari user_profiles */
  const profileLoaded = useState<boolean>('add-plant-profile-loaded', () => false)

  // Plant data
  const plants = useState<MasterPlant[]>('add-plant-plants', () => [])
  const plantsLoading = useState<boolean>('add-plant-plants-loading', () => false)
  const selectedPlant = useState<MasterPlant | null>('add-plant-selected', () => null)
  const existingPlantIds = useState<string[]>('add-plant-existing', () => [])

  // Detail tanaman (diisi user di step detail)
  const cropDetails = useState<CropDetails>('add-plant-crop-details', () => ({
    plantedAt: new Date().toISOString().slice(0, 10),
    plantCount: 1,
    notes: '',
  }))

  // Save state
  const saving = useState<boolean>('add-plant-saving', () => false)
  const error = useState<string | null>('add-plant-error', () => null)
  const showSuccess = useState<boolean>('add-plant-success', () => false)

  /**
   * Detect user location (geolocation + reverse geocode) and
   * fetch the 7-day forecast to determine the season.
   */
  function requestLocation(): Promise<boolean> {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        locationError.value = 'Browser Anda tidak mendukung geolocation. Anda tetap bisa memilih tanaman secara manual.'
        resolve(false)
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
              const parts = [
                addr.village || addr.suburb || addr.city || addr.town || addr.county,
                addr.state,
              ].filter(Boolean)
              if (parts.length > 0) locationName = parts.join(', ')
            }
          } catch {
            // Ignore geocode errors, use coordinates
          }

          location.value = { latitude, longitude, locationName }

          // Fetch weather to determine season
          await fetchSeason(latitude, longitude)

          locationLoading.value = false
          resolve(true)
        },
        (err) => {
          locationLoading.value = false
          switch (err.code) {
            case err.PERMISSION_DENIED:
              locationError.value = 'Izin lokasi ditolak. Anda tetap bisa memilih tanaman secara manual.'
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
          resolve(false)
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
      )
    })
  }

  /**
   * Klasifikasikan elevasi (mdpl) ke dataran rendah/sedang/tinggi.
   * Standar umum Indonesia: rendah <300 m, sedang 300-700 m, tinggi >700 m.
   */
  function classifyElevation(meters: number): ElevationInfo {
    const band: ElevationBand = meters < 300 ? 'rendah' : meters <= 700 ? 'sedang' : 'tinggi'
    const label = band === 'rendah'
      ? 'Dataran Rendah'
      : band === 'sedang'
        ? 'Dataran Sedang'
        : 'Dataran Tinggi'
    return { meters: Math.round(meters), band, label }
  }

  /**
   * Fetch 7-day forecast from Open-Meteo and derive the season
   * (hujan if >= 4 rainy days in the forecast, otherwise kemarau).
   * Respons juga menyertakan field "elevation" (mdpl) - dipakai untuk
   * pencocokan dataran tanpa panggilan API tambahan.
   */
  async function fetchSeason(latitude: number, longitude: number) {
    try {
      const params = new URLSearchParams({
        latitude: String(latitude),
        longitude: String(longitude),
        daily: ['temperature_2m_max', 'temperature_2m_min', 'precipitation_sum', 'precipitation_probability_max'].join(','),
        timezone: 'Asia/Jakarta',
        forecast_days: '7',
      })
      const data = await $fetch<any>(`https://api.open-meteo.com/v1/forecast?${params}`)
      const daily = data?.daily || {}

      // Elevasi lokasi (gratis, ikut dalam respons forecast)
      if (typeof data?.elevation === 'number') {
        elevationInfo.value = classifyElevation(data.elevation)
      }

      const temps = (daily.temperature_2m_max || []).map((t: number, i: number) =>
        (t + (daily.temperature_2m_min?.[i] || t)) / 2)
      const avgTemp = temps.length > 0 ? Math.round((temps.reduce((a: number, b: number) => a + b, 0) / temps.length) * 10) / 10 : null
      let rainyDays = 0
      for (let i = 0; i < (daily.time || []).length; i++) {
        const precip = daily.precipitation_sum?.[i] || 0
        const prob = daily.precipitation_probability_max?.[i] || 0
        if (precip > 0.5 || prob > 50) rainyDays++
      }

      const season: 'hujan' | 'kemarau' = rainyDays >= 4 ? 'hujan' : 'kemarau'
      seasonInfo.value = {
        season,
        label: season === 'hujan' ? 'Musim Hujan' : 'Musim Kemarau',
        summary: `${rainyDays} dari 7 hari ke depan diperkirakan hujan` +
          (avgTemp !== null ? ` • ±${avgTemp}°C` : ''),
      }
    } catch (e) {
      console.warn('[LangkahTani] fetchSeason error:', e)
      seasonInfo.value = null
    }
  }

  /**
   * Commit a manually-picked location (from map/search) and derive the season.
   */
  async function setManualLocation(latitude: number, longitude: number, locationName: string) {
    location.value = { latitude, longitude, locationName }
    await fetchSeason(latitude, longitude)
  }

  /**
   * Muat profil kebun user (user_profiles, diisi saat onboarding) sebagai
   * default: media tanam, budget, luas lahan, dan lokasi kebun.
   */
  async function loadGardenProfile(): Promise<void> {
    if (profileLoaded.value) return
    try {
      const { data: { session } } = await client.auth.getSession()
      const userId = session?.user?.id
      if (!userId) return

      const { data: prof } = await client
        .from('user_profiles')
        .select('media_tanam, budget, luas_lahan, garden_latitude, garden_longitude, garden_location_name')
        .eq('user_id', userId)
        .maybeSingle()

      if (prof) {
        profile.value = {
          mediaTanam: prof.media_tanam || 'pot_polybag',
          budget: Number(prof.budget) > 0 ? Number(prof.budget) : 150,
          luasLahan: Number(prof.luas_lahan) > 0 ? Number(prof.luas_lahan) : 5,
        }
        // Default lokasi = lokasi kebun dari onboarding (bisa dioverride user)
        if (prof.garden_latitude != null && prof.garden_longitude != null && !location.value) {
          location.value = {
            latitude: Number(prof.garden_latitude),
            longitude: Number(prof.garden_longitude),
            locationName: prof.garden_location_name || '',
          }
          // Musim/elevasi dari lokasi kebun (silent, opsional)
          fetchSeason(Number(prof.garden_latitude), Number(prof.garden_longitude))
        }
      }
    } catch (e) {
      console.warn('[LangkahTani] loadGardenProfile error:', e)
    } finally {
      profileLoaded.value = true
    }
  }

  /**
   * Fetch all master plants + the plant ids the user already has.
   */
  async function fetchPlants() {
    plantsLoading.value = true
    try {
      // Existing plants (all statuses, so paused ones are marked too)
      const { data: { session } } = await client.auth.getSession()
      const userId = session?.user?.id
      if (!userId) {
        error.value = 'Sesi tidak ditemukan. Silakan login kembali.'
        return
      }

      const [{ data: userCrops }, { data: allPlants, error: plantsError }] = await Promise.all([
        // Hanya tanaman AKTIF (planned/growing/paused) yang dilarang didobel.
        // 'harvested' tidak termasuk - tanaman yang sudah dipanen boleh ditanam lagi.
        client.from('user_crops').select('plant_id').eq('user_id', userId).in('status', ['planned', 'growing', 'paused']),
        client.from('master_plants').select('*').eq('is_active', true).order('name'),
      ])

      if (plantsError) {
        console.error('[LangkahTani] fetchPlants error:', plantsError.message)
        error.value = 'Gagal memuat data tanaman.'
        plants.value = []
        return
      }

      existingPlantIds.value = (userCrops || []).map((c: any) => c.plant_id)
      plants.value = (allPlants || []) as MasterPlant[]
    } catch (e) {
      console.error('[LangkahTani] fetchPlants exception:', e)
      error.value = 'Gagal memuat data tanaman.'
      plants.value = []
    } finally {
      plantsLoading.value = false
    }
  }

  /**
   * Save the selected plant as a new crop with sensible defaults.
   * Returns true on success.
   */
  async function saveCrop(): Promise<boolean> {
    if (!selectedPlant.value) {
      error.value = 'Pilih tanaman terlebih dahulu.'
      return false
    }

    saving.value = true
    error.value = null

    try {
      const { data: { session } } = await client.auth.getSession()
      const userId = session?.user?.id
      if (!userId) {
        error.value = 'Sesi tidak ditemukan. Silakan login kembali.'
        return false
      }

      // Validasi: batasi jumlah tanaman aktif (planned/growing/paused).
      // 'harvested' tidak dihitung — sudah jadi history user.
      const { allowed, activeCount } = await canAddCrop(client, userId)
      if (allowed === false && activeCount >= 0) {
        error.value = `Kebun Anda penuh. Maksimal ${MAX_ACTIVE_CROPS} tanaman aktif (saat ini ${activeCount}). Panen tanaman yang ada untuk menambah yang baru.`
        showCropLimitToast(error.value)
        return false
      }

      // Validasi: tolak duplikat tanaman yang masih aktif (belum panen/dihapus)
      const { data: duplicates, error: dupError } = await client
        .from('user_crops')
        .select('id')
        .eq('user_id', userId)
        .eq('plant_id', selectedPlant.value.id)
        .in('status', ['planned', 'growing', 'paused'])
        .limit(1)

      if (dupError) {
        console.error('[LangkahTani] duplicate check error:', dupError.message)
        error.value = 'Gagal memvalidasi tanaman. Coba lagi.'
        return false
      }
      if (duplicates && duplicates.length > 0) {
        error.value = `Tanaman ${selectedPlant.value.name} sudah ada di kebun Anda dan masih aktif.`
        return false
      }

      // Guard anti dobel-klik: naikkan SEBELUM await pertama (duplikat check)
      // supaya dua klik cepat tidak sama-sama lolos saat await masih pending.
      // Flag di-reset di finally apa pun hasilnya.
      if (cropInsertInFlight) {
        error.value = 'Penyimpanan sedang berjalan. Mohon tunggu...'
        return false
      }
      cropInsertInFlight = true

      const now = new Date().toISOString()
      // Tanggal tanam dari pilihan user (YYYY-MM-DD -> ISO waktu pagi lokal)
      const plantedIso = cropDetails.value.plantedAt
        ? new Date(`${cropDetails.value.plantedAt}T08:00:00`).toISOString()
        : now
      const cropData: UserCropInsert = {
        user_id: userId,
        plant_id: selectedPlant.value.id,
        media_tanam: profile.value.mediaTanam || 'pot_polybag',
        luas_lahan: profile.value.luasLahan > 0 ? profile.value.luasLahan : 1,
        budget: profile.value.budget > 0 ? profile.value.budget : 100,
        latitude: location.value?.latitude ?? null,
        longitude: location.value?.longitude ?? null,
        location_name: location.value?.locationName ?? null,
        status: 'growing',
        planted_at: plantedIso,
        plant_count: Math.max(1, Math.round(cropDetails.value.plantCount || 1)),
        notes: cropDetails.value.notes.trim() || null,
      }

      let insertPayload: UserCropInsert = { ...cropData }
      let { error: saveError } = await client.from('user_crops').insert(insertPayload)

      // Fallback: database belum dimigrasi (kolom notes/plant_count belum ada
      // - migrasi 024 belum dijalankan). Ulangi tanpa kolom baru supaya
      // penyimpanan tetap berhasil; detail tanaman diabaikan.
      if (saveError && saveError.message.includes('Could not find the') && /notes|plant_count/.test(saveError.message)) {
        console.warn('[LangkahTani] Kolom notes/plant_count belum ada (migrasi 024 belum dijalankan). Menyimpan tanpa detail tanaman.')
        const { notes, plant_count, ...rest } = insertPayload as any
        insertPayload = rest
        const retry = await client.from('user_crops').insert(insertPayload)
        saveError = retry.error
      }

      if (saveError) {
        console.error('[LangkahTani] saveCrop error:', saveError.message)
        // Trigger DB menolak saat limit tanaman aktif tercapai (kode P0001)
        if (saveError.code === 'P0001' || saveError.message.includes('Maksimal')) {
          error.value = saveError.message
          showCropLimitToast(saveError.message)
          return false
        }
        // Unique index menolak duplikat tanaman aktif (kode 23505)
        if (saveError.code === '23505' || saveError.message.includes('duplicate key')) {
          error.value = `Tanaman ${selectedPlant.value.name} sudah ada di kebun Anda dan masih aktif.`
          return false
        }
        error.value = 'Gagal menyimpan tanaman. ' + saveError.message
        return false
      }

      // Insert berhasil. Guard di-reset di finally.

      // Non-blocking refresh: jalankan generate roadmap + tugas di background
      // supaya tombol konfirmasi langsung selesai ("Menyimpan..." tidak lama).
      // silent=true: jangan flash spinner fullscreen. Kebun Saya menampilkan
      // skeleton per tanaman sampai roadmap selesai dibuat.
      useDashboard().loadDashboard(userId, { silent: true }).catch(() => {})

      showSuccess.value = true
      return true
    } catch (e) {
      console.error('[LangkahTani] saveCrop exception:', e)
      error.value = 'Gagal menyimpan tanaman.'
      return false
    } finally {
      saving.value = false
      cropInsertInFlight = false
    }
  }

  /**
   * Cek apakah tag tanaman cocok dengan musim user.
   */
  function isSeasonMatch(plant: MasterPlant): boolean {
    const season = seasonInfo.value?.season
    if (!season || !plant.climate_tags) return false
    return season === 'hujan'
      ? plant.climate_tags.includes('cocok_hujan')
      : plant.climate_tags.includes('tahan_kering')
  }

  /**
   * Cek apakah tag tanaman cocok dengan dataran lokasi user.
   * Tanaman tanpa elevation_tags dianggap adaptif (cocok di mana saja).
   */
  function isElevationMatch(plant: MasterPlant): boolean {
    const band = elevationInfo.value?.band
    if (!band || !plant.elevation_tags || plant.elevation_tags.length === 0) return true
    return plant.elevation_tags.includes(`dataran_${band}`)
  }

  /**
   * Check if a plant matches the user's location conditions (season + elevation).
   * Cocok penuh = musim DAN dataran sesuai.
   */
  function isPlantMatched(plant: MasterPlant): boolean {
    return isSeasonMatch(plant) && isElevationMatch(plant)
  }

  /**
   * Reset all state (used when leaving the page).
   */
  function reset() {
    step.value = 1
    location.value = null
    seasonInfo.value = null
    elevationInfo.value = null
    locationLoading.value = false
    locationError.value = null
    profile.value = { mediaTanam: '', budget: 0, luasLahan: 0 }
    profileLoaded.value = false
    plants.value = []
    plantsLoading.value = false
    selectedPlant.value = null
    existingPlantIds.value = []
    cropDetails.value = {
      plantedAt: new Date().toISOString().slice(0, 10),
      plantCount: 1,
      notes: '',
    }
    saving.value = false
    error.value = null
    showSuccess.value = false
  }

  return {
    // State
    step: computed(() => step.value),
    location: computed(() => location.value),
    seasonInfo: computed(() => seasonInfo.value),
    elevationInfo: computed(() => elevationInfo.value),
    locationLoading: computed(() => locationLoading.value),
    locationError: computed(() => locationError.value),
    profile: computed(() => profile.value),
    profileLoaded: computed(() => profileLoaded.value),
    cropDetails: computed(() => cropDetails.value),
    plants: computed(() => plants.value),
    plantsLoading: computed(() => plantsLoading.value),
    selectedPlant: computed(() => selectedPlant.value),
    existingPlantIds: computed(() => existingPlantIds.value),
    saving: computed(() => saving.value),
    error: computed(() => error.value),
    showSuccess: computed(() => showSuccess.value),

    // Actions
    setStep: (s: number) => { step.value = s },
    setSelectedPlant: (plant: MasterPlant | null) => { selectedPlant.value = plant },
    setProfile: (data: Partial<GardenProfile>) => {
      profile.value = { ...profile.value, ...data }
    },
    setCropDetails: (data: Partial<CropDetails>) => {
      cropDetails.value = { ...cropDetails.value, ...data }
    },
    loadGardenProfile,
    requestLocation,
    fetchSeason,
    setManualLocation,
    fetchPlants,
    saveCrop,
    isPlantMatched,
    isSeasonMatch,
    isElevationMatch,
    reset,
  }
}