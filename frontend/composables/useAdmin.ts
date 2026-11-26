/**
 * LangkahTani - Admin Composable
 * Admin CMS state, authorization check, and CRUD helpers.
 * Writes are done via the Supabase client; RLS policies in migration 016
 * only allow users with role='admin' (checked via public.is_admin()) to write.
 */
import type { KnowledgeArticle, MasterPlant } from '~/types/database.types'

export interface PlantTask {
  id: string
  plant_id: string
  phase: string
  title: string
  description: string | null
  // Jenis tugas: 'manual' (tindakan) atau 'learn_article' (pelajari artikel)
  task_type: string
  // Artikel pengetahuan terkait (jika task_type = learn_article)
  knowledge_id: string | null
  // Alat & tips khusus tugas ini (bukan data fase yang dibagikan)
  tools: string[]
  tips: string[]
  duration_minutes: number
  sort_order: number
  is_active: boolean
  created_at: string
  updated_at: string
  master_plants?: Pick<MasterPlant, 'id' | 'name' | 'category'> | null
}

export interface AppSetting {
  id: string
  module_key: string
  title: string
  description: string | null
  content: Record<string, any>
  is_active: boolean
  created_at: string
  updated_at: string
}

export type AnnouncementType = 'info' | 'warning' | 'maintenance' | 'critical'

