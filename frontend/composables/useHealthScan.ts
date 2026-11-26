/**
 * LangkahTani - Health Scan Composable
 * Manages photo capture, upload to Supabase Storage, AI health scanning, and history.
 */
import type { DetectedIssue, Recommendation } from '~/types/database.types'

export function useHealthScan() {
  const client = useSupabaseClient<any>()

  // State
  const scanning = useState<boolean>('health-scan-loading', () => false)
  const error = useState<string | null>('health-scan-error', () => null)
  const scanResult = useState<ScanResult | null>('health-scan-result', () => null)
  const imageUrl = useState<string | null>('health-scan-image', () => null)
  const showDrawer = useState<boolean>('health-scan-drawer', () => false)
  const scanHistory = useState<ScanResult[]>('health-scan-history', () => [])

  /**
   * Upload image to Supabase Storage bucket 'plant-scans'
   */
  async function uploadImage(file: File, userId: string): Promise<string> {
    const fileExt = file.name.split('.').pop() || 'jpg'
    const fileName = `${userId}/${Date.now()}.${fileExt}`

    const { data, error: uploadError } = await client.storage
      .from('plant-scans')
      .upload(fileName, file, {
        contentType: file.type,
        upsert: false,
      })

    if (uploadError) {
      throw new Error(`Gagal upload foto: ${uploadError.message}`)
    }

    const { data: urlData } = client.storage
      .from('plant-scans')
      .getPublicUrl(data.path)

    return urlData.publicUrl
  }

  /**
   * Kompres & resize gambar di browser sebelum upload.
   *
   * Foto kamera mentah (2-5 MB, 3000px+) jauh melebihi kebutuhan AI vision.
   * Resize ke sisi terpanjang 1024px + JPEG 80% membuat:
   * - Upload ke storage 10-20x lebih cepat
   * - Download ulang oleh backend jauh lebih cepat
   * - Gemini memproses gambar kecil lebih cepat
   * Kualitas diagnosis tetap terjaga pada resolusi ini.
   */
  async function compressImage(
    file: File,
    maxDim = 1024,
    quality = 0.8,
  ): Promise<File> {
    try {
      // Lewati yang bukan gambar / GIF animasi / sudah kecil
      if (!file.type.startsWith('image/') || file.type === 'image/gif') return file
      if (file.size <= 300 * 1024) return file

      let bitmap: ImageBitmap
      try {
        bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
      } catch {
        bitmap = await createImageBitmap(file)
      }

      const scale = Math.min(1, maxDim / Math.max(bitmap.width, bitmap.height))
      // Tidak perlu resize tapi file besar -> tetap re-encode JPEG agar lebih kecil
      const targetW = Math.max(1, Math.round(bitmap.width * scale))
      const targetH = Math.max(1, Math.round(bitmap.height * scale))

      const canvas = document.createElement('canvas')
      canvas.width = targetW
      canvas.height = targetH
      const ctx = canvas.getContext('2d')
      if (!ctx) return file
      ctx.drawImage(bitmap, 0, 0, targetW, targetH)
      bitmap.close()

      const blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob(resolve, 'image/jpeg', quality),
      )

      // Jika hasil kompres tidak lebih kecil, pakai file asli
      if (!blob || blob.size >= file.size) return file

      console.log(
        `[LangkahTani] Image compressed: ${(file.size / 1024).toFixed(0)}KB -> ${(blob.size / 1024).toFixed(0)}KB (${targetW}x${targetH})`,
      )
      return new File([blob], file.name.replace(/\.\w+$/, '.jpg'), { type: 'image/jpeg' })
    } catch (e) {
      console.warn('[LangkahTani] Image compression failed, using original:', e)
      return file
    }
  }

  /**
   * Scan plant health using backend API
   */
  const MAX_FILE_SIZE = 5 * 1024 * 1024 // 5MB

  // Rate limit (429) endpoint /health/scan — countdown dari header Retry-After
  const { handleRateLimitError: handleScanRl, retryMessage: scanRlMessage } = useRetryCountdown()

  async function scanPlant(
    file: File,
    userId: string,
    cropId?: string,
    context?: string,
  ): Promise<void> {
    scanning.value = true
    error.value = null
    scanResult.value = null
    showDrawer.value = true

    try {
      // Kompres dulu agar upload + analisis lebih cepat
      file = await compressImage(file)

      // Validate file size
      if (file.size > MAX_FILE_SIZE) {
        const sizeMB = (file.size / (1024 * 1024)).toFixed(1)
        error.value = `Ukuran foto terlalu besar (${sizeMB} MB). Maksimal 5 MB.`
        scanning.value = false
        return
      }

      console.log('[LangkahTani] Uploading image...')
      const url = await uploadImage(file, userId)
      imageUrl.value = url
      console.log('[LangkahTani] Image uploaded:', url)

      console.log('[LangkahTani] Calling health scan API...')
      const config = useRuntimeConfig()
      const backendUrl = config.public.backendUrl || 'http://localhost:8000'

      // [T21 §10] Backend WAJIB menerima token — user_id asli diambil dari
      // token (field user_id di body dipertahankan untuk kompatibilitas lama).
      const { data: { session } } = await client.auth.getSession()
      const response = await $fetch<any>(`${backendUrl}/api/v1/health/scan`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session?.access_token || ''}` },
        body: {
          user_id: userId,
          crop_id: cropId || null,
          image_url: url,
          context: context || null,
        },
      })

      if (response?.data) {
        const result: ScanResult = {
          diagnosis: response.data.diagnosis,
          confidence: response.data.confidence,
          plantHealth: response.data.plant_health,
          detectedIssues: response.data.detected_issues || [],
          recommendations: response.data.recommendations || [],
          scanDurationMs: response.data.scan_duration_ms,
          imageUrl: url,
          createdAt: new Date().toISOString(),
        }
        scanResult.value = result
        console.log('[LangkahTani] Scan result:', response.data.diagnosis)

        // Add to history (keep last 10 in local state)
        scanHistory.value = [result, ...scanHistory.value.slice(0, 9)]

        // Auto-cleanup: keep only last 20 scans per user
        cleanupOldScans(userId, 20)
      }
    } catch (e: any) {
      console.error('[LangkahTani] Scan error:', e)
      const errDetail = e?.data?.detail || e?.message || ''
      // 429 dari rate limiter SENDIRI → countdown Retry-After (bukan kuota Gemini)
      if (handleScanRl(e)) {
        error.value = scanRlMessage.value
      }
      // 429 dari Gemini (kuota) — deteksi dari isi pesan, bukan sekadar status
      else if (e?.status === 429 || errDetail.toLowerCase().includes('quota')) {
        error.value = 'Kuota Gemini API habis. Silakan coba lagi nanti atau hubungi admin untuk mengganti API key.'
      } else if (errDetail.includes('kehabisan kuota') || errDetail.includes('tidak tersedia')) {
        error.value = 'Semua model AI kehabisan kuota. Silakan coba lagi nanti atau gunakan API key baru.'
      } else {
        error.value = errDetail || 'Gagal menganalisis tanaman. Silakan coba lagi.'
      }
    } finally {
      scanning.value = false
    }
  }

  /**
   * Fetch scan history from Supabase
   */
  async function fetchScanHistory(userId: string, limit = 10): Promise<void> {
    try {
      const { data, error: fetchError } = await client
        .from('health_scans')
        .select('*')
        .eq('user_id', userId)
        .order('created_at', { ascending: false })
        .limit(limit)

      if (fetchError) {
        console.error('[LangkahTani] Fetch history error:', fetchError)
        return
      }

      if (data) {
        scanHistory.value = data.map((row: any) => ({
          id: row.id,
          diagnosis: row.diagnosis,
          confidence: row.confidence,
          plantHealth: row.plant_health,
          detectedIssues: row.detected_issues || [],
          recommendations: row.recommendations || [],
          scanDurationMs: row.scan_duration_ms,
          imageUrl: row.image_url,
          createdAt: row.created_at,
        }))
      }
    } catch (e) {
      console.error('[LangkahTani] History fetch error:', e)
    }
  }

  /**
   * Delete a single scan history item by Supabase row ID
   */
  async function deleteScanHistoryItem(rowId: string): Promise<void> {
    try {
      // 1. Find the scan to get its image_url for storage cleanup
      const scanToDelete = scanHistory.value.find(s => s.id === rowId)

      // 2. Delete image from storage if available
      if (scanToDelete?.imageUrl) {
        const urlParts = scanToDelete.imageUrl.split('/plant-scans/')
        if (urlParts[1]) {
          const { error: storageError } = await client.storage
            .from('plant-scans')
            .remove([urlParts[1]])
          if (storageError) {
            console.warn('[LangkahTani] Storage delete warning:', storageError.message)
          } else {
            console.log('[LangkahTani] Storage image deleted:', urlParts[1])
          }
        }
      }

      // 3. Delete the database row
      const { error: delError } = await client
        .from('health_scans')
        .delete()
        .eq('id', rowId)

      if (delError) {
        console.error('[LangkahTani] Delete scan error:', delError.message)
        return
      }

      // 4. Remove from local state
      scanHistory.value = scanHistory.value.filter(s => s.id !== rowId)
      console.log('[LangkahTani] Scan deleted:', rowId)
    } catch (e) {
      console.error('[LangkahTani] Delete error:', e)
    }
  }

  /**
   * Delete all scan history for user + clean up storage
   */
  async function deleteAllScanHistory(userId: string): Promise<void> {
    try {
      // 1. Get all scan images to delete from storage
      const { data: scans } = await client
        .from('health_scans')
        .select('image_url')
        .eq('user_id', userId)

      // 2. Delete images from storage
      if (scans && scans.length > 0) {
        const filePaths = scans
          .map((s: any) => {
            if (!s.image_url) return null
            const urlParts = s.image_url.split('/plant-scans/')
            if (urlParts[1]) return urlParts[1]
            return null
          })
          .filter(Boolean) as string[]

        if (filePaths.length > 0) {
          const { error: storageError } = await client.storage
            .from('plant-scans')
            .remove(filePaths)
          if (storageError) {
            console.warn('[LangkahTani] Storage cleanup warning:', storageError.message)
          } else {
            console.log(`[LangkahTani] Cleaned ${filePaths.length} images from storage`)
          }
        }
      }

      // 3. Also delete images from local scanHistory state (in case storage cleanup failed for some)
      const localImageUrls = scanHistory.value.map(s => s.imageUrl).filter(Boolean) as string[]
      if (localImageUrls.length > 0) {
        const localPaths = localImageUrls
          .map(url => {
            const urlParts = url.split('/plant-scans/')
            if (urlParts[1]) return urlParts[1]
            return null
          })
          .filter(Boolean) as string[]
        if (localPaths.length > 0) {
          await client.storage.from('plant-scans').remove(localPaths).catch(() => {})
        }
      }

      // 4. Delete all records from database
      const { error: delError } = await client
        .from('health_scans')
        .delete()
        .eq('user_id', userId)

      if (delError) {
        console.error('[LangkahTani] Delete all scans error:', delError.message)
        return
      }

      scanHistory.value = []
      console.log('[LangkahTani] All scan history and images deleted')
    } catch (e) {
      console.error('[LangkahTani] Delete all error:', e)
    }
  }

  /**
   * Clean up old scans (keep last N per user)
   */
  async function cleanupOldScans(userId: string, keepLast: number = 20): Promise<void> {
    try {
      // Get all scans ordered by date
      const { data: allScans } = await client
        .from('health_scans')
        .select('id, image_url')
        .eq('user_id', userId)
        .order('created_at', { ascending: false })

      if (!allScans || allScans.length <= keepLast) return

      // Delete old scans (beyond keepLast)
      const toDelete = allScans.slice(keepLast)
      const deleteIds = toDelete.map((s: any) => s.id)
      const deleteImages = toDelete
        .map((s: any) => {
          if (!s.image_url) return null
          const urlParts = s.image_url.split('/plant-scans/')
          if (urlParts[1]) return urlParts[1]
          return null
        })
        .filter(Boolean)

      // Delete from storage
      if (deleteImages.length > 0) {
        await client.storage.from('plant-scans').remove(deleteImages)
      }

      // Delete from database
      await client
        .from('health_scans')
        .delete()
        .in('id', deleteIds)

      console.log(`[LangkahTani] Cleaned ${toDelete.length} old scans`)
    } catch (e) {
      console.warn('[LangkahTani] Cleanup warning:', e)
    }
  }

  /**
   * Reset scan state
   */
  function resetScan() {
    scanning.value = false
    error.value = null
    scanResult.value = null
    imageUrl.value = null
  }

  /**
   * Close drawer
   */
  function closeDrawer() {
    showDrawer.value = false
  }

  return {
    // State
    scanning: computed(() => scanning.value),
    error: computed(() => error.value),
    scanResult: computed(() => scanResult.value),
    imageUrl: computed(() => imageUrl.value),
    showDrawer: computed(() => showDrawer.value),
    scanHistory: computed(() => scanHistory.value),

    // Actions
    scanPlant,
    resetScan,
    closeDrawer,
    fetchScanHistory,
    deleteScanHistoryItem,
    deleteAllScanHistory,
    cleanupOldScans,
    // Photo helpers (dipakai ulang fitur Analisis Tanaman — no duplication)
    uploadImage,
    compressImage,
  }
}

// =====================
// Types
// =====================
export interface ScanResult {
  id?: string
  diagnosis: string
  confidence: number
  plantHealth: string
  detectedIssues: DetectedIssue[]
  recommendations: Recommendation[]
  scanDurationMs: number | null
  imageUrl?: string
  createdAt?: string
}
