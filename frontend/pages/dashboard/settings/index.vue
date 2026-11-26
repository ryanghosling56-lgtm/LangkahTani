<script setup lang="ts">
/**
 * Pengaturan - User profile settings with photo upload via user_profiles table
 */
import {
  User,
  Camera,
  Save,
  Loader2,
  Mail,
  Calendar,
  Shield,
  Bell,
  LogOut,
  Check,
  AlertCircle,
  Key,
  Globe,
  RefreshCw,
  Lock,
  Eye,
  EyeOff,
  Smartphone,
  Trash2,
  Copy,
  ChevronDown,
  Compass,
  Star,
} from '@lucide/vue'
import type { UserProfile } from '~/types/database.types'

definePageMeta({
  layout: 'dashboard',
  middleware: 'auth',
})

useHead({ title: 'Pengaturan - LangkahTani' })

const client = useSupabaseClient<any>()
const { logout } = useAuth()
// CATATAN: checkOnboardingStatus tidak dipakai lagi di halaman ini —
// Pengaturan bebas diakses tanpa onboarding selesai (lihat onMounted).
const { updateProfile, profileState } = useUserProfile()

const user = useSupabaseUser()

const authChecked = ref(false)
const currentUserId = ref<string | null>(null) // Use this instead of user.value?.id
const saving = ref(false)
const saveSuccess = ref(false)
const saveError = ref<string | null>(null)
const uploadLoading = ref(false)
const uploadError = ref<string | null>(null)
const avatarPreview = ref<string | null>(null)
const userIdCopied = ref(false)
const phoneError = ref<string | null>(null)

// [T27] Jalankan-ulang Tur Panduan dashboard (opsi dari Pengaturan,
// sesuai spesifikasi: tur bisa diulang lewat menu bantuan/pengaturan).
// requestRestart -> force-open saat tiba di /dashboard; tidak ada watcher
// auto-open di halaman ini (hanya komponen InteractiveTour yang memilikinya).
const tour = useInteractiveTour()
const { isOnboarded } = useOnboardingStatus()

function startInteractiveTour() {
  tour.requestRestart()
  navigateTo('/dashboard')
}

// [T31] Akses MANUAL form rating dari Pengaturan/Bantuan — tanpa syarat
// cooldown (keputusan duplikat/tunda tetap di backend saat submit).
const ratingFeedback = useRatingFeedback()

function openRatingForm() {
  ratingFeedback.openManual()
}

// ===== Telepon per negara: pilih kode negara (+62), isi nomor lokalnya =====
const COUNTRIES = [
  { code: 'ID', name: 'Indonesia', flag: '🇮🇩', dial_code: '+62', minLocal: 9, maxLocal: 13, example: '8123456789' },
  { code: 'MY', name: 'Malaysia', flag: '🇲🇾', dial_code: '+60', minLocal: 8, maxLocal: 11, example: '123456789' },
  { code: 'SG', name: 'Singapura', flag: '🇸🇬', dial_code: '+65', minLocal: 8, maxLocal: 10, example: '81234567' },
  { code: 'US', name: 'Amerika Serikat', flag: '🇺🇸', dial_code: '+1', minLocal: 10, maxLocal: 14, example: '4155551234' },
  { code: 'GB', name: 'Inggris', flag: '🇬🇧', dial_code: '+44', minLocal: 9, maxLocal: 12, example: '7400123456' },
  { code: 'SA', name: 'Arab Saudi', flag: '🇸🇦', dial_code: '+966', minLocal: 9, maxLocal: 12, example: '511234567' },
  { code: 'AE', name: 'Uni Emirat Arab', flag: '🇦🇪', dial_code: '+971', minLocal: 8, maxLocal: 11, example: '501234567' },
  { code: 'AU', name: 'Australia', flag: '🇦🇺', dial_code: '+61', minLocal: 9, maxLocal: 12, example: '412345678' },
]
type Country = (typeof COUNTRIES)[number]

const selectedCountry = ref<Country>(COUNTRIES[0]) // default Indonesia
const showCountryDropdown = ref(false)
const phoneCountryButton = ref<HTMLElement | null>(null)
// Nomor lokal TANPA kode negara, contoh: 81234567890
const localPhone = ref('')

// Nomor lengkap siap simpan: selalu diawali dial code, mis. "+6281234567890"
const fullPhone = computed(() => {
  const d = phoneDigitsOnly(localPhone.value)
  return d ? selectedCountry.value.dial_code + d : ''
})

function phoneDigitsOnly(local: string) {
  return (local || '').replace(/\D/g, '')
}

function toggleCountryDropdown() {
  showCountryDropdown.value = !showCountryDropdown.value
}

function onSelectCountry(c: Country) {
  if (c.code !== selectedCountry.value.code) {
    selectedCountry.value = c
    // Normalisasi nomor lama: buang 0 di awal & batasi panjang sesuai negara baru
    localPhone.value = phoneDigitsOnly(localPhone.value).replace(/^0+/, '').slice(0, c.maxLocal)
  }
  showCountryDropdown.value = false
  validatePhone()
}

function onPhoneCountryKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') showCountryDropdown.value = false
}

function onClickOutsidePhoneCountry(e: MouseEvent) {
  if (!showCountryDropdown.value) return
  const t = e.target as HTMLElement
  const el = phoneCountryButton.value
  if (el && el.contains(t)) return
  if (t.closest && t.closest('[data-phone-country-menu]')) return
  showCountryDropdown.value = false
}
onMounted(() => document.addEventListener('click', onClickOutsidePhoneCountry))
onUnmounted(() => document.removeEventListener('click', onClickOutsidePhoneCountry))

// Isi state dari nomor tersimpan (mendukung "+62...", "08...", "8...", kosong)
function syncFromFullPhone(full: string) {
  const raw = (full || '').trim().replace(/[\s-]/g, '')
  if (!raw) {
    localPhone.value = ''
    return
  }
  const m = raw.match(/^\+(\d+)/)
  if (m) {
    const digits = m[1]
    // Cocokkan dial code terpanjang (mis. +1 vs +971)
    const match = COUNTRIES
      .map((c) => ({ c, d: c.dial_code.replace('+', '') }))
      .filter(({ d }) => digits.startsWith(d))
      .sort((a, b) => b.d.length - a.d.length)[0]
    if (match) {
      selectedCountry.value = match.c
      localPhone.value = digits.slice(match.d.length).replace(/^0+/, '')
      return
    }
  }
  // Tanpa "+": anggap nomor lokal negara terpilih (mis. "0812..." atau "812...")
  localPhone.value = raw.replace(/\D/g, '').replace(/^0+/, '')
}

// Profile from user_profiles table
const userProfile = ref<UserProfile | null>(null)

