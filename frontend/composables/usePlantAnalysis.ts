/**
 * LangkahTani - Analisis Tanaman Composable (AI Vision)
 * =====================================================
 * Fitur "Analisis Tanaman" pada Detail Progress Tanaman (menu Kebun Saya):
 *
 *   Foto -> pratinjau + konteks -> POST /api/v1/plants/{crop_id}/analyses
 *          (backend Gemini Vision via services/health.py yang SAMA dengan
 *          Scan Kesehatan) -> ringkasan hasil -> tinjau user -> konfirmasi.
 *
 * Reuse ketat (tidak ada sistem duplikat):
 *   - compressImage / uploadImage dari useHealthScan (bucket 'plant-scans',
 *     folder milik user, kompresi canvas jQuery-free).
 *   - Mesin AI = endpoint backend yang dipakai bersama; tanpa API key klien.
 *   - Riwayat analisis = entri TERPISAH (tabel growth_analyses); fase aktif
 *     TIDAK pernah berubah dari sini — konfirmasi fase lewat alur user
 *     yang sudah ada (PUT /plants/{id}/phase di composable usePlantGrowth).
 *
 * Kmintaan integritas data:
 *   - Hasil AI hanya ESTIMASI kualitatif; TIDAK menyimpan angka terukur
 *     palsu (tinggi cm, jumlah daun, dll.) — itu milik catatan manual.
 *   - Analisis gagal provider/kuota = TIDAK ada riwayat palsu.
 */
import type { PlantAnalysis } from '~/types/growth'

export type AnalysisStep = 'camera' | 'preview' | 'analyzing' | 'result'

/** Ukuran maksimal file mentah yang diterima (sama dengan chat AI). */
const MAX_PHOTO_BYTES = 12 * 1024 * 1024
const ALLOWED_PHOTO_MIME = ['image/jpeg', 'image/png', 'image/webp']

