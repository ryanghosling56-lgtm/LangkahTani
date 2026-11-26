/**
 * LangkahTani - Panduan Awal Interaktif (Tahap 26)
 * ====================================================
 * Satu-satunya sumber status panduan untuk UI sambutan & checklist
 * dashboard. Prinsip desain (sesuai spesifikasi T26):
 *
 *  1. Sambutan pertama kali muncul SETELAH onboarding selesai, dengan
 *     pilihan "Mulai Panduan" / "Nanti Saja". Pilihan disimpan di Supabase
 *     (tabel guide_onboarding_steps, migrasi 047) sehingga bertahan setelah
 *     refresh, logout/login, dan pergantian perangkat (RLS per-user).
 *  2. Progres 4 langkah DIHITUNG dari data aktual pengguna — bukan centang
 *     manual:
 *       '1' Periksa Profil       -> profil lengkap (nama + lokasi/telepon)
 *                                   ATAU pernah membuka /dashboard/settings
 *       '2' Tambah Tanaman       -> ada baris di user_crops
 *       '3' Kenali Tugas         -> ada daily_tasks ber- ATAU pernah
 *                                   membuka /dashboard/tugas
 *       '4' Jelajahi Pengetahuan -> ada article_reads ATAU pernah membuka
 *                                   /dashboard/knowledge
 *     Event kunjungan halaman disimpan di kolom JSONB step_status (bukan
 *     checkbox yang bisa diklik user).
 *  3. Saat keempat langkah terpenuhi, completed_at di-set otomatis dan
 *     sambutan tidak akan muncul lagi (juga tidak muncul ulang bila semua
 *     langkah sudah terpenuhi oleh data aktual).
 *  4. Resilien: bila migrasi 047 belum dijalankan (tabel belum ada), UI
 *     tetap tampil dengan progres berbasis data + fallback localStorage
 *     untuk menekan sambutan berulang di perangkat yang sama.
 */
import type { GuideOnboardingStepsRow, GuideStepUI, StepStatus } from '~/types/initial-guide'
import { ALL_STEPS } from '~/types/initial-guide'

export type GuideStepKey = '1' | '2' | '3' | '4'

const ALL_STEP_KEYS: GuideStepKey[] = ['1', '2', '3', '4']

/** Halaman yang menandai langkah panduan saat DIBUKA (auto, bukan klik centang). */
const ROUTE_STEP: Record<string, GuideStepKey> = {
  '/dashboard/settings': '1',
  '/dashboard/tugas': '3',
  '/dashboard/knowledge': '4',
}

/** Kunci fallback lokal (hanya untuk mode degradasi: migrasi belum jalan). */
const LOCAL_SEEN_KEY = 'lt_guide_seen'

