/**
 * LangkahTani - Composable Visualisasi Pertumbuhan Tanaman (T30)
 * =============================================================
 * Menyediakan data + aksi untuk "Visualisasi Progress dan Evolusi
 * Pertumbuhan Tanaman" pada:
 *   - kartu tanaman di Kebun Saya, dan
 *   - modal Detail Progress Tanaman (di dalam halaman yang sama).
 *
 * PENTING: DUA PERMUKAAN itu membaca STATE YANG SAMA dari composable ini,
 * jadi kartu dan modal tidak mungkin menampilkan fase/ilustrasi berbeda.
 *
 * Prinsip yang dijaga di sini:
 *  - Fase = hasil estimasi backend ATAU konfirmasi user (dibaca, bukan
 *    ditulis diam-diam). Tidak ada logika yang menaikkan fase karena
 *    refresh, re-render, atau lewatnya waktu tanpa keputusan user.
 *  - "Belum dicatat" (null) tidak pernah diisi 0.
 *  - Semua request lewat backend FastAPI (bukan /server/api/*), dengan token
 *    sesi Supabase - konsisten dengan useHarvest/useHealthScan.
 */

import type {
  GrowthLog,
  GrowthLogInput,
  PhaseEvent,
  PlantGrowth,
} from '~/types/growth'
import {
  resolveGrowthForm,
  resolveIllustrationPath,
  resolveActiveStage,
} from '~/utils/plantPhases'
import type { GrowthStage, RoadmapPhaseLike } from '~/utils/plantPhases'

interface GrowthState {
  data: PlantGrowth | null
  loading: boolean
  error: string | null
  saving: boolean
}

const emptyState = (): GrowthState => ({ data: null, loading: false, error: null, saving: false })

