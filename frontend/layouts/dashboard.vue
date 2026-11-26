<script setup lang="ts">
/**
 * Dashboard Layout - Application shell for authenticated dashboard.
 * Sidebar (desktop) + Topbar + Content area.
 */
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import {
  LayoutDashboard,
  Sprout,
  ClipboardCheck,
  Wheat,
  BookOpen,
  MessageCircle,
  Settings,
  LogOut,
  Bell,
  User,
  Menu,
  X,
  ChevronDown,
  AlertCircle,
  ShieldCheck,
  Loader2,
  CheckCircle2,
  Megaphone,
  Wrench,
  Lock,
} from '@lucide/vue'
import type { TaskNotification } from '~/composables/useTaskNotifications'

const user = useSupabaseUser()
const route = useRoute()
const { logout } = useAuth()
const { displayName, displayAvatar, initials, loadProfile, handleAvatarError } = useUserProfile()
const { todayTasks } = useDashboard()
const { isAdmin, checkAdmin, resetAdminState } = useAdmin()
const { isOnboarded, checked: onboardChecked, checkOnboardingStatus } = useOnboardingStatus()

// ============================================================
// GERBANG ONBOARDING (revisi)
// ============================================================
// Halaman "inti progress" terkunci sampai onboarding selesai:
// Dashboard, Kebun Saya, Tugas, Panen & Prestasi (+ Tambah Tanaman).
// Yang TIDAK terkunci (cukup auth + login): Pengetahuan, Chat AI,
// Pengaturan — sesuai permintaan, konten ini aman tanpa onboarding.
//
// Cara kerja: layout menampilkan <OnboardingGate> sebagai pengganti
// <slot> saat halaman terkunci & onboarding belum selesai. Tidak ada
// redirect -> user yang menekan "Lewati" di onboarding mendarat di
// dashboard dengan menu terkunci + notifikasi lengkapi onboarding
// (bukan terlempar bolak-balik ke /onboarding).
const ONBOARDING_LOCKED_PATHS = [
  '/dashboard',
  '/dashboard/kebun',
  '/dashboard/tugas',
  '/dashboard/panen',
  '/dashboard/tambah',
]

/** Halaman saat ini butuh onboarding? */
const isLockedPage = computed(() => ONBOARDING_LOCKED_PATHS.includes(route.path))

/**
 * Status onboarding belum diketahui -> tampil netral (bukan gerbang), agar
 * user yang SUDAH onboarding tidak melihat kedipan "Lengkapi Onboarding".
 */
const showOnboardingBoot = computed(() => isLockedPage.value && !onboardChecked.value)

/** Gerbang tampil hanya setelah status pasti diketahui & belum onboarding. */
const showOnboardingGate = computed(
  () => isLockedPage.value && onboardChecked.value && !isOnboarded.value,
)

/** Menu sidebar terkunci? (ikon gembok + arahkan ke onboarding) */
function isLockedItem(href: string): boolean {
  return !isOnboarded.value && ONBOARDING_LOCKED_PATHS.includes(href)
}

// Pengumuman admin (maintenance/kendala) + deteksi offline
const {
  startPolling: startAnnouncementPolling,
  stopPolling: stopAnnouncementPolling,
} = useAnnouncements()

// Notifikasi tugas harian yang belum dikerjakan
const {
  notifications: taskNotifications,
  pendingCount,
  unreadCount: taskUnreadCount,
  load: loadTaskNotifications,
  markAllRead: markAllTasksRead,
  markRead: markNotifRead,
  dismiss: dismissNotif,
  clearAll: clearAllNotifs,
  refreshIfNewDay,
} = useTaskNotifications()

