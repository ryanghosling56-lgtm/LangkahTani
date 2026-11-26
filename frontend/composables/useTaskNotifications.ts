/**
 * LangkahTani - Task Notification Composable
 * Notifikasi di bell icon header dashboard. Isi campuran:
 *
 *  1. Tugas harian yang belum dikerjakan (daily_tasks, day_number TERKINI
 *     per tanaman — pause-aware, sama dengan useDashboard.getDayNumber).
 *  2. Pengumuman dari developer/admin (app_announcements aktif), termasuk
 *     pesan "Selamat datang" yang hanya relevan sekali setelah daftar.
 *
 * Status persisten via localStorage:
 *  - read   : per user, daftar id yang sudah dibaca (badge merah hilang,
 *             HISTORY MASIH TAMPIL).
 *  - dismissed-tasks      : tugas yang dihapus dari bell — tidak muncul lagi
 *                           (persisten; kalau tugasnya selesai, memang hilang
 *                           dari daftar pending secara natural).
 *  - dismissed-announcements (per user) : pengumuman yang dihapus dari bell —
 *                           TIDAK PERNAH muncul lagi untuk akun itu. Ini yang
 *                           membuat pesan "Selamat datang" hanya tampil sekali
 *                           setelah daftar, tidak mengganggu login harian.
 */

export interface TaskNotification {
  id: string
  /** 'task' = tugas harian, 'announcement' = pengumuman admin/developer */
  kind: 'task' | 'announcement'
  taskId?: string
  cropId?: string
  cropName?: string
  dayNumber?: number
  title: string
  message: string
  type: 'task' | 'info' | 'warning' | 'critical' | 'maintenance'
  /** Untuk kind='announcement': type asli baris app_announcements */
  announcementType?: 'info' | 'warning' | 'maintenance' | 'critical'
  read: boolean
  createdAt: string
}

const LEGACY_LAST_READ_KEY = 'langkahtani-notif-lastread'
const READ_KEY = 'langkahtani-notif-read' // Record<userId, string[]>
const DISMISS_TASK_KEY = 'langkahtani-notif-dismissed-tasks' // Record<taskId, ts>
const DISMISS_ANN_KEY = 'langkahtani-notif-dismissed-announcements' // Record<userId, Record<annId, ts>>

function readJson<T>(key: string, fallback: T): T {
  if (!import.meta.client) return fallback
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

function writeJson(key: string, value: unknown) {
  if (!import.meta.client) return
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // localStorage penuh/diblokir — abaikan, in-memory tetap jalan
  }
}