// Password change
const showProfileSection = ref(true) // Open by default
const showPasswordSection = ref(false)
const showNotifSection = ref(false)
const showLoginSection = ref(false)
const showAccountSection = ref(false)
const passwordForm = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
})
const showCurrentPassword = ref(false)
const passwordLoading = ref(false)
const passwordSuccess = ref(false)
const passwordError = ref<string | null>(null)
const showNewPassword = ref(false)
const showConfirmPassword = ref(false)

// Notifications
const notificationsEnabled = ref(true)
const taskReminderEnabled = ref(true)
const weatherAlertEnabled = ref(true)

// Auth methods (a user can be linked to multiple providers, e.g. email + Google)
const authMethod = ref<string>('email')
const authProvider = ref<string>('')
const authMethods = ref<string[]>([])
const hasEmailIdentity = computed(() => authMethods.value.includes('email'))
const primaryAuthMethod = computed(() => authMethods.value[0] || authMethod.value)

// Form data
const form = reactive({
  username: '',
  fullName: '',
  email: '',
  phone: '',
  location: '',
  latitude: null as number | null,
  longitude: null as number | null,
})

// Location map component state
const locationName = ref('')

// User display
const userName = ref('')

// Initialize userName from profile/auth
function initUserName() {
  userName.value =
    userProfile.value?.username
    || userProfile.value?.full_name
    || user.value?.user_metadata?.full_name
    || user.value?.user_metadata?.name
    || user.value?.email?.split('@')[0]
    || 'Petani'
}

const userInitials = computed(() => {
  const name = userName.value
  return name.split(' ').map((n: string) => n[0]).join('').substring(0, 2).toUpperCase()
})

const avatarUrl = computed(() => {
  // If user explicitly deleted avatar, show nothing (initials)
  if (profileState.value.avatarDeleted) return null
  // Priority: local preview > user_profiles.avatar_url > Google OAuth avatar > null
  if (avatarPreview.value) return avatarPreview.value
  if (userProfile.value?.avatar_url) return userProfile.value.avatar_url
  // Google OAuth avatar — HANYA untuk akun yang primary login-nya Google;
  // akun email yang kebetulan pernah link Google jangan pakai foto huruf
  // default Google (kotak teal/biru) — biarkan fallback ke inisial hijau
  const primaryProvider = (user.value?.app_metadata as any)?.provider
  if (primaryProvider === 'google' && user.value?.user_metadata?.avatar_url) return user.value.user_metadata.avatar_url
  return null
})

const isEmailUser = computed(() => hasEmailIdentity.value || authMethod.value === 'email')

const memberSince = ref('-')

// Get registration date from auth session
async function fetchMemberSince() {
  try {
    const { data: { session } } = await client.auth.getSession()
    // created_at is available in the user object from session
    const dateStr = session?.user?.created_at
    if (dateStr) {
      memberSince.value = new Date(dateStr).toLocaleDateString('id-ID', {
        day: 'numeric', month: 'long', year: 'numeric'
      })
    }
  } catch {
    // Fallback: try to get from user_metadata or leave as '-'
  }
}

onMounted(async () => {
  const { data: { session } } = await client.auth.getSession()
  if (!session?.user?.id) { await navigateTo('/auth'); return }

  // CATATAN (revisi gerbang onboarding): Pengaturan TIDAK dikunci onboarding —
  // cukup auth + login (sama seperti Pengetahuan & Chat AI), supaya user
  // yang belum/menunda onboarding tetap bisa mengatur profil & akunnya.
  // Redirect ke /onboarding yang dulu ada di sini dihapus karena membuat
  // user tidak bisa memodifikasi akun tanpa menyelesaikan onboarding.

  const userId = session.user.id
  currentUserId.value = userId // Store userId for use in functions

  // Detect all connected auth methods (email, google, etc.)
  const identities = session.user.identities || []
  if (identities.length > 0) {
    authMethods.value = identities
      .map((i: any) => (i.provider === 'email' ? 'email' : i.provider))
      .filter((v: string, idx: number, arr: string[]) => arr.indexOf(v) === idx)
    authProvider.value = authMethods.value[0] || 'email'
    authMethod.value = authMethods.value.includes('email') ? 'email' : (authMethods.value[0] || 'email')
  }

  // Fetch or create profile from user_profiles table
  await fetchOrCreateProfile(userId)

  // Initialize display name
  initUserName()

  // Get registration date
  await fetchMemberSince()

  // Populate form from user_profiles
  const profile = userProfile.value
  if (profile) {
    form.username = profile.username || ''
    form.fullName = profile.full_name || ''
    form.email = profile.email || session.user.email || ''
    syncFromFullPhone(profile.phone || '')
    form.location = profile.location || ''
    form.latitude = profile.latitude || null
    form.longitude = profile.longitude || null
    locationName.value = profile.location || ''
  } else {
    // Fallback to auth metadata
    const meta = session.user.user_metadata || {}
    form.username = meta.username || meta.full_name || meta.name || ''
    form.fullName = meta.full_name || meta.name || meta.fullName || ''
    form.email = session.user.email || ''
    syncFromFullPhone(meta.phone || '')
    form.location = meta.location || ''
    locationName.value = meta.location || ''
  }

  // Load notification preferences
  notificationsEnabled.value = localStorage.getItem('lt_notif_enabled') !== 'false'
  taskReminderEnabled.value = localStorage.getItem('lt_task_reminder') !== 'false'
  weatherAlertEnabled.value = localStorage.getItem('lt_weather_alert') !== 'false'

  authChecked.value = true
})

/**
 * Fetch existing profile or create one from auth data
 */
async function fetchOrCreateProfile(userId: string) {
  // Try to fetch existing
  const { data: existing, error: fetchError } = await client
    .from('user_profiles')
    .select('*')
    .eq('user_id', userId)
    .limit(1)
    .maybeSingle()

  if (fetchError) {
    console.warn('[LangkahTani] Fetch profile error:', fetchError.message)
  }

  if (existing) {
    userProfile.value = existing as UserProfile
    return
  }

  // Create new profile from auth data
  const meta = user.value?.user_metadata || {}
  const provider = authProvider.value || 'email'

  const newProfile = {
    user_id: userId,
    username: meta.username || meta.full_name || meta.name || '',
    full_name: meta.full_name || meta.name || meta.fullName || '',
    avatar_url: meta.avatar_url || '',
    phone: meta.phone || '',
    location: meta.location || '',
    latitude: meta.latitude || null,
    longitude: meta.longitude || null,
    auth_provider: provider,
    email: user.value?.email || '',
  }

  const { data: saved, error: createErr } = await client
    .from('user_profiles')
    .insert(newProfile)
    .select()
    .single()

  if (createErr) {
    console.warn('[LangkahTani] Create profile error:', createErr.message)
    return
  }

  userProfile.value = saved as UserProfile
}

// Avatar upload
const avatarInput = ref<HTMLInputElement | null>(null)

function triggerAvatarUpload() {
  avatarInput.value?.click()
}

