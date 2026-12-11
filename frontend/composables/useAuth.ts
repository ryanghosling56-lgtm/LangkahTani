/**
 * LangkahTani - Authentication Composable
 * Email/Password registration + login, Google OAuth, OTP for 2FA / email verification.
 */
import type { User, Session } from '@supabase/supabase-js'

export type AuthView = 'login' | 'register' | 'verify-email' | 'verify-2fa'

export function useAuth() {
  const client = useSupabaseClient<any>()
  const user = useSupabaseUser()

  const loading = useState<boolean>('auth-loading', () => false)
  const error = useState<string | null>('auth-error', () => null)
  const view = useState<AuthView>('auth-view', () => 'login')
  const email = useState<string>('auth-email', () => '')
  const fullName = useState<string>('auth-fullname', () => '')
  const resendCooldown = useState<number>('auth-resend-cooldown', () => 0)
  const resendInterval = useState<ReturnType<typeof setInterval> | null>('auth-resend-interval', () => null)
  const session = useState<Session | null>('auth-session', () => null)

  const isAuthenticated = computed(() => !!user.value)

  function clearError() { error.value = null }
  function setError(msg: string) { error.value = msg }

  function getAuth() {
    return client?.auth
  }

  async function fetchSession() {
    const auth = getAuth()
    if (!auth) {
      console.warn('[LangkahTani] Supabase auth not available. Check .env')
      return
    }
    const { data } = await auth.getSession()
    session.value = data.session
  }

  // =====================
  // REGISTER with Email + Password
  // Sends verification OTP to email
  // =====================
  async function register(data: { email: string; password: string; fullName: string }) {
    clearError()
    const auth = getAuth()
    if (!auth) { setError('Supabase tidak terkonfigurasi. Periksa file .env'); return false }

    loading.value = true
    email.value = data.email
    fullName.value = data.fullName

    try {
      // Step 1: Sign up with email + password
      const { data: signUpData, error: signUpError } = await auth.signUp({
        email: data.email,
        password: data.password,
        options: {
          data: { full_name: data.fullName },
        },
      })

      console.log('[LangkahTani] signUp result:', {
        user: signUpData.user ? { id: signUpData.user.id, email: signUpData.user.email, confirmed: !!signUpData.user.confirmed_at, user_metadata: signUpData.user.user_metadata } : null,
        session: !!signUpData.session,
        error: signUpError,
      })

      if (signUpError) {
        console.error('[LangkahTani] signUp error:', signUpError.message)
        // Email already registered
        if (signUpError.message.includes('already registered') || signUpError.message.includes('already been registered') || signUpError.message.includes('User already registered')) {
          setError('Email ini sudah terdaftar. Silakan login dengan email/password atau Google.')
        } else {
          setError(signUpError.message)
        }
        return false
      }

      // Step 2: Check if user already exists and is confirmed
      if (signUpData.user && signUpData.user.confirmed_at) {
        setError('Email ini sudah terdaftar dan terverifikasi. Silakan login.')
        return false
      }

      // Step 2c: Distinguish a brand-new unconfirmed user from an email that's ALREADY taken.
      // When "Confirm email" is enabled, Supabase returns a fake user + null session for an
      // existing email and sends NO email — so the OTP page would be a dead end. Ask the
      // backend (authoritative, uses service_role) whether this email already exists.
      let alreadyExists = false
      try {
        const config = useRuntimeConfig()
        const backendUrl = config.public?.backendUrl || 'http://localhost:8000'
        const res = await $fetch<any>(`${backendUrl}/api/v1/auth/exists`, {
          method: 'POST',
          body: { email: data.email },
        })
        if (res?.exists) {
          alreadyExists = true
          if (res.provider === 'google') {
            setError('Email ini sudah terdaftar dan terhubung ke akun Google. Silakan login dengan Google.')
          } else {
            setError('Email ini sudah terdaftar. Silakan login dengan email dan password.')
          }
        }
      } catch (checkErr) {
        // If backend is unavailable, don't block a legitimate signup — Supabase
        // will still send the confirmation email for a genuinely new email.
        console.warn('[LangkahTani] Email existence check failed:', checkErr)
      }

      if (alreadyExists) return false

      // Step 3: Email confirmation is sent automatically by Supabase
      // No need to call signInWithOtp() — it would hit rate limits
      if (signUpData.user && !signUpData.session) {
        // Email not confirmed yet - redirect to verify view
        // The confirmation email with OTP code was already sent by signUp()
        console.log('[LangkahTani] Email not confirmed, redirecting to verify view')
        view.value = 'verify-email'
        startResendCooldown()
        return true
      }

      // If email confirmation is disabled, user is already logged in
      if (signUpData.session) {
        session.value = signUpData.session
        await navigateTo('/onboarding')
        return true
      }

      view.value = 'verify-email'
      startResendCooldown()
      return true
    } catch (e) {
      setError('Gagal mendaftar. Silakan coba lagi.')
      return false
    } finally {
      loading.value = false
    }
  }

  // =====================
  // LOGIN with Email + Password
  // =====================
  async function login(data: { email: string; password: string; redirect?: string | null }) {
    clearError()
    const auth = getAuth()
    if (!auth) { setError('Supabase tidak terkonfigurasi. Periksa file .env'); return false }

    loading.value = true
    email.value = data.email

    try {
      const { data: signInData, error: signInError } = await auth.signInWithPassword({
        email: data.email,
        password: data.password,
      })

      if (signInError) {
        console.error('[LangkahTani] login error:', signInError.message, signInError)

        // Email not confirmed
        if (signInError.message.toLowerCase().includes('email not confirmed') || signInError.message.toLowerCase().includes('not confirmed')) {
          setError('Email belum terverifikasi. Silakan cek email Anda untuk kode verifikasi.')
          return false
        }

        // Invalid credentials — show clear message
        if (signInError.message.includes('Invalid login credentials')) {
          setError('Email atau password salah. Pastikan email sudah terverifikasi; jika akun dibuatkan admin, gunakan password yang diberikan admin.')
          return false
        }

        // Other errors
        setError('Login gagal: ' + signInError.message)
        return false
      }

      // Check onboarding status
      session.value = signInData.session
      
      // Check if user has completed onboarding
      const { checkOnboardingStatus } = useOnboardingStatus()
      const isOnboarded = await checkOnboardingStatus()
      
      if (isOnboarded) {
        // Hormati ?redirect= (mis. dari banner "Login ulang" Chat AI) supaya
        // user kembali ke halaman asalnya, bukan selalu /dashboard.
        // Hanya path internal relatif yang diterima (anti open-redirect).
        const target = data.redirect
        const safe = typeof target === 'string' && target.startsWith('/') && !target.startsWith('//') && !target.startsWith('/auth')
          ? target
          : null
        await navigateTo(safe || '/dashboard')
      } else {
        await navigateTo('/onboarding')
      }
      return true
    } catch (e: any) {
      console.error('[LangkahTani] login exception:', e)
      setError('Gagal masuk: ' + (e?.message || 'Silakan coba lagi.'))
      return false
    } finally {
      loading.value = false
    }
  }

  // =====================
  // VERIFY EMAIL OTP (after registration or unverified login)
  // =====================
  async function verifyEmailOTP(token: string) {
    clearError()
    const auth = getAuth()
    if (!auth) { setError('Supabase tidak terkonfigurasi.'); return false }

    loading.value = true
    try {
      const { data, error: otpError } = await auth.verifyOtp({
        email: email.value,
        token,
        type: 'email',
      })

      if (otpError) {
        setError('Kode OTP tidak valid atau telah kedaluwarsa.')
        return false
      }

      if (data.session) {
        session.value = data.session
      }

      // Ensure full_name is saved in user_metadata after verification
      if (fullName.value) {
        const { error: metaError } = await auth.updateUser({
          data: { full_name: fullName.value },
        })
        if (metaError) {
          console.warn('[LangkahTani] Failed to update user metadata:', metaError.message)
        } else {
          console.log('[LangkahTani] User metadata updated with full_name:', fullName.value)
        }
      }

      // Email verified - go to onboarding for new users
      await navigateTo('/onboarding')
      return true
    } catch (e) {
      setError('Verifikasi gagal. Silakan coba lagi.')
      return false
    } finally {
      loading.value = false
    }
  }

  // =====================
  // RESEND OTP
  // =====================
  async function resendOTP() {
    clearError()
    const auth = getAuth()
    if (!auth) return false
    loading.value = true
    try {
      const { error: otpError } = await auth.signInWithOtp({
        email: email.value,
      })
      if (otpError) {
        console.error('[LangkahTani] resendOTP error:', otpError.message)
        // Rate limit — just inform user to wait
        if (otpError.message.includes('security purposes') || otpError.message.includes('rate limit'))
          setError('Terlalu banyak percobaan. Silakan tunggu beberapa saat lalu coba lagi.')
        else
          setError('Gagal mengirim ulang kode OTP: ' + otpError.message)
        return false
      }
      startResendCooldown()
      return true
    } catch (e) {
      setError('Gagal mengirim ulang kode OTP.')
      return false
    } finally {
      loading.value = false
    }
  }

  function startResendCooldown() {
    resendCooldown.value = 60
    if (resendInterval.value) clearInterval(resendInterval.value)
    resendInterval.value = setInterval(() => {
      if (resendCooldown.value > 0) {
        resendCooldown.value--
      } else if (resendInterval.value) {
        clearInterval(resendInterval.value)
        resendInterval.value = null
      }
    }, 1000)
  }

  // =====================
  // GOOGLE OAUTH
  // =====================
  async function signInWithGoogle() {
    clearError()
    const auth = getAuth()
    if (!auth) { setError('Supabase tidak terkonfigurasi.'); return }
    loading.value = true
    try {
      // Bawa ?redirect= (bila ada) melalui perjalanan OAuth agar user
      // kembali ke halaman tujuan setelah login (mis. /pengetahuan).
      const route = useRoute()
      const rawRedirect = route.query.redirect
      const redirectParam = (Array.isArray(rawRedirect) ? rawRedirect[0] : rawRedirect) || ''
      const safeRedirect =
        typeof redirectParam === 'string' &&
        redirectParam.startsWith('/') &&
        !redirectParam.startsWith('//') &&
        !redirectParam.startsWith('/auth')
          ? `?redirect=${encodeURIComponent(redirectParam)}`
          : ''
      const { error: authError } = await auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: `${window.location.origin}/auth/callback${safeRedirect}`,
        },
      })
      if (authError) {
        console.error('[LangkahTani] Google OAuth error:', authError.message)
        // Detect if email is already registered with email/password
        if (authError.message.includes('already registered') || authError.message.includes('already exists') || authError.message.includes('Email already')) {
          setError('Email ini sudah terdaftar menggunakan email/password. Silakan login dengan email dan password.')
        } else {
          setError('Gagal login dengan Google: ' + authError.message)
        }
      }
    } catch (e: any) {
      console.error('[LangkahTani] Google OAuth exception:', e)
      setError('Gagal login dengan Google: ' + (e?.message || 'Silakan coba lagi.'))
    } finally {
      loading.value = false
    }
  }

  // =====================
  // LOGOUT
  // =====================
  async function logout() {
    clearError()
    const auth = getAuth()
    if (!auth) return
    loading.value = true
    try {
      const { error: authError } = await auth.signOut()
      if (authError) { setError(authError.message); return }
      session.value = null
      view.value = 'login'
      email.value = ''
      fullName.value = ''
      // Reset state admin agar menu Admin CMS tidak nyangkut ke user berikutnya
      useAdmin().resetAdminState()
      // Reset cache profil (avatar/nama) agar tidak terbawa ke user berikutnya
      // (penyebab gambar avatar rusak & nama basi setelah ganti akun)
      useUserProfile().resetProfile()
      await navigateTo('/auth')
    } catch (e) {
      setError('Gagal logout.')
    } finally {
      loading.value = false
    }
  }

  function setView(newView: AuthView) {
    clearError()
    view.value = newView
  }

  onMounted(() => {
    fetchSession()
  })

  return {
    user: computed(() => user.value),
    session,
    loading: computed(() => loading.value),
    error: computed(() => error.value),
    view: computed(() => view.value),
    email: computed(() => email.value),
    fullName: computed(() => fullName.value),
    resendCooldown: computed(() => resendCooldown.value),
    isAuthenticated,

    register,
    login,
    verifyEmailOTP,
    resendOTP,
    signInWithGoogle,
    logout,
    setView,
    clearError,
    fetchSession,
  }
}