export interface AppAnnouncement {
  id: string
  title: string
  message: string
  type: AnnouncementType
  is_active: boolean
  show_modal: boolean
  starts_at: string | null
  ends_at: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface AdminUserRow {
  user_id: string
  email: string | null
  full_name: string | null
  role: string
  auth_provider: string | null
  created_at: string
}

export interface AdminUserCounts {
  total: number
  super_admin: number
  admin: number
  user: number
}

export interface AdminUsersResult {
  rows: AdminUserRow[]
  total: number
  counts: AdminUserCounts
}

export type AdminToastType = 'success' | 'error' | 'info'

export const ADMIN_PHASES: { key: string; label: string }[] = [
  { key: 'persiapan', label: 'Persiapan' },
  { key: 'penanaman', label: 'Penanaman' },
  { key: 'pertumbuhan', label: 'Pertumbuhan' },
  { key: 'perawatan', label: 'Perawatan' },
  { key: 'panen', label: 'Panen' },
]

export const ADMIN_SETTING_MODULES: { key: string; label: string; icon: string }[] = [
  { key: 'profil_saya', label: 'Profil Saya', icon: 'User' },
  { key: 'notifikasi', label: 'Notifikasi', icon: 'Bell' },
  { key: 'keamanan', label: 'Keamanan', icon: 'ShieldCheck' },
  { key: 'metode_login', label: 'Metode Login', icon: 'LogIn' },
  { key: 'informasi_akun', label: 'Informasi Akun', icon: 'Info' },
]

export function useAdmin() {
  const client = useSupabaseClient<any>()

  // Rate limit (429): dipanggil sekali di sini (setup context) — catch di bawah
  // hanya memakai hasil closenya. UI menampilkan countdown dari header Retry-After.
  const { handleRateLimitError: handleRlError, retryMessage: rlMessage } = useRetryCountdown()

  // =====================
  // State
  // =====================
  const isAdmin = useState<boolean>('admin-is-admin', () => false)
  const checking = useState<boolean>('admin-checking', () => false)
  const toast = useState<{ id: number; message: string; type: AdminToastType } | null>('admin-toast', () => null)

  let toastTimer: ReturnType<typeof setTimeout> | null = null

  function showToast(message: string, type: AdminToastType = 'success') {
    toast.value = { id: Date.now(), message, type }
    if (toastTimer) clearTimeout(toastTimer)
    toastTimer = setTimeout(() => {
      toast.value = null
    }, 3500)
  }

  function dismissToast() {
    if (toastTimer) clearTimeout(toastTimer)
    toast.value = null
  }

  // =====================
  // Authorization
  // =====================
  /**
   * Check whether the current user has role='admin'.
   * Reads the user's own profile row (RLS allows select own).
   */
  /**
   * Reset state admin (dipanggil saat logout / ganti akun).
   * Tanpa ini, isAdmin=true milik admin lama bisa nyangkut di state global
   * dan menu Admin CMS tampil untuk user berikutnya.
   */
  /**
   * Role admin yang sedang login ('admin' | 'super_admin' | null).
   * Dipakai badge dinamis di layout Admin CMS.
   */
  const adminRole = useState<string | null>('admin-role', () => null)

  function resetAdminState() {
    isAdmin.value = false
    adminRole.value = null
    checking.value = false
  }

  async function checkAdmin(): Promise<boolean> {
    checking.value = true
    // Reset dulu: kalau cek gagal/error, menu tidak boleh mewarisi nilai lama
    isAdmin.value = false
    try {
      const { data: { session } } = await client.auth.getSession()
      const userId = session?.user?.id
      if (!userId) {
        isAdmin.value = false
        return false
      }

      const { data, error } = await client
        .from('user_profiles')
        .select('role')
        .eq('user_id', userId)
        .maybeSingle()

      if (error) {
        console.warn('[LangkahTani] checkAdmin error:', error.message)
        isAdmin.value = false
        return false
      }

      // super_admin juga admin (hierarki: super_admin > admin > user)
      adminRole.value = data?.role ?? null
      isAdmin.value = data?.role === 'admin' || data?.role === 'super_admin'
      return isAdmin.value
    } catch (e) {
      console.warn('[LangkahTani] checkAdmin exception:', e)
      isAdmin.value = false
      return false
    } finally {
      checking.value = false
    }
  }

  /**
   * Fetch admin dashboard stats from the backend.
   * Backend re-verifies the admin role server-side.
   */
  async function fetchStats() {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null

    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      return await $fetch<{
        success: boolean
        stats: {
          articles: { total: number; published: number; draft: number }
          plants: { total: number }
          tasks: { total: number }
          settings: { total: number }
          users: { total: number; new_7d: number }
          crops: { total: number; active: number; paused: number; harvested: number }
          scans: { total: number; last_7d: number }
          announcements: { active: number }
          feedback: {
            total: number
            avg_rating: number
            rating_1: number
            rating_2: number
            rating_3: number
            rating_4: number
            rating_5: number
            pending_review: number
            published: number
            hidden: number
          }
        }
        recent: { articles: any[]; plants: any[] }
        top_plants: { plant_id: string; name: string; count: number }[]
        latest_announcement: { id: string; title: string; type: string; ends_at: string | null } | null
        users?: AdminUserRow[]
      }>(`${backendUrl}/api/v1/admin/stats`, {
        headers: { Authorization: `Bearer ${session.access_token}` },
      })
    } catch (e: any) {
      console.warn('[LangkahTani] fetchStats error:', e?.message || e)
      return null
    }
  }

  /**
   * Daftar pengguna untuk halaman Admin CMS > Pengguna.
   * Endpoint khusus (GET /admin/users) — bukan lagi menumpang /admin/stats,
   * supaya daftar tidak ikut kosong ketika statistik dashboard gagal.
   * Mengembalikan null saat gagal agar halaman menampilkan pesan error,
   * bukan daftar kosong yang menyesatkan.
   */
  async function fetchUsers(options?: {
    role?: 'user' | 'admin' | 'super_admin'
    search?: string
    page?: number
    perPage?: number
  }): Promise<AdminUsersResult | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return null

    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      const params = new URLSearchParams()
      if (options?.role) params.set('role', options.role)
      if (options?.search) params.set('search', options.search)
      params.set('page', String(options?.page ?? 1))
      params.set('per_page', String(options?.perPage ?? 100))

      const res = await $fetch<{
        success: boolean
        data: AdminUserRow[]
        total: number
        total_pages: number
        counts: AdminUserCounts
      }>(`${backendUrl}/api/v1/admin/users?${params.toString()}`, {
        headers: { Authorization: `Bearer ${session.access_token}` },
      })

