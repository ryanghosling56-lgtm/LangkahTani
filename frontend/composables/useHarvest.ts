/**
 * LangkahTani - Harvest & Achievement Composable
 * ============================================================
 * Fitur HARVEST (additive — tidak mengubah composable existing):
 *   - Riwayat panen via backend (/api/v1/harvests) — token auth,
 *     ownership dijaga backend + RLS.
 *   - Catat panen -> status tanaman 'harvested' (lifecycle existing).
 *   - Achievement via backend (/api/v1/achievements/me).
 *   - Upload foto panen ke bucket 'content' (folder harvests/) — bucket
 *     yang sama dengan artikel/tanaman, tanpa membuat bucket baru.
 *
 * "Siap Dipanen" DIDETEKSI dari roadmap existing (fase 'Panen') —
 * tidak ada data fase duplikat.
 */

export interface HarvestRecord {
  id: string
  user_crop_id: string
  plant_id: string | null
  plant_name?: string | null
  plant_image_url?: string | null
  harvest_date: string
  quantity: number
  unit: string
  quality: string
  notes: string | null
  photo_url: string | null
  planted_at?: string | null
  created_at?: string | null
}

export interface AchievementItem {
  id: string
  code: string
  name: string
  description: string
  icon: string
  condition_type: string
  target: number
  sort_order: number
  unlocked: boolean
  unlocked_at: string | null
}

export interface HarvestGuide {
  /** Fase panen dari roadmap (reuse, bukan data baru) */
  tasks: string[]
  tips: string[]
  tools: string[]
  /** Estimasi hari panen dari master_plants (jika tersedia) */
  growthDurationDays?: number | null
}

