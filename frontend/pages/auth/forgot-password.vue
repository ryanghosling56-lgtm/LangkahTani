<script setup lang="ts">
/**
 * Forgot Password - Send OTP via Resend, verify, and reset password
 */
import { ref, computed } from 'vue'
import {
  Mail,
  Lock,
  ArrowRight,
  Loader2,
  ShieldCheck,
  ChevronLeft,
  Send,
  Eye,
  EyeOff,
  CheckCircle2,
  KeyRound,
  Timer,
} from '@lucide/vue'
import { logApiError } from '~/utils/apiError'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Lupa Password - LangkahTani',
})

const config = useRuntimeConfig()

// Login Google (untuk akun yang ternyata terhubung ke Google — reset via OTP
// email tidak berlaku bagi mereka, lihat handleSendOtp)
const { signInWithGoogle, loading: authLoading } = useAuth()

/**
 * Base URL backend — DIBACA PER REQUEST (bukan sekali saat setup) supaya
 * hasil plugin `backend-url.client.ts` (host halaman + :8000) selalu terpakai
 * ketika halaman dibuka dari perangkat lain lewat IP LAN.
 */
function apiBase(): string {
  const configured = String(config.public.backendUrl || '').trim().replace(/\/+$/, '')
  return configured || 'http://localhost:8000'
}

/** Tanpa timeout, request yang menggantung membuat tombol "Mengirim..." selamanya. */
const REQUEST_TIMEOUT = 20_000

/**
 * Pesan error yang layak ditampilkan ke user.
 *
 * - Backend memberi `detail` (berbahasa Indonesia) -> pakai apa adanya.
 * - TIDAK ADA status HTTP = gagal di tingkat jaringan (origin ditolak CORS,
 *   server tak terjangkau, koneksi putus, timeout). ofetch mengemasnya jadi
 *   `[POST] "...": <no response> Failed to fetch` — pesan teknis itu tidak
 *   boleh tampil di UI, ganti dengan penjelasan yang bisa ditindaklanjuti.
 */
function friendlyError(e: any, fallback: string): string {
  const detail = e?.data?.detail ?? e?.response?._data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail.trim()

  const status = e?.statusCode ?? e?.status ?? e?.response?.status ?? 0
  if (!status) {
    const msg = String(e?.message || '')
    if (e?.name === 'TimeoutError' || /timeout|timed out|abort/i.test(msg)) {
      return 'Server terlalu lama tidak merespons. Periksa koneksi internet Anda lalu coba lagi.'
    }
    return 'Tidak dapat terhubung ke server. Pastikan backend berjalan dan bisa diakses dari perangkat ini, lalu coba lagi.'
  }
  if (status >= 500) return 'Server sedang bermasalah. Silakan coba lagi beberapa saat lagi.'
  return fallback
}

// Rate limit (429) — countdown otomatis dari header Retry-After backend
const { isBlocked, secondsLeft, retryMessage, handleRateLimitError } = useRetryCountdown()

// Steps: 'email' -> 'otp' -> 'new-password' -> 'success'
const step = ref<'email' | 'otp' | 'new-password' | 'success'>('email')
const loading = ref(false)
const error = ref<string | null>(null)
const successMsg = ref('')
// Email yang dimasukkan ternyata akun OAuth Google (backend membalas 400) —
// kartu khusus + tombol "Masuk dengan Google" ditampilkan, bukan error merah.
const isGoogleAccount = ref(false)

// Form data
const email = ref('')
const otp = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const showConfirmPassword = ref(false)

// Resend cooldown
const resendCooldown = ref(0)
let cooldownTimer: ReturnType<typeof setInterval> | null = null

function startCooldown() {
  resendCooldown.value = 60
  if (cooldownTimer) clearInterval(cooldownTimer)
  cooldownTimer = setInterval(() => {
    resendCooldown.value--
    if (resendCooldown.value <= 0) {
      clearInterval(cooldownTimer!)
      cooldownTimer = null
    }
  }, 1000)
}

