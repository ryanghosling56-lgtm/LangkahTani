<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import {
  Mail,
  Lock,
  User,
  ArrowRight,
  Loader2,
  LogIn,
  UserPlus,
  ShieldCheck,
  ChevronLeft,
  Send,
  Eye,
  EyeOff,
} from '@lucide/vue'

definePageMeta({
  layout: 'auth',
})

useHead({
  title: 'Masuk - LangkahTani',
})

// --- Auth ---
const {
  signInWithGoogle,
  register,
  login,
  verifyEmailOTP,
  resendOTP,
  setView,
  user,
  loading,
  error,
  view,
  email,
  fullName,
  resendCooldown,
  isAuthenticated,
} = useAuth()

// --- Local State ---
const localEmail = ref('')
const localFullName = ref('')
const localPassword = ref('')
const localConfirmPassword = ref('')
const localOtp = ref('')
const showPassword = ref(false)
const showConfirmPassword = ref(false)

// --- Computed ---
const isLogin = computed(() => view.value === 'login')
const isRegister = computed(() => view.value === 'register')
const isVerify = computed(() => view.value === 'verify-email')

const displayEmail = computed(() => email.value || localEmail.value)

const passwordStrength = computed(() => {
  const p = localPassword.value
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

const canRegister = computed(() =>
  localFullName.value.trim().length > 0 &&
  localEmail.value.trim().length > 0 &&
  localPassword.value.length >= 8 &&
  localPassword.value === localConfirmPassword.value &&
  !loading.value
)

const canLogin = computed(() =>
  localEmail.value.trim().length > 0 &&
  localPassword.value.length > 0 &&
  !loading.value
)

// --- Redirect target dari query (?redirect=...) ---
// Dipakai ketika user ditendang middleware auth dari halaman tertentu
// (mis. /pengetahuan) agar kembali ke halaman itu setelah login.
// Hanya path internal relatif yang diizinkan (anti open-redirect).
const route = useRoute()

function safeRedirectTarget(): string | null {
  const raw = route.query.redirect
  const value = Array.isArray(raw) ? raw[0] : raw
  if (!value) return null
  // Harus path internal: mulai '/' tunggal, bukan '//', bukan URL absolut
  if (typeof value !== 'string') return null
  if (!value.startsWith('/') || value.startsWith('//')) return null
  if (value.startsWith('/auth')) return null
  return value
}

// --- Redirect if authenticated (check onboarding status first) ---
watch(isAuthenticated, async (val) => {
  if (val) {
    const { checkOnboardingStatus } = useOnboardingStatus()
    const isOnboarded = await checkOnboardingStatus()
    if (isOnboarded) {
      // Hormati ?redirect= bila ada & aman, otherwise default /dashboard
      await navigateTo(safeRedirectTarget() || '/dashboard')
    } else {
      // User baru wajib onboarding dulu (alur existing tetap)
      await navigateTo('/onboarding')
    }
  }
}, { immediate: true })

// --- Methods ---
async function handleRegister() {
  if (!canRegister.value) return
  await register({
    email: localEmail.value.trim(),
    password: localPassword.value,
    fullName: localFullName.value.trim(),
  })
}

async function handleLogin() {
  if (!canLogin.value) return
  await login({
    email: localEmail.value.trim(),
    password: localPassword.value,
    // Kembalikan user ke halaman asal (mis. /dashboard/chat dari banner
    // "Login ulang") — sebelumnya login selalu mendarat di /dashboard.
    redirect: safeRedirectTarget(),
  })
}

async function handleVerify() {
  if (localOtp.value.length !== 6 || loading.value) return
  await verifyEmailOTP(localOtp.value)
}

function handleOtpComplete(code: string) {
  localOtp.value = code
  handleVerify()
}

function handleResend() {
  if (resendCooldown.value > 0) return
  resendOTP()
}

function goToLogin() {
  setView('login')
  localEmail.value = ''
  localFullName.value = ''
  localPassword.value = ''
  localConfirmPassword.value = ''
  localOtp.value = ''
  showPassword.value = false
  showConfirmPassword.value = false
}

function goToRegister() {
  setView('register')
  localEmail.value = ''
  localFullName.value = ''
  localPassword.value = ''
  localConfirmPassword.value = ''
  localOtp.value = ''
  showPassword.value = false
  showConfirmPassword.value = false
}
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-surface px-4 py-12">
    <div class="w-full max-w-md">
      <!-- Logo -->
      <div class="text-center mb-8">
        <NuxtLink to="/" class="inline-flex group" aria-label="Kembali ke beranda">
          <BrandLogo variant="primary" img-class="h-20 transition-opacity duration-200 group-hover:opacity-80" />
        </NuxtLink>
      </div>

      <!-- Card -->
      <div class="bg-white rounded-2xl shadow-eco-lg p-6 sm:p-8">

        <!-- =============================== -->
        <!-- LOGIN VIEW -->
        <!-- =============================== -->
        <template v-if="isLogin">
          <div class="text-center mb-6">
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Masuk ke Akun Anda</h1>
            <p class="text-sm text-slate">Selamat datang kembali! Masukkan email dan password Anda.</p>
          </div>

          <!-- Google OAuth -->
          <button
            type="button"
            :disabled="loading"
            class="w-full flex items-center justify-center gap-3 px-4 py-3 text-sm font-semibold text-charcoal bg-white border-2 border-gray-200 rounded-xl hover:border-gray-300 hover:bg-gray-50 active:bg-gray-100 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed mb-4"
            @click="signInWithGoogle"
          >
            <svg class="w-5 h-5" viewBox="0 0 24 24">
              <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
              <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
              <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
              <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
            </svg>
            <span v-if="loading" class="flex items-center gap-2">
              <Loader2 :size="16" class="animate-spin" />
              Memproses...
            </span>
            <span v-else>Masuk dengan Google</span>
          </button>

          <!-- Divider -->
          <div class="flex items-center gap-3 my-6">
            <div class="flex-1 h-px bg-gray-200" />
            <span class="text-xs text-slate font-medium">atau</span>
            <div class="flex-1 h-px bg-gray-200" />
          </div>

          <!-- Login Form -->
          <form @submit.prevent="handleLogin">
            <div class="space-y-4">
              <!-- Email -->
              <div class="w-full">
                <label for="login-email" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Email <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Mail :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="login-email"
                    v-model="localEmail"
                    type="email"
                    placeholder="nama@email.com"
                    required
                    autocomplete="email"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-4 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                </div>
              </div>

              <!-- Password -->
              <div class="w-full">
                <label for="login-password" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Password <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Lock :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="login-password"
                    v-model="localPassword"
                    :type="showPassword ? 'text' : 'password'"
                    placeholder="Masukkan password"
                    required
                    autocomplete="current-password"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-11 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                  <button
                    type="button"
                    class="absolute right-3 top-1/2 -translate-y-1/2 text-slate hover:text-charcoal transition-colors"
                    :aria-label="showPassword ? 'Sembunyikan password' : 'Tampilkan password'"
                    @click="showPassword = !showPassword"
                  >
                    <EyeOff v-if="showPassword" :size="18" />
                    <Eye v-else :size="18" />
                  </button>
                </div>
              </div>

              <!-- Forgot Password -->
              <div class="flex items-center justify-end">
                <NuxtLink
                  to="/auth/forgot-password"
                  class="text-xs font-medium text-forest-600 hover:text-forest-500 transition-colors"
                >
                  Lupa password?
                </NuxtLink>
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
              <button
                type="submit"
                :disabled="!canLogin"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Memproses...
                </span>
                <span v-else class="flex items-center gap-2">
                  <LogIn :size="16" />
                  Masuk
                </span>
              </button>
            </div>
          </form>

          <!-- Switch to Register -->
          <p class="mt-6 text-center text-sm text-slate">
            Belum punya akun?
            <button
              type="button"
              class="font-semibold text-forest-600 hover:text-forest-500 transition-colors duration-200"
              @click="goToRegister"
            >
              Daftar sekarang
            </button>
          </p>
        </template>

        <!-- =============================== -->
        <!-- REGISTER VIEW -->
        <!-- =============================== -->
        <template v-else-if="isRegister">
          <div class="text-center mb-6">
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Buat Akun Baru</h1>
            <p class="text-sm text-slate">Daftar untuk memulai perjalanan bertani Anda.</p>
          </div>

          <!-- Google OAuth -->
          <button
            type="button"
            :disabled="loading"
            class="w-full flex items-center justify-center gap-3 px-4 py-3 text-sm font-semibold text-charcoal bg-white border-2 border-gray-200 rounded-xl hover:border-gray-300 hover:bg-gray-50 active:bg-gray-100 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed mb-4"
            @click="signInWithGoogle"
          >
            <svg class="w-5 h-5" viewBox="0 0 24 24">
              <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
              <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
              <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
              <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
            </svg>
            <span v-if="loading" class="flex items-center gap-2">
              <Loader2 :size="16" class="animate-spin" />
              Memproses...
            </span>
            <span v-else>Daftar dengan Google</span>
          </button>

          <!-- Divider -->
          <div class="flex items-center gap-3 my-6">
            <div class="flex-1 h-px bg-gray-200" />
            <span class="text-xs text-slate font-medium">atau</span>
            <div class="flex-1 h-px bg-gray-200" />
          </div>

          <!-- Register Form -->
          <form @submit.prevent="handleRegister">
            <div class="space-y-4">
              <!-- Full Name -->
              <div class="w-full">
                <label for="reg-name" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Nama Lengkap <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <User :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="reg-name"
                    v-model="localFullName"
                    type="text"
                    placeholder="Masukkan nama lengkap"
                    required
                    autocomplete="name"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-4 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                </div>
              </div>

              <!-- Email -->
              <div class="w-full">
                <label for="reg-email" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Email <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Mail :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="reg-email"
                    v-model="localEmail"
                    type="email"
                    placeholder="nama@email.com"
                    required
                    autocomplete="email"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-4 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                </div>
              </div>

              <!-- Password -->
              <div class="w-full">
                <label for="reg-password" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Password <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Lock :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="reg-password"
                    v-model="localPassword"
                    :type="showPassword ? 'text' : 'password'"
                    placeholder="Minimal 8 karakter"
                    required
                    minlength="8"
                    autocomplete="new-password"
                    class="w-full rounded-xl border-2 border-gray-200 bg-white pl-10 pr-11 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
                  />
                  <button
                    type="button"
                    class="absolute right-3 top-1/2 -translate-y-1/2 text-slate hover:text-charcoal transition-colors"
                    :aria-label="showPassword ? 'Sembunyikan password' : 'Tampilkan password'"
                    @click="showPassword = !showPassword"
                  >
                    <EyeOff v-if="showPassword" :size="18" />
                    <Eye v-else :size="18" />
                  </button>
                </div>
                <!-- Password Strength -->
                <div v-if="localPassword.length > 0" class="mt-2 flex items-center gap-2">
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
                <label for="reg-confirm" class="mb-1.5 block text-sm font-medium text-charcoal">
                  Konfirmasi Password <span class="text-red-500 ml-0.5">*</span>
                </label>
                <div class="relative">
                  <Lock :size="18" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate" />
                  <input
                    id="reg-confirm"
                    v-model="localConfirmPassword"
                    :type="showConfirmPassword ? 'text' : 'password'"
                    placeholder="Ulangi password"
                    required
                    autocomplete="new-password"
                    class="w-full rounded-xl border-2 bg-white pl-10 pr-11 py-3 text-sm text-charcoal transition-all duration-200 placeholder:text-slate focus:outline-none focus:ring-2 focus:ring-forest-100"
                    :class="localConfirmPassword.length > 0 && localConfirmPassword !== localPassword
                      ? 'border-red-400 focus:border-red-500 focus:ring-red-100'
                      : 'border-gray-200 focus:border-forest-500'"
                  />
                  <button
                    type="button"
                    class="absolute right-3 top-1/2 -translate-y-1/2 text-slate hover:text-charcoal transition-colors"
                    :aria-label="showConfirmPassword ? 'Sembunyikan password' : 'Tampilkan password'"
                    @click="showConfirmPassword = !showConfirmPassword"
                  >
                    <EyeOff v-if="showConfirmPassword" :size="18" />
                    <Eye v-else :size="18" />
                  </button>
                </div>
                <p
                  v-if="localConfirmPassword.length > 0 && localConfirmPassword !== localPassword"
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
              <button
                type="submit"
                :disabled="!canRegister"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Membuat akun...
                </span>
                <span v-else class="flex items-center gap-2">
                  <UserPlus :size="16" />
                  Buat Akun
                </span>
              </button>
            </div>
          </form>

          <!-- Switch to Login -->
          <p class="mt-6 text-center text-sm text-slate">
            Sudah punya akun?
            <button
              type="button"
              class="font-semibold text-forest-600 hover:text-forest-500 transition-colors duration-200"
              @click="goToLogin"
            >
              Masuk
            </button>
          </p>
        </template>

        <!-- =============================== -->
        <!-- OTP VERIFY VIEW -->
        <!-- =============================== -->
        <template v-else-if="isVerify">
          <div class="text-center mb-6">
            <button
              type="button"
              class="inline-flex items-center gap-1 text-sm text-slate hover:text-charcoal transition-colors duration-200 mb-4"
              @click="goToLogin"
            >
              <ChevronLeft :size="16" />
              Kembali
            </button>

            <div class="w-16 h-16 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
              <ShieldCheck :size="32" class="text-forest-600" />
            </div>
            <h1 class="text-2xl font-display font-bold text-charcoal mb-2">Verifikasi Email</h1>
            <p class="text-sm text-slate">
              Masukkan kode 6 digit yang dikirim ke
              <span class="font-semibold text-charcoal">{{ displayEmail }}</span>
            </p>
          </div>

          <form @submit.prevent="handleVerify">
            <div class="space-y-6">
              <AppOtpInput
                v-model="localOtp"
                :error="error || undefined"
                :disabled="loading"
                :auto-focus="true"
                @complete="handleOtpComplete"
              />

              <div
                v-if="error"
                class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                role="alert"
              >
                <ShieldCheck :size="16" class="text-red-500 mt-0.5 shrink-0" />
                <p class="text-sm text-red-700">{{ error }}</p>
              </div>

              <button
                type="submit"
                :disabled="localOtp.length !== 6 || loading"
                class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="loading" class="flex items-center gap-2">
                  <Loader2 :size="16" class="animate-spin" />
                  Memverifikasi...
                </span>
                <span v-else class="flex items-center gap-2">
                  <ArrowRight :size="16" />
                  Verifikasi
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
              @click="handleResend"
            >
              <Send :size="14" />
              <span v-if="resendCooldown > 0">Kirim ulang dalam {{ resendCooldown }} detik</span>
              <span v-else>Kirim ulang kode</span>
            </button>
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