onMounted(async () => {
  // [T22 §6] Lima round-trip yang dulu BERURUTAN (getUser -> loadProfile ->
  // checkAdmin -> loadTaskNotifications -> checkOnboardingStatus) kini
  // berjalan PARALEL — request yang dikirim sama persis, hanya tidak saling
  // menunggu. Tiap task di-catch sendiri supaya satu gagal tidak mematikan
  // yang lain (state yang kosong tetap kosong, seperti saat request error).
  const client = useSupabaseClient<any>()

  const safe = (label: string, p: Promise<unknown>): Promise<void> =>
    p.then(() => undefined).catch((e: unknown) => {
      console.warn(`[LangkahTani] layout task ${label} gagal:`, e)
    })

  // PENTING: `safe()` memang membuang nilai balik (-> void) supaya aman
  // dipakai di Promise.all. Karena itu id user TIDAK boleh diambil dari
  // `refreshUser`: sebelumnya `.then(() => user.value?.id)` menuliskan nilai
  // itu ke promise yang sudah jadi void, sehingga `id` selalu undefined dan
  // loadProfile TIDAK PERNAH dipanggil -> avatar header baru muncul setelah
  // user menekan "Simpan" di Pengaturan. Nilai id diambil dari promise
  // aslinya; `safe` tetap turunan dari promise yang sama, jadi tidak ada
  // request tambahan.
  const freshUserId = client.auth.getUser().then(({ data }: any) => {
    const freshUser = data?.user
    if (freshUser) {
      console.log('[LangkahTani] Layout: user refreshed, avatar:', freshUser.user_metadata?.avatar_url ? 'found' : 'none')
    }
    return freshUser?.id || null
  })
  const refreshUser = safe('auth.getUser', freshUserId)

  // Profil: pakai id yang sudah ada di state; bila belum ada (reload pertama),
  // tunggu refresh user dulu — persis urutan lamanya, tapi hanya kasus ini.
  const knownId = user.value?.id || null
  const profileTask = knownId
    ? loadProfile(knownId)
    : freshUserId.then((id) => (id ? loadProfile(id) : undefined))

  await Promise.all([
    refreshUser,
    safe('loadProfile', profileTask),
    safe('checkAdmin', checkAdmin()),
    safe('loadTaskNotifications', loadTaskNotifications()),
    safe('checkOnboardingStatus', checkOnboardingStatus()),
  ])
  // Hard reset all overlay states
  showLogoutConfirm.value = false
  notifOpen.value = false
  profileOpen.value = false
  sidebarOpen.value = false

  // Muat ulang notifikasi saat tanggal berganti (rollover tengah malam)
  dayRefreshTimer = setInterval(() => {
    refreshIfNewDay()
  }, 60 * 1000)

  // Banner pengumuman admin + deteksi offline (polling 60s)
  startAnnouncementPolling(60_000)
})

let dayRefreshTimer: ReturnType<typeof setInterval> | null = null

onUnmounted(() => {
  if (dayRefreshTimer) clearInterval(dayRefreshTimer)
  stopAnnouncementPolling()
  // Jangan bawa state admin ke halaman/sesi berikutnya (anti nyangkut menu Admin CMS)
  resetAdminState()
})

// Mobile sidebar
const sidebarOpen = ref(false)

// Profile dropdown
const profileOpen = ref(false)
const profileRef = ref<HTMLElement | null>(null)

function toggleProfile() {
  profileOpen.value = !profileOpen.value
}

function closeProfile() {
  profileOpen.value = false
}

// Close sidebar and profile on route change
watch(() => route.path, () => {
  sidebarOpen.value = false
  profileOpen.value = false
  notifOpen.value = false
  showLogoutConfirm.value = false
})

// [T26] Auto-tandai langkah Panduan Awal saat halaman terkait dibuka
// (/dashboard/settings -> langkah 1, /dashboard/tugas -> langkah 3,
// /dashboard/knowledge(+sub) -> langkah 4). Ini EVENT navigasi otomatis,
// bukan centang manual; idempoten, tersimpan di guide_onboarding_steps,
// dan gagal query hanya ditulis ke console (tidak mengganggu halaman).
const { markRouteVisited } = useInitialGuide()
watch(() => route.path, (path) => {
  markRouteVisited(path)
}, { immediate: true })
// Landing langsung ke halaman target (deep-link) saat sesi belum hydrate:
// tandai ulang ketika user siap (idempoten, antrian serial di composable).
watch(() => user.value?.id, (uid) => {
  if (uid) markRouteVisited(route.path)
}, { immediate: true })

// Navigation items
// `tour` = id langkah Tur Panduan Interaktif (T27) yang menyorot menu ini
// (absen untuk item tanpa langkah; atribut data-tour ikut ter-render di
// sidebar desktop, bottom-nav mobile, dan tidak mengubah tampilan).
const mainNav = [
  { label: 'Dashboard', href: '/dashboard', icon: LayoutDashboard },
  { label: 'Kebun Saya', href: '/dashboard/kebun', icon: Sprout, tour: 'nav-kebun' },
]