export function useInitialGuide() {
  const client = useSupabaseClient<any>()
  const { isOnboarded, checked: onboardChecked } = useOnboardingStatus()

  // ===================== State (shared lintas komponen) =====================
  /** Baris status panduan dari Supabase; null = belum pernah ada interaksi. */
  const row = useState<GuideOnboardingStepsRow | null>('ig-row', () => null)
  /** Hasil progres dari DATA AKTUAL (bukan event kunjungan). */
  const dataDone = useState<Record<GuideStepKey, boolean>>('ig-data-done', () => ({
    '1': false, '2': false, '3': false, '4': false,
  }))
  const ready = useState<boolean>('ig-ready', () => false)
  const loading = useState<boolean>('ig-loading', () => false)
  /** false = tabel guide_onboarding_steps belum ada (migrasi 047 pending). */
  const tableAvailable = useState<boolean>('ig-table-available', () => true)
  /** Card checklist terbuka (dicek/expand). */
  const expanded = useState<boolean>('ig-expanded', () => false)
  /** Fallback localStorage saat tabel tidak tersedia. */
  const fallbackSeen = useState<boolean>('ig-fallback-seen', () => false)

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

  /** Catat error query guide: PGRST205 = tabel belum dibuat (migrasi 047). */
  function noteTableError(err: any): void {
    if (!err) return
    const msg = String(err.message || '')
    if (/PGRST205|Could not find the table|does not exist/i.test(msg)) {
      if (tableAvailable.value) {
        tableAvailable.value = false
        console.warn('[LangkahTani] Tabel guide_onboarding_steps belum ada — jalankan migrasi 047. Status panduan dipertahankan sementara secara lokal.')
      }
    } else {
      console.warn('[LangkahTani] useInitialGuide error:', msg)
    }
  }

  function markLocalFallbackSeen(): void {
    fallbackSeen.value = true
    if (process.client) {
      try { localStorage.setItem(LOCAL_SEEN_KEY, '1') } catch { /* abaikan */ }
    }
  }

  function readLocalFallbackSeen(): void {
    if (process.client && !fallbackSeen.value) {
      try {
        if (localStorage.getItem(LOCAL_SEEN_KEY) === '1') fallbackSeen.value = true
      } catch { /* abaikan */ }
    }
  }

  // ===================== Progres dari data aktual =====================
  /**
   * Hitung status tiap langkah dari data nyata pengguna (parallel, gagal
   * satu query tidak mematikan yang lain).
   */
  async function computeFromData(uid: string): Promise<Record<GuideStepKey, boolean>> {
    const [prof, crops, tasks, reads] = await Promise.allSettled([
      client
        .from('user_profiles')
        .select('full_name, username, phone, location, latitude, longitude, garden_location_name, garden_latitude, garden_longitude')
        .eq('user_id', uid)
        .limit(1)
        .maybeSingle(),
      client.from('user_crops').select('id', { count: 'exact', head: true }).eq('user_id', uid),
      client.from('daily_tasks').select('id', { count: 'exact', head: true })
        .eq('user_id', uid).eq('is_completed', true),
      client.from('article_reads').select('article_id', { count: 'exact', head: true }).eq('user_id', uid),
    ])

    const p: any = prof.status === 'fulfilled' && !prof.value?.error
      ? (prof.value?.data || {})
      : {}
    const hasName = !!(p.full_name || p.username)
    const hasProfileInfo = !!(
      p.location || p.garden_location_name ||
      p.latitude != null || p.garden_latitude != null || p.phone
    )

    const countOf = (r: PromiseSettledResult<any>): number =>
      r.status === 'fulfilled' && !r.value?.error ? (r.value?.count ?? 0) : 0

    return {
      '1': hasName && hasProfileInfo,   // nama + (lokasi/telepon) terisi
      '2': countOf(crops) > 0,          // minimal satu tanaman
      '3': countOf(tasks) > 0,          // minimal satu tugas perawatan selesai
      '4': countOf(reads) > 0,          // minimal satu artikel dibaca
    }
  }

  /** Status akhir sebuah langkah = data aktual ATAU event kunjungan tercatat. */
  function stepDone(step: GuideStepKey): boolean {
    return !!dataDone.value[step] || !!row.value?.step_status?.[step]
  }

  function allStepsDone(): boolean {
    return ALL_STEP_KEYS.every(s => stepDone(s))
  }

  // ===================== Sambutan & status card =====================
  /** Sambutan sudah pernah dilihat/diputuskan (via DB maupun fallback lokal). */
  const hasSeenWelcome = computed(() =>
    !!row.value &&
    (!!row.value.started_at || !!row.value.dismissed_at || !!row.value.completed_at),
  )

  /**
   * Tampilkan sambutan hanya bila: status onboarding pasti selesai,
   * panduan siap dievaluasi, dan belum pernah ada keputusan (Mulai/Nanti
   * Saya) maupun penyelesaian.
   */
  const shouldShowWelcome = computed(() => {
    if (!ready.value) return false
    if (!onboardChecked.value || !isOnboarded.value) return false
    return !hasSeenWelcome.value && !fallbackSeen.value
  })

  /** Panduan sedang berjalan (sudah Mulai, belum selesai). */
  const guideActive = computed(() =>
    !!row.value?.started_at && !row.value?.completed_at,
  )
  const completed = computed(() => !!row.value?.completed_at)

  const steps = computed<GuideStepUI[]>(() =>
    ALL_STEP_KEYS.map(s => ({
      step: s,
      label: ALL_STEPS[s].title,
      actionLabel: ALL_STEPS[s].actionLabel,
      route: ALL_STEPS[s].route,
      description: ALL_STEPS[s].description,
      done: stepDone(s),
    })),
  )

  const doneCount = computed(() => steps.value.filter(s => s.done).length)
  const allDone = computed(() => ALL_STEP_KEYS.every(s => stepDone(s)))

  // ===================== Persistensi =====================
  /** Upsert parsial: kolom yang tidak dikirim tetap memakai nilai lama. */
  async function persistRow(uid: string, patch: Record<string, any>): Promise<boolean> {
    const { error } = await client
      .from('guide_onboarding_steps')
      .upsert({ user_id: uid, ...patch }, { onConflict: 'user_id' })
    if (error) {
      noteTableError(error)
      return false
    }
    const base: GuideOnboardingStepsRow = row.value || {
      user_id: uid,
      started_at: null,
      dismissed_at: null,
      completed_at: null,
      winback_state: 'pending',
      step_status: {},
      last_seen_at: null,
      first_dashboard_visit: null,
      created_at: nowIso(),
      updated_at: nowIso(),
    }
    row.value = { ...base, ...patch, updated_at: nowIso() } as GuideOnboardingStepsRow
    return true
  }

  /** Tandai panduan selesai (dipanggil otomatis saat keempat langkah terpenuhi). */
  async function maybeComplete(): Promise<void> {
    if (!row.value || row.value.completed_at || !allStepsDone()) return
    const now = nowIso()
    const patch: Partial<GuideOnboardingStepsRow> = {
      completed_at: now,
      winback_state: 'completed',
      last_seen_at: now,
    }
    if (tableAvailable.value) {
      const { error } = await client
        .from('guide_onboarding_steps')
        .update(patch)
        .eq('user_id', row.value.user_id)
      if (error) {
        noteTableError(error)
        return
      }
    }
    row.value = { ...row.value, ...patch }
    console.log('[LangkahTani] Panduan awal selesai (keempat langkah terpenuhi)')
  }

  /** Buka kembali: ada langkah yang gugur (mis. tanaman dihapus) -> batalkan status selesai agar data jujur. */
  async function revertCompletionIfNeeded(): Promise<void> {
    if (!row.value?.completed_at || allStepsDone()) return
    const patch = {
      completed_at: null,
      winback_state: (row.value.dismissed_at && !row.value.started_at)
        ? 'dismissed' as const
        : 'pending' as const,
    }
    if (tableAvailable.value) {
      const { error } = await client
        .from('guide_onboarding_steps')
        .update(patch)
        .eq('user_id', row.value.user_id)
      if (error) {
        noteTableError(error)
        return
      }
    }
    row.value = { ...row.value, ...patch }
  }

  // ===================== Muat status =====================
  let loadInFlight: Promise<void> | null = null

  async function loadGuide(): Promise<void> {
    if (loadInFlight) return loadInFlight
    const run = (async () => {
      loading.value = true
      try {
        readLocalFallbackSeen()
        const uid = await getUid()
        if (!uid) {
          ready.value = true
          return
        }
        const rowAtStart = row.value

        const [rowRes, data] = await Promise.all([
          client
            .from('guide_onboarding_steps')
            .select('*')
            .eq('user_id', uid)
            .limit(1)
            .maybeSingle(),
          computeFromData(uid),
        ])

        noteTableError(rowRes.error)
        const fetched = rowRes.error ? null : (rowRes.data ?? null)
        if (rowRes.error && row.value) {
          // Tabel tidak tersedia / query gagal tapi ada state lokal sesi ini:
          // pertahankan (jangan di-reset) agar pilihan user tidak hilang.
        } else if (row.value !== rowAtStart && row.value) {
          // Ada penulis lain (event kunjungan) selama load berjalan ->
          // pertahankan state lokal yang lebih baru, difusion dari fetch.
          row.value = { ...(fetched || {}), ...row.value } as GuideOnboardingStepsRow
        } else {
          row.value = fetched
        }
        dataDone.value = data

        // Catat kunjungan dashboard pertama (sekali saja, bila baris sudah ada)
        if (row.value && !row.value.first_dashboard_visit) {
          const now = nowIso()
          const { error } = await client
            .from('guide_onboarding_steps')
            .update({ first_dashboard_visit: now, last_seen_at: now })
            .eq('user_id', uid)
          if (!error) {
            row.value = { ...row.value, first_dashboard_visit: now, last_seen_at: now }
          } else {
            noteTableError(error)
          }
        }

        // Auto-selesai / auto-batalkan agar status selalu jujur terhadap data
        if (row.value?.completed_at) await revertCompletionIfNeeded()
        else await maybeComplete()

        // State tampilan awal checklist
        expanded.value = guideActive.value
      } catch (e: any) {
        console.warn('[LangkahTani] loadGuide error:', e?.message)
      } finally {
        loading.value = false
        ready.value = true
        loadInFlight = null
      }
    })()
    loadInFlight = run
    return run
  }

  // ===================== Aksi sambutan =====================
  async function startGuide(): Promise<void> {
    const uid = await getUid()
    if (!uid) return
    const now = nowIso()
    const patch: Record<string, any> = {
      started_at: row.value?.started_at || now,
      winback_state: row.value?.completed_at
        ? 'completed'
        : (row.value?.dismissed_at ? 'resumed' : 'pending'),
      last_seen_at: now,
      first_dashboard_visit: row.value?.first_dashboard_visit || now,
      step_status: row.value?.step_status || {},
    }
    const ok = await persistRow(uid, patch)
    // Mode degradasi (tabel belum ada / write gagal): state lokal tetap
    // disiapkan agar UI berfungsi untuk sesi ini.
    if (!ok) {
      row.value = row.value
        ? { ...row.value, ...patch } as GuideOnboardingStepsRow
        : {
            user_id: uid,
            started_at: patch.started_at as string,
            dismissed_at: null,
            completed_at: null,
            winback_state: patch.winback_state,
            step_status: {},
            last_seen_at: now,
            first_dashboard_visit: now,
            created_at: now,
            updated_at: now,
          }
    }
    markLocalFallbackSeen()
    expanded.value = true
    await maybeComplete()
  }

  async function dismissWelcome(): Promise<void> {
    const uid = await getUid()
    if (!uid) return
    const now = nowIso()
    const patch: Record<string, any> = {
      dismissed_at: row.value?.dismissed_at || now,
      winback_state: row.value?.completed_at ? 'completed' : 'dismissed',
      last_seen_at: now,
      first_dashboard_visit: row.value?.first_dashboard_visit || now,
      step_status: row.value?.step_status || {},
    }
    await persistRow(uid, patch)
    // Baik tersimpan di DB maupun tidak, sambutan tidak diulang di sesi/perangkat ini.
    markLocalFallbackSeen()
    expanded.value = false
  }

  /** Buka kembali checklist (mis. setelah selesai, atau setelah "Nanti Saja"). */
  function reopenGuide(): void {
    expanded.value = true
  }

  function collapseGuide(): void {
    expanded.value = false
  }

  function toggleExpanded(): void {
    expanded.value = !expanded.value
  }

  // ===================== Event kunjungan halaman (auto-mark) =====================
  // Antrian serial: mencegah race "lost update" bila dua halaman berturut-turut
  // menandai langkah sebelum baris sempat dimuat/ditulis.
  let visitQueue: Promise<void> = Promise.resolve()

  function markVisited(step: GuideStepKey): Promise<void> {
    visitQueue = visitQueue.then(() => doMarkVisited(step)).catch(() => undefined)
    return visitQueue
  }

  async function doMarkVisited(step: GuideStepKey): Promise<void> {
    try {
      const uid = await getUid()
      if (!uid) return
      if (row.value?.step_status?.[step]) {
        await maybeComplete()
        return
      }

      // Baris belum dimuat (mis. user landing langsung di halaman target)
      if (!ready.value) {
        const { data, error } = await client
          .from('guide_onboarding_steps')
          .select('*')
          .eq('user_id', uid)
          .limit(1)
          .maybeSingle()
        if (error) {
          noteTableError(error)
          return
        }
        row.value = data ?? null
        if (row.value?.step_status?.[step]) return
      }

      const now = nowIso()
      const nextStatus = { ...(row.value?.step_status || {}), [step]: true }
      const patch = {
        step_status: nextStatus,
        last_seen_at: now,
        first_dashboard_visit: row.value?.first_dashboard_visit || now,
      }

      if (row.value) {
        const { error } = await client
          .from('guide_onboarding_steps')
          .update(patch)
          .eq('user_id', uid)
        if (error) {
          noteTableError(error)
          return
        }
        row.value = { ...row.value, ...patch }
      } else {
        const { error } = await client
          .from('guide_onboarding_steps')
          .upsert({ user_id: uid, ...patch }, { onConflict: 'user_id' })
        if (error) {
          noteTableError(error)
          return
        }
        row.value = {
          user_id: uid,
          started_at: null,
          dismissed_at: null,
          completed_at: null,
          winback_state: 'pending',
          step_status: nextStatus,
          last_seen_at: now,
          first_dashboard_visit: now,
          created_at: now,
          updated_at: now,
        }
      }
      await maybeComplete()
    } catch (e: any) {
      console.warn('[LangkahTani] guide markVisited:', e?.message)
    }
  }

  /** Dipanggil layout saat route berubah: tandai langkah terkait (idempoten). */
  function markRouteVisited(path: string): Promise<void> {
    const hit = Object.keys(ROUTE_STEP).find(
      p => path === p || path.startsWith(`${p}/`),
    )
    return hit ? markVisited(ROUTE_STEP[hit]) : Promise.resolve()
  }

  return {
    // State
    row: computed(() => row.value),
    ready: computed(() => ready.value),
    loading: computed(() => loading.value),
    tableAvailable: computed(() => tableAvailable.value),
    expanded: computed(() => expanded.value),
    steps,
    doneCount,
    allDone,
    guideActive,
    completed,
    shouldShowWelcome,
    // Aksi
    loadGuide,
    startGuide,
    dismissWelcome,
    reopenGuide,
    collapseGuide,
    toggleExpanded,
    markVisited,
    markRouteVisited,
    // Util (untuk unit-style check manual)
    stepDone,
    computeFromData,
  }
}
