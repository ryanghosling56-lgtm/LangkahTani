/**
 * LangkahTani - User Profile Shared State
 * Shared state for profile data (avatar, name, etc.)
 * Used by Settings page and Dashboard Layout to stay in sync.
 */

export interface ProfileState {
  username: string
  fullName: string
  avatarUrl: string | null
  avatarDeleted: boolean
  email: string
}

export function useUserProfile() {
  const profileState = useState<ProfileState>('user-profile-state', () => ({
    username: '',
    fullName: '',
    avatarUrl: null,
    avatarDeleted: false,
    email: '',
  }))

  const client = useSupabaseClient<any>()
  const user = useSupabaseUser()

  // User id yang sudah pernah dimuat loadProfile (dicegah query dobel &
  // dipakai plugin user-profile.client.ts untuk auto-reload per user)
  const loadedFor = useState<string | null>('user-profile-loaded-for', () => null)

  // Cache localStorage hanya dipakai SEKALI untuk hidrasi cepat, dan tidak
  // boleh menimpa state yang sudah dimuat dari DB (kalau tidak, cache lama
  // bisa mengalahkan data terbaru setiap kali composable dipanggil lagi).
  const cacheSeeded = useState<boolean>('user-profile-cache-seeded', () => false)

  // Penghitung percobaan per user — mencegah loop retry tanpa henti saat
  // query terus gagal (mis. sesi belum siap / jaringan putus).
  const loadAttempts = useState<Record<string, number>>('user-profile-load-attempts', () => ({}))

  // Computed display values
  const displayName = computed(() => {
    return profileState.value.username
      || profileState.value.fullName
      || user.value?.user_metadata?.full_name
      || user.value?.user_metadata?.name
      || user.value?.email?.split('@')[0]
      || 'Petani'
  })

  const displayAvatar = computed(() => {
    // If user explicitly deleted avatar, show nothing (initials)
    if (profileState.value.avatarDeleted) return null
    const url = profileState.value.avatarUrl
    // Hanya URL http(s) yang layak dirender — blob:/data: dari sesi lampau
    // pasti mati setelah reload dan hanya menghasilkan gambar rusak
    if (url && /^https?:\/\//.test(url)) return url

    // Cadangan terakhir: foto dari metadata auth. Setiap unggahan avatar
    // selalu menyalin URL-nya ke user_metadata lewat auth.updateUser()
    // (settings/index.vue), jadi header tetap benar walau profil dari
    // database belum sempat termuat. Metadata ini milik user sendiri,
    // jadi tidak ada kebocoran antar-pengguna.
    const metaAvatar = user.value?.user_metadata?.avatar_url
    if (typeof metaAvatar === 'string' && /^https?:\/\//.test(metaAvatar)) return metaAvatar

    return null
  })

  /**
   * <img> gagal load (URL mati: file terhapus, cache lintas sesi basi,
   * dsb). Tanpa ini yang tampil ikon gambar rusak — sekarang fallback ke
   * inisial dan cache yang busuk dibersihkan.
   */
  function handleAvatarError() {
    profileState.value = { ...profileState.value, avatarUrl: null }
    if (process.client) {
      try { localStorage.setItem('lt_avatar_url', '') } catch { /* abaikan */ }
    }
  }

  /**
   * Bersihkan state + cache profil (dipanggil saat logout).
   * Cache avatar/nama di localStorage sengaja GLOBAL (bukan per-user) agar
   * UI instan — tapi tanpa reset saat logout, cache user SEBELUMNYA bisa
   * terbawa ke user berikutnya (avatar rusak/nama salah sampai loadProfile
   * selesai). Pola sama dengan bug state admin yang nyangkut.
   */
  function resetProfile() {
    profileState.value = { username: '', fullName: '', avatarUrl: null, avatarDeleted: false, email: '' }
    loadedFor.value = null
    loadAttempts.value = {}
    cacheSeeded.value = false
    if (process.client) {
      try {
        localStorage.removeItem('lt_avatar_url')
        localStorage.removeItem('lt_avatar_deleted')
        localStorage.removeItem('lt_full_name')
        localStorage.removeItem('lt_username')
      } catch { /* abaikan */ }
    }
  }

  const initials = computed(() => {
    const name = displayName.value
    return name.split(' ').map((n: string) => n[0]).join('').substring(0, 2).toUpperCase()
  })

  // Load cached values from localStorage on init (immediate, before DB query).
  // Hanya sekali, dan hanya bila profil belum dimuat — kalau tidak, cache
  // basi bisa menimpa state yang baru saja dimuat dari database.
  if (process.client && !cacheSeeded.value) {
    cacheSeeded.value = true
    const cachedDeleted = localStorage.getItem('lt_avatar_deleted') === 'true'
    const cachedAvatar = localStorage.getItem('lt_avatar_url')
    const cachedName = localStorage.getItem('lt_full_name')
    const cachedUsername = localStorage.getItem('lt_username')

    if (cachedDeleted) {
      profileState.value.avatarDeleted = true
      profileState.value.avatarUrl = null
    } else if (cachedAvatar) {
      profileState.value.avatarUrl = cachedAvatar
    }
    if (cachedName) {
      profileState.value.fullName = cachedName
    }
    if (cachedUsername) {
      profileState.value.username = cachedUsername
    }
  }

  // Load profile from user_profiles table
  //
  // PENTING (bug avatar hilang setelah logout → login):
  // query yang GAGAL tidak boleh (a) menimpa state jadi kosong,
  // (b) menulis cache kosong ke localStorage, atau (c) meninggalkan
  // loadedFor terisi. Kalau iya, satu request yang gagal sesaat setelah
  // login membuat avatar/nama hilang permanen sampai reload — padahal
  // baris di database masih ada. Halaman Pengaturan punya query sendiri,
  // jadi foto tetap terlihat di sana tapi header jatuh ke inisial.
  async function loadProfile(userId: string) {
    if (!userId || loadedFor.value === userId) return

    // Batasi percobaan ulang agar tidak berputar terus bila error permanen.
    const tries = loadAttempts.value[userId] ?? 0
    if (tries >= 3) return

    loadedFor.value = userId
    try {
      // 0. Pastikan sesi siap. Tepat setelah login, user.id bisa sudah ada
      //    sementara access token belum terpasang → query PostgREST ditolak.
      const { data: sessionData } = await client.auth.getSession()
      if (!sessionData.session?.access_token) {
        console.warn('[LangkahTani] loadProfile: sesi belum siap, coba lagi nanti')
        loadAttempts.value = { ...loadAttempts.value, [userId]: tries + 1 }
        loadedFor.value = null
        return
      }

      // 1. Try user_profiles table
      // PENTING: .limit(1) wajib ada. Tanpa itu, maybeSingle() mengembalikan
      // error PGRST116 bila tabel punya >1 baris untuk user yang sama —
      // avatar pun gagal terisi walau barisnya sehat. Halaman Pengaturan
      // sudah pakai .limit(1).maybeSingle() dan itu yang membuatnya bekerja.
      const { data, error } = await client
        .from('user_profiles')
        .select('username, full_name, avatar_url, email')
        .eq('user_id', userId)
        .limit(1)
        .maybeSingle()

      // Query gagal JANGAN ditelan diam-diam — tanpa log ini, avatar header
      // hilang (fallback inisial) tanpa jejak debugging sama sekali.
      if (error) {
        console.warn('[LangkahTani] loadProfile query error:', error.message)
        // Biarkan state & cache apa adanya; lepaskan penanda "sudah dimuat"
        // supaya plugin user-profile.client.ts mencoba lagi.
        loadAttempts.value = { ...loadAttempts.value, [userId]: tries + 1 }
        loadedFor.value = null
        return
      }

      loadAttempts.value = { ...loadAttempts.value, [userId]: 0 }

      let avatarUrl: string | null = null
      let username = ''
      let fullName = ''
      let email = ''
      let avatarDeleted = profileState.value.avatarDeleted // preserve current state

      if (data) {
        avatarUrl = data.avatar_url && data.avatar_url.trim() !== '' ? data.avatar_url : null
        username = data.username || ''
        fullName = data.full_name || ''
        email = data.email || ''
        console.log('[LangkahTani] loadProfile from user_profiles: avatar', avatarUrl ? 'found' : 'none')
      } else {
        console.log('[LangkahTani] loadProfile: no user_profiles row')
      }

      // 2. Determine avatarDeleted state
      if (avatarUrl) {
        // DB has avatar = not deleted
        avatarDeleted = false
      } else if (!avatarDeleted) {
        // DB kosong & tidak pernah dihapus → hanya akun yang PRIMARY
        // login-nya Google yang memakai foto Google. Akun email/password yang
        // sekadar pernah link Google (identities berisi 'google' juga) TIDAK —
        // foto metadata-nya cuma avatar huruf default Google (kotak warna),
        // yang bikin avatar terlihat "bukan hijau seperti biasanya".
        const primaryProvider = (user.value?.app_metadata as any)?.provider
        if (primaryProvider === 'google' && user.value?.user_metadata?.avatar_url) {
          avatarUrl = user.value.user_metadata.avatar_url
          console.log('[LangkahTani] loadProfile: using auth metadata avatar')
        }
      }
      // If avatarDeleted is true and DB is empty → show initials (do nothing)

      // 3. Fallback: check auth metadata name
      if (!fullName && user.value?.user_metadata) {
        fullName = user.value.user_metadata.full_name
          || user.value.user_metadata.name
          || user.value.user_metadata.fullName
          || ''
      }
      if (!email) {
        email = user.value?.email || ''
      }

      profileState.value = { username, fullName, avatarUrl, avatarDeleted, email }

      // Cache in localStorage for persistence — hanya setelah query BENAR-BENAR
      // sukses, supaya kegagalan network tidak meng-cache "tidak ada avatar".
      if (process.client) {
        localStorage.setItem('lt_avatar_url', avatarUrl || '')
        localStorage.setItem('lt_avatar_deleted', String(avatarDeleted))
        localStorage.setItem('lt_full_name', fullName)
        localStorage.setItem('lt_username', username)
      }
    } catch (e) {
      console.warn('[LangkahTani] loadProfile error:', e)
      // Jangan biarkan profil terkunci sebagai "sudah dimuat" —
      // plugin akan mencoba lagi pada uid yang sama.
      loadedFor.value = null
    }
  }

  // Update profile state (called from Settings after save)
  function updateProfile(data: Partial<ProfileState>) {
    profileState.value = { ...profileState.value, ...data }
    // Cache in localStorage for persistence across navigations
    if (process.client) {
      if (data.avatarUrl !== undefined) localStorage.setItem('lt_avatar_url', data.avatarUrl || '')
      if (data.avatarDeleted !== undefined) localStorage.setItem('lt_avatar_deleted', String(data.avatarDeleted))
      if (data.fullName !== undefined) localStorage.setItem('lt_full_name', data.fullName)
      if (data.username !== undefined) localStorage.setItem('lt_username', data.username)
    }
  }

  /** true bila profil user ini sudah pernah dimuat oleh loadProfile. */
  function hasLoadedFor(userId: string) {
    return loadedFor.value === userId
  }

  return {
    displayName,
    displayAvatar,
    initials,
    profileState: computed(() => profileState.value),
    loadProfile,
    hasLoadedFor,
    updateProfile,
    handleAvatarError,
    resetProfile,
  }
}