      return {
        rows: res?.data || [],
        total: res?.total ?? (res?.data?.length || 0),
        counts: res?.counts || { total: 0, super_admin: 0, admin: 0, user: 0 },
      }
    } catch (e: any) {
      if (handleRlError(e)) {
        showToast(rlMessage.value, 'error')
        return null
      }
      const detail = e?.data?.detail || e?.response?._data?.detail || e?.message
      console.warn('[LangkahTani] fetchUsers error:', detail || e)
      return null
    }
  }

  /**
   * Buat akun pengguna baru manual (email + password) — khusus super_admin.
   * Backend membuat user via GoTrue Admin API + kirim OTP verifikasi email.
   * Akun baru otomatis masuk daftar di halaman Pengguna.
   */
  async function createUserByAdmin(payload: {
    email: string
    password: string
    full_name: string
    send_otp?: boolean
  }): Promise<{ ok: boolean; message?: string; otp_sent?: boolean; resumed?: boolean; rate_limited?: boolean }> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) {
      showToast('Sesi tidak ditemukan', 'error')
      return { ok: false }
    }
    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      const res = await $fetch<any>(`${backendUrl}/api/v1/admin/users`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: payload,
      })
      return { ok: true, message: res?.message, otp_sent: !!res?.otp_sent, resumed: !!res?.resumed }
    } catch (e: any) {
      // 429 → countdown global dimulai; halaman menampilkan chip Retry-After
      if (handleRlError(e)) {
        return { ok: false, rate_limited: true, message: rlMessage.value }
      }
      const detail = e?.data?.detail || e?.response?._data?.detail || e?.message
      showToast(detail ? `Gagal menambah pengguna: ${detail}` : 'Gagal menambah pengguna', 'error')
      console.error('[LangkahTani] createUserByAdmin error:', e)
      return { ok: false }
    }
  }

  /**
   * Verifikasi OTP email akun baru — relay server-side.
   * PENTING: verifikasi TIDAK dilakukan via client Supabase browser, karena
   * sesi admin akan tertimpa sesi user baru. Backend membuang session-nya.
   */
  async function verifyUserOtp(email: string, token: string): Promise<boolean> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) {
      showToast('Sesi tidak ditemukan', 'error')
      return false
    }
    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      await $fetch(`${backendUrl}/api/v1/admin/users/verify-otp`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: { email, token },
      })
      return true
    } catch (e: any) {
      // 429 → tanpa toast; chip countdown + label tombol di halaman sudah otomatis
      if (handleRlError(e)) return false
      const detail = e?.data?.detail || e?.response?._data?.detail
      showToast(detail || 'Kode OTP tidak valid atau telah kedaluwarsa', 'error')
      return false
    }
  }

  /** Kirim ulang OTP verifikasi (relay server-side). */
  async function resendUserOtp(email: string): Promise<boolean> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) return false
    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      await $fetch(`${backendUrl}/api/v1/admin/users/resend-otp`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: { email },
      })
      showToast('Kode verifikasi dikirim ulang', 'success')
      return true
    } catch (e: any) {
      // 429 → toast berisi countdown (chip di halaman juga tampil otomatis)
      if (handleRlError(e)) {
        showToast(rlMessage.value, 'error')
        return false
      }
      const detail = e?.data?.detail || e?.response?._data?.detail
      showToast(detail || 'Gagal mengirim ulang kode', 'error')
      return false
    }
  }

  /**
   * Ubah role user (admin/user). Backend memverifikasi admin + melarang
   * demote akun sendiri + melarang admin biasa menyentuh akun super_admin.
   */
  async function setUserRole(userId: string, role: 'admin' | 'user'): Promise<boolean> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.access_token) {
      showToast('Sesi tidak ditemukan', 'error')
      return false
    }
    try {
      const config = useRuntimeConfig()
      const backendUrl = (config.public as any)?.backendUrl || 'http://localhost:8000'
      await $fetch(`${backendUrl}/api/v1/admin/users/${userId}/role`, {
        method: 'PATCH',
        headers: { Authorization: `Bearer ${session.access_token}` },
        body: { role },
      })
      return true
    } catch (e: any) {
      const detail = e?.data?.detail || e?.response?._data?.detail || e?.message
      showToast(detail ? `Gagal mengubah role: ${detail}` : 'Gagal mengubah role', 'error')
      console.error('[LangkahTani] setUserRole error:', e)
      return false
    }
  }

  // =====================
  // Image upload (bucket 'content')
  // =====================
  async function uploadImage(file: File, folder: 'articles' | 'plants'): Promise<string | null> {
    const { data: { session } } = await client.auth.getSession()
    if (!session?.user?.id) return null

    const ext = file.name.split('.').pop()?.toLowerCase() || 'jpg'
    const path = `${folder}/${session.user.id}-${Date.now()}.${ext}`

    const { error } = await client.storage
      .from('content')
      .upload(path, file, { cacheControl: '3600', upsert: false })

    if (error) {
      console.error('[LangkahTani] uploadImage error:', error.message)
      return null
    }

    const { data: { publicUrl } } = client.storage.from('content').getPublicUrl(path)
    return publicUrl
  }

  async function deleteImage(pathOrUrl: string) {
    if (!pathOrUrl) return
    // Extract path from public URL if needed
    const path = pathOrUrl.includes('/content/')
      ? pathOrUrl.split('/content/')[1]
      : pathOrUrl
    if (!path) return
    const { error } = await client.storage.from('content').remove([path])
    if (error) console.warn('[LangkahTani] deleteImage error:', error.message)
  }

  // =====================
  // CRUD: Knowledge Articles
  // =====================
  async function fetchArticlesAdmin(options?: { search?: string; category?: string; status?: string }): Promise<KnowledgeArticle[]> {
    try {
      let query = client
        .from('knowledge_articles')
        .select('*, master_plants(name)')
        .order('created_at', { ascending: false })

      if (options?.category) query = query.eq('category', options.category)
      if (options?.status) query = query.eq('status', options.status)
      if (options?.search) {
        query = query.or(`title.ilike.%${options.search}%,summary.ilike.%${options.search}%`)
      }

      const { data, error } = await query
      if (error) throw error
      return (data || []) as unknown as KnowledgeArticle[]
    } catch (e: any) {
      console.error('[LangkahTani] fetchArticlesAdmin error:', e?.message || e)
      return []
    }
  }

  async function saveArticle(data: Partial<KnowledgeArticle>, id?: string): Promise<boolean> {
    try {
      if (id) {
        const { error } = await client.from('knowledge_articles').update(data).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await client.from('knowledge_articles').insert(data)
        if (error) throw error
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] saveArticle error:', e?.message || e)
      return false
    }
  }

  async function deleteArticle(id: string): Promise<boolean> {
    try {
      // Ambil image_url dulu supaya file di bucket bisa dibersihkan setelah baris terhapus
      const { data: row } = await client
        .from('knowledge_articles')
        .select('image_url')
        .eq('id', id)
        .single()
      const { error } = await client.from('knowledge_articles').delete().eq('id', id)
      if (error) throw error
      // Hapus file fisik di bucket (hanya URL milik bucket content, bukan URL eksternal)
      if (row?.image_url?.includes('/storage/v1/object/public/content/')) {
        await deleteImage(row.image_url)
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deleteArticle error:', e?.message || e)
      return false
    }
  }

  /**
   * Delete multiple rows at once (used by bulk actions on list pages).
   */
  async function bulkDeleteRows(
    table: 'knowledge_articles' | 'master_plants' | 'plant_tasks',
    ids: string[],
  ): Promise<boolean> {
    if (!ids.length) return false
    try {
      // Ambil image_url yang terlanjur di-upload ke bucket sebelum baris dihapus
      const imageColumn = table === 'plant_tasks' ? null : 'image_url'
      let urls: string[] = []
      if (imageColumn) {
        const { data } = await client
          .from(table)
          .select(imageColumn)
          .in('id', ids)
        urls = (data || [])
          .map((r: any) => r.image_url)
          .filter((u: string | null): u is string => !!u && u.includes('/storage/v1/object/public/content/'))
      }
      const { error } = await client.from(table).delete().in('id', ids)
      if (error) throw error
      // Bersihkan file fisik di bucket (fire-and-forget per file)
      await Promise.all(urls.map(u => deleteImage(u)))
      return true
    } catch (e: any) {
      console.error(`[LangkahTani] bulkDelete ${table} error:`, e?.message || e)
      return false
    }
  }

  // =====================
  // CRUD: Master Plants
  // =====================
  async function fetchPlantsAdmin(options?: { search?: string; category?: string; status?: 'active' | 'inactive' }): Promise<MasterPlant[]> {
    try {
      let query = client
        .from('master_plants')
        .select('*')
        .order('name')

      if (options?.category) query = query.eq('category', options.category)
      // Baris lama bisa punya is_active NULL — hitung sebagai aktif (sama
      // seperti badge status di tabel admin).
      if (options?.status === 'active') query = query.or('is_active.is.null,is_active.eq.true')
      if (options?.status === 'inactive') query = query.eq('is_active', false)
      if (options?.search) query = query.ilike('name', `%${options.search}%`)

      const { data, error } = await query
      if (error) throw error
      return (data || []) as MasterPlant[]
    } catch (e: any) {
      console.error('[LangkahTani] fetchPlantsAdmin error:', e?.message || e)
      return []
    }
  }

  async function savePlant(data: Partial<MasterPlant>, id?: string): Promise<boolean> {
    try {
      if (id) {
        const { error } = await client.from('master_plants').update(data).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await client.from('master_plants').insert(data)
        if (error) throw error
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] savePlant error:', e?.message || e)
      return false
    }
  }

  async function deletePlant(id: string): Promise<boolean> {
    try {
      // Ambil image_url dulu supaya file di bucket bisa dibersihkan setelah baris terhapus
      const { data: row } = await client
        .from('master_plants')
        .select('image_url')
        .eq('id', id)
        .single()
      const { error } = await client.from('master_plants').delete().eq('id', id)
      if (error) throw error
      // Hapus file fisik di bucket (hanya URL milik bucket content, bukan URL eksternal)
      if (row?.image_url?.includes('/storage/v1/object/public/content/')) {
        await deleteImage(row.image_url)
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deletePlant error:', e?.message || e)
      return false
    }
  }

  // =====================
  // CRUD: Plant Tasks
  // =====================
  async function fetchPlantTasksAdmin(options?: {
    plantId?: string
    phase?: string
    search?: string
    taskType?: string
  }): Promise<PlantTask[]> {
    try {
      let query = client
        .from('plant_tasks')
        .select('*, master_plants(id, name, category)')
        .order('sort_order', { ascending: true })
        .order('created_at', { ascending: false })

      if (options?.plantId) query = query.eq('plant_id', options.plantId)
      if (options?.phase) query = query.eq('phase', options.phase)
      if (options?.taskType) query = query.eq('task_type', options.taskType)
      if (options?.search) {
        // Buang karakter yang memecah sintaks filter .or() Supabase
        const q = options.search.replace(/[,()]/g, ' ').trim()
        if (q) query = query.or(`title.ilike.%${q}%,description.ilike.%${q}%`)
      }

      const { data, error } = await query
      if (error) throw error
      return (data || []) as unknown as PlantTask[]
    } catch (e: any) {
      console.error('[LangkahTani] fetchPlantTasksAdmin error:', e?.message || e)
      return []
    }
  }

  async function savePlantTask(data: Partial<PlantTask>, id?: string): Promise<boolean> {
    try {
      if (id) {
        const { error } = await client.from('plant_tasks').update(data).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await client.from('plant_tasks').insert(data)
        if (error) throw error
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] savePlantTask error:', e?.message || e)
      return false
    }
  }

  async function deletePlantTask(id: string): Promise<boolean> {
    try {
      const { error } = await client.from('plant_tasks').delete().eq('id', id)
      if (error) throw error
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deletePlantTask error:', e?.message || e)
      return false
    }
  }

  // =====================
  // CRUD: App Settings
  // =====================
  async function fetchSettingsAdmin(): Promise<AppSetting[]> {
    try {
      const { data, error } = await client
        .from('app_settings')
        .select('*')
        .order('module_key')
      if (error) throw error
      return (data || []) as AppSetting[]
    } catch (e: any) {
      console.error('[LangkahTani] fetchSettingsAdmin error:', e?.message || e)
      return []
    }
  }

  async function saveSetting(data: Partial<AppSetting>, id?: string): Promise<boolean> {
    try {
      if (id) {
        const { error } = await client.from('app_settings').update(data).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await client.from('app_settings').insert(data)
        if (error) throw error
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] saveSetting error:', e?.message || e)
      return false
    }
  }

  async function deleteSetting(id: string): Promise<boolean> {
    try {
      const { error } = await client.from('app_settings').delete().eq('id', id)
      if (error) throw error
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deleteSetting error:', e?.message || e)
      return false
    }
  }

  // =====================
  // CRUD: App Announcements (notifikasi manual admin)
  // =====================
  async function fetchAnnouncementsAdmin(options?: { status?: 'active' | 'inactive' }): Promise<AppAnnouncement[]> {
    try {
      let query = client
        .from('app_announcements')
        .select('*')
        .order('created_at', { ascending: false })

      if (options?.status === 'active') query = query.eq('is_active', true)
      if (options?.status === 'inactive') query = query.eq('is_active', false)

      const { data, error } = await query
      if (error) throw error
      return (data || []) as AppAnnouncement[]
    } catch (e: any) {
      console.error('[LangkahTani] fetchAnnouncementsAdmin error:', e?.message || e)
      return []
    }
  }

  async function saveAnnouncement(data: Partial<AppAnnouncement>, id?: string): Promise<boolean> {
    try {
      const { data: { session } } = await client.auth.getSession()
      const payload = { ...data, created_by: session?.user?.id || null }
      if (id) {
        const { error } = await client.from('app_announcements').update(payload).eq('id', id)
        if (error) throw error
      } else {
        const { error } = await client.from('app_announcements').insert(payload)
        if (error) throw error
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] saveAnnouncement error:', e?.message || e)
      return false
    }
  }

  async function deleteAnnouncement(id: string): Promise<boolean> {
    try {
      const { error } = await client.from('app_announcements').delete().eq('id', id)
      if (error) throw error
      return true
    } catch (e: any) {
      console.error('[LangkahTani] deleteAnnouncement error:', e?.message || e)
      return false
    }
  }

  async function toggleAnnouncementActive(announcement: AppAnnouncement): Promise<boolean> {
    return saveAnnouncement({ is_active: !announcement.is_active }, announcement.id)
  }

  return {
    // State
    isAdmin: computed(() => isAdmin.value),
    adminRole: computed(() => adminRole.value),
    checking: computed(() => checking.value),
    toast: computed(() => toast.value),

    // Users
    setUserRole,
    createUserByAdmin,
    verifyUserOtp,
    resendUserOtp,

    // Actions
    checkAdmin,
    resetAdminState,
    fetchStats,
    fetchUsers,
    uploadImage,
    deleteImage,
    showToast,
    dismissToast,

    // Knowledge
    fetchArticlesAdmin,
    saveArticle,
    deleteArticle,
    bulkDeleteRows,

    // Plants
    fetchPlantsAdmin,
    savePlant,
    deletePlant,

    // Plant Tasks
    fetchPlantTasksAdmin,
    savePlantTask,
    deletePlantTask,

    // Settings
    fetchSettingsAdmin,
    saveSetting,
    deleteSetting,

    // Announcements
    fetchAnnouncementsAdmin,
    saveAnnouncement,
    deleteAnnouncement,
    toggleAnnouncementActive,
  }
}