async function handleAvatarChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  const userId = currentUserId.value
  console.log('[LangkahTani] Avatar file selected:', file?.name, file?.type, file?.size, 'userId:', userId)

  if (!file || !userId) {
    console.warn('[LangkahTani] Avatar: no file or no user id, file:', !!file, 'userId:', userId)
    return
  }

  uploadError.value = null

  // Validate file type
  const validTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']
  if (!validTypes.includes(file.type)) {
    uploadError.value = 'Format file tidak didukung. Gunakan JPG, PNG, atau WebP.'
    input.value = ''
    return
  }

  // Validate file size (max 5MB)
  const MAX_SIZE = 5 * 1024 * 1024
  if (file.size > MAX_SIZE) {
    const sizeMB = (file.size / (1024 * 1024)).toFixed(1)
    uploadError.value = `Ukuran foto terlalu besar (${sizeMB} MB). Maksimal 5 MB.`
    input.value = ''
    return
  }

  uploadLoading.value = true

  // Set local preview immediately
  const localPreview = URL.createObjectURL(file)
  avatarPreview.value = localPreview
  console.log('[LangkahTani] Local preview set')

  try {
    // Upload to Supabase Storage
    const fileExt = file.name.split('.').pop() || 'jpg'
    const fileName = `${userId}/${Date.now()}.${fileExt}`
    console.log('[LangkahTani] Uploading to avatars:', fileName, 'size:', file.size)

    const { data: uploadData, error: uploadErr } = await client.storage
      .from('avatars')
      .upload(fileName, file, {
        contentType: file.type || 'image/jpeg',
        upsert: true,
      })

    if (uploadErr) {
      console.error('[LangkahTani] Storage upload error:', uploadErr)
      // Keep the local preview so user sees something
      uploadError.value = 'Gagal upload ke server: ' + uploadErr.message
      uploadLoading.value = false
      input.value = ''
      return
    }

    console.log('[LangkahTani] Storage upload success:', uploadData)

    // Get public URL
    const { data: urlData } = client.storage.from('avatars').getPublicUrl(fileName)
    const publicUrl = urlData.publicUrl
    console.log('[LangkahTani] Public URL:', publicUrl)

    // Replace blob preview with real URL
    avatarPreview.value = publicUrl
    URL.revokeObjectURL(localPreview)

    // 1. Save to user_profiles table
    console.log('[LangkahTani] Saving to user_profiles...')
    const { error: profileErr } = await client
      .from('user_profiles')
      .upsert({
        user_id: userId,
        avatar_url: publicUrl,
      }, { onConflict: 'user_id' })

    if (profileErr) {
      console.warn('[LangkahTani] user_profiles save failed:', profileErr.message)
    } else {
      console.log('[LangkahTani] user_profiles updated with avatar URL')
    }

    // 2. Save to auth metadata (most reliable for refresh)
    console.log('[LangkahTani] Saving to auth metadata...')
    const { error: metaErr } = await client.auth.updateUser({ data: { avatar_url: publicUrl } })
    if (metaErr) {
      console.error('[LangkahTani] Auth metadata save error:', metaErr)
    } else {
      console.log('[LangkahTani] Auth metadata updated with avatar')
    }

    // 3. CRITICAL: Refresh user data so useSupabaseUser() picks up new metadata
    await client.auth.getUser()
    console.log('[LangkahTani] User data refreshed after avatar save')

    // 4. Update local state
    if (userProfile.value) {
      userProfile.value = { ...userProfile.value, avatar_url: publicUrl }
    }

    // 5. Sync with layout header immediately
    updateProfile({ avatarUrl: publicUrl, avatarDeleted: false })

    console.log('[LangkahTani] Avatar upload + save complete!')
  } catch (err: any) {
    console.error('[LangkahTani] Avatar exception:', err)
    uploadError.value = 'Terjadi kesalahan: ' + (err?.message || 'Unknown error')
  } finally {
    uploadLoading.value = false
    input.value = ''
  }
}

// Delete avatar confirmation
const showDeleteAvatarConfirm = ref(false)

function confirmDeleteAvatar() {
  showDeleteAvatarConfirm.value = true
}

// Delete avatar photo
async function deleteAvatar() {
  showDeleteAvatarConfirm.value = false
  if (!currentUserId.value || !avatarUrl.value) return

  try {
    // Delete from avatars storage bucket
    const { data: files } = await client.storage.from('avatars').list(currentUserId.value)
    if (files && files.length > 0) {
      const filePaths = files.map(f => `${currentUserId.value}/${f.name}`)
      await client.storage.from('avatars').remove(filePaths)
      console.log('[LangkahTani] Deleted avatar files:', filePaths)
    }

    // Clear avatar_url in user_profiles
    await client
      .from('user_profiles')
      .upsert({ user_id: currentUserId.value, avatar_url: '' }, { onConflict: 'user_id' })

    // Clear in auth metadata
    await client.auth.updateUser({ data: { avatar_url: '' } })

    // Clear local state
    avatarPreview.value = null
    if (userProfile.value) {
      userProfile.value = { ...userProfile.value, avatar_url: null }
    }

    // Sync with layout - mark as explicitly deleted
    updateProfile({ avatarUrl: null, avatarDeleted: true })

    // Refresh user data
    await client.auth.getUser()

    console.log('[LangkahTani] Avatar deleted successfully')
  } catch (e) {
    console.error('[LangkahTani] Delete avatar error:', e)
  }
}

// Filter input aktif: hanya angka, tanpa 0 di awal (kode negara ada di tombol)
function formatPhoneInput() {
  localPhone.value = phoneDigitsOnly(localPhone.value).replace(/^0+/, '')
  if (localPhone.value.length > selectedCountry.value.maxLocal) {
    localPhone.value = localPhone.value.slice(0, selectedCountry.value.maxLocal)
  }
  validatePhone()
}

function validatePhone(): boolean {
  const d = phoneDigitsOnly(localPhone.value)
  if (!d) {
    phoneError.value = null
    return true // Optional field
  }
  if (d.length < selectedCountry.value.minLocal) {
    phoneError.value = `Minimal ${selectedCountry.value.minLocal} digit setelah kode negara ${selectedCountry.value.dial_code}`
    return false
  }
  if (d.length > selectedCountry.value.maxLocal) {
    phoneError.value = `Maksimal ${selectedCountry.value.maxLocal} digit setelah kode negara ${selectedCountry.value.dial_code}`
    return false
  }
  phoneError.value = null
  return true
}

// Sync location from map component events
function onLatUpdate(val: number | null) {
  form.latitude = val
}
function onLngUpdate(val: number | null) {
  form.longitude = val
}
function onLocationNameUpdate(name: string) {
  locationName.value = name
  form.location = name
}