// Step 1: Send OTP
async function handleSendOtp() {
  if (!email.value.trim() || loading.value) return
  loading.value = true
  error.value = null
  isGoogleAccount.value = false

  try {
    const response = await $fetch<any>(`${apiBase()}/api/v1/auth/forgot-password`, {
      method: 'POST',
      body: { email: email.value.trim() },
      timeout: REQUEST_TIMEOUT,
    })

    if (response?.success) {
      step.value = 'otp'
      startCooldown()
    }
  } catch (e: any) {
    logApiError('forgot-password/send-otp', e, { target: apiBase() })
    // 429 rate limit → countdown global dimulai, pesan tampil via chip live
    if (handleRateLimitError(e)) return
    const detail = e?.data?.detail || e?.response?._data?.detail || ''
    if (detail.includes('Google')) {
      // Akun OAuth Google: tidak punya password, reset-via-OTP tidak berlaku.
      isGoogleAccount.value = true
      error.value = 'Akun ini menggunakan login Google. Silakan login dengan Google.'
    } else if (detail.includes('tidak ditemukan')) {
      error.value = 'Email tidak terdaftar di LangkahTani.'
    } else {
      error.value = friendlyError(e, 'Gagal mengirim kode OTP. Silakan coba lagi.')
    }
  } finally {
    loading.value = false
  }
}

// Auto-verify when all 6 digits are entered (matches sign-up OTP flow)
function handleOtpComplete(code: string) {
  otp.value = code
  handleVerifyOtp()
}

// Step 2: Verify OTP
async function handleVerifyOtp() {
  if (otp.value.length !== 6 || loading.value) return
  loading.value = true
  error.value = null

  try {
    const response = await $fetch<any>(`${apiBase()}/api/v1/auth/verify-otp`, {
      method: 'POST',
      body: {
        email: email.value.trim(),
        code: otp.value,
      },
      timeout: REQUEST_TIMEOUT,
    })

    if (response?.success) {
      step.value = 'new-password'
    }
  } catch (e: any) {
    logApiError('forgot-password/verify-otp', e, { target: apiBase() })
    if (handleRateLimitError(e)) return
    error.value = friendlyError(e, 'Kode OTP salah atau sudah kedaluwarsa.')
  } finally {
    loading.value = false
  }
}

// Step 3: Reset password
async function handleResetPassword() {
  if (!newPassword.value || !confirmPassword.value || loading.value) return

  if (newPassword.value.length < 6) {
    error.value = 'Password baru minimal 6 karakter'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = 'Konfirmasi password tidak cocok'
    return
  }

  loading.value = true
  error.value = null

  try {
    const response = await $fetch<any>(`${apiBase()}/api/v1/auth/reset-password`, {
      method: 'POST',
      body: {
        email: email.value.trim(),
        code: otp.value,
        new_password: newPassword.value,
      },
      timeout: REQUEST_TIMEOUT,
    })

    if (response?.success) {
      step.value = 'success'
      successMsg.value = response.message || 'Password berhasil diubah!'
    }
  } catch (e: any) {
    logApiError('forgot-password/reset-password', e, { target: apiBase() })
    if (handleRateLimitError(e)) return
    error.value = friendlyError(e, 'Gagal mengubah password. Silakan coba lagi.')
  } finally {
    loading.value = false
  }
}

// Resend OTP
async function handleResendOtp() {
  if (resendCooldown.value > 0 || loading.value) return
  await handleSendOtp()
}

// Password strength
const passwordStrength = computed(() => {
  const p = newPassword.value
  if (p.length === 0) return { score: 0, label: '', color: '' }
  let score = 0
  if (p.length >= 8) score++
  if (p.length >= 12) score++
  if (/[A-Z]/.test(p)) score++
  if (/[0-9]/.test(p)) score++
  if (/[^A-Za-z0-9]/.test(p)) score++

  if (score <= 1) return { score, label: 'Lemah', color: 'text-red-500 bg-red-50' }
  if (score <= 2) return { score, label: 'Sedang', color: 'text-amber-600 bg-amber-50' }
  if (score <= 3) return { score, label: 'Kuat', color: 'text-forest-600 bg-mint' }
  return { score, label: 'Sangat Kuat', color: 'text-forest-600 bg-mint' }
})

const canSubmitEmail = computed(() => email.value.trim().length > 0 && !loading.value && !isBlocked.value)
const canSubmitOtp = computed(() => otp.value.length === 6 && !loading.value && !isBlocked.value)
const canResetPassword = computed(() =>
  newPassword.value.length >= 6 &&
  confirmPassword.value.length > 0 &&
  newPassword.value === confirmPassword.value &&
  !loading.value &&
  !isBlocked.value
)