const activityNav = [
  { label: 'Tugas', href: '/dashboard/tugas', icon: ClipboardCheck, tour: 'nav-tugas' },
  { label: 'Panen & Prestasi', href: '/dashboard/panen', icon: Wheat },
  { label: 'Pengetahuan', href: '/dashboard/knowledge', icon: BookOpen, tour: 'nav-pengetahuan' },
  { label: 'Chat AI', href: '/dashboard/chat', icon: MessageCircle, tour: 'nav-chat' },
]

const settingsNav = [
  { label: 'Pengaturan', href: '/dashboard/settings', icon: Settings },
]

// Admin link (only shown to admins)
const adminNav = [
  { label: 'Admin CMS', href: '/admin', icon: ShieldCheck },
]

function isActive(href: string): boolean {
  if (href === '/dashboard') return route.path === '/dashboard'
  return route.path.startsWith(href)
}

// Logout confirmation
const showLogoutConfirm = ref(false)

// Notifications UI state
const notifOpen = ref(false)
const notifRef = ref<HTMLElement | null>(null)

// Notifikasi tugas dari composable (sudah pause-aware + read state persisten)
const notifications = taskNotifications
const unreadCount = taskUnreadCount
const notifLoading = computed(() => false)

function handleMarkAllRead() {
  markAllTasksRead()
}

function handleMarkAllReadClick() {
  handleMarkAllRead()
}

// Refresh notifikasi saat tugas di-toggle (selesai/batal) di halaman manapun
watch(() => todayTasks.value.map(t => `${t.id}:${t.is_completed}`).join('|'), () => {
  loadTaskNotifications()
})

function goToTasks() {
  notifOpen.value = false
  navigateTo('/dashboard/tugas')
}

/** Klik card: tugas → buka halaman Tugas; pengumuman → cukup tandai dibaca */
function onNotifClick(notif: TaskNotification) {
  if (notif.kind === 'announcement') {
    markNotifRead(notif.id)
  } else {
    goToTasks()
  }
}

function toggleNotif(e: MouseEvent) {
  e.stopPropagation()
  notifOpen.value = !notifOpen.value
  if (notifOpen.value) loadTaskNotifications()
}

function closeNotif() {
  notifOpen.value = false
}

function getNotifIcon(type: string) {
  switch (type) {
    case 'task': return ClipboardCheck
    case 'warning': return AlertCircle
    case 'critical': return AlertCircle
    case 'maintenance': return Wrench
    case 'info': return Megaphone
    default: return Bell
  }
}

function getNotifColor(type: string) {
  switch (type) {
    case 'task': return 'bg-amber-100 text-amber-600'
    case 'warning': return 'bg-red-100 text-red-600'
    case 'critical': return 'bg-red-100 text-red-700'
    case 'maintenance': return 'bg-orange-100 text-orange-600'
    case 'info': return 'bg-blue-100 text-blue-600'
    default: return 'bg-blue-100 text-blue-600'
  }
}
</script>

