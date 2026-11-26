<script setup lang="ts">
/**
 * LangkahTani - Notifikasi "Lengkapi Onboarding".
 *
 * Banner pengingat untuk user yang SUDAH login tapi onboarding-nya belum
 * selesai (mis. pernah menekan "Lewati dulu"). Dipakai di tiga tempat:
 *   - Beranda            (/)
 *   - Pengetahuan      (/pengetahuan)
 *   - Pengaturan         (/dashboard/settings) -> shortcut melanjutkan
 *
 * SENGaja tidak bisa ditutup: tujuan banner ini adalah terus mengingatkan
 * user menyelesaikan onboarding sampai menu Dashboard, Kebun, Tugas, dan
 * Panen benar-benar terbuka (lihat OnboardingGate).
 *
 * Hanya tampil setelah status onboarding TERPERIKSA (checked) — mencegah
 * kedipan untuk user yang sebenarnya sudah selesai.
 */
import { Sprout, ArrowRight } from '@lucide/vue'

const props = withDefaults(
  defineProps<{
    /** 'banner' untuk halaman konten, 'card' untuk panel pengaturan */
    variant?: 'banner' | 'card'
  }>(),
  { variant: 'banner' },
)

const user = useSupabaseUser()
const { isOnboarded, checked } = useOnboardingStatus()

const show = computed(() => !!user.value && checked.value && !isOnboarded.value)

async function goOnboarding() {
  await navigateTo('/onboarding')
}
</script>

<template>
  <div v-if="show" class="w-full">
    <!-- Banner (halaman konten: Beranda, Pengetahuan) -->
    <div
      v-if="props.variant === 'banner'"
      class="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center gap-3 sm:gap-4"
      role="status"
    >
      <div class="w-10 h-10 bg-amber-100 rounded-xl flex items-center justify-center shrink-0">
        <Sprout :size="20" class="text-amber-700" />
      </div>

      <div class="flex-1 min-w-0">
        <p class="text-sm font-bold text-amber-900">Lengkapi onboarding kamu</p>
        <p class="text-[13px] text-amber-800/90 leading-relaxed mt-0.5">
          Isi profil kebun dan pilih tanaman pertama — sekitar 1 menit. Setelah itu menu
          Dashboard, Kebun Saya, Tugas, dan Panen &amp; Prestasi terbuka.
        </p>
      </div>

      <NuxtLink
        to="/onboarding"
        class="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors duration-200 shrink-0"
      >
        Lengkapi Sekarang
        <ArrowRight :size="15" />
      </NuxtLink>
    </div>

    <!-- Card (Pengaturan) -->
    <div
      v-else
      class="rounded-2xl border border-amber-200 bg-amber-50/70 p-5"
      role="status"
    >
      <div class="flex items-start gap-3">
        <div class="w-10 h-10 bg-amber-100 rounded-xl flex items-center justify-center shrink-0">
          <Sprout :size="20" class="text-amber-700" />
        </div>
        <div class="min-w-0">
          <p class="text-sm font-bold text-amber-900">Lengkapi Onboarding</p>
          <p class="text-[13px] text-amber-800/90 leading-relaxed mt-1">
            Profil kebun &amp; tanaman pertama belum lengkap. Selesaikan agar menu
            Dashboard, Kebun Saya, Tugas, dan Panen &amp; Prestasi bisa dibuka.
          </p>
          <ul class="mt-3 space-y-1.5">
            <li class="flex items-center gap-2 text-[12px] text-amber-900/90">
              <span class="w-1.5 h-1.5 rounded-full bg-amber-400 shrink-0" />
              Lokasi kebun, media tanam, budget, luas lahan
            </li>
            <li class="flex items-center gap-2 text-[12px] text-amber-900/90">
              <span class="w-1.5 h-1.5 rounded-full bg-amber-400 shrink-0" />
              Pilih tanaman pertama kamu
            </li>
          </ul>
          <NuxtLink
            to="/onboarding"
            class="mt-4 inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors duration-200"
          >
            Lanjutkan Onboarding
            <ArrowRight :size="15" />
          </NuxtLink>
        </div>
      </div>
    </div>
  </div>
</template>