function goBack() {
  error.value = null
  isGoogleAccount.value = false
  if (step.value === 'otp') {
    step.value = 'email'
    otp.value = ''
  } else if (step.value === 'new-password') {
    step.value = 'otp'
    newPassword.value = ''
    confirmPassword.value = ''
  }
}

/** Kembali ke halaman Masuk (/auth) — dipakai kartu akun Google. */
function backToLogin() {
  error.value = null
  isGoogleAccount.value = false
  navigateTo('/auth')
}
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-surface px-4 py-12">
    <div class="w-full max-w-md">
      <!-- Logo -->
      <div class="text-center mb-8">
        <NuxtLink to="/auth" class="inline-flex group" aria-label="Kembali ke login">
          <BrandLogo variant="primary" img-class="h-20 transition-opacity duration-200 group-hover:opacity-80" />
        </NuxtLink>
      </div>

      <!-- Card -->
      <div class="bg-white rounded-2xl shadow-eco-lg p-6 sm:p-8">

        <!-- =============================== -->
        <!-- STEP 1: EMAIL INPUT -->
        <!-- =============================== -->
        <template v-if="step === 'email'">
          <div class="text-center mb-6">
            <div class="w-16 h-16 bg-amber-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <KeyRound :size="32" class="text-amber-600" />
            </div>
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Lupa Password?</h1>
            <p class="text-sm text-slate">
              Masukkan email akun Anda. Kami akan mengirim kode OTP 6 digit untuk mereset password.
            </p>
          </div>

          <form @submit.prevent="handleSendOtp">
            <div class="space-y-4">
              <!-- Email -->
              <div class="w-full">
                <label for="fp-email" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Email <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Mail :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="fp-email"
                    v-model="email"
                    type="email"
                    placeholder="nama@email.com"
                    required
                    autocomplete="email"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-4 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                </div>
              </div>

              <!-- Error Alert (akun Google ditampilkan lewat kartu khusus di bawah) -->
              <div
                v-if="error && !isGoogleAccount"
                class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                role="alert"
              >
                <ShieldCheck :size="16" class="text-red-500 mt-0.5 shrink-0" />
                <p class="text-sm text-red-700">{{ error }}</p>
              </div>

              <!-- Akun Google: reset password diatur di akun Google, bukan di sini -->
              <div
                v-if="isGoogleAccount"
                class="p-4 bg-blue-50 border border-blue-200 rounded-xl"
                role="alert"
              >
                <div class="flex items-start gap-2">
                  <ShieldCheck :size="16" class="text-blue-600 mt-0.5 shrink-0" />
                  <div class="text-sm">
                    <p class="font-semibold text-blue-800">Akun ini masuk dengan Google</p>
                    <p class="text-blue-700 mt-1 leading-relaxed">
                      Kata sandi akun Google dikelola di akun Google Anda, sehingga
                      tidak bisa direset dari sini. Silakan lanjutkan dengan
                      "Masuk dengan Google".
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  :disabled="authLoading"
                  class="mt-3 w-full flex items-center justify-center gap-3 px-4 py-2.5 text-sm font-semibold text-charcoal bg-white border-2 border-gray-200 rounded-xl hover:border-gray-300 hover:bg-gray-50 active:bg-gray-100 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
                  @click="signInWithGoogle"
                >
                  <svg class="w-5 h-5" viewBox="0 0 24 24">
                    <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
                    <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                    <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                    <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                  </svg>
                  <span v-if="authLoading" class="flex items-center gap-2">
                    <Loader2 :size="16" class="animate-spin" />
                    Mengalihkan ke Google...
                  </span>
                  <span v-else>Masuk dengan Google</span>
                </button>

                <button
                  type="button"
                  class="mt-2 w-full inline-flex items-center justify-center gap-1 text-sm font-medium text-blue-700 hover:text-blue-800 transition-colors duration-200"
                  @click="backToLogin"
                >
                  <ChevronLeft :size="16" />
                  Kembali ke halaman Masuk
                </button>
              </div>

              <!-- Rate limit countdown (dari header Retry-After) -->
              <div
                v-if="isBlocked"
                class="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-xl"
                role="status"
                aria-live="polite"
              >
                <Timer :size="16" class="text-amber-600 shrink-0" />
                <p class="text-sm text-amber-700 font-medium">{{ retryMessage }}</p>
              </div>

              <!-- Submit -->
              <button
                type="submit"
                :disabled="!canSubmitEmail"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Mengirim...
                </span>
                <span v-else class="flex items-center gap-2">
                  <Send :size="16" />
                  Kirim Kode OTP
                </span>
              </button>
            </div>
          </form>
        </template>

        <!-- =============================== -->
        <!-- STEP 2: OTP VERIFICATION -->
        <!-- =============================== -->
        <template v-else-if="step === 'otp'">
          <div class="text-center mb-6">
            <button
              type="button"
              class="inline-flex items-center gap-1 text-sm text-slate hover:text-charcoal transition-colors duration-200 mb-4"
              @click="goBack"
            >
              <ChevronLeft :size="16" />
              Kembali
            </button>

            <div class="w-16 h-16 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
              <ShieldCheck :size="32" class="text-forest-600" />
            </div>
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Verifikasi Kode</h1>
            <p class="text-sm text-slate">
              Masukkan kode 6 digit yang dikirim ke
              <span class="font-semibold text-charcoal">{{ email }}</span>
            </p>
          </div>

          <form @submit.prevent="handleVerifyOtp">
            <div class="space-y-6">
              <!-- OTP Input (same animated boxes as sign-up verification) -->
              <AppOtpInput
                v-model="otp"
                :error="error || undefined"
                :disabled="loading"
                :auto-focus="true"
                @complete="handleOtpComplete"
              />

              <!-- Error Alert -->
              <div
                v-if="error"
                class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                role="alert"
              >
                <ShieldCheck :size="16" class="text-red-500 mt-0.5 shrink-0" />
                <p class="text-sm text-red-700">{{ error }}</p>
              </div>

              <!-- Rate limit countdown (dari header Retry-After) -->
              <div
                v-if="isBlocked"
                class="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-xl"
                role="status"
                aria-live="polite"
              >
                <Timer :size="16" class="text-amber-600 shrink-0" />
                <p class="text-sm text-amber-700 font-medium">{{ retryMessage }}</p>
              </div>

              <!-- Submit -->
              <button
                type="submit"
                :disabled="!canSubmitOtp"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Memverifikasi...
                </span>
                <span v-else class="flex items-center gap-2">
                  <ArrowRight :size="16" />
                  Verifikasi Kode
                </span>
              </button>
            </div>
          </form>

          <!-- Resend -->
          <div class="mt-6 text-center">
            <p class="text-sm text-slate mb-2">Tidak menerima kode?</p>
            <button
              type="button"
              :disabled="resendCooldown > 0 || loading"
              class="inline-flex items-center gap-1.5 text-sm font-semibold text-forest-600 hover:text-forest-500 transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed disabled:text-slate"
              @click="handleResendOtp"
            >
              <Send :size="14" />
              <span v-if="resendCooldown > 0">Kirim ulang dalam {{ resendCooldown }} detik</span>
              <span v-else>Kirim ulang kode</span>
            </button>
          </div>
        </template>

        <!-- =============================== -->
        <!-- STEP 3: NEW PASSWORD -->
        <!-- =============================== -->
        <template v-else-if="step === 'new-password'">
          <div class="text-center mb-6">
            <button
              type="button"
              class="inline-flex items-center gap-1 text-sm text-slate hover:text-charcoal transition-colors duration-200 mb-4"
              @click="goBack"
            >
              <ChevronLeft :size="16" />
              Kembali
            </button>

            <div class="w-16 h-16 bg-forest-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Lock :size="32" class="text-forest-600" />
            </div>
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Password Baru</h1>
            <p class="text-sm text-slate">Masukkan password baru untuk akun Anda.</p>
          </div>

          <form @submit.prevent="handleResetPassword">
            <div class="space-y-4">
              <!-- New Password -->
              <div class="w-full">
                <label for="fp-new-pw" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Password Baru <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Lock :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="fp-new-pw"
                    v-model="newPassword"
                    :type="showPassword ? 'text' : 'password'"
                    placeholder="Minimal 6 karakter"
                    required
                    minlength="6"
                    autocomplete="new-password"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-11 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                  <button
                    type="button"
                    class="absolute right-3 top-1/2 -translate-y-1/2 text-slate hover:text-charcoal transition-colors"
                    @click="showPassword = !showPassword"
                  >
                    <EyeOff v-if="showPassword" :size="18" />
                    <Eye v-else :size="18" />
                  </button>
                </div>
                <!-- Password Strength -->
                <div v-if="newPassword.length > 0" class="mt-2 flex items-center gap-2">
                  <div class="flex-1 flex gap-1">
                    <div
                      v-for="i in 5"
                      :key="i"
                      class="h-1 flex-1 rounded-full transition-colors duration-200"
                      :class="i <= passwordStrength.score
                        ? passwordStrength.score <= 1 ? 'bg-red-400' : passwordStrength.score <= 2 ? 'bg-amber-400' : 'bg-forest-500'
                        : 'bg-gray-200'"
                    />
                  </div>
                  <span :class="['text-xs font-medium px-2 py-0.5 rounded-full', passwordStrength.color]">
                    {{ passwordStrength.label }}
                  </span>
                </div>
              </div>

              <!-- Confirm Password -->
              <div class="w-full">
                <label for="fp-confirm-pw" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Konfirmasi Password <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Lock :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="fp-confirm-pw"
                    v-model="confirmPassword"
                    :type="showConfirmPassword ? 'text' : 'password'"
                    placeholder="Ulangi password baru"
                    required
                    autocomplete="new-password"
                    class="w-full rounded-xl border-2 bg-white pl-10 pr-11 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:ring-2 focus:ring-forest-100"
                    :class="confirmPassword.length > 0 && confirmPassword !== newPassword
                      ? 'border-red-400 focus:border-red-500 focus:ring-red-100'
                      : 'border-gray-200 focus:border-forest-500'"
                  />
                  <button
                    type="button"
                    class="absolute right-3 top-1/2 -translate-y-1/2 text-slate hover:text-charcoal transition-colors"
                    @click="showConfirmPassword = !showConfirmPassword"
                  >
                    <EyeOff v-if="showConfirmPassword" :size="18" />
                    <Eye v-else :size="18" />
                  </button>
                </div>
                <p
                  v-if="confirmPassword.length > 0 && confirmPassword !== newPassword"
                  class="mt-1.5 text-xs text-red-600"
                >
                  Password tidak cocok
                </p>
              </div>

              <!-- Error Alert -->
              <div
                v-if="error"
                class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                role="alert"
              >
                <ShieldCheck :size="16" class="text-red-500 mt-0.5 shrink-0" />
                <p class="text-sm text-red-700">{{ error }}</p>
              </div>

              <!-- Submit -->
              <!-- Rate limit countdown (dari header Retry-After) -->
              <div
                v-if="isBlocked"
                class="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-xl"
                role="status"
                aria-live="polite"
              >
                <Timer :size="16" class="text-amber-600 shrink-0" />
                <p class="text-sm text-amber-700 font-medium">{{ retryMessage }}</p>
              </div>

              <button
                type="submit"
                :disabled="!canResetPassword"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Mengubah password...
                </span>
                <span v-else class="flex items-center gap-2">
                  <CheckCircle2 :size="16" />
                  Ubah Password
                </span>
              </button>
            </div>
          </form>
        </template>

        <!-- =============================== -->
        <!-- STEP 4: SUCCESS -->
        <!-- =============================== -->
        <template v-else-if="step === 'success'">
          <div class="text-center py-4">
            <div class="w-16 h-16 bg-emerald-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <CheckCircle2 :size="32" class="text-emerald-600" />
            </div>
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Berhasil!</h1>
            <p class="text-sm text-slate mb-8">{{ successMsg }}</p>

            <NuxtLink
              to="/auth"
              class="inline-flex items-center justify-center gap-2 w-full px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md"
            >
              <ArrowRight :size="16" />
              Masuk dengan Password Baru
            </NuxtLink>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <p class="mt-6 text-center text-xs text-slate">
        Dengan melanjutkan, Anda menyetujui
        <a href="#privacy" class="text-forest-600 hover:text-forest-500 font-medium">Kebijakan Privasi</a>
        kami.
      </p>
    </div>
  </div>
</template>
