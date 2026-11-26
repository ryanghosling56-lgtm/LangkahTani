/**
 * LangkahTani - Rating Popup Kontekstual (Tahap 31)
 * ==================================================
 * Mekanisme TERPUSAT untuk memicu ajakan rating setelah aktivitas
 * BERHASIL (bukan berdasarkan waktu login/kunjungan dashboard).
 *
 * Prinsip:
 *  - Panggil notifySuccess(source) HANYA setelah aksi benar-benar
 *    tersimpan di backend/database (aksi gagal/batal TIDAK memicu).
 *  - Keputusan tampil (cooldown 30 hari, tunda "Nanti saja", satu
 *    rating per akun, ambang aktivitas) dihitung BACKEND
 *    (POST /api/v1/feedback/events) — klien tidak menyimpan aturan.
 *  - Anti duplikasi: debounce antar event + satu popup dalam satu
 *    waktu; aktivitas yang berdekatan dikelompokkan jadi satu prompt.
 *  - Tidak mengganggu alur: ditahan saat form fokus, analisis AI
 *    berjalan (setBlocked), modal lain terbuka, atau di halaman
 *    onboarding.
 *  - Akses manual via Pengaturan (openManual) tanpa syarat cooldown.
 *
 * State di level modul (bukan per-pemanggil) agar semua composable
 * berbagi satu popup yang sama.
 */

export type RatingTriggerSource =
  | 'task_completed'
  | 'ai_analysis_saved'
  | 'first_plant_added'
  | 'onboarding_completed'
  | 'activity_threshold'
  | 'manual'

// =====================
// State singleton (dipakai lintas pemanggil)
// =====================
const popupOpen = ref(false)
const manualMode = ref(false)
const blocked = ref(false) // AI/form sedang berjalan -> jangan ganggu
const pendingOpen = ref(false) // tampil saat komponen popup terpasang
const alreadySubmitted = ref(false)
const lastRating = ref<number | null>(null)
const submitting = ref(false)
const submitError = ref('')
const busy = ref(false) // memeriksa state ke backend

const EVENT_DEBOUNCE_MS = 5000 // aktivitas berdekatan -> satu prompt
const POPUP_DELAY_MS = 800 // jeda agar transisi aksi selesai dulu

let lastEventAt = 0
let openTimer: ReturnType<typeof setTimeout> | null = null

function backendUrl(): string {
  const config = useRuntimeConfig()
  return (config.public as any)?.backendUrl || 'http://localhost:8000'
}

async function authHeaders(): Promise<Record<string, string> | null> {
  const client = useSupabaseClient<any>()
  const { data: { session } } = await client.auth.getSession()
  if (!session?.access_token) return null
  return {
    Authorization: `Bearer ${session.access_token}`,
    'Content-Type': 'application/json',
  }
}

/**
 * Kondisi yang melarang popup tampil sekarang: blokir eksplisit
 * (analisis AI/form), form sedang fokus, atau modal/drawer lain terbuka.
 */
function shouldHold(): boolean {
  if (blocked.value) return true
  if (typeof document === 'undefined') return true
  const el = document.activeElement as HTMLElement | null
  if (el && ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) return true
  return !!document.querySelector('[role="dialog"], .fixed.inset-0')
}

function clearTimer() {
  if (openTimer) {
    clearTimeout(openTimer)
    openTimer = null
  }
}

function tryOpen(source: RatingTriggerSource) {
  clearTimer()
  openTimer = setTimeout(() => {
    openTimer = null
    if (popupOpen.value) return // sudah ada satu popup
    if (shouldHold()) return // jangan ganggu kondisi aktif
    const route = useRoute()
    if (route.path.startsWith('/onboarding')) {
      // Saat onboarding: tunda sampai dashboard (komponen terpasang)
      pendingOpen.value = true
      return
    }
    manualMode.value = false
    popupOpen.value = true
    // catat sumber trigger (untuk dikirim saat submit)
    popupSource.value = source
  }, POPUP_DELAY_MS)
}

const popupSource = ref<RatingTriggerSource>('task_completed')