export function useHarvest() {
  const client = useSupabaseClient<any>()
  const config = useRuntimeConfig()

  // ---- State riwayat ----
  const harvests = ref<HarvestRecord[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // ---- State achievement ----
  const achievements = ref<AchievementItem[]>([])
  const achievementsLoading = ref(false)

  const saving = ref(false)

  function backendUrl(): string {
    return config.public.backendUrl || 'http://localhost:8000'
  }

  async function authHeaders(): Promise<Record<string, string> | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null
    return {
      Authorization: `Bearer ${session.access_token}`,
      'Content-Type': 'application/json',
    }
  }

  // ============================================================
  // RIWAYAT PANEN
  // ============================================================
  async function fetchHarvests(opts?: {
    cropId?: string
    limit?: number
    offset?: number
  }): Promise<HarvestRecord[]> {
    loading.value = true
    error.value = null
    try {
      const headers = await authHeaders()
      if (!headers) { harvests.value = []; return [] }

      const params = new URLSearchParams()
      if (opts?.cropId) params.set('crop', opts.cropId)
      params.set('limit', String(opts?.limit ?? 100))
      params.set('offset', String(opts?.offset ?? 0))

      const res = await $fetch<any>(`${backendUrl()}/api/v1/harvests?${params}`, { headers })
      harvests.value = res?.data ?? []
      total.value = res?.total ?? 0
      return harvests.value
    } catch (e: any) {
      console.error('[LangkahTani] fetchHarvests error:', e?.data?.detail || e?.message)
      error.value = e?.data?.detail || 'Gagal memuat riwayat panen'
      return []
    } finally {
      loading.value = false
    }
  }

  /**
   * Catat hasil panen. Returns:
   *   - record yang tersimpan (atau null jika gagal)
   *   - achievement yang BARU terbuka (untuk notifikasi)
   */
  async function createHarvest(payload: {
    userCropId: string
    harvestDate: string
    quantity: number
    unit: string
    quality: string
    notes?: string
    photoUrl?: string | null
  }): Promise<{ record: HarvestRecord | null; unlocked: any[] }> {
    saving.value = true
    try {
      const headers = await authHeaders()
      if (!headers) {
        error.value = 'Sesi tidak ditemukan. Silakan login ulang.'
        return { record: null, unlocked: [] }
      }

      const res = await $fetch<any>(`${backendUrl()}/api/v1/harvests`, {
        method: 'POST',
        headers,
        body: {
          user_crop_id: payload.userCropId,
          harvest_date: payload.harvestDate,
          quantity: payload.quantity,
          unit: payload.unit,
          quality: payload.quality,
          notes: payload.notes || null,
          photo_url: payload.photoUrl || null,
        },
      })
      return { record: res?.data ?? null, unlocked: res?.unlocked_achievements ?? [] }
    } catch (e: any) {
      console.error('[LangkahTani] createHarvest error:', e?.data?.detail || e?.message)
      error.value = e?.data?.detail || 'Gagal mencatat hasil panen'
      return { record: null, unlocked: [] }
    } finally {
      saving.value = false
    }
  }

  async function deleteHarvest(id: string): Promise<boolean> {
    try {
      const headers = await authHeaders()
      if (!headers) return false
      await $fetch(`${backendUrl()}/api/v1/harvests/${id}`, { method: 'DELETE', headers })
      harvests.value = harvests.value.filter(h => h.id !== id)
      total.value = Math.max(0, total.value - 1)
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deleteHarvest error:', e?.data?.detail || e?.message)
      error.value = e?.data?.detail || 'Gagal menghapus catatan panen'
      return false
    }
  }

  // ============================================================
  // ACHIEVEMENT
  // ============================================================
  async function fetchAchievements(): Promise<AchievementItem[]> {
    achievementsLoading.value = true
    try {
      const headers = await authHeaders()
      if (!headers) { achievements.value = []; return [] }
      const res = await $fetch<any>(`${backendUrl()}/api/v1/achievements/me`, { headers })
      achievements.value = res?.data ?? []
      return achievements.value
    } catch (e: any) {
      console.error('[LangkahTani] fetchAchievements error:', e?.data?.detail || e?.message)
      return []
    } finally {
      achievementsLoading.value = false
    }
  }

  /**
   * Evaluasi manual (dipanggil setelah aksi penting, mis. selesai baca
   * artikel). Returns achievement yang BARU terbuka.
   */
  async function evaluateAchievements(): Promise<any[]> {
    try {
      const headers = await authHeaders()
      if (!headers) return []
      const res = await $fetch<any>(`${backendUrl()}/api/v1/achievements/evaluate`, {
        method: 'POST',
        headers,
      })
      return res?.unlocked_achievements ?? []
    } catch (e: any) {
      console.error('[LangkahTani] evaluateAchievements error:', e?.data?.detail || e?.message)
      return []
    }
  }

  // ============================================================
  // FOTO PANEN (bucket 'content' existing — folder harvests/)
  // ============================================================
  const uploadingPhoto = ref(false)

  async function uploadHarvestPhoto(file: File, userId: string): Promise<string | null> {
    uploadingPhoto.value = true
    try {
      const MAX = 5 * 1024 * 1024
      if (file.size > MAX) {
        error.value = 'Ukuran foto maksimal 5MB.'
        return null
      }
      if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(file.type)) {
        error.value = 'Format foto harus JPG, PNG, WebP, atau GIF.'
        return null
      }
      const ext = file.name.split('.').pop()?.toLowerCase() || 'jpg'
      const path = `harvests/${userId}-${Date.now()}.${ext}`
      const { error: upErr } = await client.storage
        .from('content')
        .upload(path, file, { cacheControl: '3600', upsert: false })
      if (upErr) {
        console.error('[LangkahTani] uploadHarvestPhoto error:', upErr.message)
        error.value = 'Gagal mengunggah foto. Cek koneksi atau izin bucket.'
        return null
      }
      const { data: { publicUrl } } = client.storage.from('content').getPublicUrl(path)
      return publicUrl
    } finally {
      uploadingPhoto.value = false
    }
  }

  async function deleteHarvestPhoto(photoUrl: string | null) {
    if (!photoUrl || !photoUrl.includes('/content/')) return
    const path = photoUrl.split('/content/')[1]
    if (!path) return
    const { error: delErr } = await client.storage.from('content').remove([path])
    if (delErr) console.warn('[LangkahTani] deleteHarvestPhoto:', delErr.message)
  }

  return {
    // state
    harvests: computed(() => harvests.value),
    total: computed(() => total.value),
    loading: computed(() => loading.value),
    saving: computed(() => saving.value),
    error: computed(() => error.value),
    achievements: computed(() => achievements.value),
    achievementsLoading: computed(() => achievementsLoading.value),
    uploadingPhoto: computed(() => uploadingPhoto.value),

    // actions
    fetchHarvests,
    createHarvest,
    deleteHarvest,
    fetchAchievements,
    evaluateAchievements,
    uploadHarvestPhoto,
    deleteHarvestPhoto,
  }
}

// ============================================================
// Helper "Siap Dipanen" — dari roadmap existing (tanpa data duplikat)
// ============================================================

/**
 * Fase 'Panen' pada roadmap crop. Returns fase atau null.
 */
export function findHarvestPhase(roadmap: any | null | undefined): any | null {
  if (!roadmap?.phases?.length) return null
  return roadmap.phases.find((p: any) => p.name === 'Panen') || null
}

/**
 * Apakah tanaman sudah masuk masa panen (fase Panen tercapai)?
 * Dipakai untuk badge "Siap Dipanen" + action "Panen Sekarang".
 */
export function isReadyForHarvest(crop: { status: string }, roadmap: any | null | undefined, dayNumber: number): boolean {
  if (crop.status !== 'growing' && crop.status !== 'planned') return false
  const phase = findHarvestPhase(roadmap)
  if (!phase) return false
  return dayNumber >= (phase.start_day ?? Number.POSITIVE_INFINITY)
}

/**
 * Panduan panen dari roadmap (reuse fase Panen existing) — ciri siap,
 * cara memanen, tips, alat. Tidak membuat data panduan duplikat.
 */
export function buildHarvestGuide(roadmap: any | null | undefined, growthDurationDays?: number | null): HarvestGuide {
  const phase = findHarvestPhase(roadmap)
  return {
    tasks: phase?.tasks ?? [],
    tips: phase?.task_tips?.flat?.() ?? phase?.tips ?? [],
    tools: phase?.task_tools?.flat?.() ?? [],
    growthDurationDays: growthDurationDays ?? null,
  }
}
