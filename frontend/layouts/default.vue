<script setup lang="ts">
import { ref, computed } from 'vue'
import { Menu, X, LogOut, User, BookOpen } from '@lucide/vue'

const isMobileMenuOpen = ref(false)

function toggleMobileMenu() {
  isMobileMenuOpen.value = !isMobileMenuOpen.value
}

function closeMobileMenu() {
  isMobileMenuOpen.value = false
}

const route = useRoute()

/**
 * Halaman /pengetahuan (showcase publik): header hanya menampilkan menu
 * "Beranda" — link Fitur/Cara Kerja/Tentang/Pengetahuan/Mulai Bertani
 * disembunyikan supaya user tidak tersesat ke menu yang tidak relevan saat
 * sedang membaca pusat pengetahuan. Tombol user + logout tetap tampil
 * (logout harus selalu bisa dipakai).
 */
const isKnowledgeShowcase = computed(() => route.path === '/pengetahuan')

// --- Auth State ---
const user = useSupabaseUser()
const { logout } = useAuth()
const { isOnboarded, checkOnboardingStatus } = useOnboardingStatus()

const isAuthenticated = computed(() => !!user.value)
const userName = computed(() => {
  const meta = user.value?.user_metadata
  return meta?.full_name || meta?.name || meta?.fullName || user.value?.email?.split('@')[0] || 'Petani'
})

// Check onboarding status on mount
onMounted(() => {
  if (user.value) {
    checkOnboardingStatus()
  }
})

const navLinks = computed(() => {
  // /pengetahuan: hanya "Beranda" (revisi header halaman pengetahuan)
  if (isKnowledgeShowcase.value) {
    return [{ label: 'Beranda', href: '/' }]
  }

  const links = [
    { label: 'Beranda', href: '/' },
    { label: 'Fitur', href: '#features' },
    { label: 'Cara Kerja', href: '#how-it-works' },
    { label: 'Tentang', href: '#about' },
    // Pengetahuan = halaman publik showcase; gate login ada di dalamnya.
    // Sudah login + onboarding → tombol "Buka Pengetahuan" ke hub dashboard.
    { label: 'Pengetahuan', href: '/pengetahuan' },
  ]

  if (isAuthenticated.value) {
    if (isOnboarded.value) {
      links.push({ label: 'Dashboard', href: '/dashboard' })
    } else {
      links.push({ label: 'Mulai Bertani', href: '/onboarding' })
    }
  }

  return links
})
</script>