export function usePlantGrowth() {
  const client = useSupabaseClient<any>()
  const config = useRuntimeConfig()

  // Map per tanaman: kartu beberapa tanaman + modal tetap konsisten & hemat
  const states = useState<Record<string, GrowthState>>('plant-growth-states', () => ({}))
  const phaseEvents = useState<Record<string, PhaseEvent[]>>('plant-growth-phase-events', () => ({}))

  function backendUrl(): string {
    return config.public.backendUrl || 'http://localhost:8000'
  }

  function stateFor(cropId: string): GrowthState {
    if (!states.value[cropId]) states.value = { ...states.value, [cropId]: emptyState() }
    return states.value[cropId]
  }

  /**
   * Baca state TANPA membuat entri baru. Dipakai saat render kartu agar
   * tidak ada mutasi state di tengah render (cukup baca yang sudah ada).
   */
  function peekState(cropId: string): GrowthState | null {
    return states.value[cropId] ?? null
  }

  function patchState(cropId: string, patch: Partial<GrowthState>) {
    states.value = { ...states.value, [cropId]: { ...stateFor(cropId), ...patch } }
  }

  async function authHeaders(): Promise<Record<string, string> | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null
    return { Authorization: `Bearer ${session.access_token}`, 'Content-Type': 'application/json' }
  }

  function errorText(e: any, fallback: string): string {
    return e?.data?.detail || e?.data?.message || e?.message || fallback
  }

  // ============================================================
  // READ
  // ============================================================
  async function fetchGrowth(cropId: string, opts?: { silent?: boolean }): Promise<PlantGrowth | null> {
    if (!cropId) return null
    if (!opts?.silent) patchState(cropId, { loading: true })
    patchState(cropId, { error: null })

    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { loading: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return null
      }
      const res = await $fetch<PlantGrowth>(`${backendUrl()}/api/v1/plants/${cropId}/growth`, { headers })
      patchState(cropId, { data: res, loading: false, error: null })
      return res
    } catch (e: any) {
      console.error('[LangkahTani] fetchGrowth error:', errorText(e, ''))
      patchState(cropId, { loading: false, error: errorText(e, 'Gagal memuat data pertumbuhan tanaman') })
      return null
    }
  }

  async function fetchPhaseEvents(cropId: string): Promise<PhaseEvent[]> {
    if (!cropId) return []
    try {
      const headers = await authHeaders()
      if (!headers) return []
      const res = await $fetch<any>(`${backendUrl()}/api/v1/plants/${cropId}/phase-history?limit=20`, { headers })
      const rows: PhaseEvent[] = res?.data ?? []
      phaseEvents.value = { ...phaseEvents.value, [cropId]: rows }
      return rows
    } catch (e: any) {
      console.warn('[LangkahTani] fetchPhaseEvents error:', errorText(e, ''))
      return phaseEvents.value[cropId] ?? []
    }
  }

  // ============================================================
  // WRITE - catatan pertumbuhan
  // ============================================================
  async function createLog(cropId: string, input: GrowthLogInput): Promise<GrowthLog | null> {
    patchState(cropId, { saving: true, error: null })
    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { saving: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return null
      }
      const res = await $fetch<GrowthLog>(`${backendUrl()}/api/v1/plants/${cropId}/growth-logs`, {
        method: 'POST',
        headers,
        body: input,
      })
      await fetchGrowth(cropId, { silent: true })
      if (input.confirm_phase) await fetchPhaseEvents(cropId)
      patchState(cropId, { saving: false })
      return res
    } catch (e: any) {
      console.error('[LangkahTani] createLog error:', errorText(e, ''))
      patchState(cropId, { saving: false, error: errorText(e, 'Gagal menyimpan catatan pertumbuhan') })
      return null
    }
  }

  async function updateLog(cropId: string, logId: string, input: GrowthLogInput): Promise<GrowthLog | null> {
    patchState(cropId, { saving: true, error: null })
    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { saving: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return null
      }
      const res = await $fetch<GrowthLog>(
        `${backendUrl()}/api/v1/plants/${cropId}/growth-logs/${logId}`,
        { method: 'PATCH', headers, body: input },
      )
      await fetchGrowth(cropId, { silent: true })
      patchState(cropId, { saving: false })
      return res
    } catch (e: any) {
      console.error('[LangkahTani] updateLog error:', errorText(e, ''))
      patchState(cropId, { saving: false, error: errorText(e, 'Gagal memperbarui catatan pertumbuhan') })
      return null
    }
  }

  async function deleteLog(cropId: string, logId: string): Promise<boolean> {
    patchState(cropId, { saving: true, error: null })
    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { saving: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return false
      }
      await $fetch(`${backendUrl()}/api/v1/plants/${cropId}/growth-logs/${logId}`, { method: 'DELETE', headers })
      await fetchGrowth(cropId, { silent: true })
      patchState(cropId, { saving: false })
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deleteLog error:', errorText(e, ''))
      patchState(cropId, { saving: false, error: errorText(e, 'Gagal menghapus catatan pertumbuhan') })
      return false
    }
  }

  // ============================================================
  // WRITE - konfirmasi / koreksi fase
  // ============================================================
  async function confirmPhase(cropId: string, phaseNumber: number, note?: string): Promise<boolean> {
    patchState(cropId, { saving: true, error: null })
    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { saving: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return false
      }
      await $fetch(`${backendUrl()}/api/v1/plants/${cropId}/phase`, {
        method: 'PUT',
        headers,
        body: { phase_number: phaseNumber, note: note || null },
      })
      await fetchGrowth(cropId, { silent: true })
      await fetchPhaseEvents(cropId)
      patchState(cropId, { saving: false })
      return true
    } catch (e: any) {
      console.error('[LangkahTani] confirmPhase error:', errorText(e, ''))
      patchState(cropId, { saving: false, error: errorText(e, 'Gagal menyimpan konfirmasi fase') })
      return false
    }
  }

  async function resetPhase(cropId: string): Promise<boolean> {
    patchState(cropId, { saving: true, error: null })
    try {
      const headers = await authHeaders()
      if (!headers) {
        patchState(cropId, { saving: false, error: 'Sesi tidak ditemukan. Silakan login ulang.' })
        return false
      }
      await $fetch(`${backendUrl()}/api/v1/plants/${cropId}/phase`, { method: 'DELETE', headers })
      await fetchGrowth(cropId, { silent: true })
      await fetchPhaseEvents(cropId)
      patchState(cropId, { saving: false })
      return true
    } catch (e: any) {
      console.error('[LangkahTani] resetPhase error:', errorText(e, ''))
      patchState(cropId, { saving: false, error: errorText(e, 'Gagal kembali ke estimasi sistem') })
      return false
    }
  }

  // ============================================================
  // Foto dokumentasi (bucket 'content', folder growth-logs/ - migrasi 052)
  // ============================================================
  const uploadingPhoto = ref(false)
  const photoError = ref<string | null>(null)

  async function uploadLogPhoto(file: File, userId: string): Promise<string | null> {
    photoError.value = null
    uploadingPhoto.value = true
    try {
      const MAX = 5 * 1024 * 1024
      if (file.size > MAX) {
        photoError.value = 'Ukuran foto maksimal 5MB.'
        return null
      }
      if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(file.type)) {
        photoError.value = 'Format foto harus JPG, PNG, WebP, atau GIF.'
        return null
      }
      const ext = (file.name.split('.').pop() || 'jpg').toLowerCase()
      // Konvensi path: growth-logs/{uid}-{timestamp}.{ext}
      // (policy storage 050+052 mewajibkan segment ke-2 diawali uid)
      const path = `growth-logs/${userId}-${Date.now()}.${ext}`
      const { error: upErr } = await client.storage
        .from('content')
        .upload(path, file, { cacheControl: '3600', upsert: false })
      if (upErr) {
        console.error('[LangkahTani] uploadLogPhoto error:', upErr.message)
        return null
      }
      const { data: { publicUrl } } = client.storage.from('content').getPublicUrl(path)
      return publicUrl
    } finally {
      uploadingPhoto.value = false
    }
  }

  async function deleteLogPhoto(photoUrl: string | null) {
    if (!photoUrl || !photoUrl.includes('/content/')) return
    const path = photoUrl.split('/content/')[1]
    if (!path) return
    const { error } = await client.storage.from('content').remove([path])
    if (error) console.warn('[LangkahTani] deleteLogPhoto:', error.message)
  }

  function clearCrop(cropId: string) {
    const next = { ...states.value }
    delete next[cropId]
    states.value = next
    const nextEvents = { ...phaseEvents.value }
    delete nextEvents[cropId]
    phaseEvents.value = nextEvents
  }

  return {
    // state
    stateFor,
    peekState,
    eventsFor: (cropId: string) => phaseEvents.value[cropId] ?? [],
    uploadingPhoto: computed(() => uploadingPhoto.value),
    photoError: computed(() => photoError.value),

    // actions
    fetchGrowth,
    fetchPhaseEvents,
    createLog,
    updateLog,
    deleteLog,
    confirmPhase,
    resetPhase,
    uploadLogPhoto,
    deleteLogPhoto,
    clearCrop,
  }
}

