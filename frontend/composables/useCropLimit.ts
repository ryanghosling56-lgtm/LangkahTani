/**
 * LangkahTani - Crop Limit
 * Batas tanaman aktif per user agar database tidak membludak.
 *
 * Yang dihitung: status 'planned' | 'growing' | 'paused' (belum selesai).
 * 'harvested' TIDAK dihitung — sudah jadi history/pencapaian user.
 */
export const MAX_ACTIVE_CROPS = 5

export const ACTIVE_CROP_STATUSES = ['planned', 'growing', 'paused'] as const

/**
 * Hitung jumlah tanaman aktif user (semua status kecuali harvested).
 */
export async function fetchActiveCropCount(
  client: any,
  userId: string,
): Promise<number> {
  const { count, error } = await client
    .from('user_crops')
    .select('id', { count: 'exact', head: true })
    .eq('user_id', userId)
    .in('status', [...ACTIVE_CROP_STATUSES])

  if (error) {
    console.error('[LangkahTani] fetchActiveCropCount error:', error.message)
    return -1 // -1 = gagal hitung (biar tidak salah blokir user)
  }
  return count ?? 0
}

/**
 * Cek apakah user masih boleh menambah tanaman.
 */
export async function canAddCrop(
  client: any,
  userId: string,
): Promise<{ allowed: boolean; activeCount: number }> {
  const activeCount = await fetchActiveCropCount(client, userId)
  return { allowed: activeCount < MAX_ACTIVE_CROPS, activeCount }
}

/**
 * State global untuk pesan penolakan limit (dipakai toast di dashboard).
 * Dipicu saat saveCrop ditolak karena kebun penuh.
 *
 * Catatan: useState HARUS dipanggil di dalam fungsi (bukan top-level modul),
 * karena butuh akses Nuxt instance.
 */
let cropLimitTimer: ReturnType<typeof setTimeout> | null = null

export function useCropLimitToast() {
  const cropLimitMessage = useState<string | null>('crop-limit-message', () => null)

  function showCropLimitToast(message?: string) {
    cropLimitMessage.value = message
      ?? `Kebun Anda penuh. Maksimal ${MAX_ACTIVE_CROPS} tanaman aktif. Panen tanaman yang ada untuk menambah yang baru.`
    if (cropLimitTimer) clearTimeout(cropLimitTimer)
    cropLimitTimer = setTimeout(() => { cropLimitMessage.value = null }, 6000)
  }

  function dismissCropLimitToast() {
    if (cropLimitTimer) clearTimeout(cropLimitTimer)
    cropLimitMessage.value = null
  }

  return {
    cropLimitMessage: computed(() => cropLimitMessage.value),
    showCropLimitToast,
    dismissCropLimitToast,
  }
}
