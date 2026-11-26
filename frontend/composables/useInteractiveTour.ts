/**
 * LangkahTani - Tur Panduan Interaktif (Tahap 27)
 * ====================================================
 * Satu-satunya sumber state tur dashboard: overlay spotlight + tooltip 7
 * langkah yang menyorot elemen dashboard secara bergantian. Prinsip desain
 * (sesuai spesifikasi T27):
 *
 *  1. Tur tampil SEKALI setelah onboarding selesai dan sambutan Panduan
 *     Awal (T26) sudah ditangani. Status disimpan di Supabase (tabel
 *     interactive_tour_progress, migrasi 048) -> bertahan setelah refresh,
 *     logout/login, dan pergantian perangkat (RLS per-user).
 *  2. "Lewati" -> skipped_at terisi -> tur TIDAK muncul lagi pada
 *     navigasi berikutnya. "Selesai" -> completed_at terisi.
 *     Keduanya tetap bisa dijalankan ulang lewat menu Pengaturan
 *     (requestRestart -> force open saat kembali ke /dashboard).
 *  3. Progres langkah (last_step) dipersist tiap navigasi tur; bila tur
 *     terputus (mis. browser back), kunjungan /dashboard berikutnya
 *     melanjutkan dari langkah terakhir.
 *  4. Resilien: bila migrasi 048 BELUM dijalankan (tabel belum ada),
 *     semua state jatuh ke localStorage tanpa error console yang
 *     merusak UX (mode degradasi, pola sama dengan useInitialGuide).
 *
 * ATURAN ANTI-BERTUMPUAN dengan sambutan T26: auto-open dinilai saat
 * MASUK /dashboard; bila saat itu sambutan masih tampil, sesi kunjungan
 * ini DIBLOKIR (mencegah overlay tur menutupi aksi "Mulai Panduan /
 * Nanti Saja" yang diuji test T26). Kunjungan berikutnya baru dibuka.
 */
import type { InteractiveTourRow } from '~/types/interactive-tour'
import { TOUR_STEPS, TOUR_TOTAL } from '~/types/interactive-tour'

/** Bentuk state lokal (mirror DB sekaligus mode degradasi). */
interface TourLocalState {
  last_step: number
  started_at: string | null
  completed_at: string | null
  skipped_at: string | null
}

/** Kunci fallback lokal (hanya untuk mode degradasi: migrasi 048 pending). */
const LOCAL_KEY = 'lt_tour_state'

