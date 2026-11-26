<script setup lang="ts">
/**
 * Redirect kompatibilitas: /knowledge → /pengetahuan
 * URL lama tetap hidup (bookmark/link lama tidak mati).
 * Halaman publik baru menangani gate login & arahkan ke modul.
 */
definePageMeta({
  layout: 'default',
})

// User yang sudah onboarding langsung diarahkan ke hub dalam dashboard,
// sesuai perilaku menu lama; anon → halaman publik showcase.
const user = useSupabaseUser()
const { checkOnboardingStatus } = useOnboardingStatus()

onMounted(async () => {
  if (user.value) {
    const isOnboarded = await checkOnboardingStatus()
    await navigateTo(isOnboarded ? '/dashboard/knowledge' : '/onboarding', { replace: true })
  } else {
    await navigateTo('/pengetahuan', { replace: true })
  }
})
</script>

<template>
  <div class="min-h-screen bg-surface flex items-center justify-center">
    <div class="animate-pulse text-sm text-slate">Mengalihkan ke Pengetahuan…</div>
  </div>
</template>