<template>
  <div class="min-h-screen flex flex-col bg-surface">
    <!-- Header -->
    <header class="sticky top-0 z-50 w-full bg-white/80 backdrop-blur-md border-b border-gray-100">
      <div class="container-eco">
        <div class="flex items-center justify-between h-16">
          <!-- Logo -->
          <NuxtLink to="/" class="group inline-flex items-center" aria-label="LangkahTani - Beranda">
            <BrandLogo variant="primary" img-class="h-12 transition-opacity duration-200 group-hover:opacity-80" />
          </NuxtLink>

          <!-- Desktop Nav -->
          <nav class="hidden md:flex items-center gap-1" aria-label="Navigasi utama">
            <a
              v-for="link in navLinks"
              :key="link.href"
              :href="link.href"
              class="px-4 py-2 text-sm font-medium text-slate rounded-lg hover:text-charcoal hover:bg-mint transition-colors duration-200"
            >
              {{ link.label }}
            </a>
          </nav>

          <!-- Desktop Auth -->
          <div class="hidden md:flex items-center gap-3">
            <template v-if="isAuthenticated">
              <!-- User Menu -->
              <div class="flex items-center gap-2">
                <span class="flex items-center gap-2 px-3 py-1.5 bg-mint rounded-lg">
                  <User :size="14" class="text-forest-600" />
                  <span class="text-sm font-medium text-forest-600 truncate max-w-[120px]">{{ userName }}</span>
                </span>
                <button
                  type="button"
                  class="inline-flex items-center justify-center w-9 h-9 rounded-xl text-slate hover:text-red-600 hover:bg-red-50 transition-all duration-200"
                  aria-label="Logout"
                  title="Logout"
                  @click="logout"
                >
                  <LogOut :size="18" />
                </button>
              </div>
            </template>
            <template v-else>
              <NuxtLink
                to="/auth"
                class="inline-flex items-center px-5 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-colors duration-200 shadow-eco-sm hover:shadow-eco"
              >
                Mulai Gratis
              </NuxtLink>
            </template>
          </div>

          <!-- Mobile Menu Toggle -->
          <button
            type="button"
            class="md:hidden inline-flex items-center justify-center w-10 h-10 rounded-xl text-charcoal hover:bg-gray-100 transition-colors"
            :aria-expanded="isMobileMenuOpen"
            aria-label="Toggle menu navigasi"
            @click="toggleMobileMenu"
          >
            <Menu v-if="!isMobileMenuOpen" :size="22" />
            <X v-else :size="22" />
          </button>
        </div>

        <!-- Mobile Nav -->
        <Transition
          enter-active-class="transition duration-200 ease-out"
          enter-from-class="opacity-0 -translate-y-2"
          enter-to-class="opacity-100 translate-y-0"
          leave-active-class="transition duration-150 ease-in"
          leave-from-class="opacity-100 translate-y-0"
          leave-to-class="opacity-0 -translate-y-2"
        >
          <nav
            v-if="isMobileMenuOpen"
            class="md:hidden pb-4 border-t border-gray-100 pt-3"
            aria-label="Navigasi mobile"
          >
            <div class="flex flex-col gap-1">
              <a
                v-for="link in navLinks"
                :key="link.href"
                :href="link.href"
                class="px-4 py-2.5 text-sm font-medium text-slate rounded-lg hover:text-charcoal hover:bg-mint transition-colors duration-200"
                @click="closeMobileMenu"
              >
                {{ link.label }}
              </a>

              <template v-if="isAuthenticated">
                <div class="flex items-center gap-2 px-4 py-2.5">
                  <User :size="14" class="text-forest-600" />
                  <span class="text-sm font-medium text-forest-600">{{ userName }}</span>
                </div>
                <button
                  type="button"
                  class="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-red-600 rounded-lg hover:bg-red-50 transition-colors duration-200"
                  @click="logout(); closeMobileMenu()"
                >
                  <LogOut :size="16" />
                  Logout
                </button>
              </template>
              <template v-else>
                <NuxtLink
                  to="/auth"
                  class="px-4 py-2.5 text-sm font-medium text-slate rounded-lg hover:text-charcoal hover:bg-mint transition-colors duration-200"
                  @click="closeMobileMenu"
                >
                  Masuk
                </NuxtLink>
                <NuxtLink
                  to="/auth"
                  class="mt-2 inline-flex items-center justify-center px-5 py-2.5 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors duration-200"
                  @click="closeMobileMenu"
                >
                  Mulai Gratis
                </NuxtLink>
              </template>
            </div>
          </nav>
        </Transition>
      </div>
    </header>

    <!-- Main Content -->
    <main class="flex-1">
      <slot />
    </main>

    <!-- Footer -->
    <footer class="bg-charcoal text-white">
      <div class="container-eco section-eco">
        <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-10">
          <!-- Brand -->
          <div class="sm:col-span-2 md:col-span-1">
            <div class="mb-4 inline-flex items-center rounded-2xl bg-white px-4 py-2.5 shadow-eco-sm">
              <BrandLogo variant="primary" img-class="h-10" alt="LangkahTani" />
            </div>
            <p class="text-gray-400 text-sm leading-relaxed max-w-sm">
              Platform pendamping bertani berbasis AI untuk petani pemula dan
              urban farmer. Mulai perjalanan bertani Anda dengan panduan
              langkah demi langkah.
            </p>
          </div>

          <!-- Produk -->
          <!-- [Revisi Dukungan] Anchor polos (#features) hanya hidup di halaman
               landing — dari /pengetahuan atau /dukungan tautannya mati. Pakai
               NuxtLink ber-route /#section agar selalu berfungsi di semua halaman. -->
          <nav aria-label="Tautan produk di footer">
            <h2 class="text-sm font-semibold text-white mb-4 uppercase tracking-wider">Produk</h2>
            <ul class="space-y-2.5">
              <li><NuxtLink to="/#features" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Fitur</NuxtLink></li>
              <li><NuxtLink to="/#how-it-works" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Cara Kerja</NuxtLink></li>
              <li><NuxtLink to="/pengetahuan" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Pengetahuan</NuxtLink></li>
              <li><NuxtLink to="/#about" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Tentang Kami</NuxtLink></li>
            </ul>
          </nav>

          <!-- Dukungan -->
          <nav aria-label="Tautan dukungan di footer">
            <h2 class="text-sm font-semibold text-white mb-4 uppercase tracking-wider">Dukungan</h2>
            <ul class="space-y-2.5">
              <li><NuxtLink to="/dukungan/faq" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">FAQ</NuxtLink></li>
              <li><NuxtLink to="/dukungan/bantuan" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Bantuan</NuxtLink></li>
              <li><NuxtLink to="/dukungan/kontak" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Kontak</NuxtLink></li>
              <li><NuxtLink to="/#preview" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Preview Produk</NuxtLink></li>
            </ul>
          </nav>

          <!-- Legal -->
          <nav aria-label="Tautan legal di footer">
            <h2 class="text-sm font-semibold text-white mb-4 uppercase tracking-wider">Legal</h2>
            <ul class="space-y-2.5">
              <li><NuxtLink to="/dukungan/kebijakan-privasi" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Kebijakan Privasi</NuxtLink></li>
              <li><NuxtLink to="/dukungan/syarat-ketentuan" class="text-sm text-gray-400 hover:text-sage transition-colors duration-200">Syarat &amp; Ketentuan</NuxtLink></li>
            </ul>
            <p class="mt-4 text-xs text-gray-500 leading-relaxed">
              Masuk tersedia melalui email atau Google (OAuth 2.0 via Supabase Auth).
            </p>
          </nav>
        </div>

        <!-- Bottom Bar -->
        <div class="mt-12 pt-8 border-t border-gray-700">
          <div class="flex flex-col md:flex-row items-center justify-between gap-4">
            <p class="text-sm text-gray-500">
              &copy; 2026 LangkahTani. Hak cipta dilindungi.
            </p>
            <p class="text-sm text-gray-500">
              Dibuat untuk petani Indonesia
            </p>
          </div>
        </div>
      </div>
    </footer>

    <!-- Toast celebrasi achievement (global, additive) -->
    <AppAchievementToast />
  </div>
</template>