export function usePlantAnalysis() {
  const client = useSupabaseClient<any>()
  const config = useRuntimeConfig()

  // -- Helper foto DARI useHealthScan (reuse, bukan salinan) ------------
  const scanHelpers = useHealthScan()

  // ---- State global (dipakai panel + accordion riwayat di modal) ------
  const analysisStep = useState<AnalysisStep>('plant-analysis-step', () => 'camera')
  const flowCropId = useState<string | null>('plant-analysis-crop-id', () => null)
  const activeAnalysis = useState<PlantAnalysis | null>('plant-analysis-active', () => null)
  const analyzing = useState<boolean>('plant-analysis-analyzing', () => false)
  const analysisError = useState<string | null>('plant-analysis-error', () => null)
  const analysisNote = useState<string>('plant-analysis-note', () => '')
  const photoFile = useState<File | null>('plant-analysis-photo', () => null)
  const photoPreviewUrl = useState<string | null>('plant-analysis-photo-preview', () => null)
  // Cache URL upload untuk file yang SAMA: "Analisis Ulang" tidak mengunggah
  // foto identik berulang kali (hemat storage + hindari objek duplikat).
  const uploadedPhotoUrl = useState<string | null>('plant-analysis-uploaded-url', () => null)
  const uploadedPhotoKey = useState<string | null>('plant-analysis-uploaded-key', () => null)
  const confirmingId = useState<string | null>('plant-analysis-confirming', () => null)

  // Riwayat per tanaman (hanya dimuat saat dibuka; membukanya TIDAK
  // mengubah fase aktif maupun data catatan pertumbuhan).
  const histories = useState<Record<string, PlantAnalysis[]>>(
    'plant-analysis-history-map',
    () => ({}),
  )
  const loadedHistory = useState<Record<string, boolean>>(
    'plant-analysis-history-loaded',
    () => ({}),
  )
  const historyLoading = useState<Record<string, boolean>>(
    'plant-analysis-history-loading',
    () => ({}),
  )
  const historyError = useState<string | null>('plant-analysis-history-error', () => null)

  // Rate limit (429) — countdown seperti Scan Kesehatan
  const { handleRateLimitError, retryMessage } = useRetryCountdown()

  function backendUrl(): string {
    return (config.public as any).backendUrl || 'http://localhost:8000'
  }

  async function authHeaders(): Promise<Record<string, string> | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null
    return { Authorization: `Bearer ${session.access_token}` }
  }

  /** ID user untuk path storage (claim `sub` fallback getUser —) */
  async function currentUserId(): Promise<string | null> {
    const user = useSupabaseUser()
    const claims = user.value as any
    const fromState = claims?.id || claims?.sub
    if (fromState) return String(fromState)
    try {
      const { data } = await client.auth.getUser()
      return data.user?.id ?? null
    } catch {
      return null
    }
  }

  // =====================
  // Alur utama (Foto -> Analisis -> Tinjau)
  // =====================
  function openFlow(cropId: string, options?: { keepPhoto?: boolean; keepResult?: boolean }) {
    if (flowCropId.value !== cropId) {
      // Ganti tanaman -> alur sebelumnya tidak relevan (anti campur data)
      closeFlow()
      flowCropId.value = cropId
    }
    // keepResult: buka ulang panel saat masih meninjau hasil -> jangan reset
    const keepResult =
      !!options?.keepResult &&
      analysisStep.value === 'result' &&
      !!activeAnalysis.value
    if (!options?.keepPhoto && !keepResult) clearPhoto()
    analysisError.value = null
    analysisStep.value = keepResult
      ? 'result'
      : options?.keepPhoto && photoFile.value
        ? 'preview'
        : 'camera'
  }

  function closeFlow() {
    clearPhoto()
    flowCropId.value = null
    activeAnalysis.value = null
    analysisStep.value = 'camera'
    analysisError.value = null
    analysisNote.value = ''
  }

  /** Pindah antar tanaman di modal: alur dibereskan, foto/antribuan dihapus. */
  function guardCropSwitch(cropId: string) {
    if (flowCropId.value && flowCropId.value !== cropId) closeFlow()
  }

  function clearPhoto() {
    if (photoPreviewUrl.value) {
      try { URL.revokeObjectURL(photoPreviewUrl.value) } catch { /* noop */ }
    }
    photoFile.value = null
    photoPreviewUrl.value = null
    uploadedPhotoUrl.value = null
    uploadedPhotoKey.value = null
  }

  function photoCacheKey(file: File): string {
    return `${file.name}:${file.size}:${file.lastModified}`
  }

  async function pickPhoto(file: File): Promise<string | null> {
    analysisError.value = null
    const sniffed = file.type?.toLowerCase() || ''
    if (!ALLOWED_PHOTO_MIME.includes(sniffed)) {
      const msg = 'Format foto tidak didukung. Gunakan JPG, PNG, atau WebP.'
      analysisError.value = msg
      return msg
    }
    if (file.size > MAX_PHOTO_BYTES) {
      const msg = 'Ukuran foto terlalu besar. Maksimal 12 MB.'
      analysisError.value = msg
      return msg
    }
    if (!sniffed.startsWith('image/') || file.size === 0) {
      const msg = 'Foto tidak dapat dibaca. Coba pilih foto lain.'
      analysisError.value = msg
      return msg
    }
    clearPhoto()
    try {
      photoPreviewUrl.value = URL.createObjectURL(file)
    } catch {
      photoPreviewUrl.value = null
    }
    photoFile.value = file
    analysisStep.value = 'preview'
    return null
  }

  function retrySamePhoto() {
    // "Analisis Ulang" tanpa meminta foto baru bila masih ada
    analysisStep.value = photoFile.value ? 'preview' : 'camera'
    activeAnalysis.value = null
    analysisError.value = null
  }

  /**
   * Kirim foto ke backend -> hasil AI -> simpan otomatis sebagai DRAFT
   * (is_confirmed=false). Konfirmasi user lewat confirmAnalysis().
   */
  async function runAnalysis(cropId: string, note?: string): Promise<PlantAnalysis | null> {
    const file = photoFile.value
    if (!file) {
      analysisError.value = 'Pilih foto tanaman terlebih dahulu.'
      analysisStep.value = 'camera'
      return null
    }
    analyzing.value = true
    analysisError.value = null
    analysisStep.value = 'analyzing'
    // [T31] Jangan tampilkan popup rating selama analisis AI berjalan
    useRatingFeedback().setBlocked(true)
    let savedOk = false
    try {
      // Kompres reuse dari useHealthScan (canvas, sisi terpanjang 1280)
      const compressed = await scanHelpers.compressImage(file, 1280, 0.85)
      if (compressed.size > 5 * 1024 * 1024) {
        throw new Error('Ukuran foto masih besar setelah dikompres. Coba foto lain.')
      }

      const uid = await currentUserId()
      if (!uid) throw new Error('Sesi login berakhir. Muat ulang halaman lalu coba lagi.')

      // Upload ke bucket 'plant-scans' (kebijakan tulis milik uid masing-masing).
      // File yang sama (Analisis Ulang) memakai URL yang sudah diunggah.
      const cacheKey = photoCacheKey(file)
      let imageUrl = uploadedPhotoUrl.value
      if (!imageUrl || uploadedPhotoKey.value !== cacheKey) {
        imageUrl = await scanHelpers.uploadImage(compressed, uid)
        if (!imageUrl) throw new Error('Upload foto gagal. Periksa koneksi lalu coba lagi.')
        uploadedPhotoUrl.value = imageUrl
        uploadedPhotoKey.value = cacheKey
      }

      // Kepala-paksaan Bearer: identitas diambil backend dari TOKEN
      const headers = await authHeaders()
      if (!headers) throw new Error('Sesi login berakhir. Muat ulang halaman lalu coba lagi.')

      const analysis = await $fetch<PlantAnalysis>(
        `${backendUrl()}/api/v1/plants/${cropId}/analyses`,
        {
          method: 'POST',
          headers,
          body: {
            image_url: imageUrl,
            user_note: note?.trim() || null,
          },
        },
      )

      if (!analysis?.id) throw new Error('Respon analisis tidak valid.')

      activeAnalysis.value = analysis
      analysisStep.value = 'result'
      // [T31] Hasil analisis AI BERHASIL disimpan -> kandidat ajakan rating
      // (notififikasi ditunda setelah blokir dilepas di blok finally)
      savedOk = true
      // Muat ulang riwayat (data baru dimasukkan di front saat cache valid)
      loadedHistory.value = { ...loadedHistory.value, [cropId]: false }
      await ensureHistory(cropId, true)
      return analysis
    } catch (e: any) {
      const errDetail = e?.data?.detail || e?.message || ''
      if (handleRateLimitError(e)) {
        analysisError.value = retryMessage.value
      } else if (e?.status === 503 && String(errDetail).includes('growth_analyses')) {
        analysisError.value = 'Riwayat analisis belum aktif di server. Jalankan migrasi 053_growth_analyses.sql di Supabase SQL Editor.'
      } else if (e?.status === 504) {
        analysisError.value = 'Analisis melebihi batas waktu. Coba foto yang lebih kecil dan jelas.'
      } else if (e?.status === 429 || String(errDetail).toLowerCase().includes('quota')) {
        analysisError.value = 'Kuota AI sedang habis. Coba lagi beberapa menit lagi.'
      } else if (e?.response?.status === 403 || String(errDetail).includes('bukan milik')) {
        analysisError.value = 'Foto tidak terverifikasi milik akun ini. Pilih ulang foto dari panel ini.'
      } else if (String(errDetail).includes('GEMINI')) {
        analysisError.value = 'Layanan AI belum terkonfigurasi di server. Hubungi admin.'
      } else {
        analysisError.value = errDetail || 'Analisis gagal. Coba lagi beberapa saat lagi.'
      }
      // Kembali ke pratinjau supaya user bisa analisis ulang foto yang sama
      analysisStep.value = 'preview'
      return null
    } finally {
      analyzing.value = false
      useRatingFeedback().setBlocked(false)
      if (savedOk) {
        // [T31] Analisis selesai & tersimpan -> baru boleh memicu popup
        useRatingFeedback().notifySuccess('ai_analysis_saved').catch(() => {})
      }
    }
  }

  // =====================
  // Riwayat analisis (terpisah dari catatan pertumbuhan)
  // =====================
  function historyFor(cropId: string): PlantAnalysis[] {
    return histories.value[cropId] || []
  }

  function putHistory(cropId: string, rows: PlantAnalysis[]) {
    histories.value = { ...histories.value, [cropId]: rows }
  }

  async function ensureHistory(cropId: string, force = false): Promise<void> {
    if (!cropId) return
    if (!force && loadedHistory.value[cropId]) return
    if (historyLoading.value[cropId]) return
    historyLoading.value = { ...historyLoading.value, [cropId]: true }
    historyError.value = null
    try {
      const headers = await authHeaders()
      if (!headers) throw new Error('Sesi login berakhir.')
      const res = await $fetch<any>(
        `${backendUrl()}/api/v1/plants/${cropId}/analyses?limit=20&offset=0`,
        { headers },
      )
      const rows: PlantAnalysis[] = res?.data || []
      putHistory(cropId, rows)
      loadedHistory.value = { ...loadedHistory.value, [cropId]: true }
    } catch (e: any) {
      const raw = JSON.stringify(e?.data || {})
      if (raw.includes('growth_analyses') || (e?.status === 500 && raw.includes('relation'))) {
        historyError.value = 'Riwayat analisis belum tersedia (tabel growth_analyses belum dibuat). Jalankan migrasi 053 di Supabase SQL Editor.'
      } else {
        historyError.value = e?.data?.detail || e?.message || 'Gagal memuat riwayat analisis.'
      }
    } finally {
      historyLoading.value = { ...historyLoading.value, [cropId]: false }
    }
  }

  /** "Konfirmasi & Simpan ke Riwayat" (draft -> terkonfirmasi). */
  async function confirmAnalysis(
    cropId: string,
    analysisId: string,
    reviewNote?: string,
  ): Promise<void> {
    confirmingId.value = analysisId
    try {
      const headers = await authHeaders()
      if (!headers) throw new Error('Sesi login berakhir.')
      const body: Record<string, unknown> = { is_confirmed: true }
      if (reviewNote !== undefined) body.user_note = reviewNote.trim() || null
      const updated = await $fetch<PlantAnalysis>(
        `${backendUrl()}/api/v1/plants/${cropId}/analyses/${analysisId}`,
        { method: 'PATCH', headers, body },
      )
      activeAnalysis.value = updated
      const rows = historyFor(cropId).map((r) => (r.id === analysisId ? updated : r))
      putHistory(cropId, rows)
    } catch (e: any) {
      analysisError.value = e?.data?.detail || e?.message || 'Konfirmasi gagal. Coba lagi.'
    } finally {
      confirmingId.value = null
    }
  }

  /** Simpan koreksi catatan tinjauan tanpa mengubah status konfirmasi. */
  async function saveAnalysisNote(
    cropId: string,
    analysisId: string,
    reviewNote: string,
  ): Promise<void> {
    confirmingId.value = analysisId
    try {
      const headers = await authHeaders()
      if (!headers) throw new Error('Sesi login berakhir.')
      const updated = await $fetch<PlantAnalysis>(
        `${backendUrl()}/api/v1/plants/${cropId}/analyses/${analysisId}`,
        {
          method: 'PATCH',
          headers,
          body: { user_note: reviewNote.trim() || null },
        },
      )
      activeAnalysis.value = updated
      const rows = historyFor(cropId).map((r) => (r.id === analysisId ? updated : r))
      putHistory(cropId, rows)
    } catch (e: any) {
      analysisError.value = e?.data?.detail || e?.message || 'Gagal menyimpan catatan.'
    } finally {
      confirmingId.value = null
    }
  }

  /** Hapus entri (server menghapus baris + foto storage best-effort). */
  async function deleteAnalysis(cropId: string, analysisId: string): Promise<void> {
    confirmingId.value = analysisId
    try {
      const headers = await authHeaders()
      if (!headers) throw new Error('Sesi login berakhir.')
      await $fetch(
        `${backendUrl()}/api/v1/plants/${cropId}/analyses/${analysisId}`,
        { method: 'DELETE', headers },
      )
      const rows = historyFor(cropId).filter((r) => r.id !== analysisId)
      putHistory(cropId, rows)
      if (activeAnalysis.value?.id === analysisId) activeAnalysis.value = null
    } catch (e: any) {
      analysisError.value = e?.data?.detail || e?.message || 'Hapus gagal. Coba lagi.'
    } finally {
      confirmingId.value = null
    }
  }

  function openFromHistory(cropId: string, analysis: PlantAnalysis) {
    flowCropId.value = cropId
    activeAnalysis.value = analysis
    analysisError.value = null
    analysisStep.value = 'result'
    clearPhoto()
  }

  return {
    // state
    analysisStep: computed(() => analysisStep.value),
    flowCropId: computed(() => flowCropId.value),
    activeAnalysis: computed(() => activeAnalysis.value),
    analyzing: computed(() => analyzing.value),
    analysisError: computed(() => analysisError.value),
    analysisNote: computed(() => analysisNote.value),
    analysisNoteSetter: (v: string) => { analysisNote.value = v },
    photoPreviewUrl: computed(() => photoPreviewUrl.value),
    hasPhoto: computed(() => photoFile.value != null),
    confirmingId: computed(() => confirmingId.value),
    historyError: computed(() => historyError.value),
    // riwayat
    historyFor,
    historyState: (cropId: string) => computed(() => historyLoading.value[cropId] || false),
    ensureHistory,
    guardCropSwitch,
    // alur
    openFlow,
    closeFlow,
    pickPhoto,
    retrySamePhoto,
    runAnalysis,
    confirmAnalysis,
    saveAnalysisNote,
    deleteAnalysis,
    openFromHistory,
  }
}
