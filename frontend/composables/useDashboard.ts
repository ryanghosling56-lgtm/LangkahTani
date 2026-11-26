/**
 * LangkahTani - Dashboard Composable
 * Manages crops, roadmaps, weather, and daily tasks for the dashboard.
 */
import type {
  UserCrop,
  MasterPlant,
  CropRoadmap,
  RoadmapData,
  RoadmapPhase,
  DailyTask,
  DailyTaskInsert,
  DailyWeather,
  WeatherSummary,
} from '~/types/database.types'

// WMO Weather Code mapping
const WMO_LABELS: Record<number, string> = {
  0: 'Cerah',
  1: 'Cerah Sebagian',
  2: 'Berawan',
  3: 'Berawan Tebal',
  45: 'Berkabut',
  48: 'Berkabut Embun',
  51: 'Gerimis Ringan',
  53: 'Gerimis Sedang',
  55: 'Gerimis Lebat',
  61: 'Hujan Ringan',
  63: 'Hujan Sedang',
  65: 'Hujan Lebat',
  71: 'Salju Ringan',
  73: 'Salju Sedang',
  75: 'Salju Lebat',
  80: 'Hujan Badai Ringan',
  81: 'Hujan Badai Sedang',
  82: 'Hujan Badai Hebat',
  95: 'Petir',
  96: 'Petir + Hujan',
  99: 'Petir + Hujan Hebat',
}

// Keywords that indicate watering tasks
const WATERING_KEYWORDS = ['siram', 'penyiraman', 'air', 'watering', 'basahi']

// Guard module-level: cegah dua loadDashboard berjalan bersamaan (mis. dipanggil
// dari background refresh add-plant + mount halaman dashboard hampir bersamaan).
// Dobel-panggilan bisa membuat roadmap/tugas dobel untuk crop yang sama dan
// memicu 2x panggilan Gemini (lemot + buang kuota).
let dashboardLoadInFlight: Promise<void> | null = null
let dashboardLoadUserId: string | null = null
// Counter versi data: naik setiap ada mutasi tugas (clear/toggle). Load yang
// dimulai sebelum mutasi tidak boleh menimpa state dengan snapshot basi.
let dashboardDataVersion = 0