// Copy user ID to clipboard
async function copyUserId() {
  if (!currentUserId.value) return
  try {
    await navigator.clipboard.writeText(currentUserId.value)
    userIdCopied.value = true
    setTimeout(() => { userIdCopied.value = false }, 2000)
  } catch {
    // Fallback for older browsers
    const textarea = document.createElement('textarea')
    textarea.value = currentUserId.value!
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
    userIdCopied.value = true
    setTimeout(() => { userIdCopied.value = false }, 2000)
  }
}

// Save profile - try user_profiles table first, fallback to auth metadata
async function saveProfile() {
  if (!currentUserId.value) {
    console.warn('[LangkahTani] Save profile: no user id')
    return
  }
  saving.value = true
  saveSuccess.value = false
  saveError.value = null

  console.log('[LangkahTani] saveProfile called, user:', currentUserId.value)

  // Validate phone before saving
  if (!validatePhone()) {
    saving.value = false
    return
  }

  try {
    // Determine avatar URL
    let avatarUrlToSave = avatarPreview.value || userProfile.value?.avatar_url || ''
    if (avatarUrlToSave.startsWith('blob:')) {
      avatarUrlToSave = userProfile.value?.avatar_url || ''
    }

    // Sync location from map component
    form.location = locationName.value || form.location

    const profileData = {
      username: form.username || form.fullName || '',
      full_name: form.fullName,
      phone: fullPhone.value,
      location: form.location,
      latitude: form.latitude,
      longitude: form.longitude,
      avatar_url: avatarUrlToSave,
    }

    console.log('[LangkahTani] Saving profile data:', profileData)

    // Strategy 1: Upsert to user_profiles
    console.log('[LangkahTani] Attempting upsert to user_profiles...')
    const { data: upsertData, error: upsertError } = await client
      .from('user_profiles')
      .upsert({
        user_id: currentUserId.value,
        ...profileData,
      }, { onConflict: 'user_id' })
      .select()

    if (upsertError) {
      console.error('[LangkahTani] user_profiles upsert failed:', upsertError.code, upsertError.message)

      if (upsertError.code === '42P01' || upsertError.message?.includes('does not exist') || upsertError.message?.includes('relation')) {
        saveError.value = 'Tabel profil belum tersedia. Jalankan migration 009_create_user_profiles.sql di Supabase SQL Editor.'
      } else {
        saveError.value = 'Gagal menyimpan ke database: ' + (upsertError.message || 'Unknown error')
      }
    } else {
      console.log('[LangkahTani] Upsert success:', upsertData)
    }

    // Strategy 2: Always update auth metadata as backup
    console.log('[LangkahTani] Updating auth metadata...')
    const { error: metaError } = await client.auth.updateUser({
      data: {
        username: form.username || form.fullName || '',
        full_name: form.fullName,
        avatar_url: avatarUrlToSave,
        phone: fullPhone.value,
        location: form.location,
      },
    })
    if (metaError) {
      console.warn('[LangkahTani] Auth metadata update failed:', metaError.message)
    } else {
      console.log('[LangkahTani] Auth metadata updated')
    }

    // Refresh user data so header picks up new name/avatar
    await client.auth.getUser()

    // Update local state
    if (userProfile.value) {
      userProfile.value = { ...userProfile.value, ...profileData }
    } else {
      userProfile.value = {
        id: '',
        user_id: currentUserId.value,
        ...profileData,
        auth_provider: authMethod.value,
        email: form.email || user.value?.email || '',
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      } as UserProfile
    }

    userName.value = form.username || form.fullName || userName.value

    // Update shared profile state (so layout header updates)
    updateProfile({
      username: form.username || form.fullName || '',
      fullName: form.fullName,
      avatarUrl: avatarUrlToSave || null,
      avatarDeleted: false,
    })

    if (!saveError.value) {
      saveSuccess.value = true
      console.log('[LangkahTani] Profile saved successfully!')
      setTimeout(() => { saveSuccess.value = false }, 3000)
    }
  } catch (e: any) {
    console.error('[LangkahTani] Save profile exception:', e)
    saveError.value = 'Terjadi kesalahan: ' + (e?.message || 'Unknown error')
  } finally {
    saving.value = false
  }
}

// Password change - verify current password first, then update
async function changePassword() {
  if (!passwordForm.currentPassword || !passwordForm.newPassword || !passwordForm.confirmPassword) {
    passwordError.value = 'Semua field harus diisi'
    return
  }
  if (passwordForm.newPassword.length < 6) {
    passwordError.value = 'Password baru minimal 6 karakter'
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirmPassword) {
    passwordError.value = 'Konfirmasi password tidak cocok'
    return
  }
  if (passwordForm.currentPassword === passwordForm.newPassword) {
    passwordError.value = 'Password baru harus berbeda dari password lama'
    return
  }

  passwordLoading.value = true
  passwordError.value = null
  passwordSuccess.value = false

  try {
    // Step 1: Verify current password by signing in
    const email = user.value?.email
    if (!email) {
      passwordError.value = 'Email tidak ditemukan'
      return
    }

    console.log('[LangkahTani] Verifying current password...')
    const { error: signInError } = await client.auth.signInWithPassword({
      email,
      password: passwordForm.currentPassword,
    })

    if (signInError) {
      console.error('[LangkahTani] Current password verification failed:', signInError.message)
      passwordError.value = 'Password lama salah'
      return
    }

    // Step 2: Update to new password
    console.log('[LangkahTani] Current password verified, updating...')
    const { error } = await client.auth.updateUser({
      password: passwordForm.newPassword,
    })

    if (error) {
      passwordError.value = error.message
      return
    }

    passwordSuccess.value = true
    passwordForm.currentPassword = ''
    passwordForm.newPassword = ''
    passwordForm.confirmPassword = ''
    setTimeout(() => { passwordSuccess.value = false }, 3000)
  } catch (e: any) {
    passwordError.value = e?.message || 'Gagal mengubah password'
  } finally {
    passwordLoading.value = false
  }
}

// Notification toggles
function toggleNotifications() {
  notificationsEnabled.value = !notificationsEnabled.value
  localStorage.setItem('lt_notif_enabled', String(notificationsEnabled.value))
}

function toggleTaskReminder() {
  taskReminderEnabled.value = !taskReminderEnabled.value
  localStorage.setItem('lt_task_reminder', String(taskReminderEnabled.value))
}

function toggleWeatherAlert() {
  weatherAlertEnabled.value = !weatherAlertEnabled.value
  localStorage.setItem('lt_weather_alert', String(weatherAlertEnabled.value))
}

// Auth method display
const PROVIDER_LABELS: Record<string, string> = {
  email: 'Email / Password',
  google: 'Google',
  github: 'GitHub',
  facebook: 'Facebook',
  apple: 'Apple',
  phone: 'No. Telepon',
}

function providerLabel(provider: string) {
  return PROVIDER_LABELS[provider] || provider
}

