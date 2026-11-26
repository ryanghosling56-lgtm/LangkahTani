/**
 * LangkahTani - Auto-load Profil User
 *
 * Memuat profil (avatar/nama) ke shared state `useUserProfile()` begitu ada
 * sesi yang bisa dibaca — saat login (email/Google), reload halaman, maupun
 * navigasi. Tanpa ini, avatar header hanya muncul setelah user menekan
 * "Simpan" di Pengaturan (yang memanggil updateProfile dan mengisi state
 * secara langsung).
 *
 * SUMBER SESI: `client.auth.getSession()` + `onAuthStateChange`, bukan
 * `watch(user.value)`. Alasannya: `useSupabaseUser()` di dalam plugin
 * diuji selalu bernilai null dan tidak pernah berubah -> watcher-nya tidak
 * pernah berdenyut, jadi profil tidak pernah dimuat. `auth` adalah sumber
 * kebenaran yang sama dengan yang dipakai login/logout, jadi tidak bergantung
 * pada kapan state `supabase-user` terisi.
 *
 * Pemeriksaan `hasLoadedFor(uid)` mencegah permintaan berulang: saat
 * `resetProfile()` (logout / unmount layout admin) mengosongkan guard
 * `loadedFor`, profil dimuat ulang meski user id-nya sama.
 */
export default defineNuxtPlugin((nuxtApp) => {
  const client = useSupabaseClient()
  const { loadProfile, hasLoadedFor } = useUserProfile()

  const loadForCurrentSession = async (): Promise<void> => {
    try {
      const { data, error } = await client.auth.getSession()
      if (error) throw error
      const uid = data.session?.user?.id
      if (!uid || hasLoadedFor(uid)) return
      await loadProfile(uid)
    } catch (e: unknown) {
      console.warn('[LangkahTani] auto loadProfile gagal:', e)
    }
  }

  // Saat plugin berjalan sesi belum tentu ada (SSR cookie baru dibaca di
  // sisi klien), jadi cek ulang setelah app selesai mount.
  nuxtApp.hook('app:mounted', () => {
    void loadForCurrentSession()
  })

  // Login, logout, dan pergantian akun: muat profil begitu uid baru muncul.
  client.auth.onAuthStateChange((_event, session) => {
    if (!session) return
    if (hasLoadedFor(session.user.id)) return
    void loadForCurrentSession()
  })
})
