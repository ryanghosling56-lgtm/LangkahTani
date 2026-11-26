<script setup lang="ts">
import { Loader2, CheckCircle, XCircle } from '@lucide/vue'

definePageMeta({
  layout: 'auth',
  ssr: false,
})

useHead({
  title: 'Memproses... - LangkahTani',
})

const client = useSupabaseClient<any>()
const { checkOnboardingStatus } = useOnboardingStatus()

const status = ref<'loading' | 'success' | 'error'>('loading')
const errorMsg = ref('')
const redirectTarget = ref('/dashboard')

// --- Redirect target dari query (?redirect=...) — sama validasinya dgn auth/index ---
const route = useRoute()

function safeRedirectTarget(): string | null {
  const raw = route.query.redirect
  const value = Array.isArray(raw) ? raw[0] : raw
  if (!value || typeof value !== 'string') return null
  if (!value.startsWith('/') || value.startsWith('//')) return null
  if (value.startsWith('/auth')) return null
  return value
}

async function handleCallback() {
  try {
    // @nuxtjs/supabase v2 handles PKCE code exchange server-side
    // Just check if session exists via cookie
    const { data: { session }, error: sessionError } = await client.auth.getSession()

    if (sessionError) {
      console.error('[Auth Callback] Session error:', sessionError.message)
      status.value = 'error'
      errorMsg.value = sessionError.message || 'Gagal memproses autentikasi.'
      return
    }

    if (!session) {
      status.value = 'error'
      errorMsg.value = 'Sesi tidak ditemukan. Silakan login kembali.'
      return
    }

    status.value = 'success'
    const isOnboarded = await checkOnboardingStatus()
    // Hormati ?redirect= bila ada & aman (user datang dari halaman tertentu,
    // mis. /pengetahuan), otherwise alur default: dashboard / onboarding.
    redirectTarget.value = isOnboarded
      ? (safeRedirectTarget() || '/dashboard')
      : '/onboarding'
    setTimeout(() => navigateTo(redirectTarget.value), 1500)
  } catch (e: any) {
    console.error('[Auth Callback] Exception:', e)
    status.value = 'error'
    errorMsg.value = 'Terjadi kesalahan. Silakan coba lagi.'
  }
}

onMounted(() => {
  handleCallback()
})
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-surface px-4">
    <div class="text-center max-w-sm">
      <!-- Loading -->
      <div v-if="status === 'loading'" class="space-y-4">
        <div class="w-16 h-16 bg-mint rounded-2xl flex items-center justify-center mx-auto">
          <Loader2 :size="32" class="text-forest-600 animate-spin" />
        </div>
        <h1 class="text-xl font-display font-bold text-charcoal">Memproses autentikasi...</h1>
        <p class="text-sm text-slate">Mohon tunggu sebentar.</p>
      </div>

      <!-- Success -->
      <div v-else-if="status === 'success'" class="space-y-4">
        <div class="w-16 h-16 bg-mint rounded-2xl flex items-center justify-center mx-auto">
          <CheckCircle :size="32" class="text-forest-600" />
        </div>
        <h1 class="text-xl font-display font-bold text-charcoal">Login Berhasil!</h1>
        <p class="text-sm text-slate">{{ redirectTarget === '/dashboard' ? 'Mengalihkan ke dashboard...' : 'Mengalihkan ke onboarding...' }}</p>
      </div>

      <!-- Error -->
      <div v-else class="space-y-4">
        <div class="w-16 h-16 bg-red-50 rounded-2xl flex items-center justify-center mx-auto">
          <XCircle :size="32" class="text-red-500" />
        </div>
        <h1 class="text-xl font-display font-bold text-charcoal">Gagal Memproses</h1>
        <p class="text-sm text-slate">{{ errorMsg }}</p>
        <NuxtLink
          to="/auth"
          class="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors duration-200 shadow-eco"
        >
          Kembali ke Login
        </NuxtLink>
      </div>
    </div>
  </div>
</template>