function providerIcon(provider: string) {
  if (provider === 'google') return Globe
  if (provider === 'email') return Mail
  return Smartphone
}

const authMethodLabelList = computed(() =>
  authMethods.value.map(providerLabel).join(' + ')
)
</script>

<template>
  <div class="min-h-screen pb-20 lg:pb-8">
    <div class="max-w-2xl mx-auto px-4 lg:px-6 py-6 lg:py-8">

      <!-- Loading -->
      <div v-if="!authChecked" class="flex items-center justify-center py-24">
        <div class="text-center">
          <div class="w-12 h-12 bg-forest-50 rounded-xl flex items-center justify-center mx-auto mb-3">
            <Loader2 :size="24" class="text-forest-600 animate-spin" />
          </div>
          <p class="text-sm text-gray-500">Memuat pengaturan...</p>
        </div>
      </div>

      <!-- Content -->
      <template v-else>
        <!-- Header -->
        <div class="mb-6">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Pengaturan</h1>
          <p class="text-sm text-gray-500 mt-1">Kelola profil dan pengaturan akun Anda</p>
        </div>

        <!-- Shortcut: lanjutkan onboarding yang belum selesai (user yang pernah
             menekan "Lewati dulu"). Pengaturan sengaja TIDAK dikunci onboarding
             supaya titik ini jadi jalan tercepat melanjutkan. -->
        <div class="mb-4">
          <OnboardingNudge variant="card" />
        </div>

        <!-- Profile Card -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-4">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between hover:bg-gray-50/50 transition-colors"
            @click="showProfileSection = !showProfileSection"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-forest-50 rounded-lg flex items-center justify-center">
                <User :size="16" class="text-forest-600" />
              </div>
              <h2 class="text-sm font-bold text-gray-900">Profil Saya</h2>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-400 transition-transform duration-200" :class="showProfileSection ? 'rotate-180' : ''"><path d="m6 9 6 6 6-6"/></svg>
          </button>

          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[800px] opacity-100"
            leave-from-class="max-h-[800px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
          <div v-if="showProfileSection" class="overflow-hidden">
          <div class="p-5 border-t border-gray-50">
            <!-- Avatar -->
            <div class="flex items-center gap-4 mb-6">
              <div class="relative group">
                <!-- With photo -->
                <div
                  v-if="avatarUrl"
                  class="w-20 h-20 rounded-2xl overflow-hidden border-2 border-gray-200"
                >
                  <img :src="avatarUrl" alt="Avatar" class="w-full h-full object-cover" />
                </div>
                <!-- Without photo (initials) -->
                <div
                  v-else
                  class="w-20 h-20 bg-gradient-to-br from-forest-100 to-mint rounded-2xl flex items-center justify-center border-2 border-gray-200"
                >
                  <span class="text-xl font-bold text-forest-700">{{ userInitials }}</span>
                </div>

                <!-- Hover overlay: Delete photo (only when photo exists) -->
                <button
                  v-if="avatarUrl && !uploadLoading"
                  type="button"
                  class="absolute inset-0 bg-red-500/70 rounded-2xl flex flex-col items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity gap-1"
                  @click="confirmDeleteAvatar"
                >
                  <Trash2 :size="18" class="text-white" />
                  <span class="text-[10px] font-semibold text-white">Hapus</span>
                </button>

                <!-- Loading overlay -->
                <div
                  v-if="uploadLoading"
                  class="absolute inset-0 bg-black/40 rounded-2xl flex items-center justify-center"
                >
                  <Loader2 :size="20" class="text-white animate-spin" />
                </div>
              </div>

              <input
                ref="avatarInput"
                type="file"
                accept="image/*"
                class="hidden"
                @change="handleAvatarChange"
              />

              <!-- opsional loginMethods: <p v-if="authMethods.length > 0" class="text-[11px] text-gray-400 mt-0.5">
                  Login via {{ authMethodLabelList }}
                </p> -->

              <div>
                <p class="text-sm font-semibold text-gray-1000">{{ userName }}</p>
                <p class="text-xs text-gray-400 mt-0.5">{{ form.email }}</p>
                <button
                  type="button"
                  class="mt-2 text-xs font-medium text-forest-600 hover:text-forest-500 transition-colors"
                  @click="triggerAvatarUpload"
                >
                  {{ avatarUrl ? 'Ganti Foto' : 'Upload Foto' }}
                </button>
                <p v-if="uploadError" class="text-[10px] text-red-500 mt-1">{{ uploadError }}</p>
                <p v-if="uploadLoading" class="text-[10px] text-forest-600 mt-1 flex items-center gap-1">
                  <Loader2 :size="10" class="animate-spin" /> Mengupload...
                </p>
              </div>
            </div>

            <!-- Form -->
            <div class="space-y-4">
              <!-- Username -->
              <div>
                <label class="block text-xs font-medium text-gray-700 mb-1.5">Username Akun</label>
                <div class="relative">
                  <User :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                  <input
                    v-model="form.username"
                    type="text"
                    class="w-full pl-10 pr-4 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
                    placeholder="Username Anda"
                  />
                </div>
                <p class="text-[10px] text-gray-400 mt-1">Username ini ditampilkan di header, profil, dan dashboard.</p>
              </div>

              <!-- Full Name -->
              <div>
                <label class="block text-xs font-medium text-gray-700 mb-1.5">Nama Lengkap</label>
                <div class="relative">
                  <User :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                  <input
                    v-model="form.fullName"
                    type="text"
                    class="w-full pl-10 pr-4 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
                    placeholder="Nama lengkap Anda"
                  />
                </div>
              </div>

              <!-- Phone: pilih negara (+62) lalu isi nomor lokalnya -->
              <div>
                <label class="block text-xs font-medium text-gray-700 mb-1.5">Nomor Telepon</label>
                <div class="relative">
                  <div
                    class="flex items-stretch rounded-xl border bg-gray-50 overflow-hidden focus-within:bg-white transition-all"
                    :class="
                      phoneError
                        ? 'border-red-300 focus-within:ring-2 focus-within:ring-red-500 focus-within:border-red-500'
                        : 'border-gray-200 focus-within:ring-2 focus-within:ring-forest-500 focus-within:border-forest-500'
                    "
                  >
                    <!-- Kode negara -->
                    <button
                      ref="phoneCountryButton"
                      type="button"
                      class="shrink-0 flex items-center gap-1.5 pl-3.5 pr-2.5 text-sm text-gray-700 hover:bg-gray-100 focus:outline-none border-r border-gray-200"
                      aria-haspopup="listbox"
                      :aria-expanded="showCountryDropdown"
                      aria-label="Pilih kode negara"
                      @click="toggleCountryDropdown"
                      @keydown.esc="onPhoneCountryKeydown"
                    >
                      <span>{{ selectedCountry.flag }}</span>
                      <span class="font-medium">{{ selectedCountry.dial_code }}</span>
                      <ChevronDown :size="14" class="text-gray-400 transition-transform" :class="{ 'rotate-180': showCountryDropdown }" />
                    </button>
                    <!-- Nomor lokal -->
                    <div class="relative flex-1 flex items-center">
                      <input
                        v-model="localPhone"
                        type="tel"
                        inputmode="numeric"
                        autocomplete="tel-national"
                        class="w-full pl-4 pr-4 py-2.5 bg-transparent text-sm text-gray-900 focus:outline-none"
                        :placeholder="selectedCountry.example"
                        :aria-label="`Nomor telepon tanpa kode negara ${selectedCountry.dial_code}`"
                        @input="formatPhoneInput"
                        @keydown.esc="onPhoneCountryKeydown"
                      />
                    </div>
                  </div>
                  <!-- Dropdown pilih negara (di luar container overflow-hidden agar tidak terpotong) -->
                  <div
                    v-if="showCountryDropdown"
                    data-phone-country-menu
                    class="absolute z-30 left-0 top-full mt-1 w-64 max-h-64 overflow-y-auto bg-white border border-gray-200 rounded-xl shadow-lg py-1"
                    role="listbox"
                  >
                    <button
                      v-for="c in COUNTRIES"
                      :key="c.code"
                      type="button"
                      role="option"
                      :aria-selected="c.code === selectedCountry.code"
                      class="w-full flex items-center gap-2 px-3 py-2 text-sm"
                      :class="c.code === selectedCountry.code ? 'bg-forest-50 text-forest-700' : 'text-gray-700 hover:bg-gray-50'"
                      @click="onSelectCountry(c)"
                    >
                      <span>{{ c.flag }}</span>
                      <span class="flex-1 text-left">{{ c.name }}</span>
                      <span class="text-gray-500">{{ c.dial_code }}</span>
                    </button>
                  </div>
                  <p v-if="phoneError" class="text-[10px] text-red-500 mt-1 flex items-center gap-1">
                    <AlertCircle :size="10" />
                    {{ phoneError }}
                  </p>
                  <p v-else class="text-[10px] text-gray-400 mt-1">
                    Pilih kode negara, isi nomor tanpa kode negara — contoh {{ selectedCountry.flag }} {{ selectedCountry.dial_code }} {{ selectedCountry.example }}. Angka 0 di awal otomatis dihilangkan.
                  </p>
                </div>
              </div>

              <!-- Location with interactive map -->
              <div>
                <label class="block text-xs font-medium text-gray-700 mb-1.5">Lokasi</label>
                <ClientOnly>
                  <LocationMap
                    :latitude="form.latitude"
                    :longitude="form.longitude"
                    :location-name="locationName"
                    @lat-change="onLatUpdate"
                    @lng-change="onLngUpdate"
                    @name-change="onLocationNameUpdate"
                  />
                  <template #fallback>
                    <div class="h-[320px] bg-gray-100 rounded-xl flex items-center justify-center">
                      <Loader2 :size="20" class="text-forest-500 animate-spin" />
                    </div>
                  </template>
                </ClientOnly>
              </div>
            </div>

            <!-- Save button -->
            <div class="mt-6 space-y-2">
              <div v-if="saveError" class="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-xl">
                <AlertCircle :size="14" class="text-red-500 shrink-0" />
                <p class="text-xs text-red-700">{{ saveError }}</p>
              </div>
              <div v-if="saveSuccess" class="flex items-center gap-2 p-3 bg-emerald-50 border border-emerald-200 rounded-xl">
                <Check :size="14" class="text-emerald-500 shrink-0" />
                <p class="text-xs text-emerald-700">Profil berhasil disimpan!</p>
              </div>
              <button
                type="button"
                :disabled="saving"
                class="flex items-center gap-2 px-5 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50"
                @click="saveProfile"
              >
                <Loader2 v-if="saving" :size="16" class="animate-spin" />
                <Check v-else-if="saveSuccess" :size="16" />
                <Save v-else :size="16" />
                {{ saving ? 'Menyimpan...' : saveSuccess ? 'Tersimpan!' : 'Simpan Perubahan' }}
              </button>
            </div>
          </div>
          </div>
          </Transition>
        </div>

        <!-- Notifications -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-4">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between hover:bg-gray-50/50 transition-colors"
            @click="showNotifSection = !showNotifSection"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-blue-50 rounded-lg flex items-center justify-center">
                <Bell :size="16" class="text-blue-600" />
              </div>
              <h2 class="text-sm font-bold text-gray-900">Notifikasi</h2>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-400 transition-transform duration-200" :class="showNotifSection ? 'rotate-180' : ''"><path d="m6 9 6 6 6-6"/></svg>
          </button>

          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[600px] opacity-100"
            leave-from-class="max-h-[600px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
          <div v-if="showNotifSection" class="overflow-hidden">
          <div class="divide-y divide-gray-50 border-t border-gray-50">
            <!-- Master toggle -->
            <div class="px-5 py-3.5 flex items-center justify-between">
              <div>
                <p class="text-sm font-medium text-gray-900">Aktifkan Notifikasi</p>
                <p class="text-[11px] text-gray-400">Izinkan notifikasi dari LangkahTani</p>
              </div>
              <button
                type="button"
                class="w-10 h-6 rounded-full relative transition-colors"
                :class="notificationsEnabled ? 'bg-forest-500' : 'bg-gray-300'"
                @click="toggleNotifications"
              >
                <div
                  class="absolute top-1 w-4 h-4 bg-white rounded-full shadow-sm transition-all"
                  :class="notificationsEnabled ? 'left-5' : 'left-1'"
                />
              </button>
            </div>

            <!-- Task reminder -->
            <div class="px-5 py-3.5 flex items-center justify-between">
              <div>
                <p class="text-sm font-medium text-gray-900">Pengingat Tugas</p>
                <p class="text-[11px] text-gray-400">Ingatkan jika tugas belum dikerjakan</p>
              </div>
              <button
                type="button"
                class="w-10 h-6 rounded-full relative transition-colors"
                :class="taskReminderEnabled && notificationsEnabled ? 'bg-forest-500' : 'bg-gray-300'"
                :disabled="!notificationsEnabled"
                @click="toggleTaskReminder"
              >
                <div
                  class="absolute top-1 w-4 h-4 bg-white rounded-full shadow-sm transition-all"
                  :class="taskReminderEnabled && notificationsEnabled ? 'left-5' : 'left-1'"
                />
              </button>
            </div>

            <!-- Weather alert -->
            <div class="px-5 py-3.5 flex items-center justify-between">
              <div>
                <p class="text-sm font-medium text-gray-900">Peringatan Cuaca</p>
                <p class="text-[11px] text-gray-400">Peringatan saat cuaca tidak mendukung</p>
              </div>
              <button
                type="button"
                class="w-10 h-6 rounded-full relative transition-colors"
                :class="weatherAlertEnabled && notificationsEnabled ? 'bg-forest-500' : 'bg-gray-300'"
                :disabled="!notificationsEnabled"
                @click="toggleWeatherAlert"
              >
                <div
                  class="absolute top-1 w-4 h-4 bg-white rounded-full shadow-sm transition-all"
                  :class="weatherAlertEnabled && notificationsEnabled ? 'left-5' : 'left-1'"
                />
              </button>
            </div>
          </div>
          </div>
          </Transition>
        </div>

        <!-- Security / Change Password -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-4">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between border-b border-gray-50 hover:bg-gray-50/50 transition-colors"
            @click="showPasswordSection = !showPasswordSection"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-emerald-50 rounded-lg flex items-center justify-center">
                <Shield :size="16" class="text-emerald-600" />
              </div>
              <div class="text-left">
                <h3 class="text-sm font-bold text-gray-900">Keamanan</h3>
                <p class="text-[11px] text-gray-400">
                  {{ isEmailUser ? 'Ubah password akun Anda' : 'Kelola keamanan akun' }}
                </p>
              </div>
            </div>
            <svg
              width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
              stroke-linecap="round" stroke-linejoin="round"
              class="text-gray-400 transition-transform duration-200"
              :class="showPasswordSection ? 'rotate-180' : ''"
            >
              <path d="m6 9 6 6 6-6"/>
            </svg>
          </button>

          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[600px] opacity-100"
            leave-from-class="max-h-[600px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
            <div v-if="showPasswordSection" class="overflow-hidden">
              <div class="p-5 space-y-4">
                <!-- Email users: password change form -->
                <template v-if="isEmailUser">
                  <div>
                    <label class="block text-xs font-medium text-gray-700 mb-1.5">Password Saat Ini</label>
                    <div class="relative">
                      <Lock :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                      <input
                        v-model="passwordForm.currentPassword"
                        :type="showCurrentPassword ? 'text' : 'password'"
                        class="w-full pl-10 pr-10 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
                        placeholder="Masukkan password saat ini"
                      />
                      <button
                        type="button"
                        class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                        @click="showCurrentPassword = !showCurrentPassword"
                      >
                        <EyeOff v-if="showCurrentPassword" :size="16" />
                        <Eye v-else :size="16" />
                      </button>
                    </div>
                  </div>

                  <div>
                    <label class="block text-xs font-medium text-gray-700 mb-1.5">Password Baru</label>
                    <div class="relative">
                      <Key :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                      <input
                        v-model="passwordForm.newPassword"
                        :type="showNewPassword ? 'text' : 'password'"
                        class="w-full pl-10 pr-10 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
                        placeholder="Minimal 6 karakter"
                      />
                      <button
                        type="button"
                        class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                        @click="showNewPassword = !showNewPassword"
                      >
                        <EyeOff v-if="showNewPassword" :size="16" />
                        <Eye v-else :size="16" />
                      </button>
                    </div>
                  </div>

                  <div>
                    <label class="block text-xs font-medium text-gray-700 mb-1.5">Konfirmasi Password Baru</label>
                    <div class="relative">
                      <Shield :size="16" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                      <input
                        v-model="passwordForm.confirmPassword"
                        :type="showConfirmPassword ? 'text' : 'password'"
                        class="w-full pl-10 pr-10 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 focus:bg-white transition-all"
                        placeholder="Ulangi password baru"
                      />
                      <button
                        type="button"
                        class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                        @click="showConfirmPassword = !showConfirmPassword"
                      >
                        <EyeOff v-if="showConfirmPassword" :size="16" />
                        <Eye v-else :size="16" />
                      </button>
                    </div>
                  </div>

                  <p v-if="passwordError" class="text-xs text-red-500 flex items-center gap-1">
                    <AlertCircle :size="12" />
                    {{ passwordError }}
                  </p>
                  <p v-if="passwordSuccess" class="text-xs text-emerald-600 flex items-center gap-1">
                    <Check :size="12" />
                    Password berhasil diubah!
                  </p>

                  <button
                    type="button"
                    :disabled="passwordLoading || !passwordForm.currentPassword || !passwordForm.newPassword"
                    class="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-50"
                    @click="changePassword"
                  >
                    <Loader2 v-if="passwordLoading" :size="16" class="animate-spin" />
                    <Key v-else :size="16" />
                    {{ passwordLoading ? 'Mengubah...' : 'Ubah Password' }}
                  </button>
                </template>

                <!-- OAuth users: info -->
                <template v-else>
                  <div class="flex items-center gap-3 p-3 bg-blue-50 rounded-xl">
                    <Globe :size="16" class="text-blue-600 shrink-0" />
                    <div>
                      <p class="text-xs font-medium text-blue-800">Login via {{ authMethodLabelList }}</p>
                      <p class="text-[11px] text-blue-600">Password dikelola oleh {{ primaryAuthMethod }}. Untuk mengubah password, silakan kunjungi pengaturan akun {{ primaryAuthMethod }} Anda.</p>
                    </div>
                  </div>
                </template>
              </div>
            </div>
          </Transition>
        </div>

        <!-- Auth Method / Sync Status -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-4">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between hover:bg-gray-50/50 transition-colors"
            @click="showLoginSection = !showLoginSection"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-indigo-50 rounded-lg flex items-center justify-center">
                <RefreshCw :size="16" class="text-indigo-600" />
              </div>
              <h3 class="text-sm font-bold text-gray-900">Metode Login</h3>
            </div>
            <div class="flex items-center gap-2">
              <div class="flex items-center gap-1.5 px-2.5 py-1 bg-emerald-50 rounded-lg border border-emerald-200">
                <div class="w-1.5 h-1.5 bg-emerald-500 rounded-full animate-pulse" />
                <span class="text-[10px] font-semibold text-emerald-700">{{ authMethods.length }} metode</span>
              </div>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-400 transition-transform duration-200" :class="showLoginSection ? 'rotate-180' : ''"><path d="m6 9 6 6 6-6"/></svg>
            </div>
          </button>
          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[400px] opacity-100"
            leave-from-class="max-h-[400px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
          <div v-if="showLoginSection" class="overflow-hidden">
            <div class="px-5 pb-4 border-t border-gray-50">
              <!-- All connected methods -->
              <div v-for="provider in authMethods" :key="provider" class="flex items-center gap-3 p-3 bg-gray-50 rounded-xl mt-3">
                <component :is="providerIcon(provider)" :size="16" class="text-gray-500" />
                <div class="flex-1">
                  <p class="text-xs font-medium text-gray-700">{{ providerLabel(provider) }}</p>
                  <p class="text-[10px] text-gray-400">Terhubung &amp; tersinkronisasi</p>
                </div>
                <Check :size="14" class="text-emerald-500" />
              </div>
              <p class="text-[10px] text-gray-400 mt-3">Terdaftar: {{ memberSince }}</p>
            </div>
          </div>
          </Transition>
        </div>

        <!-- Account Info -->
        <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden mb-4">
          <button
            type="button"
            class="w-full px-5 py-4 flex items-center justify-between hover:bg-gray-50/50 transition-colors"
            @click="showAccountSection = !showAccountSection"
          >
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                <Calendar :size="16" class="text-gray-600" />
              </div>
              <h3 class="text-sm font-bold text-gray-900">Informasi Akun</h3>
            </div>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-gray-400 transition-transform duration-200" :class="showAccountSection ? 'rotate-180' : ''"><path d="m6 9 6 6 6-6"/></svg>
          </button>
          <Transition
            enter-active-class="transition-all duration-300 ease-out"
            leave-active-class="transition-all duration-200 ease-in"
            enter-from-class="max-h-0 opacity-0"
            enter-to-class="max-h-[600px] opacity-100"
            leave-from-class="max-h-[600px] opacity-100"
            leave-to-class="max-h-0 opacity-0"
          >
          <div v-if="showAccountSection" class="overflow-hidden">
          <div class="px-5 pb-4 space-y-0 border-t border-gray-50 mt-1">
            <!-- Email -->
            <div class="py-3 border-b border-gray-50">
              <span class="block text-[11px] text-gray-400 mb-1">Email</span>
              <span class="text-sm font-medium text-gray-900">{{ form.email }}</span>
            </div>

            <!-- User ID -->
            <div class="py-3 border-b border-gray-50">
              <span class="block text-[11px] text-gray-400 mb-1">ID Pengguna</span>
              <div class="flex items-center gap-2">
                <span class="text-xs font-mono text-gray-700 truncate max-w-[220px]">{{ currentUserId }}</span>
                <button
                  type="button"
                  class="shrink-0 flex items-center gap-1 px-2 py-1 text-[10px] font-medium rounded-lg transition-colors"
                  :class="userIdCopied ? 'bg-emerald-50 text-emerald-600' : 'bg-gray-100 text-gray-500 hover:bg-gray-200'"
                  @click="copyUserId"
                >
                  <Check v-if="userIdCopied" :size="10" />
                  <Copy v-else :size="10" />
                  {{ userIdCopied ? 'Tersalin!' : 'Salin' }}
                </button>
              </div>
            </div>

            <!-- Registration Date -->
            <div class="py-3 border-b border-gray-50">
              <span class="block text-[11px] text-gray-400 mb-1">Tanggal Bergabung</span>
              <span class="text-sm font-medium text-gray-900">{{ memberSince }}</span>
            </div>

            <!-- Account Status -->
            <div class="py-3">
              <span class="block text-[11px] text-gray-400 mb-1">Status Akun</span>
              <div class="inline-flex items-center gap-1.5 px-2.5 py-1 bg-emerald-50 rounded-lg border border-emerald-200">
                <div class="w-1.5 h-1.5 bg-emerald-500 rounded-full" />
                <span class="text-xs font-semibold text-emerald-700">Aktif</span>
              </div>
            </div>

            <!-- Helper text -->
            <p class="text-[10px] text-gray-400 pt-2">Informasi ini berasal dari sistem dan tidak dapat diubah.</p>
          </div>
          </div>
          </Transition>
        </div>

        <!-- [T27] Bantuan: jalankan ulang Tur Panduan dashboard -->
        <div
          v-if="isOnboarded"
          class="bg-white rounded-2xl border border-gray-100 shadow-sm px-5 py-4 flex items-center gap-3"
        >
          <div class="w-8 h-8 bg-forest-50 rounded-lg flex items-center justify-center shrink-0">
            <Compass :size="16" class="text-forest-600" />
          </div>
          <div class="flex-1 min-w-0">
            <h3 class="text-sm font-bold text-gray-900">Tur Panduan Dashboard</h3>
            <p class="text-xs text-gray-500">Lihat lagi sorotan fitur dashboard dari awal.</p>
          </div>
          <button
            type="button"
            class="shrink-0 text-xs font-semibold text-forest-600 bg-forest-50 hover:bg-forest-100 rounded-lg px-3 py-2 transition-colors"
            @click="startInteractiveTour"
          >
            Jalankan Tur
          </button>
        </div>

        <!-- [T31] Beri Penilaian: akses manual form rating (Bantuan/Pengaturan) -->
        <div
          class="bg-white rounded-2xl border border-gray-100 shadow-sm px-5 py-4 flex items-center gap-3"
        >
          <div class="w-8 h-8 bg-mustard-50 rounded-lg flex items-center justify-center shrink-0">
            <Star :size="16" class="text-mustard-500 fill-mustard-400" />
          </div>
          <div class="flex-1 min-w-0">
            <h3 class="text-sm font-bold text-gray-900">Beri Penilaian</h3>
            <p class="text-xs text-gray-500">Nilai LangkahTani dan sampaikan masukanmu.</p>
          </div>
          <button
            type="button"
            class="shrink-0 text-xs font-semibold text-forest-600 bg-forest-50 hover:bg-forest-100 rounded-lg px-3 py-2 transition-colors"
            @click="openRatingForm"
          >
            Beri Penilaian
          </button>
        </div>

        <!-- Logout -->
        <button
          type="button"
          class="w-full bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden px-5 py-4 flex items-center gap-3 hover:bg-red-50 hover:border-red-200 transition-colors group"
          @click="logout"
        >
          <div class="w-8 h-8 bg-red-50 rounded-lg flex items-center justify-center group-hover:bg-red-100 transition-colors">
            <LogOut :size="16" class="text-red-500" />
          </div>
          <div class="flex-1 text-left">
            <h3 class="text-sm font-bold text-red-600">Keluar</h3>
            <p class="text-xs text-red-400">Keluar dari akun Anda</p>
          </div>
        </button>
      </template>
    </div>

    <!-- Delete Avatar Confirmation -->
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="showDeleteAvatarConfirm"
        class="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="showDeleteAvatarConfirm = false"
      >
        <div
          class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
          @click.stop
        >
          <div class="flex items-center gap-3 mb-4">
            <div class="w-10 h-10 bg-red-100 rounded-xl flex items-center justify-center shrink-0">
              <Trash2 :size="18" class="text-red-600" />
            </div>
            <div>
              <h3 class="text-sm font-bold text-gray-900">Hapus Foto Profil?</h3>
              <p class="text-xs text-gray-500 mt-0.5">Foto profil akan dihapus dari akun Anda.</p>
            </div>
          </div>
          <div class="flex gap-2">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
              @click="showDeleteAvatarConfirm = false"
            >
              Batal
            </button>
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-red-600 text-white text-sm font-semibold rounded-xl hover:bg-red-500 transition-colors"
              @click="deleteAvatar"
            >
              Hapus
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>