export function useInteractiveTour() {
  const client = useSupabaseClient<any>()
  const route = useRoute()
  const { isOnboarded, checked: onboardChecked } = useOnboardingStatus()
  const guide = useInitialGuide()

  // ===================== State (shared lintas komponen) =====================
  /** Baris status tur dari Supabase; null = belum pernah ada interaksi. */
  const row = useState<InteractiveTourRow | null>('it-row', () => null)
  /** Mirror state (DB bila ada, else localStorage) — sumber baca semua aksesor. */
  const state = useState<TourLocalState>('it-state', () => ({
    last_step: 0,
    started_at: null,
    completed_at: null,
    skipped_at: null,
  }))
  const ready = useState<boolean>('it-ready', () => false)
  /** false = tabel interactive_tour_progress belum ada (migrasi 048 pending). */
  const tableAvailable = useState<boolean>('it-table-available', () => true)
  /** Overlay tur sedang tampil. */
  const active = useState<boolean>('it-active', () => false)
  /** Index langkah aktif (0-based). */
  const index = useState<number>('it-index', () => 0)
  /** Kartu penutup ("Semua siap!...") sedang tampil. */
  const finishedView = useState<boolean>('it-finished', () => false)
  /** Permintaan jalankan-ulang dari Pengaturan (bypass status completed/skipped). */
  const forceRequested = useState<boolean>('it-force', () => false)
  /** Status evaluasi kunjungan /dashboard sesi ini. */
  const visitState = useState<'idle' | 'enter' | 'blocked'>('it-visit', () => 'idle')
  /** Hasil count user_crops saat tur dibuka (null = belum tahu). */
  const hasCrops = useState<boolean | null>('it-has-crops', () => null)

  // ===================== Util =====================
  async function getUid(): Promise<string | null> {
    try {
      const { data: { session } } = await client.auth.getSession()
      return session?.user?.id ?? null
    } catch {
      return null
    }
  }

  function nowIso(): string {
    return new Date().toISOString()
  }

  /** Catat error query tur: PGRST205 = tabel belum dibuat (migrasi 048). */
  function noteTableError(err: any): void {
    if (!err) return
    const msg = String(err.message || '')
    if (/PGRST205|Could not find the table|does not exist/i.test(msg)) {
      if (tableAvailable.value) {
        tableAvailable.value = false
        console.warn('[LangkahTani] Tabel interactive_tour_progress belum ada — jalankan migrasi 048. Status tur dipertahankan sementara secara lokal.')
      }
    } else {
      console.warn('[LangkahTani] useInteractiveTour error:', msg)
    }
  }

  function readLocal(): void {
    if (!process.client) return
    try {
      const raw = localStorage.getItem(LOCAL_KEY)
      if (!raw) return
      const parsed = JSON.parse(raw) || {}
      // Merge konservatif: status tertinggi menang agar tur tidak muncul
      // berulang ketika migrasi 048 baru saja dijalankan (DB row kosong,
      // lokal sudah pernah skip/selesai).
      state.value = {
        last_step: Math.max(state.value.last_step || 0, parsed.last_step || 0),
        started_at: state.value.started_at || parsed.started_at || null,
        completed_at: state.value.completed_at || parsed.completed_at || null,
        skipped_at: state.value.skipped_at || parsed.skipped_at || null,
      }
    } catch { /* abaikan */ }
  }

  function writeLocal(): void {
    if (!process.client) return
    try {
      localStorage.setItem(LOCAL_KEY, JSON.stringify(state.value))
    } catch { /* abaikan */ }
  }

  // ===================== Aksesor =====================
  const lastStep = computed(() => state.value.last_step || 0)
  const completedAt = computed(() => state.value.completed_at)
  const skippedAt = computed(() => state.value.skipped_at)
  /** Tur sudah pernah diselesaikan ATAU dilewati (auto-open mati). */
  const tourDone = computed(
    () => !!(state.value.completed_at || state.value.skipped_at),
  )
  const step = computed(() => TOUR_STEPS[Math.min(index.value, TOUR_TOTAL - 1)])
  const isLast = computed(() => index.value >= TOUR_TOTAL - 1)

  // ===================== Persistensi =====================
  async function persist(patch: Partial<TourLocalState>): Promise<void> {
    // Mirror lokal dulu (UI tidak menunggu jaringan), lalu DB bila tersedia.
    state.value = { ...state.value, ...patch }
    writeLocal()
    if (!tableAvailable.value) return
    const uid = await getUid()
    if (!uid) return
    try {
      const { error } = await client
        .from('interactive_tour_progress')
        .upsert({ user_id: uid, ...patch }, { onConflict: 'user_id' })
      if (error) noteTableError(error)
      else row.value = { ...(row.value || {}), user_id: uid, ...patch } as InteractiveTourRow
    } catch (e: any) {
      console.warn('[LangkahTani] tour persist:', e?.message)
    }
  }

  // ===================== Muat status =====================
  let loadInFlight: Promise<void> | null = null

  async function loadTour(): Promise<void> {
    if (loadInFlight) return loadInFlight
    const run = (async () => {
      try {
        readLocal()
        const uid = await getUid()
        if (!uid) {
          ready.value = true
          return
        }
        const { data, error } = await client
          .from('interactive_tour_progress')
          .select('*')
          .eq('user_id', uid)
          .limit(1)
          .maybeSingle()
        if (error) {
          noteTableError(error)
        } else {
          const d = data ?? null
          row.value = d
          if (d) {
            state.value = {
              last_step: Math.max(state.value.last_step || 0, d.last_step || 0),
              started_at: d.started_at ?? state.value.started_at,
              completed_at: d.completed_at ?? state.value.completed_at,
              skipped_at: d.skipped_at ?? state.value.skipped_at,
            }
            writeLocal()
          }
        }
      } catch (e: any) {
        console.warn('[LangkahTani] loadTour error:', e?.message)
      } finally {
        ready.value = true
        loadInFlight = null
      }
    })()
    loadInFlight = run
    return run
  }

  /** (Re)hitung apakah pengguna punya tanaman -> menentukan CTA penutup. */
  async function loadHasCrops(): Promise<void> {
    try {
      const uid = await getUid()
      if (!uid) return
      const { count, error } = await client
        .from('user_crops')
        .select('id', { count: 'exact', head: true })
        .eq('user_id', uid)
      if (!error) hasCrops.value = (count || 0) > 0
    } catch { /* biarkan null -> default */ }
  }

  // ===================== Kontrol tur =====================
  function openTour(fromStart: boolean): void {
    const start = fromStart ? 0 : Math.min(state.value.last_step || 0, TOUR_TOTAL - 1)
    index.value = start
    finishedView.value = false
    active.value = true
    void persist({
      started_at: state.value.started_at || nowIso(),
      last_step: start,
    })
    void loadHasCrops()
  }

  function next(): void {
    if (index.value < TOUR_TOTAL - 1) {
      index.value += 1
      void persist({
        last_step: index.value,
        started_at: state.value.started_at || nowIso(),
      })
    }
  }

  function prev(): void {
    if (index.value > 0) {
      index.value -= 1
      void persist({ last_step: index.value })
    }
  }

  /** "Lewati": tutup tur + tandai skipped -> tidak muncul lagi otomatis. */
  async function skip(): Promise<void> {
    const now = nowIso()
    active.value = false
    finishedView.value = false
    visitState.value = 'blocked'
    await persist({
      skipped_at: state.value.skipped_at || now,
      started_at: state.value.started_at || now,
      last_step: index.value,
    })
  }

  /** "Selesai" di langkah terakhir: tandai completed + tampil kartu penutup. */
  async function finish(): Promise<void> {
    const now = nowIso()
    active.value = true
    finishedView.value = true
    index.value = TOUR_TOTAL - 1
    await persist({
      completed_at: now,
      started_at: state.value.started_at || now,
      last_step: TOUR_TOTAL - 1,
    })
  }

  /** Tutup kartu penutup tanpa navigasi CTA. */
  function closeFinish(): void {
    active.value = false
    finishedView.value = false
    visitState.value = 'blocked'
  }

  /** Dari Pengaturan: minta tur dibuka lagi saat tiba di /dashboard. */
  function requestRestart(): void {
    forceRequested.value = true
  }

  // ===================== Auto-open =====================
  /**
   * Dinilai dari komponen tour (satu pemilik watcher) setiap deps berubah
   * DAN saat masuk /dashboard. Bila sesi kunjungan ini diblokir (sambutan
   * T26 belum ditangani / belum onboarding), evaluate jadi no-op sampai
   * kunjungan berikutnya — sengaja, agar tur tidak menumpuk di atas
   * sambutan.
   */
  function evaluateAutoOpen(): void {
    if (!process.client) return
    if (route.path !== '/dashboard') return
    if (active.value) return
    if (!onboardChecked.value) return // tunggu status onboarding pasti

    // Jalankan-ulang dari Pengaturan: niat eksplisit user, bypass
    // status selesai/lewati (tetap butuh onboarding).
    if (forceRequested.value) {
      if (!isOnboarded.value) {
        visitState.value = 'blocked'
        return // biarkan force terbawa; dinilai lagi di kunjungan berikut
      }
      forceRequested.value = false
      openTour(true)
      return
    }

    if (!isOnboarded.value) {
      visitState.value = 'blocked'
      return
    }
    if (!guide.ready.value) return // tunggu status panduan T26 siap
    if (guide.shouldShowWelcome.value) {
      visitState.value = 'blocked' // sambutan tampil -> sesi INI tanpa tur
      return
    }
    if (visitState.value === 'blocked') return
    if (!ready.value) return // tunggu status tur siap
    if (tourDone.value) {
      visitState.value = 'blocked'
      return
    }
    openTour(false)
  }

  /** Dipanggil tour component saat route berubah. */
  function onRouteChange(path: string, prev?: string): void {
    if (!process.client) return
    if (prev === '/dashboard' && path !== '/dashboard') {
      // Keluar dari dashboard (mis. browser back) -> jeda tur; progres
      // sudah dipersist, kunjungan berikutnya melanjutkan.
      if (active.value) {
        active.value = false
        finishedView.value = false
      }
      visitState.value = 'idle'
    } else if (path === '/dashboard' && prev !== '/dashboard') {
      visitState.value = 'enter'
      evaluateAutoOpen()
    }
  }

  return {
    // State
    active: computed(() => active.value),
    index: computed(() => index.value),
    finishedView: computed(() => finishedView.value),
    ready: computed(() => ready.value),
    tableAvailable: computed(() => tableAvailable.value),
    hasCrops: computed(() => hasCrops.value),
    lastStep,
    completedAt,
    skippedAt,
    tourDone,
    step,
    isLast,
    // Deps (untuk watcher komponen tour)
    isOnboarded,
    onboardChecked,
    guideReady: computed(() => guide.ready.value),
    welcomePending: computed(() => guide.shouldShowWelcome.value),
    // Aksi
    loadTour,
    evaluate: evaluateAutoOpen,
    onRouteChange,
    next,
    prev,
    skip,
    finish,
    closeFinish,
    requestRestart,
    // Util (untuk unit-style check manual)
    loadHasCrops,
  }
}