<template>
  <div class="min-h-screen bg-gray-50 flex">
    <!-- Mobile Overlay -->
    <Transition
      enter-active-class="transition-opacity duration-300"
      leave-active-class="transition-opacity duration-200"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="sidebarOpen"
        class="fixed inset-0 bg-black/30 backdrop-blur-sm z-40 lg:hidden"
        @click="sidebarOpen = false"
      />
    </Transition>

    <!-- Sidebar -->
    <aside
      class="fixed top-0 left-0 bottom-0 z-50 w-[260px] bg-white border-r border-gray-200 flex flex-col transform transition-transform duration-300 lg:translate-x-0"
      :class="sidebarOpen ? 'translate-x-0' : '-translate-x-full'"
    >
      <!-- Logo -->
      <div class="h-16 flex items-center gap-2.5 px-5 border-b border-gray-100 shrink-0">
        <NuxtLink to="/dashboard" class="flex min-w-0 items-center" aria-label="LangkahTani - Dashboard">
          <BrandLogo variant="primary" img-class="h-12" />
        </NuxtLink>
        <!-- Close button (mobile) -->
        <button
          type="button"
          class="ml-auto lg:hidden w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
          @click="sidebarOpen = false"
        >
          <X :size="18" />
        </button>
      </div>

      

      <!-- Navigation -->
      <nav class="flex-1 overflow-y-auto py-4 px-3 space-y-6">
        <!-- Admin (hanya tampil untuk role admin) -->
        <div v-if="isAdmin">
          <p class="px-3 mb-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">Page Admin</p>
          <div class="space-y-0.5">
          <!-- Admin link -->
            <NuxtLink
              v-for="item in adminNav"
              :key="item.href"
              :to="item.href"
              class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150"
              :class="[
                isActive(item.href)
                  ? 'bg-forest-50 text-forest-700'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              ]"
            >
              <component
                :is="item.icon"
                :size="18"
                :class="isActive(item.href) ? 'text-forest-600' : 'text-gray-400'"
              />
              {{ item.label }}
            </NuxtLink>
          </div>
        </div>

        <!-- Utama -->
        <div>
          <p class="px-3 mb-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">Utama</p>
          <div class="space-y-0.5">
            <NuxtLink
              v-for="item in mainNav"
              :key="item.href"
              :to="isLockedItem(item.href) ? '/onboarding' : item.href"
              :title="isLockedItem(item.href) ? 'Lengkapi onboarding dulu' : item.label"
              :data-tour="item.tour"
              class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150"
              :class="[
                isLockedItem(item.href)
                  ? 'text-gray-400 hover:bg-amber-50 hover:text-amber-700'
                  : isActive(item.href)
                    ? 'bg-forest-50 text-forest-700'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              ]"
            >
              <component
                :is="item.icon"
                :size="18"
                :class="[
                  isLockedItem(item.href)
                    ? 'text-gray-300'
                    : isActive(item.href)
                      ? 'text-forest-600'
                      : 'text-gray-400'
                ]"
              />
              {{ item.label }}
              <!-- Menu terkunci: gembok kecil -->
              <Lock
                v-if="isLockedItem(item.href)"
                :size="13"
                class="ml-auto text-amber-500"
                aria-label="Terkunci"
              />
              <div
                v-else-if="isActive(item.href)"
                class="ml-auto w-1.5 h-1.5 bg-forest-500 rounded-full"
              />
            </NuxtLink>
          </div>
        </div>

        <!-- Aktivitas -->
        <div>
          <p class="px-3 mb-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">Aktivitas</p>
          <div class="space-y-0.5">
            <NuxtLink
              v-for="item in activityNav"
              :key="item.href"
              :to="isLockedItem(item.href) ? '/onboarding' : item.href"
              :title="isLockedItem(item.href) ? 'Lengkapi onboarding dulu' : item.label"
              :data-tour="item.tour"
              class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150"
              :class="[
                isLockedItem(item.href)
                  ? 'text-gray-400 hover:bg-amber-50 hover:text-amber-700'
                  : isActive(item.href)
                    ? 'bg-forest-50 text-forest-700'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              ]"
            >
              <component
                :is="item.icon"
                :size="18"
                :class="[
                  isLockedItem(item.href)
                    ? 'text-gray-300'
                    : isActive(item.href)
                      ? 'text-forest-600'
                      : 'text-gray-400'
                ]"
              />
              {{ item.label }}
              <Lock
                v-if="isLockedItem(item.href)"
                :size="13"
                class="ml-auto text-amber-500"
                aria-label="Terkunci"
              />
              <div
                v-else-if="isActive(item.href)"
                class="ml-auto w-1.5 h-1.5 bg-forest-500 rounded-full"
              />
            </NuxtLink>
          </div>
        </div>

        <!-- Lainnya -->
        <div>
          <p class="px-3 mb-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">Lainnya</p>
          <div class="space-y-0.5">
            <NuxtLink
              v-for="item in settingsNav"
              :key="item.href"
              :to="item.href"
              class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150"
              :class="[
                isActive(item.href)
                  ? 'bg-forest-50 text-forest-700'
                  : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
              ]"
            >
              <component
                :is="item.icon"
                :size="18"
                :class="isActive(item.href) ? 'text-forest-600' : 'text-gray-400'"
              />
              {{ item.label }}
            </NuxtLink>
            
          </div>
        </div>
      </nav>

      <!-- Logout -->
      <div class="px-3 py-4 border-t border-gray-100">
        <button
          type="button"
          class="flex items-center gap-3 w-full px-3 py-2.5 rounded-xl text-sm font-medium text-gray-500 hover:bg-red-50 hover:text-red-600 transition-all duration-150"
          @click.stop="showLogoutConfirm = true"
        >
          <LogOut :size="18" />
          Keluar
        </button>
      </div>
    </aside>

    <!-- Main Area -->
    <div class="flex-1 lg:ml-[260px] min-h-screen flex flex-col">
      <!-- Global banners: offline + pengumuman admin (di atas topbar) -->
      <AppStatusBanners />

      <!-- Header Chat AI di topbar (HANYA saat halaman Chat aktif).
           Kartu pill melayang sejajar logo; halaman chat jadi lebih luas
           karena header internal ChatWindow disembunyikan. -->
      <ChatTopbarHeader v-if="route.path.startsWith('/dashboard/chat')" />

      <!-- Topbar -->
      <header class="sticky top-0 z-30 h-16 bg-white/80 backdrop-blur-md border-b border-gray-100 flex items-center px-4 lg:px-6 shrink-0">
        <!-- Mobile: Hamburger -->
        <button
          type="button"
          class="lg:hidden w-9 h-9 rounded-lg flex items-center justify-center text-gray-600 hover:bg-gray-100 transition-colors mr-3"
          @click="sidebarOpen = true"
        >
          <Menu :size="20" />
        </button>

        <!-- Mobile: Logo -->
        <NuxtLink to="/dashboard" class="lg:hidden flex items-center" aria-label="LangkahTani - Dashboard">
          <BrandLogo variant="primary" img-class="h-10" />
        </NuxtLink>

        <!-- Spacer -->
        <div class="flex-1" />

        <!-- Right side -->
        <div class="flex items-center gap-2">
          <!-- Notification -->
          <div ref="notifRef" class="relative">
            <button
              type="button"
              class="relative w-9 h-9 rounded-lg flex items-center justify-center text-gray-500 hover:bg-gray-100 hover:text-gray-700 transition-colors"
              aria-label="Notifikasi tugas"
              @click.stop="toggleNotif"
            >
              <Bell :size="18" />
              <!-- Badge jumlah BELUM DIBACA (hilang saat Tandai dibaca / dibaca) -->
              <span
                v-if="unreadCount > 0"
                class="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center shadow-sm"
              >
                {{ unreadCount > 9 ? '9+' : unreadCount }}
              </span>
            </button>

            <!-- Notification Dropdown -->
            <Transition
              enter-active-class="transition duration-150 ease-out"
              leave-active-class="transition duration-100 ease-in"
              enter-from-class="opacity-0 scale-95 -translate-y-1"
              enter-to-class="opacity-100 scale-100 translate-y-0"
              leave-from-class="opacity-100 scale-100 translate-y-0"
              leave-to-class="opacity-0 scale-95 -translate-y-1"
            >
              <div
                v-if="notifOpen"
                class="absolute right-0 top-full mt-2 w-80 bg-white rounded-xl shadow-lg border border-gray-200 z-50 overflow-hidden"
                @click.stop
              >
                <div class="px-4 py-3 border-b border-gray-100 flex items-center justify-between gap-2">
                  <div class="min-w-0">
                    <h3 class="text-sm font-bold text-gray-900">Notifikasi</h3>
                    <p v-if="pendingCount > 0" class="text-[11px] text-gray-500 mt-0.5 truncate">
                      {{ pendingCount }} tugas belum dikerjakan
                    </p>
                    <p v-else class="text-[11px] text-gray-500 mt-0.5">Tidak ada notifikasi baru</p>
                  </div>
                  <div class="flex items-center gap-3 shrink-0">
                    <button
                      v-if="unreadCount > 0"
                      type="button"
                      class="text-[11px] font-medium text-forest-600 hover:text-forest-500"
                      @click="handleMarkAllReadClick"
                    >
                      Tandai dibaca
                    </button>
                    <button
                      v-if="notifications.length > 0"
                      type="button"
                      class="text-[11px] font-medium text-red-500 hover:text-red-600"
                      @click="clearAllNotifs"
                    >
                      Hapus semua
                    </button>
                  </div>
                </div>

                <div class="max-h-80 overflow-y-auto">
                  <!-- Loading state -->
                  <div v-if="notifLoading" class="p-6 text-center">
                    <Loader2 :size="20" class="text-forest-500 animate-spin mx-auto mb-2" />
                    <p class="text-xs text-gray-500">Memuat...</p>
                  </div>

                  <!-- Empty state: tidak ada notifikasi (selesai / dihapus) -->
                  <div v-else-if="notifications.length === 0" class="p-6 text-center">
                    <div class="w-10 h-10 bg-emerald-50 rounded-xl flex items-center justify-center mx-auto mb-2">
                      <CheckCircle2 :size="20" class="text-emerald-500" />
                    </div>
                    <p class="text-xs font-semibold text-gray-700">Tidak ada notifikasi</p>
                    <p class="text-[11px] text-gray-500 mt-0.5">Notifikasi baru akan muncul di sini.</p>
                  </div>

                  <div v-else>
                    <div
                      v-for="notif in notifications"
                      :key="notif.id"
                      class="group px-4 py-3 flex items-start gap-3 hover:bg-gray-50 transition-colors border-b border-gray-50 last:border-0 cursor-pointer"
                      :class="notif.read ? '' : 'bg-forest-50/30'"
                      @click="onNotifClick(notif)"
                    >
                      <div class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0" :class="getNotifColor(notif.type)">
                        <component :is="getNotifIcon(notif.type)" :size="14" />
                      </div>
                      <div class="flex-1 min-w-0">
                        <p class="text-xs font-semibold text-gray-900">{{ notif.title }}</p>
                        <p class="text-[11px] text-gray-500 mt-0.5 line-clamp-2">{{ notif.message }}</p>
                      </div>
                      <div v-if="!notif.read" class="w-2 h-2 bg-forest-500 rounded-full shrink-0 mt-1" />
                      <!-- Hapus per card (persisten) -->
                      <button
                        type="button"
                        class="shrink-0 w-6 h-6 -mr-1 rounded-md flex items-center justify-center text-gray-300 hover:text-red-500 hover:bg-red-50 transition-all opacity-100 sm:opacity-0 sm:group-hover:opacity-100"
                        :aria-label="`Hapus notifikasi: ${notif.title}`"
                        @click.stop="dismissNotif(notif.id)"
                      >
                        <X :size="13" />
                      </button>
                    </div>
                  </div>
                </div>

                <div class="px-4 py-2.5 border-t border-gray-100 bg-gray-50/50">
                  <NuxtLink
                    to="/dashboard/tugas"
                    class="text-center block text-xs font-medium text-forest-600 hover:text-forest-500"
                    @click="notifOpen = false"
                  >
                    Lihat Tugas Hari Ini
                  </NuxtLink>
                </div>
              </div>
            </Transition>
          </div>

          <!-- Profile -->
          <div ref="profileRef" class="relative">
            <button
              type="button"
              data-tour="profile"
              class="flex items-center gap-2 px-2 py-1.5 rounded-xl hover:bg-gray-100 transition-colors"
              @click.stop="toggleProfile"
            >
              <!-- Avatar or Initials -->
              <div class="w-8 h-8 rounded-lg overflow-hidden flex items-center justify-center shrink-0" :class="displayAvatar ? '' : 'bg-forest-100'">
                <img v-if="displayAvatar" :src="displayAvatar" alt="Avatar" class="w-full h-full object-cover" @error="handleAvatarError" />
                <span v-else class="text-xs font-bold text-forest-700">{{ initials }}</span>
              </div>
              <span class="hidden sm:block text-sm font-medium text-gray-700 max-w-[120px] truncate">
                {{ displayName }}
              </span>
              <ChevronDown :size="14" class="hidden sm:block text-gray-400" />
            </button>

            <!-- Dropdown -->
            <Transition
              enter-active-class="transition duration-150 ease-out"
              leave-active-class="transition duration-100 ease-in"
              enter-from-class="opacity-0 scale-95 -translate-y-1"
              enter-to-class="opacity-100 scale-100 translate-y-0"
              leave-from-class="opacity-100 scale-100 translate-y-0"
              leave-to-class="opacity-0 scale-95 -translate-y-1"
            >
              <div
                v-if="profileOpen"
                class="absolute right-0 top-full mt-2 w-56 bg-white rounded-xl shadow-lg border border-gray-200 py-1.5 z-50"
                @click.stop
              >
                <!-- User info -->
                <div class="px-4 py-3 border-b border-gray-100">
                  <div class="flex items-center gap-2.5">
                    <div class="w-9 h-9 rounded-xl overflow-hidden flex items-center justify-center shrink-0" :class="displayAvatar ? '' : 'bg-forest-100'">
                      <img v-if="displayAvatar" :src="displayAvatar" alt="Avatar" class="w-full h-full object-cover" @error="handleAvatarError" />
                      <span v-else class="text-sm font-bold text-forest-700">{{ initials }}</span>
                    </div>
                    <div>
                      <p class="text-sm font-semibold text-gray-900 truncate">{{ displayName }}</p>
                      <p class="text-xs text-gray-500">Profil Petani</p>
                    </div>
                  </div>

                </div>

                <!-- Menu -->
                <div class="py-1.5">
                  <NuxtLink
                    to="/dashboard/settings"
                    class="flex items-center gap-3 px-4 py-2.5 text-sm text-gray-700 hover:bg-gray-50 transition-colors"
                    @click="closeProfile"
                  >
                    <Settings :size="16" class="text-gray-400" />
                    Profil dan Pengaturan
                  </NuxtLink>
                </div>

                <div class="border-t border-gray-100 py-1.5">
                  <button
                    type="button"
                    class="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-red-600 hover:bg-red-50 transition-colors"
                    @click.stop="closeProfile(); showLogoutConfirm = true"
                  >
                    <LogOut :size="16" />
                    Keluar
                  </button>
                </div>
              </div>
            </Transition>
          </div>
        </div>
      </header>

      <!-- Content: gerbang onboarding menggantikan isi halaman terkunci -->
      <main class="flex-1">
        <OnboardingGate v-if="showOnboardingGate" />
        <div v-else-if="showOnboardingBoot" class="min-h-[70vh] flex items-center justify-center">
          <Loader2 :size="28" class="text-forest-600 animate-spin" />
        </div>
        <slot v-else />
      </main>

      <!-- Mobile Bottom Nav -->
      <!-- data-tour-nav: penanda buat Tur Panduan (T27) memilih target
           bottom-nav pada viewport mobile -->
      <nav data-tour-nav="mobile" class="lg:hidden fixed bottom-0 left-0 right-0 z-30 bg-white border-t border-gray-200 safe-bottom">
        <div class="flex items-center justify-around h-16">
          <NuxtLink
            v-for="item in [...mainNav, ...activityNav.slice(0, 2)]"
            :key="item.href"
            :to="isLockedItem(item.href) ? '/onboarding' : item.href"
            :data-tour="item.tour"
            class="relative flex flex-col items-center gap-1 px-3 py-2 rounded-xl transition-colors min-w-[56px]"
            :class="[
              isLockedItem(item.href)
                ? 'text-gray-300'
                : isActive(item.href)
                  ? 'text-forest-600'
                  : 'text-gray-400 hover:text-gray-600'
            ]"
          >
            <component :is="item.icon" :size="20" />
            <span class="text-[10px] font-medium">{{ item.label }}</span>
            <Lock
              v-if="isLockedItem(item.href)"
              :size="10"
              class="absolute top-1 right-2 text-amber-500"
              aria-label="Terkunci"
            />
          </NuxtLink>
        </div>
      </nav>
    </div>

    <!-- [T27] Tur Panduan Interaktif: overlay spotlight + tooltip 7 langkah,
         auto-setelah onboarding + sambutan T26 ditangani; bisa dijalankan
         ulang dari menu Pengaturan. State di useInteractiveTour. -->
    <InteractiveTour />

    <!-- Logout Confirmation Dialog -->
    <LogoutConfirmDialog v-model="showLogoutConfirm" />

    <!-- Toast celebrasi achievement (global, additive) -->
    <AppAchievementToast />

    <!-- [T31] Popup rating kontekstual: muncul hanya setelah aksi berhasil
         (trigger terpusat di useRatingFeedback) + akses manual Pengaturan. -->
    <RatingPopup />
  </div>
</template>

<style scoped>
.safe-bottom {
  padding-bottom: env(safe-area-inset-bottom, 0px);
}
</style>
