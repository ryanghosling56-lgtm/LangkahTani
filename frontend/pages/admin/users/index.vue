<script setup lang="ts">
/**
 * Admin - Manajemen Pengguna
 * List semua user terdaftar + promote/demote role admin.
 * Data + perubahan role diverifikasi server-side di backend.
 */
import {
  Users,
  Search,
  Loader2,
  Crown,
  User as UserIcon,
  ShieldCheck,
  ShieldOff,
  UserPlus,
  Eye,
  EyeOff,
  MailCheck,
  X,
  User,
  Mail,
  Lock,
  ArrowRight,
  ChevronLeft,
  Send,
  Timer,
  RefreshCw,
} from '@lucide/vue'
import type { AdminUserCounts, AdminUserRow } from '~/composables/useAdmin'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Pengguna - Admin LangkahTani' })

const { fetchUsers, adminRole, setUserRole, createUserByAdmin, verifyUserOtp, resendUserOtp, showToast } = useAdmin()

const users = ref<AdminUserRow[]>([])
const loading = ref(true)
const loadError = ref('')
const search = ref('')
const roleFilter = ref<'all' | 'super_admin' | 'admin' | 'user'>('all')
const providerFilter = ref('')

// Total per role dari server (bukan dihitung dari halaman yang terbatas)
const counts = ref<AdminUserCounts>({ total: 0, super_admin: 0, admin: 0, user: 0 })

// Role change state
const roleTarget = ref<AdminUserRow | null>(null)
const changingRole = ref(false)

// Current admin user id (untuk mencegah demote diri sendiri di UI)
const currentUserId = ref<string | null>(null)

onMounted(async () => {
  const client = useSupabaseClient<any>()
  const { data: { session } } = await client.auth.getSession()
  currentUserId.value = session?.user?.id || null
  await load()
})

async function load() {
  loading.value = true
  loadError.value = ''
  // Endpoint khusus daftar pengguna: bila gagal, tampilkan error — jangan
  // tampilkan "tidak ada pengguna" (dulu daftar kosong tanpa penjelasan).
  const res = await fetchUsers({ perPage: 500 })
  if (res) {
    users.value = res.rows
    counts.value = res.counts
  } else {
    users.value = []
    loadError.value = 'Gagal memuat daftar pengguna dari server.'
  }
  loading.value = false
}

const filtered = computed(() => {
  let list = users.value
  if (roleFilter.value !== 'all') {
    list = list.filter(u => u.role === roleFilter.value)
  }
  if (providerFilter.value) {
    list = list.filter(u => (u.auth_provider || 'email') === providerFilter.value)
  }
  const q = search.value.trim().toLowerCase()
  if (q) {
    list = list.filter(u =>
      (u.full_name || '').toLowerCase().includes(q) ||
      (u.email || '').toLowerCase().includes(q)
    )
  }
  return list
})

// Role akun yang sedang login — dari profil sendiri (checkAdmin di layout),
// bukan dicari di dalam daftar: dulu daftar kosong/terbatas membuat tombol
// "Tambah Pengguna" hilang untuk super admin yang sah.
const isSuperAdmin = computed(() => adminRole.value === 'super_admin')

function canManageRole(u: AdminUserRow): boolean {
  // Super admin tidak bisa diubah oleh admin biasa (backend juga memvalidasi)
  if (u.role === 'super_admin') return isSuperAdmin.value
  return true
}

function getRoleLabel(role: string): string {
  if (role === 'super_admin') return 'Super Admin'
  return role === 'admin' ? 'Admin' : 'User'
}

// =====================
// Tambah pengguna (super_admin only)
// 3 langkah: form lengkap (seperti daftar akun) → input OTP (seperti halaman
// verifikasi daftar) → sukses. OTP diverifikasi server-side (relay backend)
// agar sesi admin tidak tertimpa sesi user baru.
// =====================
const createOpen = ref(false)
const creating = ref(false)
const createStep = ref<'form' | 'otp' | 'success'>('form')
// otpVerified = OTP BERHASIL DIVERIFIKASI (bukan sekadar 'terkirim').
// Nama lama 'otpSent' menyesatkan: layar sukses memakainya untuk membedakan
// 'Akun terverifikasi' vs 'gagal kirim', padahal sukses layar OTP = terverifikasi.
const otpVerified = ref(false)
const showPassword = ref(false)
const showConfirmPassword = ref(false)
const createError = ref('')
const createForm = reactive({
  full_name: '',
  email: '',
  password: '',
  confirm_password: '',
  send_otp: true,
})