export function useTaskNotifications() {
  const client = useSupabaseClient<any>()
  const { getDayNumber } = useDashboard()

  const notifications = useState<TaskNotification[]>('task-notifications', () => [])
  const loading = useState<boolean>('task-notifications-loading', () => false)
  const lastLoadedDate = useState<string>('task-notifications-load-date', () => '')
  const currentUserId = useState<string>('task-notifications-uid', () => '')

  // Set id notifikasi yang sudah dibaca (persisten per user)
  const readIds = useState<Set<string>>('task-notifications-read', () => new Set())

  const pendingCount = computed(() => notifications.value.length)
  const unreadCount = computed(() => notifications.value.filter(n => !n.read).length)

  // =====================
  // Persistensi read / dismiss
  // =====================
  function loadReadIds(userId: string): Set<string> {
    if (!userId) return new Set()
    const all = readJson<Record<string, string[]>>(READ_KEY, {})
    // Migrasi satu kali dari mekanisme timestamp lama
    const legacyTs = parseInt(localStorage.getItem(LEGACY_LAST_READ_KEY) || '0', 10) || 0
    const stored = new Set(all[userId] || [])
    if (legacyTs > 0 && stored.size === 0) {
      for (const n of notifications.value) {
        if (new Date(n.createdAt).getTime() <= legacyTs) stored.add(n.id)
      }
    }
    return stored
  }

  function persistReadIds() {
    if (!currentUserId.value) return
    const all = readJson<Record<string, string[]>>(READ_KEY, {})
    all[currentUserId.value] = [...readIds.value]
    writeJson(READ_KEY, all)
  }

  function markRead(id: string) {
    if (readIds.value.has(id)) return
    const next = new Set(readIds.value)
    next.add(id)
    readIds.value = next
    notifications.value = notifications.value.map(n =>
      n.id === id ? { ...n, read: true } : n,
    )
    persistReadIds()
  }

  /** Tandai SEMUA notifikasi saat ini dibaca — badge hilang, history tetap */
  function markAllRead() {
    const next = new Set(readIds.value)
    for (const n of notifications.value) next.add(n.id)
    readIds.value = next
    notifications.value = notifications.value.map(n => ({ ...n, read: true }))
    persistReadIds()
  }

  function getDismissedTasks(): Record<string, number> {
    return readJson<Record<string, number>>(DISMISS_TASK_KEY, {})
  }

  function getDismissedAnnouncements(userId: string): Record<string, number> {
    if (!userId) return {}
    const all = readJson<Record<string, Record<string, number>>>(DISMISS_ANN_KEY, {})
    return all[userId] || {}
  }

  /**
   * Hapus SATU notifikasi dari bell (persisten):
   * - tugas → tidak muncul lagi selama masih pending
   * - pengumuman → tidak pernah muncul lagi untuk akun ini
   *   (mekanisme "welcome hanya sekali setelah daftar")
   */
  function dismiss(id: string) {
    const notif = notifications.value.find(n => n.id === id)
    if (!notif) return
    if (notif.kind === 'task' && notif.taskId) {
      const map = getDismissedTasks()
      map[notif.taskId] = Date.now()
      writeJson(DISMISS_TASK_KEY, map)
    } else if (notif.kind === 'announcement' && currentUserId.value) {
      const all = readJson<Record<string, Record<string, number>>>(DISMISS_ANN_KEY, {})
      const userMap = all[currentUserId.value] || {}
      userMap[notif.id] = Date.now()
      all[currentUserId.value] = userMap
      writeJson(DISMISS_ANN_KEY, all)
    }
    notifications.value = notifications.value.filter(n => n.id !== id)
  }

  /** Hapus SEMUA notifikasi saat ini (persisten per item) */
  function clearAll() {
    for (const n of [...notifications.value]) dismiss(n.id)
    notifications.value = []
  }

  // =====================
  // Muat notifikasi
  // =====================
  async function load(): Promise<void> {
    const { data: { session } } = await client.auth.getSession()
    const userId = session?.user?.id
    if (!userId) {
      notifications.value = []
      return
    }

    loading.value = true
    try {
      if (currentUserId.value !== userId) {
        currentUserId.value = userId
        readIds.value = new Set()
      }
      if (readIds.value.size === 0) {
        readIds.value = loadReadIds(userId)
      }

      // ---------- 1. Tugas harian yang belum dikerjakan ----------
      const { data: crops, error: cropsError } = await client
        .from('user_crops')
        .select('id, status, planted_at, created_at, paused_at, paused_days, master_plants(name)')
        .eq('user_id', userId)
        .in('status', ['planned', 'growing'])

      if (cropsError) throw new Error(cropsError.message)

      const cropInfo = new Map<string, { dayNumber: number; plantName: string }>()
      for (const crop of (crops || []) as any[]) {
        cropInfo.set(crop.id, {
          dayNumber: getDayNumber(crop),
          plantName: crop.master_plants?.name || 'Tanaman',
        })
      }

      const taskNotifs: TaskNotification[] = []
      if (cropInfo.size > 0) {
        const cropIds = [...cropInfo.keys()]
        const { data: tasks, error: tasksError } = await client
          .from('daily_tasks')
          .select('id, crop_id, day_number, task_text, created_at')
          .eq('user_id', userId)
          .in('crop_id', cropIds)
          .eq('is_completed', false)
          .eq('skipped_by_weather', false)
          .order('created_at', { ascending: true })

        if (tasksError) throw new Error(tasksError.message)

        const dismissedTasks = getDismissedTasks()
        for (const task of (tasks || []) as any[]) {
          const crop = cropInfo.get(task.crop_id)
          // Hanya tugas milik HARI INI (per tanaman)
          if (!crop || task.day_number !== crop.dayNumber) continue
          // Sudah dihapus user dari bell? Jangan tampilkan lagi
          if (dismissedTasks[task.id]) continue
          const id = `task-${task.id}`
          taskNotifs.push({
            id,
            kind: 'task',
            taskId: task.id,
            cropId: task.crop_id,
            cropName: crop.plantName,
            dayNumber: crop.dayNumber,
            title: task.task_text,
            message: `${crop.plantName} • Hari ke-${task.day_number}`,
            type: 'task',
            read: readIds.value.has(id),
            createdAt: task.created_at,
          })
        }
      }

      // ---------- 2. Pengumuman admin/developer (termasuk welcome) ----------
      const annNotifs: TaskNotification[] = []
      try {
        const { data: anns, error: annError } = await client
          .from('app_announcements')
          .select('id, title, message, type, is_active, show_modal, starts_at, ends_at, created_at')
          .eq('is_active', true)
          .order('created_at', { ascending: false })
          .limit(5)

        if (!annError) {
          const now = Date.now()
          const sessionDismissed = readJson<string[]>('langkahtani-dismissed-announcements', [])
          const dismissedAnns = getDismissedAnnouncements(userId)
          for (const a of (anns || []) as any[]) {
            // Hormati jadwal tampil (sama dengan banner pengumuman)
            if (a.starts_at && new Date(a.starts_at).getTime() > now) continue
            if (a.ends_at && new Date(a.ends_at).getTime() < now) continue
            // Sudah di-dismiss di banner sesi ini, atau dihapus permanen dari bell
            if (sessionDismissed.includes(a.id)) continue
            if (dismissedAnns[`ann-${a.id}`]) continue
            const annType = (a.type || 'info') as TaskNotification['announcementType']
            annNotifs.push({
              id: `ann-${a.id}`,
              kind: 'announcement',
              title: a.title,
              message: a.message,
              type: annType === 'critical' ? 'critical' : annType === 'maintenance' ? 'maintenance' : annType === 'warning' ? 'warning' : 'info',
              announcementType: annType,
              read: readIds.value.has(`ann-${a.id}`),
              createdAt: a.created_at,
            })
          }
        }
      } catch {
        // Tabel app_announcements belum ada / RLS — pengumuman saja kosong
      }

      // Pengumuman di atas, tugas di bawah; masing-masing terbaru dulu
      const list = [
        ...annNotifs.sort((a, b) => b.createdAt.localeCompare(a.createdAt)),
        ...taskNotifs.sort((a, b) =>
          (a.cropName || '').localeCompare(b.cropName || '') || a.createdAt.localeCompare(b.createdAt),
        ),
      ]
      notifications.value = list
      lastLoadedDate.value = new Date().toDateString()
    } catch (e) {
      console.warn('[LangkahTani] Task notifications error:', e)
    } finally {
      loading.value = false
    }
  }

  /**
   * Muat ulang notifikasi hanya jika tanggal sudah berganti
   * (dipanggil periodik dari layout untuk rollover tengah malam).
   */
  async function refreshIfNewDay(): Promise<void> {
    if (lastLoadedDate.value !== new Date().toDateString()) {
      await load()
    }
  }

  return {
    notifications: computed(() => notifications.value),
    loading: computed(() => loading.value),
    pendingCount,
    unreadCount,
    load,
    markRead,
    markAllRead,
    dismiss,
    clearAll,
    refreshIfNewDay,
  }
}
