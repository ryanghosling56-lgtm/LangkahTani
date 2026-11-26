/**
 * LangkahTani - Toast Achievement (composable)
 * ============================================================
 * Notifikasi celebrasi saat achievement TERBUKA (additive).
 * Dipanggil frontend setelah evaluasi achievement mengembalikan
 * daftar yang BARU terbuka (mis. selesai baca artikel, catat panen).
 *
 * - Global state (useState) → bisa dipicu dari halaman mana pun,
 *   ditampilkan oleh komponen <AppAchievementToast /> di layout.
 * - Antrian: beberapa achievement terbuka bersamaan → tampil
 *   bertumpuk, masing-masing menghilang sendiri setelah 6 detik.
 * - Idempotent di sisi caller: daftar kosong = tidak ada toast.
 */

export interface UnlockedAchievement {
  id: string
  code?: string
  name: string
  description?: string
  icon?: string
}

interface ToastItem extends UnlockedAchievement {
  /** key unik untuk v-for / transisi */
  key: number
}

const TOAST_DURATION_MS = 6000

export function useAchievementToast() {
  // Antrian toast aktif (paling baru di bawah)
  const queue = useState<ToastItem[]>('achievement-toast-queue', () => [])

  /**
   * Tampilkan toast celebrasi untuk daftar achievement yang baru terbuka.
   * Aman dipanggil dengan array kosong / undefined.
   */
  function showAchievementToasts(unlocked: UnlockedAchievement[] | null | undefined) {
    if (!unlocked?.length) return
    for (const a of unlocked) {
      if (!a?.name) continue
      const item: ToastItem = { ...a, key: Date.now() + Math.floor(Math.random() * 1000) }
      queue.value.push(item)
      // Auto-dismiss per item (client-side; dipanggil dari alur client)
      setTimeout(() => dismissAchievementToast(item.key), TOAST_DURATION_MS)
    }
    // Batasi maksimal 3 tampil bersamaan (buang paling lama)
    while (queue.value.length > 3) queue.value.shift()
  }

  /** Tutup satu toast (tombol X / auto-dismiss) */
  function dismissAchievementToast(key: number) {
    queue.value = queue.value.filter(t => t.key !== key)
  }

  return { queue, showAchievementToasts, dismissAchievementToast }
}