// Meter kekuatan password — sama seperti halaman daftar akun
const passwordStrength = computed(() => {
  const p = createForm.password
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

const canSubmitCreate = computed(() =>
  createForm.full_name.trim().length > 0 &&
  createForm.email.trim().length > 0 &&
  createForm.password.length >= 8 &&
  createForm.password === createForm.confirm_password &&
  !creating.value)

// OTP state
const localOtp = ref('')
const verifyingOtp = ref(false)
const otpError = ref('')
const resendCooldown = ref(0)
const resendInterval = ref<ReturnType<typeof setInterval> | null>(null)

// Rate limit (429) — countdown global dari header Retry-After backend
const { isBlocked: otpBlocked, secondsLeft: otpBlockedSeconds, retryMessage: otpRetryMessage, handleRateLimitError } = useRetryCountdown()

function startResendCooldown(seconds = 60) {
  resendCooldown.value = seconds
  if (resendInterval.value) clearInterval(resendInterval.value)
  resendInterval.value = setInterval(() => {
    resendCooldown.value--
    if (resendCooldown.value <= 0) {
      if (resendInterval.value) clearInterval(resendInterval.value)
      resendInterval.value = null
    }
  }, 1000)
}

function openCreate() {
  createForm.full_name = ''
  createForm.email = ''
  createForm.password = ''
  createForm.confirm_password = ''
  createForm.send_otp = true
  createError.value = ''
  createStep.value = 'form'
  localOtp.value = ''
  otpError.value = ''
  otpVerified.value = false
  createOpen.value = true
}

function closeCreate() {
  createOpen.value = false
  if (resendInterval.value) clearInterval(resendInterval.value)
}

function backToForm() {
  createStep.value = 'form'
  localOtp.value = ''
  otpError.value = ''
}

async function submitCreate() {
  createError.value = ''
  if (!canSubmitCreate.value) {
    createError.value = 'Lengkapi semua field. Password minimal 8 karakter dan konfirmasi harus cocok.'
    return
  }
  creating.value = true
  createError.value = ''
  const res = await createUserByAdmin({
    email: createForm.email.trim(),
    password: createForm.password,
    full_name: createForm.full_name.trim(),
    send_otp: createForm.send_otp,
  })
  creating.value = false
  if (res.ok) {
    if (res.otp_sent) {
      // OTP terkirim (akun baru ATAU lanjutan akun belum-terverifikasi)
      otpVerified.value = false
      createStep.value = 'otp'
      localOtp.value = ''
      otpError.value = ''
      startResendCooldown(60)
      if ((res as any).resumed) {
        showToast('Email sudah terdaftar (belum verifikasi) — kode baru dikirim', 'info')
      }
    } else if (!createForm.send_otp) {
      // Admin sengaja tidak meminta OTP — akun valid, verifikasi via Lupa Password
      otpVerified.value = false
      createStep.value = 'success'
      await load()
      showToast('Akun dibuat tanpa verifikasi email. User dapat verifikasi mandiri via Lupa Password.', 'info')
    } else {
      // OTP diminta tapi gagal terkirim — akun ada, bisa lanjut via Lupa Password
      otpVerified.value = false
      createStep.value = 'success'
      await load()
      showToast('Akun dibuat, tetapi kode verifikasi gagal dikirim. User dapat verifikasi mandiri via Lupa Password.', 'error')
    }
  } else if (res.rate_limited) {
    createError.value = res.message || 'Terlalu banyak percobaan. Tunggu beberapa saat lalu coba lagi.'
  } else {
    createError.value = 'Gagal membuat akun — email mungkin sudah terdaftar (sudah terverifikasi) atau password ditolak.'
  }
}

async function handleVerifyOtp() {
  if (localOtp.value.length !== 6 || verifyingOtp.value) return
  verifyingOtp.value = true
  otpError.value = ''
  const ok = await verifyUserOtp(createForm.email.trim(), localOtp.value)
  verifyingOtp.value = false
  if (ok) {
    otpVerified.value = true
    createStep.value = 'success'
    await load()
  } else {
    // Kalau 429, countdown global sudah dimulai oleh verifyUserOtp — tampilkan chip
    otpError.value = otpBlocked.value
      ? otpRetryMessage.value
      : 'Kode OTP tidak valid atau telah kedaluwarsa.'
    localOtp.value = ''
  }
}

function handleOtpComplete(code: string) {
  localOtp.value = code
  handleVerifyOtp()
}

async function handleResendOtp() {
  if (resendCooldown.value > 0 || otpBlocked.value) return
  const ok = await resendUserOtp(createForm.email.trim())
  if (ok) startResendCooldown(60)
}

function getInitials(name: string | null, email: string | null): string {
  const source = name || email || '?'
  return source
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(s => s[0]!.toUpperCase())
    .join('')
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}

function getProviderLabel(provider: string | null): string {
  switch (provider) {
    case 'google': return 'Google'
    case 'email': return 'Email'
    default: return provider || '-'
  }
}

async function confirmRoleChange() {
  if (!roleTarget.value) return
  changingRole.value = true
  const target = roleTarget.value
  // Promote: user → admin. Demote: admin/super_admin → user biasa.
  const newRole = target.role === 'user' ? 'admin' : 'user'
  const ok = await setUserRole(target.user_id, newRole)
  changingRole.value = false
  if (ok) {
    showToast(
      `${target.full_name || target.email} sekarang ${newRole === 'admin' ? 'admin' : 'user biasa'}`,
      'success'
    )
    roleTarget.value = null
    await load()
  }
}
</script>

<template>
  <div class="p-4 lg:p-8 max-w-5xl mx-auto">
    <!-- Header -->
    <div class="flex items-start justify-between gap-3 mb-6">
      <div>
        <h1 class="text-xl font-display font-bold text-charcoal flex items-center gap-2">
          <Users :size="22" class="text-forest-600" />
          Pengguna
        </h1>
        <p class="text-sm text-gray-500 mt-1">
          {{ counts.total }} user terdaftar  •  {{ counts.super_admin }} super admin  •  {{ counts.admin }} admin  •  {{ counts.user }} user biasa
        </p>
      </div>
      <button
        v-if="isSuperAdmin"
        type="button"
        class="flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors shrink-0"
        @click="openCreate"
      >
        <UserPlus :size="15" />
        <span class="hidden sm:inline">Tambah Pengguna</span>
      </button>
    </div>

    <!-- Search + Filter -->
    <div class="flex flex-col sm:flex-row gap-3 mb-5">
      <div class="relative flex-1">
        <Search :size="15" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          v-model="search"
          type="text"
          placeholder="Cari nama atau email..."
          class="w-full pl-9 pr-3 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
        />
      </div>
      <div class="inline-flex items-center gap-1 p-1 bg-gray-100 rounded-xl self-start">
        <button
          v-for="f in [
            { key: 'all' as const, label: 'Semua' },
            { key: 'super_admin' as const, label: 'Super Admin' },
            { key: 'admin' as const, label: 'Admin' },
            { key: 'user' as const, label: 'User biasa' },
          ]"
          :key="f.key"
          type="button"
          class="px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all"
          :class="roleFilter === f.key ? 'bg-white text-forest-700 shadow-sm' : 'text-gray-500 hover:text-gray-700'"
          @click="roleFilter = f.key"
        >
          {{ f.label }}
        </button>
      </div>
      <select
        v-model="providerFilter"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
      >
        <option value="">Semua Provider</option>
        <option value="email">Email</option>
        <option value="google">Google</option>
      </select>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-20">
      <Loader2 :size="24" class="text-forest-500 animate-spin" />
    </div>

    <!-- Gagal memuat (backend/database) -->
    <div v-else-if="loadError" class="flex flex-col items-center justify-center py-20 text-center">
      <div class="w-16 h-16 bg-red-50 rounded-2xl flex items-center justify-center mb-4">
        <Users :size="28" class="text-red-300" />
      </div>
      <h3 class="text-sm font-bold text-gray-700 mb-1">Daftar pengguna tidak bisa dimuat</h3>
      <p class="text-xs text-gray-500 max-w-xs">{{ loadError }}</p>
      <button
        type="button"
        class="mt-4 flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors"
        @click="load"
      >
        <RefreshCw :size="14" />
        Coba lagi
      </button>
    </div>

    <!-- Empty -->
    <div v-else-if="filtered.length === 0" class="flex flex-col items-center justify-center py-20">
      <div class="w-16 h-16 bg-gray-100 rounded-2xl flex items-center justify-center mb-4">
        <Users :size="28" class="text-gray-300" />
      </div>
      <h3 class="text-sm font-bold text-gray-700 mb-1">Tidak ada pengguna</h3>
      <p class="text-xs text-gray-500">Coba ubah kata kunci pencarian atau filter.</p>
    </div>

    <!-- User list -->
    <div v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      <div class="divide-y divide-gray-50">
        <div
          v-for="u in filtered"
          :key="u.user_id"
          class="px-4 lg:px-5 py-3.5 flex items-center gap-3 hover:bg-gray-50/50 transition-colors"
        >
          <!-- Avatar -->
          <div
            class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 font-bold text-xs"
            :class="u.role === 'admin' || u.role === 'super_admin' ? 'bg-amber-100 text-amber-700' : 'bg-forest-50 text-forest-700'"
          >
            {{ getInitials(u.full_name, u.email) }}
          </div>

          <!-- Info -->
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 flex-wrap">
              <p class="text-sm font-semibold text-gray-900 truncate">
                {{ u.full_name || 'Tanpa Nama' }}
              </p>
              <span
                v-if="u.role === 'super_admin'"
                class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-forest-600 text-white"
              >
                <Crown :size="9" />
                Super Admin
              </span>
              <span
                v-else-if="u.role === 'admin'"
                class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-700"
              >
                <ShieldCheck :size="9" />
                Admin
              </span>
              <span
                v-if="u.user_id === currentUserId"
                class="inline-flex items-center px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-forest-100 text-forest-700"
              >
                Anda
              </span>
            </div>
            <div class="flex items-center gap-2 mt-0.5 text-[11px] text-gray-400 flex-wrap">
              <span class="truncate">{{ u.email || '-' }}</span>
              <span class="text-gray-300">•</span>
              <span>{{ getProviderLabel(u.auth_provider) }}</span>
              <span class="text-gray-300">•</span>
              <span>Daftar {{ formatDate(u.created_at) }}</span>
            </div>
          </div>

          <!-- Role action -->
          <button
            v-if="u.user_id !== currentUserId && canManageRole(u)"
            type="button"
            class="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold transition-colors shrink-0"
            :class="u.role !== 'user'
              ? 'text-gray-500 hover:bg-gray-100 hover:text-gray-700'
              : 'text-amber-600 hover:bg-amber-50'"
            :title="u.role !== 'user' ? `Cabut role ${getRoleLabel(u.role)}` : 'Jadikan admin'"
            @click="roleTarget = u"
          >
            <ShieldOff v-if="u.role !== 'user'" :size="14" />
            <ShieldCheck v-else :size="14" />
            <span class="hidden sm:inline">{{ u.role !== 'user' ? 'Cabut Admin' : 'Jadikan Admin' }}</span>
          </button>
          <span v-else-if="u.user_id === currentUserId" class="text-[10px] font-semibold text-gray-300 shrink-0 px-3">Akun sendiri</span>
          <span v-else-if="!canManageRole(u)" class="text-[10px] font-medium text-gray-300 shrink-0 px-3" title="Hanya Super Admin lain yang dapat mengubah akun ini">🔒</span>
        </div>
      </div>
    </div>

    <!-- Role change confirmation -->
    <ConfirmDialog
      :open="!!roleTarget"
      :title="roleTarget?.role !== 'user' ? 'Cabut Role Admin?' : 'Jadikan Admin?'"
      :message="roleTarget?.role !== 'user'
        ? `${roleTarget?.full_name || roleTarget?.email} akan kehilangan akses ke Admin CMS.`
        : `${roleTarget?.full_name || roleTarget?.email} akan mendapat akses penuh ke Admin CMS (kelola artikel, tanaman, tugas, pengumuman, dan role user lain).`"
      :confirm-text="roleTarget?.role !== 'user' ? 'Ya, Cabut' : 'Ya, Jadikan Admin'"
      :loading="changingRole"
      @confirm="confirmRoleChange"
      @cancel="roleTarget = null"
    />

    <!-- Tambah Pengguna (super_admin only) -->
    <div
      v-if="createOpen"
      class="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="createOpen = false" />
      <div class="relative bg-white rounded-2xl shadow-xl w-full max-w-md max-h-[90vh] overflow-y-auto">
        <!-- Step 1: Form lengkap (samakan dengan daftar akun) -->
        <template v-if="createStep === 'form'">
          <div class="flex items-start justify-between p-5 pb-0">
            <div>
              <h2 class="text-lg font-display font-bold text-gray-900">Tambah Pengguna</h2>
              <p class="text-xs text-gray-500 mt-1">Daftar manual email + password (bukan Google) — sama seperti pendaftaran biasa.</p>
            </div>
            <button
              type="button"
              class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:bg-gray-100 transition-colors"
              @click="closeCreate"
            >
              <X :size="16" />
            </button>
          </div>

          <form class="p-5 space-y-4" @submit.prevent="submitCreate">
            <!-- Nama Lengkap -->
            <div>
              <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Nama Lengkap <span class="text-red-500">*</span></label>
              <div class="relative">
                <User :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  v-model="createForm.full_name"
                  type="text"
                  required
                  autocomplete="name"
                  placeholder="Masukkan nama lengkap"
                  class="w-full pl-10 pr-3.5 py-2.5 rounded-xl border-2 border-gray-200 text-sm focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100 transition-all"
                />
              </div>
            </div>
            <!-- Email -->
            <div>
              <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Email <span class="text-red-500">*</span></label>
              <div class="relative">
                <Mail :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  v-model="createForm.email"
                  type="email"
                  required
                  autocomplete="email"
                  placeholder="nama@email.com"
                  class="w-full pl-10 pr-3.5 py-2.5 rounded-xl border-2 border-gray-200 text-sm focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100 transition-all"
                />
              </div>
            </div>
            <!-- Password + meter kekuatan (sama seperti daftar akun) -->
            <div>
              <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Password <span class="text-red-500">*</span></label>
              <div class="relative">
                <Lock :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  v-model="createForm.password"
                  :type="showPassword ? 'text' : 'password'"
                  required
                  minlength="8"
                  autocomplete="new-password"
                  placeholder="Minimal 8 karakter"
                  class="w-full pl-10 pr-11 py-2.5 rounded-xl border-2 border-gray-200 text-sm focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100 transition-all"
                />
                <button
                  type="button"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                  :aria-label="showPassword ? 'Sembunyikan password' : 'Tampilkan password'"
                  @click="showPassword = !showPassword"
                >
                  <EyeOff v-if="showPassword" :size="15" />
                  <Eye v-else :size="15" />
                </button>
              </div>
              <div v-if="createForm.password.length > 0" class="mt-2 flex items-center gap-2">
                <div class="flex-1 flex gap-1">
                  <div
                    v-for="i in 5"
                    :key="i"
                    class="h-1 flex-1 rounded-full transition-colors"
                    :class="i <= passwordStrength.score
                      ? passwordStrength.score <= 1 ? 'bg-red-400' : passwordStrength.score <= 2 ? 'bg-amber-400' : 'bg-forest-500'
                      : 'bg-gray-200'"
                  />
                </div>
                <span :class="['text-[10px] font-semibold px-2 py-0.5 rounded-full', passwordStrength.color]">
                  {{ passwordStrength.label }}
                </span>
              </div>
            </div>
            <!-- Konfirmasi Password -->
            <div>
              <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Konfirmasi Password <span class="text-red-500">*</span></label>
              <div class="relative">
                <Lock :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  v-model="createForm.confirm_password"
                  :type="showConfirmPassword ? 'text' : 'password'"
                  required
                  autocomplete="new-password"
                  placeholder="Ulangi password"
                  class="w-full pl-10 pr-11 py-2.5 rounded-xl border-2 text-sm focus:outline-none focus:ring-2 focus:ring-forest-100 transition-all"
                  :class="createForm.confirm_password.length > 0 && createForm.confirm_password !== createForm.password
                    ? 'border-red-400 focus:border-red-500'
                    : 'border-gray-200 focus:border-forest-500'"
                />
                <button
                  type="button"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                  @click="showConfirmPassword = !showConfirmPassword"
                >
                  <EyeOff v-if="showConfirmPassword" :size="15" />
                  <Eye v-else :size="15" />
                </button>
              </div>
              <p
                v-if="createForm.confirm_password.length > 0 && createForm.confirm_password !== createForm.password"
                class="mt-1.5 text-xs text-red-600"
              >
                Password tidak cocok
              </p>
            </div>
            <label class="flex items-center gap-2.5 cursor-pointer">
              <input
                v-model="createForm.send_otp"
                type="checkbox"
                class="w-4 h-4 accent-forest-600 rounded"
              />
              <span class="text-xs text-gray-600">Kirim kode verifikasi (OTP) ke email user</span>
            </label>

            <p v-if="createError" class="text-xs text-red-600 bg-red-50 border border-red-100 rounded-xl px-3 py-2">
              {{ createError }}
            </p>

            <div class="flex items-center justify-end gap-2 pt-1">
              <button
                type="button"
                class="px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
                @click="closeCreate"
              >
                Batal
              </button>
              <button
                type="submit"
                :disabled="!canSubmitCreate"
                class="flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
              >
                <Loader2 v-if="creating" :size="14" class="animate-spin" />
                <UserPlus v-else :size="14" />
                {{ creating ? 'Membuat akun...' : 'Buat Akun' }}
              </button>
            </div>
          </form>
        </template>

        <!-- Step 2: Input kode OTP (samakan dengan halaman verifikasi daftar akun) -->
        <template v-else-if="createStep === 'otp'">
          <div class="p-5">
            <div class="text-center">
              <button
                type="button"
                class="inline-flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700 transition-colors mb-4"
                @click="backToForm"
              >
                <ChevronLeft :size="15" />
                Kembali
              </button>

              <div class="w-14 h-14 bg-forest-50 rounded-2xl flex items-center justify-center mx-auto mb-3">
                <ShieldCheck :size="26" class="text-forest-600" />
              </div>
              <h2 class="text-lg font-display font-bold text-gray-900">Verifikasi Email</h2>
              <p class="text-xs text-gray-500 mt-1.5">
                Masukkan kode 6 digit yang dikirim ke
                <span class="font-semibold text-gray-700">{{ createForm.email }}</span>
              </p>
            </div>

            <form class="mt-5" @submit.prevent="handleVerifyOtp">
              <div class="space-y-4">
                <AppOtpInput
                  v-model="localOtp"
                  :error="otpError || undefined"
                  :disabled="verifyingOtp"
                  :auto-focus="true"
                  @complete="handleOtpComplete"
                />

                <div
                  v-if="otpError"
                  class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                  role="alert"
                >
                  <ShieldCheck :size="14" class="text-red-500 mt-0.5 shrink-0" />
                  <p class="text-xs text-red-700">{{ otpError }}</p>
                </div>

                <!-- Rate limit countdown (dari header Retry-After) -->
                <div
                  v-if="otpBlocked"
                  class="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-xl"
                  role="status"
                  aria-live="polite"
                >
                  <Timer :size="14" class="text-amber-600 shrink-0" />
                  <p class="text-xs text-amber-700 font-medium">{{ otpRetryMessage }}</p>
                </div>

                <button
                  type="submit"
                  :disabled="localOtp.length !== 6 || verifyingOtp || otpBlocked"
                  class="w-full flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Loader2 v-if="verifyingOtp" :size="15" class="animate-spin" />
                  <ArrowRight v-else :size="15" />
                  {{ verifyingOtp ? 'Memverifikasi...' : 'Verifikasi' }}
                </button>
              </div>
            </form>

            <!-- Kirim ulang -->
            <div class="mt-4 text-center">
              <p class="text-xs text-gray-500 mb-1.5">Tidak menerima kode?</p>
              <button
                type="button"
                :disabled="resendCooldown > 0 || verifyingOtp || otpBlocked"
                class="inline-flex items-center gap-1.5 text-xs font-semibold text-forest-600 hover:text-forest-500 transition-colors disabled:opacity-50 disabled:cursor-not-allowed disabled:text-gray-400"
                @click="handleResendOtp"
              >
                <Send :size="12" />
                <span v-if="otpBlocked">Tunggu {{ otpBlockedSeconds }} detik (batas percobaan)</span>
                <span v-else-if="resendCooldown > 0">Kirim ulang dalam {{ resendCooldown }} detik</span>
                <span v-else>Kirim ulang kode</span>
              </button>
            </div>
          </div>
        </template>

        <!-- Step 3: Sukses -->
        <template v-else>
          <div class="p-6 text-center">
            <div class="w-14 h-14 rounded-2xl bg-forest-50 flex items-center justify-center mx-auto mb-4">
              <MailCheck :size="26" class="text-forest-600" />
            </div>
            <h2 class="text-lg font-display font-bold text-gray-900">
              {{ otpVerified ? 'Akun terverifikasi!' : 'Akun berhasil dibuat!' }}
            </h2>
            <p class="text-sm text-gray-500 mt-2 leading-relaxed">
              {{ otpVerified
                ? `Email ${createForm.email} telah terverifikasi. User sudah bisa login dengan email & password yang Anda buat.`
                : `Akun untuk ${createForm.email} dibuat, tetapi belum terverifikasi. User dapat memverifikasi mandiri melalui "Lupa Password" di halaman login, atau Super Admin dapat mengulang Tambah Pengguna dengan email yang sama untuk mengirim ulang kode.` }}
            </p>
            <button
              type="button"
              class="mt-5 w-full px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors"
              @click="closeCreate"
            >
              Selesai
            </button>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>