// ============================================================
// Helper turunan (dipakai kartu & modal agar sumber fase identik)
// ============================================================

/**
 * Tahap visual aktif untuk tanaman.
 *
 * Memakai data frontend yang SUDAH ADA (roadmap per tanaman + hari ke-N)
 * supaya tidak perlu menunggu HTTP. Backend mengembalikan angka fase yang
 * sama; bila keduanya tersedia, `phaseOverride` (konfirmasi user) yang
 * menang - persis seperti aturan di backend (build_growth_payload).
 */
export function stageForGrowth(params: {
  phases?: RoadmapPhaseLike[] | null
  dayNumber: number
  phaseSource?: 'system_estimate' | 'user_confirmed'
  currentPhase?: number | null
}): GrowthStage {
  const { phases, dayNumber, phaseSource, currentPhase } = params
  // Hanya konfirmasi/koreksi user yang menimpa estimasi; estimasi sistem
  // selalu dihitung ulang dari roadmap + hari ke-N (murni, tanpa efek samping).
  const override = phaseSource === 'user_confirmed' ? currentPhase ?? null : null
  return resolveActiveStage({ phases, dayNumber, phaseOverride: override })
}

/**
 * Aset ilustrasi untuk satu tahap.
 * Mengembalikan null kalau tidak ada aset khusus -> pemanggil memakai
 * ilustrasi parametrik. Tidak pernah menebak file yang tidak ada.
 */
export function illustrationFor(params: {
  plantName?: string | null
  stage: GrowthStage
  phaseImages?: Record<string, string> | null
}): { path: string | null; form: ReturnType<typeof resolveGrowthForm> } {
  const form = resolveGrowthForm({ name: params.plantName })
  const path = resolveIllustrationPath({
    plantName: params.plantName,
    stage: params.stage,
    phaseImages: params.phaseImages,
  })
  return { path, form }
}