export function useDashboard() {
  const client = useSupabaseClient<any>()

  // State
  const loading = useState<boolean>('dashboard-loading', () => true)
  const error = useState<string | null>('dashboard-error', () => null)

  // Crops with plant info
  const crops = useState<UserCropWithPlant[]>('dashboard-crops', () => [])

  // ALL crops including paused (used by Kebun page for pause/resume management)
  const allCrops = useState<UserCropWithPlant[]>('dashboard-all-crops', () => [])

  // Roadmaps keyed by crop_id
  const roadmaps = useState<Record<string, RoadmapData>>('dashboard-roadmaps', () => ({}))

  // Crop yang sedang membuat roadmap di background (via Gemini) -
  // dipakai Kebun Saya untuk menampilkan skeleton sampai roadmap siap
  const generatingRoadmaps = useState<Record<string, boolean>>('dashboard-roadmap-generating', () => ({}))

  // Today's tasks
  const todayTasks = useState<DailyTaskWithMeta[]>('dashboard-tasks', () => [])
  /**
   * Transisi cuaca per task id (untuk badge di DailyTaskCard):
   * 'skipped' = baru otomatis terskip, 'released' = skip baru dilepas.
   * Isinya sementara (auto-clear 60 detik di recheckWateringSkips).
   */
  const weatherTransitions = useState<Record<string, 'skipped' | 'released'>>('dashboard-weather-transitions', () => ({}))

  // Weather
  const weather = useState<WeatherSummary | null>('dashboard-weather', () => null)
  const weatherLoading = useState<boolean>('dashboard-weather-loading', () => false)

  // Today's date info (recalculated each time to handle midnight rollover)
  function getToday() { return new Date() }
  function getTodayStr() { return getToday().toISOString().split('T')[0] }
  /**
   * Fetch user crops with plant info
   */
  async function fetchCrops(authUserId: string, includePaused = false): Promise<UserCropWithPlant[]> {
    console.log('[LangkahTani] fetchCrops for user:', authUserId)
    const { data, error: fetchError } = await client
      .from('user_crops')
      .select('*, master_plants(*)')
      .eq('user_id', authUserId)
      .in('status', includePaused ? ['planned', 'growing', 'paused', 'harvested'] : ['planned', 'growing'])
      .order('created_at', { ascending: false })

    if (fetchError) {
      console.error('[LangkahTani] fetchCrops error:', fetchError.message)
      return []
    }
    console.log('[LangkahTani] fetchCrops result:', data?.length, 'crops')
    return (data || []) as UserCropWithPlant[]
  }

  /**
   * Load ALL crops (including paused) + their roadmaps.
   * `crops` stays active-only so dashboard/tasks ignore paused plants.
   */
  async function loadAllCrops(authUserId: string, options?: { silent?: boolean }) {
    // Kelola loading agar akses LANGSUNG ke halaman yang memakai fungsi ini
    // (misal /dashboard/kebun) tidak menggantung di spinner selamanya.
    // silent=true untuk refresh di tengah interaksi (jangan flash spinner fullscreen).
    if (!options?.silent) loading.value = true
    try {
      // Crops + roadmaps paralel (hemat 1 round-trip; query roadmap
      // cukup difilter by user, tidak perlu menunggu daftar crop id)
      const [cropsList, maps] = await Promise.all([
        fetchCrops(authUserId, true),
        fetchRoadmaps(authUserId),
      ])

      allCrops.value = cropsList
      // Dashboard/tugas hanya peduli tanaman yang sedang tumbuh
      // (paused & harvested disembunyikan dari perhitungan harian)
      crops.value = cropsList.filter(c => c.status === 'growing' || c.status === 'planned')
      roadmaps.value = { ...maps }
      return cropsList
    } finally {
      if (!options?.silent) loading.value = false
    }
  }

  /**
   * Set crop status (e.g. 'paused' to stop progress, 'growing' to resume)
   */
  async function setCropStatus(cropId: string, status: string): Promise<boolean> {
    // Hitung hari paused sebelumnya untuk freeze/unfreeze day counter
    const crop = allCrops.value.find(c => c.id === cropId)
    const patch: Record<string, any> = { status }

    if (status === 'paused') {
      // Catat kapan tanaman mulai dijeda
      patch.paused_at = new Date().toISOString()
    } else if (status === 'growing' && crop) {
      // Saat resume: akumulasi total hari paused ke paused_days,
      // lalu reset paused_at. Hasilnya day counter melanjutkan dari
      // nilai saat dijeda, bukan melompat.
      if (crop.paused_at) {
        const pausedFrom = new Date(crop.paused_at)
        const daysPaused = Math.max(0, Math.floor((Date.now() - pausedFrom.getTime()) / (1000 * 60 * 60 * 24)))
        const prior = (crop as any).paused_days || 0
        patch.paused_days = prior + daysPaused
      }
      patch.paused_at = null
    }

    const { error } = await client
      .from('user_crops')
      .update(patch)
      .eq('id', cropId)

    if (error) {
      console.error('[LangkahTani] setCropStatus error:', error.message)
      return false
    }

    // Update local states (merge patch agar paused_at/paused_days ikut terupdate)
    const idx = allCrops.value.findIndex(c => c.id === cropId)
    if (idx !== -1) {
      allCrops.value[idx] = { ...allCrops.value[idx], ...patch }
      allCrops.value = [...allCrops.value]
    }
    crops.value = allCrops.value.filter(c => c.status === 'growing' || c.status === 'planned')
    return true
  }

  /**
   * Fetch roadmaps for given crop IDs.
   * cropIds opsional - jika tidak diberikan, ambil semua roadmap milik user
   * (semua roadmap pasti milik crop user sendiri via RLS).
   */
  async function fetchRoadmaps(authUserId: string, cropIds?: string[]): Promise<Record<string, RoadmapData>> {
    if (cropIds && cropIds.length === 0) return {}

    let query = client
      .from('crop_roadmaps')
      .select('*')
      .eq('user_id', authUserId)
      .eq('status', 'active')
      .order('created_at', { ascending: false })

    if (cropIds) query = query.in('crop_id', cropIds)

    const { data, error: fetchError } = await query

    if (fetchError) {
      console.warn('[LangkahTani] fetchRoadmaps error:', fetchError.message)
      return {}
    }

    const map: Record<string, RoadmapData> = {}
    for (const row of (data || []) as CropRoadmap[]) {
      if (!map[row.crop_id]) {
        map[row.crop_id] = row.roadmap_data
      }
    }
    console.log('[LangkahTani] fetchRoadmaps:', Object.keys(map).length, 'roadmaps found')
    return map
  }

  /**
   * Calculate day_number for a crop based on planted_at.
   * Hari saat tanaman dijeda TIDAK dihitung — progress "membeku"
   * selama status 'paused' dan berlanjut setelah di-resume.
   *
   * Rumus: hari efektif = (anchor - tanam) - total_hari_paused + 1
   * - anchor = sekarang, KECUALI sedang paused (maka paused_at)
   * - paused_days di-akumulasi setiap kali resume (lihat setCropStatus)
   */
  function getDayNumber(crop: UserCropWithPlant): number {
    const dateRef = crop.planted_at || crop.created_at
    if (!dateRef) return 1

    const priorPausedDays = (crop as any).paused_days || 0

    // Sedang paused -> hari membeku di paused_at
    const anchorMs = (crop.status === 'paused' && crop.paused_at)
      ? new Date(crop.paused_at).getTime()
      : getToday().getTime()

    const elapsedDays = Math.floor((anchorMs - new Date(dateRef).getTime()) / (1000 * 60 * 60 * 24))
    const effectiveDays = Math.max(0, elapsedDays - priorPausedDays)
    return Math.max(1, effectiveDays + 1)
  }

  /**
   * Find which phase a crop is in based on day_number
   */
  function getCurrentPhase(roadmap: RoadmapData, dayNumber: number): RoadmapPhase | null {
    for (const phase of roadmap.phases) {
      if (dayNumber >= phase.start_day && dayNumber <= phase.end_day) {
        return phase
      }
    }
    // If past all phases, return last phase
    if (roadmap.phases.length > 0 && dayNumber > roadmap.phases[roadmap.phases.length - 1].end_day) {
      return roadmap.phases[roadmap.phases.length - 1]
    }
    // Before first phase
    return roadmap.phases[0] || null
  }

  /**
   * Check if today's weather is rainy
   * - Pertimbangkan kondisi saat ini (current) untuk keputusan "hari ini hujan?"
   * - Pertimbangkan juga prediksi harian/jendela hujan hari ini, tapi lebih konservatif
   */
  function isRainyToday(): boolean {
    if (!weather.value) return false

    // 1) Cek kondisi saat ini terlebih dahulu (paling akurat)
    if (weather.value.current) {
      const cur = weather.value.current
      // Jika sedang hujan (precipitation > 0) atau probabilitas hujan saat ini cukup tinggi
      if (cur.precipitation > 0.1) return true
      // Beberapa sumber tidak mengisi precipitation_probability untuk current; abaikan jika 0
      // tapi tetap aman
    }

    // 2) Cek jendela hujan hari ini (jam-jam mendatang)
    const now = new Date()
    const hhmm = now.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', hour12: false })
    if (Array.isArray(weather.value.rain_windows_today) && weather.value.rain_windows_today.length > 0) {
      for (const w of weather.value.rain_windows_today) {
        // Hanya pertimbangkan jendela yang relevan (sedang berlangsung atau akan datang dalam waktu dekat)
        // Cek apakah sekarang masuk jendela atau jendela dimulai dalam <= 2 jam
        if (w.probability >= 60 || w.precipitation_mm >= 1) {
          // Bandingkan waktu sederhana HH:MM
          const toMin = (t: string) => { const [h,m]=t.split(':'); return parseInt(h)*60 + parseInt(m) }
          const nowMin = toMin(hhmm)
          const startMin = toMin(w.start)
          const endMin = toMin(w.end)
          if (nowMin >= startMin && nowMin <= endMin) return true
          if (startMin > nowMin && startMin - nowMin <= 120) return true // dalam 2 jam
        }
      }
    }

    // 3) Fallback: prediksi harian - lebih konservatif
    const todayWeather = weather.value.daily.find(d => d.date === getTodayStr())
    if (!todayWeather) return false
    // Turunkan ambang: hanya skip jika hujan cukup signifikan / probabilitas tinggi
    return todayWeather.precipitation_sum > 2.0 || todayWeather.precipitation_probability > 70
  }

  /**
   * Check if a task text is a watering task
   */
  function isWateringTask(taskText: string): boolean {
    const lower = taskText.toLowerCase()
    return WATERING_KEYWORDS.some(kw => lower.includes(kw))
  }

  /**
   * Fetch or create today's tasks from roadmap
   */
  async function fetchOrCreateTasks(
    authUserId: string,
    cropId: string,
    roadmapId: string,
    roadmap: RoadmapData,
    dayNumber: number,
  ): Promise<DailyTaskWithMeta[]> {
    // Determine the current phase first (needed for both existing & new tasks)
    const phase = getCurrentPhase(roadmap, dayNumber)

    // Try to fetch existing tasks for today
    const { data: existing, error: fetchErr } = await client
      .from('daily_tasks')
      .select('*')
      .eq('user_id', authUserId)
      .eq('crop_id', cropId)
      .eq('day_number', dayNumber)
      .order('task_index')

    if (fetchErr) {
      console.error('[LangkahTani] fetchTasks error:', fetchErr.message)
    }

    if (existing && existing.length > 0) {
      // Backfill per-task data on rows created before per-task tools/tips existed.
      // Hanya mengisi dari data per-tugas roadmap (task_tools/task_tips) —
      // TIDAK pernah menyalin data fase (shared) ke semua tugas.
      if (phase) {
        const patchOps: Promise<any>[] = []
        const tasks = (existing as any[]).map((row, index) => {
          const tools = phase.task_tools?.[index] || []
          const tips = phase.task_tips?.[index] || []
          const taskType = phase.task_types?.[index] || 'manual'
          const hasNewData = tools.length > 0 || tips.length > 0 || taskType !== 'manual'
          const rowEmpty = (!row.tools || row.tools.length === 0) && (!row.tips || row.tips.length === 0)
          if (hasNewData && rowEmpty) {
            patchOps.push(
              Promise.resolve(
                client.from('daily_tasks').update({ tools, tips, task_type: taskType }).eq('id', row.id)
              )
            )
            return { ...row, tools, tips, task_type: taskType }
          }
          return row
        })
        if (patchOps.length) {
          const results = await Promise.all(patchOps)
          const failed = results.filter(r => r?.error)
          if (failed.length) console.warn('[LangkahTani] patch task data errors:', failed.length)
          console.log('[LangkahTani] Patched per-task data for', patchOps.length, 'existing tasks')
        }
        return tasks as DailyTaskWithMeta[]
      }
      console.log('[LangkahTani] Found', existing.length, 'existing tasks for day', dayNumber)
      return existing as DailyTaskWithMeta[]
    }

    if (!phase) {
      console.warn('[LangkahTani] No phase found for day', dayNumber)
      return []
    }

    console.log('[LangkahTani] Creating tasks for phase', phase.name, '- day', dayNumber, '- tasks:', phase.tasks.length)

    const rainy = isRainyToday()
    const validRoadmapId = roadmapId && !roadmapId.startsWith('local-') ? roadmapId : null
    const inserts: DailyTaskInsert[] = phase.tasks.map((taskText, index) => {
      const skipWater = rainy && isWateringTask(taskText)
      return {
        user_id: authUserId,
        crop_id: cropId,
        roadmap_id: validRoadmapId,
        day_number: dayNumber,
        phase_number: phase.phase,
        task_index: index,
        task_text: taskText,
        task_type: phase.task_types?.[index] || 'manual',
        tools: phase.task_tools?.[index] || [],
        tips: phase.task_tips?.[index] || [],
        skipped_by_weather: skipWater,
        skip_reason: skipWater ? 'Hujan hari ini - penyiraman tidak diperlukan' : null,
      }
    })

    const { data: created, error: insertError } = await client
      .from('daily_tasks')
      .insert(inserts)
      .select()

    if (insertError) {
      console.error('[LangkahTani] createTasks error:', insertError.message, insertError.details, insertError.hint)
      return []
    }

    console.log('[LangkahTani] Created', created?.length, 'tasks for day', dayNumber)
    return (created || []) as DailyTaskWithMeta[]
  }

  /**
   * Get auth user ID from session (not from useSupabaseUser which may not be hydrated)
   */
  async function getAuthUserId(): Promise<string | null> {
    const { data: { session } } = await client.auth.getSession()
    return session?.user?.id || null
  }

  /**
   * Lokasi user berjenjang (dipakai widget cuaca dashboard):
   *   1. Tanaman aktif pertama yang punya koordinat
   *   2. Profil kebun onboarding (user_profiles.garden_* — migrasi 024)
   *   3. Lokasi akun di Settings (user_profiles.latitude/longitude)
   */
  async function resolveUserLocation(userId: string): Promise<{ lat: number; lng: number } | null> {
    try {
      // Prioritas 1: crop aktif dengan koordinat
      const { data: crops } = await client
        .from('user_crops')
        .select('latitude, longitude, status')
        .eq('user_id', userId)
        .in('status', ['active', 'growing'])
        .order('created_at', { ascending: true })
        .limit(5)
      if (crops && crops.length > 0) {
        for (const c of crops) {
          if (typeof c.latitude === 'number' && typeof c.longitude === 'number') {
            return { lat: c.latitude, lng: c.longitude }
          }
        }
      }

      // Prioritas 2 & 3: profil
      const { data: prof } = await client
        .from('user_profiles')
        .select('latitude, longitude, garden_latitude, garden_longitude')
        .eq('user_id', userId)
        .limit(1)
        .maybeSingle()
      const p = prof || ({} as any)
      const garden = { lat: p.garden_latitude, lng: p.garden_longitude }
      const account = { lat: p.latitude, lng: p.longitude }
      for (const src of [garden, account]) {
        if (typeof src.lat === 'number' && typeof src.lng === 'number') {
          return { lat: src.lat, lng: src.lng }
        }
      }
    } catch { /* abaikan */ }
    return null
  }

  /**
   * Toggle task completion
   */
  async function toggleTask(taskId: string, currentValue: boolean): Promise<boolean> {
    const newValue = !currentValue
    const completedAt = newValue ? new Date().toISOString() : null

    // Optimistic update local state first
    const idx = todayTasks.value.findIndex(t => t.id === taskId)
    if (idx !== -1) {
      todayTasks.value[idx] = {
        ...todayTasks.value[idx],
        is_completed: newValue,
        completed_at: completedAt,
      }
      todayTasks.value = [...todayTasks.value]
    }

    const { data, error } = await client
      .from('daily_tasks')
      .update({
        is_completed: newValue,
        completed_at: completedAt,
      })
      .eq('id', taskId)
      .select('id')

    if (error) {
      console.error('[LangkahTani] toggleTask error:', error.message, error.details, error.hint)
      // Revert on error
      if (idx !== -1) {
        todayTasks.value[idx] = {
          ...todayTasks.value[idx],
          is_completed: currentValue,
          completed_at: currentValue ? todayTasks.value[idx].completed_at : null,
        }
        todayTasks.value = [...todayTasks.value]
      }
      return false
    }

    if (!data || data.length === 0) {
      console.warn('[LangkahTani] toggleTask: No row updated for id:', taskId, '- task may not exist in Supabase yet')
      return true // Keep optimistic update, task might be local-only
    }

    console.log('[LangkahTani] toggleTask success:', taskId, '->', newValue)

    // [T31] Tugas perawatan SELESAI (tersimpan di DB) -> kandidat ajakan
    // rating; keputusan tampil (cooldown/tunda) dihitung backend.
    if (newValue) {
      useRatingFeedback().notifySuccess('task_completed').catch(() => {})
    }
    return true
  }

  /**
   * Clear cached today tasks (used after deleting/regenerating tasks)
   * so pages reload fresh data on next visit.
   */
  function clearTodayTasks() {
    todayTasks.value = []
    weatherTransitions.value = {}
    // Invalidasi: data berubah (regenerate/hapus). Load lama yang sedang
    // berjalan tidak boleh menimpa state dengan snapshot basi, dan
    // loadDashboard berikutnya harus benar-benar jalan ulang (bukan
    // dedupe ke promise lama yang datanya sudah tidak valid).
    dashboardDataVersion++
    dashboardLoadInFlight = null
    dashboardLoadUserId = null
  }

  /**
   * Recheck dinamis skip penyiraman berdasarkan cuaca TERKINI.
   * Dipanggil tiap selesai fetchWeather: snapshot skip yang dibuat saat
   * tugas dibuat bisa basi (prakiraan berubah sepanjang hari), jadi
   * tugas penyiraman HARI INI yang belum selesai di-update agar selalu
   * mengikuti prakiraan terbaru:
   *   - prakiraan hujan  -> di-skip (penyiraman tidak diperlukan)
   *   - prakiraan cerah  -> skip dilepas, tugas kembali normal
   * Tugas yang sudah dicentang user TIDAK disentuh apa pun hasilnya.
   */
  async function recheckWateringSkips(): Promise<void> {
    if (!weather.value || todayTasks.value.length === 0) return
    const rainy = isRainyToday()

    const targets = todayTasks.value.filter((t) => {
      if (t.is_completed) return false               // sudah dikerjakan -> biarkan
      if (!isWateringTask(t.task_text)) return false // bukan tugas air -> bukan urusan cuaca
      return rainy ? !t.skipped_by_weather : !!t.skipped_by_weather
    })
    if (targets.length === 0) return

    const ids = targets.map(t => t.id)
    const patch = rainy
      ? { skipped_by_weather: true, skip_reason: 'Hujan hari ini - penyiraman tidak diperlukan' }
      : { skipped_by_weather: false, skip_reason: null }

    const { error } = await client
      .from('daily_tasks')
      .update(patch)
      .in('id', ids)

    if (error) {
      console.warn('[LangkahTani] recheckWateringSkips error:', error.message)
      return
    }

    // Local update agar UI langsung berubah tanpa reload
    todayTasks.value = todayTasks.value.map(t =>
      ids.includes(t.id) ? { ...t, ...patch } : t,
    )

    // Rekam transisi untuk badge di kartu tugas:
    //   'released' = skip dilepas otomatis (hujan -> cerah)
    //   'skipped'  = baru terskip otomatis (cerah -> hujan)
    // Otomatis dibersihkan setelah 60 detik — badge hanya "berita",
    // bukan status permanen.
    const transitionVal: 'skipped' | 'released' = rainy ? 'skipped' : 'released'
    const nextTransitions = { ...weatherTransitions.value }
    for (const id of ids) nextTransitions[id] = transitionVal
    weatherTransitions.value = nextTransitions
    setTimeout(() => {
      const remaining = { ...weatherTransitions.value }
      for (const id of ids) delete remaining[id]
      weatherTransitions.value = remaining
    }, 60_000)

    console.log(`[LangkahTani] weather recheck: ${rainy ? 'skip' : 'unskip'} ${ids.length} tugas penyiraman`)
  }

  // Dedup fetch cuaca simultan: beberapa tanaman dengan lokasi sama (atau
  // re-render cepat) tidak boleh memicu beberapa panggilan sekaligus —
  // panggilan berikutnya menunggu & memakai hasil yang sama.
  let weatherInFlight: Promise<void> | null = null
  let weatherInFlightKey = ''

  /**
   * Fetch weather.
   * OPTIMASI: primer lewat BACKEND (endpoint /api/v1/weather) supaya dapat:
   * - cache server 15 menit per titik (hemat panggilan Open-Meteo global)
   * - rain_windows_today (jadwal hujan per jam) untuk widget
   * Fallback: kalau backend gagal/tidak tersedia, pakai jalur langsung
   * Open-Meteo seperti semula — behavior UI tetap identik.
   */
  async function fetchWeather(latitude: number, longitude: number): Promise<void> {
    const dedupKey = `${latitude.toFixed(4)}:${longitude.toFixed(4)}`
    if (weatherInFlight && weatherInFlightKey === dedupKey) return weatherInFlight

    weatherLoading.value = true
    const run = (async () => {
    try {
      // --- Jalur 1: backend (cache + jendela hujan) ---
      try {
        const config = useRuntimeConfig()
        const backendUrl = config.public?.backendUrl || 'http://localhost:8000'
        const res = await $fetch<any>(`${backendUrl}/api/v1/weather`, {
          params: { latitude, longitude },
          timeout: 12_000,
        })
        if (res?.data?.daily?.length) {
          weather.value = res.data
          recheckWateringSkips().catch(() => {})
          return
        }
        // Bentuk tak dikenal -> jatuh ke jalur langsung
      } catch {
        // backend down/timeout -> fallback di bawah
      }

      // --- Jalur 2 (fallback, perilaku lama): langsung Open-Meteo ---
      const params = new URLSearchParams({
        latitude: String(latitude),
        longitude: String(longitude),
        daily: ['temperature_2m_max', 'temperature_2m_min', 'precipitation_sum', 'precipitation_probability_max', 'weather_code', 'wind_speed_10m_max'].join(','),
        // [T26 cuaca] current = kondisi SAAT INI (bukan daily forecast) —
        // dipakai widget untuk label/ikon/background yang jujur.
        current: ['weather_code', 'temperature_2m', 'precipitation', 'is_day'].join(','),
        timezone: 'Asia/Jakarta',
        forecast_days: '7',
      })

      const data = await $fetch<any>(`https://api.open-meteo.com/v1/forecast?${params}`, { timeout: 12_000 })
      const daily = data.daily || {}
      const dates: string[] = daily.time || []

      const dailyWeather: DailyWeather[] = dates.map((date: string, i: number) => ({
        date,
        temperature_max: daily.temperature_2m_max?.[i] ?? 0,
        temperature_min: daily.temperature_2m_min?.[i] ?? 0,
        precipitation_sum: daily.precipitation_sum?.[i] ?? 0,
        precipitation_probability: daily.precipitation_probability_max?.[i] ?? 0,
        weather_code: daily.weather_code?.[i] ?? 0,
        wind_speed_max: daily.wind_speed_10m_max?.[i] ?? 0,
      }))

      // [T26 cuaca] Peta blok current Open-Meteo -> CurrentWeather (nullable).
      const cur = data.current || null
      const current = cur && Number.isFinite(cur.temperature_2m)
        ? {
            time: String(cur.time || '').split('T')[1] || '',
            temperature: Number(cur.temperature_2m),
            weather_code: Number(cur.weather_code ?? 0),
            precipitation: Number(cur.precipitation ?? 0),
            precipitation_probability: 0,
            is_day: cur.is_day !== 0,
          }
        : null

      let totalPrecip = 0
      let totalTemp = 0
      let rainyDays = 0
      for (const dw of dailyWeather) {
        totalPrecip += dw.precipitation_sum
        totalTemp += (dw.temperature_max + dw.temperature_min) / 2
        if (dw.precipitation_sum > 0.5 || dw.precipitation_probability > 50) rainyDays++
      }

      let condition = 'normal'
      if (rainyDays >= 5) condition = 'berhujan'
      else if (totalPrecip < 5 && rainyDays <= 2) condition = 'kering'

      weather.value = {
        location: `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`,
        latitude,
        longitude,
        avg_temperature: Math.round((totalTemp / Math.max(dates.length, 1)) * 10) / 10,
        total_precipitation: Math.round(totalPrecip * 10) / 10,
        rainy_days: rainyDays,
        weather_condition: condition,
        daily: dailyWeather,
        current,
      }

      // Recheck dinamis: skip penyiraman mengikuti prakiraan TERBARU.
      // Fire-and-forget agar tidak memperlambat fetch cuaca; tugas yang
      // dibuat setelah ini otomatis pakai state cuaca terbaru juga.
      recheckWateringSkips().catch(() => {})
    } catch (e) {
      console.warn('[LangkahTani] fetchWeather error:', e)
    } finally {
      weatherLoading.value = false
    }
    })()
    weatherInFlightKey = dedupKey
    weatherInFlight = run
    try {
      await run
    } finally {
      if (weatherInFlight === run) weatherInFlight = null
    }
  }

  /**
   * Get today's weather info
   */
  function getTodayWeather(): DailyWeather | null {
    if (!weather.value) return null
    return weather.value.daily.find(d => d.date === getTodayStr()) || null
  }

  /**
   * Generate a default roadmap based on growth_duration_days
   */
  function generateDefaultRoadmap(crop: UserCropWithPlant): RoadmapData {
    const plantName = crop.master_plants?.name || 'Tanaman'
    const totalDays = crop.master_plants?.growth_duration_days || 90
    
    // Create phases proportionally
    const p1End = Math.max(3, Math.floor(totalDays * 0.05))
    const p2End = p1End + Math.max(3, Math.floor(totalDays * 0.05))
    const p3End = p2End + Math.floor(totalDays * 0.35)
    const p4End = p3End + Math.floor(totalDays * 0.40)
    const p5End = p4End + Math.floor(totalDays * 0.10)

    return {
      plant_name: plantName,
      total_duration_days: totalDays,
      phases: [
        {
          phase: 1,
          name: 'Persiapan',
          start_day: 1,
          end_day: p1End,
          duration_days: p1End,
          tasks: [
            'Siapkan media tanam dan wadah',
            'Siapkan alat berkebun',
            'Pelajari panduan perawatan tanaman',
          ],
          task_types: ['manual', 'manual', 'learn_article'],
          task_tools: [
            ['Wadah/pot atau polybag', 'Tanah subur', 'Kompos', 'Sekam bakar'],
            ['Cangkul kecil', 'Gembor atau sprayer', 'Sarung tangan', 'Gunting tanaman'],
            [],
          ],
          task_tips: [
            ['Campur tanah, kompos, dan sekam dengan perbandingan 2:1:1 agar media gembur dan kaya nutrisi.'],
            ['Bersihkan semua alat sebelum dipakai agar tidak menyebarkan penyakit ke tanaman.'],
            ['Pahami kebutuhan air, cahaya, dan nutrisi tanaman agar perawatan berikutnya tepat sasaran.'],
          ],
          tips: [],
          tools: [],
        },
        {
          phase: 2,
          name: 'Penanaman',
          start_day: p1End + 1,
          end_day: p2End,
          duration_days: p2End - p1End,
          tasks: [
            'Siapkan bibit atau benih',
            'Tanam bibit ke media tanam',
            'Siram secukupnya setelah penanaman',
          ],
          task_types: ['manual', 'manual', 'manual'],
          task_tools: [
            ['Bibit atau benih berkualitas'],
            ['Bibit/benih', 'Sekop kecil'],
            ['Gembor atau selang air'],
          ],
          task_tips: [
            ['Pilih bibit yang bebas hama dan berdaun hijau segar.'],
            ['Pastikan kedalaman tanam sesuai anjuran, jangan terlalu dalam.'],
            ['Siram perlahan sampai media lembab, jangan sampai tergenang.'],
          ],
          tips: [],
          tools: [],
        },
        {
          phase: 3,
          name: 'Perawatan Awal',
          start_day: p2End + 1,
          end_day: p3End,
          duration_days: p3End - p2End,
          tasks: [
            'Siram tanaman secara rutin',
            'Pupuk NPK sesuai jadwal',
            'Periksa hama dan penyakit',
            'Cabut gulma di sekitar tanaman',
          ],
          task_types: ['manual', 'manual', 'manual', 'manual'],
          task_tools: [
            ['Gembor atau selang air'],
            ['Pupuk NPK', 'Sendok takar'],
            ['Kaca pembesar (opsional)'],
            ['Sarung tangan'],
          ],
          task_tips: [
            ['Siram di pagi atau sore hari agar air tidak cepat menguap.'],
            ['Larutkan pupuk sesuai dosis dan hindari terkena batang secara langsung.'],
            ['Periksa bagian bawah daun — tempat awal munculnya hama.'],
            ['Cabut gulma beserta akarnya agar tidak tumbuh kembali.'],
          ],
          tips: [],
          tools: [],
        },
        {
          phase: 4,
          name: 'Pertumbuhan',
          start_day: p3End + 1,
          end_day: p4End,
          duration_days: p4End - p3End,
          tasks: [
            'Lanjutkan penyiraman rutin',
            'Pemupukan susulan',
            'Pangkas daun tidak perlu',
            'Pasang ajir/stake jika perlu',
            'Pantau pertumbuhan mingguan',
          ],
          task_types: ['manual', 'manual', 'manual', 'manual', 'manual'],
          task_tools: [
            ['Gembor atau selang air'],
            ['Pupuk organik atau NPK'],
            ['Gunting tanaman'],
            ['Tali rafia', 'Ajir/bambu'],
            ['Buku catatan atau aplikasi pencatat'],
          ],
          task_tips: [
            ['Kurangi frekuensi siram saat musim hujan agar akar tidak busuk.'],
            ['Perhatikan tanda kekurangan nutrisi seperti daun menguning.'],
            ['Pangkas hanya daun yang menguning atau terkena penyakit.'],
            ['Ikat batang ke ajir dengan longgar agar tidak melukai batang.'],
            ['Catat tinggi dan jumlah daun setiap minggu untuk memantau laju pertumbuhan.'],
          ],
          tips: [],
          tools: [],
        },
        {
          phase: 5,
          name: 'Pra-Panen',
          start_day: p4End + 1,
          end_day: p5End,
          duration_days: p5End - p4End,
          tasks: [
            'Hentikan pemupukan 1 minggu sebelum panen',
            'Kurangi penyiraman',
            'Periksa kematangan buah/pasar',
            'Siapkan alat panen',
          ],
          task_types: ['manual', 'manual', 'manual', 'manual'],
          task_tools: [
            [],
            ['Gembor atau selang air'],
            [],
            ['Gunting panen', 'Keranjang'],
          ],
          task_tips: [
            ['Hentikan pupuk menjelang panen agar rasa dan kualitas hasil tetap baik.'],
            ['Kurangi penyiraman agar hasil panen lebih awet dan tidak mudah busuk.'],
            ['Tandai tanaman yang sudah siap panen agar tidak terlewat.'],
            ['Pastikan gunting panen bersih dan tajam.'],
          ],
          tips: [],
          tools: [],
        },
        {
          phase: 6,
          name: 'Panen',
          start_day: p5End + 1,
          end_day: totalDays,
          duration_days: totalDays - p5End,
          tasks: [
            'Panen tanaman sesuai waktu yang tepat',
            'Cuci dan sortir hasil panen',
            'Simpan atau jual hasil panen',
          ],
          task_types: ['manual', 'manual', 'manual'],
          task_tools: [
            ['Gunting panen', 'Keranjang'],
            ['Air bersih', 'Wadah penampung'],
            ['Kantong atau wadah penyimpanan'],
          ],
          task_tips: [
            ['Panen di pagi hari untuk kualitas terbaik dan kesegaran maksimal.'],
            ['Pisahkan hasil yang cacat agar tidak menular ke hasil lainnya.'],
            ['Simpan di tempat sejuk dan kering, jangan dicuci sebelum disimpan.'],
          ],
          tips: [],
          tools: [],
        },
      ],
      summary: `Roadmap perawatan ${plantName} selama ${totalDays} hari dari persiapan hingga panen.`,
      weather_note: 'Sesuaikan jadwal penyiraman dengan kondisi cuaca.',
      estimated_harvest: `${totalDays} hari setelah penanaman`,
    }
  }

  /**
   * Rantai roadmap: 1) Gemini (personal) -> 2) Template admin dari
   * database (plant_tasks, dikurasi di Admin CMS) -> 3) Default bawaan.
   */
  async function ensureRoadmap(authUserId: string, crop: UserCropWithPlant): Promise<{ roadmap: RoadmapData; roadmapId: string } | null> {
    // Tandai "sedang membuat" sejak awal (untuk skeleton di Kebun Saya),
    // bersihkan di akhir apa pun hasilnya (semua jalur return)
    generatingRoadmaps.value = { ...generatingRoadmaps.value, [crop.id]: true }
    try {
      return await generateRoadmapInternal(authUserId, crop)
    } finally {
      const flags = { ...generatingRoadmaps.value }
      delete flags[crop.id]
      generatingRoadmaps.value = flags
    }
  }

  async function generateRoadmapInternal(authUserId: string, crop: UserCropWithPlant): Promise<{ roadmap: RoadmapData; roadmapId: string } | null> {
    // 1. Try backend API first
    // TIMEOUT PENTING: kalau backend hang/dead (pengalaman nyata: uvicorn
    // listening tapi tak pernah membalas), tanpa timeout frontend menggantung
    // selamanya di "Menyiapkan tugas...". 20s cukup untuk Gemini normal;
    // kalau lewat, langsung fallback ke template admin / default.
    const BACKEND_TIMEOUT_MS = 20_000
    const config = useRuntimeConfig()
    const backendUrl = config.public?.backendUrl || 'http://localhost:8000'
    try {
      // [T21 §10] Backend WAJIB menerima token — user_id asli diambil dari
      // token; roadmap hanya disimpan ke crop milik user login.
      const { data: { session } } = await client.auth.getSession()
      const response = await $fetch<any>(`${backendUrl}/api/v1/roadmap/generate`, {
        method: 'POST',
        timeout: BACKEND_TIMEOUT_MS,
        headers: { Authorization: `Bearer ${session?.access_token || ''}` },
        body: {
          user_id: authUserId,
          crop_id: crop.id,
          plant_id: crop.plant_id,
          plant_name: crop.master_plants?.name || 'Tanaman',
          scientific_name: crop.master_plants?.scientific_name || null,
          media_tanam: crop.media_tanam || 'pot_polybag',
          luas_lahan: crop.luas_lahan || 1,
          budget: crop.budget || 100,
          difficulty: crop.master_plants?.difficulty || 'sedang',
          growth_duration_days: crop.master_plants?.growth_duration_days || 90,
          latitude: crop.latitude || null,
          longitude: crop.longitude || null,
        },
      })

      if (response?.data) {
        console.log('[LangkahTani] Roadmap generated from backend for:', crop.master_plants?.name)
        return { roadmap: response.data, roadmapId: response.roadmap_id }
      }
    } catch (e) {
      console.warn('[LangkahTani] Backend roadmap failed, trying admin template:', e)
    }

    // 2. Fallback: roadmap dari template admin (plant_tasks, dikurasi di Admin CMS)
    try {
      const tpl = await $fetch<any>(`${backendUrl}/api/v1/roadmap/template/${crop.plant_id}`, {
        timeout: 10_000,
      })
      if (tpl?.data) {
        console.log('[LangkahTani] Roadmap from admin template for:', crop.master_plants?.name)
        // Simpan sebagai roadmap aktif agar konsisten dengan roadmap Gemini
        const { data: saved, error: saveError } = await client
          .from('crop_roadmaps')
          .insert({
            user_id: authUserId,
            crop_id: crop.id,
            roadmap_data: tpl.data,
            status: 'active',
          })
          .select('id')
          .single()
        if (saveError) {
          console.warn('[LangkahTani] Failed to save template roadmap:', saveError.message)
          return { roadmap: tpl.data, roadmapId: 'local-' + crop.id }
        }
        return { roadmap: tpl.data, roadmapId: saved.id }
      }
    } catch (e) {
      console.warn('[LangkahTani] Admin template not available, using default:', e)
    }

    // 3. Fallback terakhir: generate default roadmap and save to Supabase
    const defaultRoadmap = generateDefaultRoadmap(crop)
    console.log('[LangkahTani] Using default roadmap for:', crop.master_plants?.name)

    // Save to crop_roadmaps table
    try {
      const { data: saved, error: saveError } = await client
        .from('crop_roadmaps')
        .insert({
          user_id: authUserId,
          crop_id: crop.id,
          roadmap_data: defaultRoadmap,
          status: 'active',
        })
        .select('id')
        .single()

      if (saveError) {
        console.warn('[LangkahTani] Failed to save default roadmap:', saveError.message)
        return { roadmap: defaultRoadmap, roadmapId: 'local-' + crop.id }
      }

      return { roadmap: defaultRoadmap, roadmapId: saved.id }
    } catch (e) {
      console.warn('[LangkahTani] Save default roadmap error:', e)
      return { roadmap: defaultRoadmap, roadmapId: 'local-' + crop.id }
    }
  }

  /**
   * Finalize a crop whose progress reached 100%: tandai panen dan
   * tutup roadmap-nya. Dipanggil otomatis saat load dashboard/tasks.
   */
  async function finalizeCompletedCrop(crop: UserCropWithPlant): Promise<void> {
    const roadmap = roadmaps.value[crop.id]
    const total = roadmap?.total_duration_days || crop.master_plants?.growth_duration_days || 90
    const day = getDayNumber(crop)
    if (day < total) return // belum selesai

    // Crop: growing/planned -> harvested (sekali saja)
    if (crop.status === 'growing' || crop.status === 'planned') {
      const { error } = await client
        .from('user_crops')
        .update({ status: 'harvested' })
        .eq('id', crop.id)
        .eq('status', 'growing') // guard: jangan menimpa status lain
      if (!error) {
        console.log('[LangkahTani] Crop finalized as harvested:', crop.id)
        crop.status = 'harvested'
      } else {
        console.warn('[LangkahTani] finalize crop error:', error.message)
      }
    }

    // Roadmap: active -> completed (sekali saja)
    if (roadmap) {
      const { data: row } = await client
        .from('crop_roadmaps')
        .select('id, status')
        .eq('crop_id', crop.id)
        .limit(1)
        .single()
      if (row && row.status === 'active') {
        const { error } = await client
          .from('crop_roadmaps')
          .update({ status: 'completed' })
          .eq('id', row.id)
        if (!error) console.log('[LangkahTani] Roadmap marked completed:', row.id)
      }
    }
  }

  /**
   * Load all dashboard data
   */
  async function loadDashboard(userId: string, options?: { silent?: boolean }) {
    // Jika sudah ada load berjalan untuk user yang sama, pakai janji yang sama (dedupe)
    if (dashboardLoadInFlight && dashboardLoadUserId === userId) return dashboardLoadInFlight

    // silent=true untuk refresh background (mis. setelah tambah tanaman):
    // jangan flash spinner fullscreen di halaman yang sedang dibuka user.
    if (!options?.silent) loading.value = true
    error.value = null

    let processedCropIds: string[] = []
    const run = (async () => {
    try {
      // Versi data saat load dimulai - untuk guard snapshot basi
      const myVersion = dashboardDataVersion
      // 1. Get auth user ID ONCE and reuse
      const authUserId = await getAuthUserId()
      if (!authUserId) {
        error.value = 'Sesi login tidak valid. Silakan login kembali.'
        return
      }

      // 2. Fetch crops first
      const userCrops = await fetchCrops(authUserId)
      crops.value = userCrops

      if (userCrops.length === 0) {
        todayTasks.value = []
        // Cuaca TETAP di-fetch utk user tanpa tanaman — lokasi dari profil
        // kebun (garden_*) atau lokasi akun Settings. Dulu early-return di
        // sini membuat widget cuaca kosong untuk user baru.
        resolveUserLocation(authUserId)
          .then(loc => loc ? fetchWeather(loc.lat, loc.lng).catch(() => {}) : null)
          .catch(() => {})
        return
      }

      // 3. Fetch weather (non-blocking): tanaman berlokasi -> profil kebun
      //    -> lokasi akun Settings.
      const cropWithLocation = userCrops.find(c => c.latitude && c.longitude)
      if (cropWithLocation) {
        fetchWeather(cropWithLocation.latitude!, cropWithLocation.longitude!).catch(() => {})
      } else {
        resolveUserLocation(authUserId)
          .then(loc => loc ? fetchWeather(loc.lat, loc.lng).catch(() => {}) : null)
          .catch(() => {})
      }

      // 4. Fetch roadmaps for all crops
      const cropIds = userCrops.map(c => c.id)
      processedCropIds = cropIds
      const cropsRoadmaps = await fetchRoadmaps(authUserId, cropIds)
      console.log('[LangkahTani] roadmaps found:', Object.keys(cropsRoadmaps).length)

      // Tandai crop yang belum punya roadmap sebagai "sedang membuat" -
      // roadmap dibuat via Gemini di background (bisa puluhan detik)
      const missingIds = cropIds.filter(id => !cropsRoadmaps[id])
      if (missingIds.length > 0) {
        const nextFlags = { ...generatingRoadmaps.value }
        for (const id of missingIds) nextFlags[id] = true
        generatingRoadmaps.value = nextFlags
      }

      // 5. Process each crop PARALEL: generate roadmap via Gemini bisa 15-45s
      // per tanaman - serial berarti tanaman ke-2 harus menunggu yang pertama.
      // Parallel = semua selesai dalam waktu tanaman paling lambat.
      // Publikasi inkremental: tugas tiap tanaman langsung tampil begitu
      // siapnya (tidak menunggu semua selesai) - progress tanaman lain
      // tidak ikut "hilang" saat satu tanaman masih generate.
      const publishTasks = (cropId: string, taskList: DailyTaskWithMeta[]) => {
        if (myVersion !== dashboardDataVersion) return
        todayTasks.value = [
          ...todayTasks.value.filter(t => t.crop_id !== cropId),
          ...taskList,
        ]
      }

      const perCropResults = await Promise.allSettled(
        userCrops.map(async (crop) => {
          // Data dimutasi selama load (regenerate/hapus) -> abort, hasil basi
          if (myVersion !== dashboardDataVersion) throw new Error('stale-load')

          let roadmap = cropsRoadmaps[crop.id]
          let roadmapId: string

          if (!roadmap) {
            const result = await ensureRoadmap(authUserId, crop)
            if (!result) return []
            roadmap = result.roadmap
            roadmapId = result.roadmapId
            cropsRoadmaps[crop.id] = roadmap
          } else {
            // Ambil ID roadmap aktif (tanpa .single() - bisa 0 atau 2+ row,
            // jangan biarkan error PGRST116 melempar dan men-skip tanaman)
            const { data: roadmapRows, error: rowErr } = await client
              .from('crop_roadmaps')
              .select('id')
              .eq('crop_id', crop.id)
              .eq('user_id', authUserId)
              .eq('status', 'active')
              .order('created_at', { ascending: false })
              .limit(1)
            if (rowErr) {
              console.warn('[LangkahTani] roadmap row lookup error:', crop.id, rowErr.message)
              return []
            }
            if (!roadmapRows || roadmapRows.length === 0) {
              // Roadmap tidak ada di DB (mis. hanya tersimpan lokal) - buat ulang
              const result = await ensureRoadmap(authUserId, crop)
              if (!result) return []
              roadmap = result.roadmap
              roadmapId = result.roadmapId
              cropsRoadmaps[crop.id] = roadmap
            } else {
              roadmapId = roadmapRows[0].id
            }
          }

          // Merge (bukan replace): map ini hanya mencakup crop aktif, jangan
          // buang roadmap milik tanaman paused/harvested yang sudah termuat
          roadmaps.value = { ...roadmaps.value, ...cropsRoadmaps }

          // Tandai panen otomatis jika progress sudah 100%
          if (myVersion !== dashboardDataVersion) throw new Error('stale-load')
          await finalizeCompletedCrop(crop)

          const dayNumber = getDayNumber(crop)
          const tasks = await fetchOrCreateTasks(
            authUserId,
            crop.id,
            roadmapId,
            roadmap,
            dayNumber,
          )

          if (myVersion !== dashboardDataVersion) throw new Error('stale-load')

          const phase = getCurrentPhase(roadmap, dayNumber)
          const taskList = tasks.map((task) => ({
            ...task,
            crop_name: crop.master_plants?.name || 'Tanaman',
            crop_id: crop.id,
            phase_name: phase?.name || '',
            plant_image_url: crop.master_plants?.image_url || null,
          }))

          // Tampilkan segera - jangan tunggu tanaman lain selesai
          publishTasks(crop.id, taskList)
          return taskList
        })
      )

      // Kumpulkan hasil (yang gagal di-skip dengan warning, jangan bawa seluruh load jatuh)
      const allTasks: DailyTaskWithMeta[] = []
      perCropResults.forEach((res, i) => {
        if (res.status === 'fulfilled') {
          allTasks.push(...res.value)
        } else {
          console.warn('[LangkahTani] crop processing failed:', userCrops[i]?.master_plants?.name, res.reason)
        }
      })

      // Guard snapshot basi: kalau antara load dimulai dan sekarang ada
      // mutasi tugas (regenerate roadmap/hapus tanaman), buang hasil ini -
      // jangan menimpa data segar dengan snapshot lama.
      if (myVersion !== dashboardDataVersion) {
        console.log('[LangkahTani] loadDashboard: result discarded (data changed during load)')
        return
      }

      // Final write: gabungkan hasil semua tanaman, TANPA membuang tugas
      // milik crop yang mungkin dipublikasikan incremental setelahnya
      // (urutan selesai bisa beda dengan urutan array).
      const publishedIds = new Set(allTasks.map(t => t.crop_id))
      const kept = todayTasks.value.filter(t => !publishedIds.has(t.crop_id) && processedCropIds.includes(t.crop_id || ''))
      todayTasks.value = [...kept, ...allTasks]

      // Tutup race: kalau cuaca sudah ter-fetch duluan sementara tugas baru
      // selesai dibuat belakangan, recheck sekali lagi agar skip penyiraman
      // langsung sinkron dengan prakiraan terbaru.
      if (weather.value) recheckWateringSkips().catch(() => {})
    } catch (e: any) {
      console.error('[LangkahTani] loadDashboard error:', e)
      error.value = 'Gagal memuat data dashboard. Silakan coba lagi.'
    } finally {
      if (!options?.silent) loading.value = false
      // Selesai (sukses/gagal): bersihkan flag generating semua crop yang diproses
      const nextFlags = { ...generatingRoadmaps.value }
      let changed = false
      for (const id of processedCropIds) {
        if (nextFlags[id]) { delete nextFlags[id]; changed = true }
      }
      if (changed) generatingRoadmaps.value = nextFlags
    }
    })()

    dashboardLoadUserId = userId
    const owned = run.finally(() => {
      // Hanya bersihkan guard jika ini MASIH load yang terdaftar -
      // jangan sampai finally-nya load lama (yang di-invalidate clearTodayTasks)
      // merusak guard milik load yang lebih baru.
      if (dashboardLoadInFlight === owned) {
        dashboardLoadInFlight = null
        dashboardLoadUserId = null
      }
    })
    dashboardLoadInFlight = owned
    return owned
  }

  /** Apakah roadmap crop ini sedang dibuat di background (untuk skeleton UI) */
  function isRoadmapGenerating(cropId: string): boolean {
    return !!generatingRoadmaps.value[cropId]
  }

  return {
    // State
    loading: computed(() => loading.value),
    generatingRoadmaps: computed(() => generatingRoadmaps.value),
    error: computed(() => error.value),
    crops: computed(() => crops.value),
    allCrops: computed(() => allCrops.value),
    roadmaps: computed(() => roadmaps.value),
    todayTasks: computed(() => todayTasks.value),
    weather: computed(() => weather.value),
    weatherLoading: computed(() => weatherLoading.value),

    // Helpers
    getDayNumber,
    getCurrentPhase,
    getTodayWeather,
    isRainyToday,

    // Actions
    loadDashboard,
    loadAllCrops,
    setCropStatus,
    toggleTask,
    fetchWeather,
    ensureRoadmap,
    isRoadmapGenerating,
    clearTodayTasks,
    recheckWateringSkips,
    weatherTransitions,
  }
}

// =====================
// Extended Types
// =====================
export interface UserCropWithPlant extends UserCrop {
  master_plants?: MasterPlant | null
}

export interface DailyTaskWithMeta extends Omit<DailyTask, 'crop_id'> {
  crop_name?: string
  crop_id?: string | null
  phase_name?: string
  plant_image_url?: string | null
}