export function useRatingFeedback() {
  /**
   * Ambil state feedback (sudah pernah rating? rating terakhir?).
   * Gagal diam-diam (offline) — popup tetap bisa dicoba kirim nanti.
   */
  async function ensureState(): Promise<void> {
    busy.value = true
    try {
      const headers = await authHeaders()
      if (!headers) return
      const res = await $fetch<any>(`${backendUrl()}/api/v1/feedback/state`, { headers })
      alreadySubmitted.value = !!res?.has_submitted
      lastRating.value = res?.last_rating ?? null
    } catch {
      /* state tidak kritis — abaikan */
    } finally {
      busy.value = false
    }
  }

  /**
   * Trigger UTAMA: dipanggil setelah aksi penting BERHASIL tersimpan.
   * - SEMUA event dicatat backend (dasar ambang aktivitas).
   *   Pengelompokan: hanya satu prompt untuk aktivitas berdekatan
   *   (debounce POPUP, bukan pencatatan event).
   * - Keputusan tampil (cooldown/tunda/ambang) dari backend.
   */
  async function notifySuccess(source: RatingTriggerSource): Promise<void> {
    if (import.meta.server) return
    if (blocked.value || popupOpen.value || pendingOpen.value) return
    const now = Date.now()
    // Debounce hanya untuk PENYEBABAN popup: aktivitas berdekatan
    // dikelompokkan jadi satu prompt (event tetap tercatat).
    const canPrompt = now - lastEventAt >= EVENT_DEBOUNCE_MS
    if (canPrompt) lastEventAt = now

    try {
      const headers = await authHeaders()
      if (!headers) return
      const res = await $fetch<any>(`${backendUrl()}/api/v1/feedback/events`, {
        method: 'POST',
        headers,
        body: { source },
      })
      if (res?.show_popup && canPrompt) tryOpen(source)
    } catch {
      /* gagal memicu bukan masalah pengguna — abaikan */
    }
  }

  /** DIPANGGIL komponen popup saat terpasang (menunggu tunda onboarding). */
  function onPopupMounted() {
    if (pendingOpen.value) {
      pendingOpen.value = false
      if (!shouldHold()) {
        manualMode.value = false
        popupOpen.value = true
      }
    }
  }

  /** Blokir popup selama analisis AI / form penting berjalan. */
  function setBlocked(value: boolean): void {
    blocked.value = value
    if (value) clearTimer()
  }

  /** Akses manual dari Pengaturan/Bantuan — tanpa syarat cooldown. */
  async function openManual(): Promise<void> {
    clearTimer()
    pendingOpen.value = false
    manualMode.value = true
    popupOpen.value = true
    submitError.value = ''
    await ensureState()
  }

  /** Tutup tanpa menunda (ikon X). */
  function closePopup(): void {
    clearTimer()
    popupOpen.value = false
    manualMode.value = false
    submitError.value = ''
  }

  /** "Nanti saja" -> tunda permintaan berikutnya (backend: 14 hari). */
  async function deferPopup(): Promise<void> {
    try {
      const headers = await authHeaders()
      if (headers) {
        await $fetch(`${backendUrl()}/api/v1/feedback/defer`, { method: 'POST', headers })
      }
    } catch {
      /* tunda lokal tetap berlaku via penutupan popup */
    }
    closePopup()
  }

  /** Kirim penilaian. Returns true bila berhasil. */
  async function submitFeedback(rating: number, comment: string): Promise<boolean> {
    if (submitting.value || rating < 1 || rating > 5) return false
    submitting.value = true
    submitError.value = ''
    try {
      const headers = await authHeaders()
      if (!headers) {
        submitError.value = 'Sesi login berakhir. Masuk ulang lalu coba lagi.'
        return false
      }
      // Kategori diturunkan dari rating (desain popup minimalis tanpa
      // pilihan kategori terpisah)
      const category = rating >= 4 ? 'pujian' : rating === 3 ? 'saran' : 'keluhan'
      await $fetch(`${backendUrl()}/api/v1/feedback`, {
        method: 'POST',
        headers,
        body: {
          rating,
          comment: comment?.trim() || null,
          category,
          source: manualMode.value ? 'manual' : popupSource.value,
        },
      })
      alreadySubmitted.value = true
      lastRating.value = rating
      popupOpen.value = false
      manualMode.value = false
      return true
    } catch (e: any) {
      if (e?.status === 409) {
        alreadySubmitted.value = true
        lastRating.value = lastRating.value ?? null
        popupOpen.value = false
        manualMode.value = false
        return true
      }
      submitError.value =
        e?.data?.detail || e?.message || 'Gagal mengirim penilaian. Coba lagi.'
      return false
    } finally {
      submitting.value = false
    }
  }

  return {
    popupOpen,
    manualMode,
    alreadySubmitted,
    lastRating,
    submitting,
    submitError,
    busy,
    notifySuccess,
    onPopupMounted,
    setBlocked,
    openManual,
    closePopup,
    deferPopup,
    submitFeedback,
    ensureState,
  }
}
