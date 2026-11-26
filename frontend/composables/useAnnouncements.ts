/**
 * LangkahTani - Announcements Composable
 * Banner pengumuman manual dari admin (maintenance, kendala, info)
 * + deteksi offline/kesalahan jaringan untuk semua halaman aplikasi.
 *
 * - Polling ringan setiap 60 detik + saat tab kembali visible.
 * - Dismiss per pengumuman per sesi (sessionStorage) - muncul lagi
 *   di sesi berikutnya agar pengumuman penting tidak terlewat.
 * - Status koneksi dipantau via navigator.onLine + event online/offline.
 */

export interface AppAnnouncement {
  id: string
  title: string
  message: string
  type: 'info' | 'warning' | 'maintenance' | 'critical'
  is_active: boolean
  show_modal: boolean
  starts_at: string | null
  ends_at: string | null
  created_at: string
}

const DISMISS_KEY = 'langkahtani-dismissed-announcements'

export function useAnnouncements() {
  const client = useSupabaseClient<any>()

  const announcements = useState<AppAnnouncement[]>('app-announcements', () => [])
  const loading = useState<boolean>('app-announcements-loading', () => false)
  const isOnline = useState<boolean>('app-online-status', () => true)
  const lastFetchAt = useState<number>('app-announcements-fetched-at', () => 0)

  let pollTimer: ReturnType<typeof setInterval> | null = null
  let visibilityHooked = false

  // =====================
  // Online / Offline detection
  // =====================
  function updateOnlineStatus() {
    if (import.meta.client) {
      isOnline.value = navigator.onLine
    }
  }

  function setupConnectionListeners() {
    if (!import.meta.client || visibilityHooked) return
    updateOnlineStatus()
    window.addEventListener('online', updateOnlineStatus)
    window.addEventListener('offline', updateOnlineStatus)
    visibilityHooked = true
  }

  function teardownConnectionListeners() {
    if (!import.meta.client || !visibilityHooked) return
    window.removeEventListener('online', updateOnlineStatus)
    window.removeEventListener('offline', updateOnlineStatus)
    visibilityHooked = false
  }

  // =====================
  // Dismiss helpers (per session)
  // =====================
  function getDismissed(): string[] {
    if (!import.meta.client) return []
    try {
      return JSON.parse(sessionStorage.getItem(DISMISS_KEY) || '[]')
    } catch {
      return []
    }
  }

  function dismissAnnouncement(id: string) {
    if (!import.meta.client) return
    const dismissed = getDismissed()
    if (!dismissed.includes(id)) {
      dismissed.push(id)
      try {
        sessionStorage.setItem(DISMISS_KEY, JSON.stringify(dismissed))
      } catch {
        // sessionStorage penuh - abaikan
      }
    }
    announcements.value = announcements.value.filter(a => a.id !== id)
  }

  // =====================
  // Fetch announcements
  // =====================
  async function fetchAnnouncements(): Promise<void> {
    // Jangan fetch saat offline - data lama tetap ditampilkan
    if (!isOnline.value) return

    loading.value = true
    try {
      const { data, error } = await client
        .from('app_announcements')
        .select('id, title, message, type, is_active, show_modal, starts_at, ends_at, created_at')
        .eq('is_active', true)
        .order('created_at', { ascending: false })
        .limit(5)

      if (error) throw new Error(error.message)

      const now = Date.now()
      const dismissed = getDismissed()
      announcements.value = ((data || []) as AppAnnouncement[]).filter((a) => {
        // Filter jadwal: sudah mulai & belum berakhir (jika diatur admin)
        if (a.starts_at && new Date(a.starts_at).getTime() > now) return false
        if (a.ends_at && new Date(a.ends_at).getTime() < now) return false
        // Sembunyikan yang di-dismiss user di sesi ini
        return !dismissed.includes(a.id)
      })
      lastFetchAt.value = now
    } catch (e) {
      // Gagal fetch (RLS/table belum ada) - jangan crash, banner saja kosong
      console.warn('[LangkahTani] fetchAnnouncements error:', e)
    } finally {
      loading.value = false
    }
  }

  // =====================
  // Polling setup (dipanggil sekali dari layout)
  // =====================
  function startPolling(intervalMs = 60_000) {
    setupConnectionListeners()
    void fetchAnnouncements()

    if (pollTimer) clearInterval(pollTimer)
    pollTimer = setInterval(() => {
      void fetchAnnouncements()
    }, intervalMs)

    // Refresh saat tab kembali aktif (user pindah aplikasi lalu kembali)
    if (import.meta.client) {
      document.addEventListener('visibilitychange', onVisibilityChange)
    }
  }

  function onVisibilityChange() {
    if (import.meta.client && document.visibilityState === 'visible') {
      // Saat kembali online/visible, cek langsung
      updateOnlineStatus()
      void fetchAnnouncements()
    }
  }

  function stopPolling() {
    if (pollTimer) clearInterval(pollTimer)
    pollTimer = null
    if (import.meta.client) {
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
    teardownConnectionListeners()
  }

  // =====================
  // Modal announcement (critical / maintenance besar)
  // =====================
  const modalAnnouncement = computed<AppAnnouncement | null>(() => {
    return announcements.value.find(a => a.show_modal) || null
  })

  const bannerAnnouncements = computed<AppAnnouncement[]>(() => {
    return announcements.value.filter(a => !a.show_modal)
  })

  function acknowledgeModal(id: string) {
    dismissAnnouncement(id)
  }

  return {
    // State
    announcements: computed(() => announcements.value),
    bannerAnnouncements,
    modalAnnouncement,
    loading: computed(() => loading.value),
    isOnline: computed(() => isOnline.value),
    lastFetchAt: computed(() => lastFetchAt.value),

    // Actions
    fetchAnnouncements,
    startPolling,
    stopPolling,
    dismissAnnouncement,
    acknowledgeModal,
    setupConnectionListeners,
  }
}
