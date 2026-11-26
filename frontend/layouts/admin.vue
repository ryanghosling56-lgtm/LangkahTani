<script setup lang="ts">
/**
 * Admin Layout - separate application shell for the Admin CMS.
 * Sidebar (desktop) + Topbar + Content area, distinct from the user dashboard.
 */
import {
  LayoutDashboard,
  BookOpen,
  BookMarked,
  ListChecks,
  Settings,
  LogOut,
  Menu,
  X,
  ChevronDown,
  ArrowLeft,
  ShieldCheck,
  Layers,
  Megaphone,
  Users,
  Sprout,
  BotMessageSquare,
  MessageSquare,
} from '@lucide/vue'

const route = useRoute()
const { logout } = useAuth()
const { displayName, displayAvatar, initials, loadProfile, handleAvatarError } = useUserProfile()
const { adminRole, checkAdmin } = useAdmin()

// Banner pengumuman admin + deteksi offline (juga tampil di Admin CMS)
const {
  startPolling: startAnnouncementPolling,
  stopPolling: stopAnnouncementPolling,
} = useAnnouncements()

const sidebarOpen = ref(false)

onMounted(async () => {
  const client = useSupabaseClient<any>()
  const { data: { session } } = await client.auth.getSession()
  const userId = session?.user?.id
  if (userId) await loadProfile(userId)
  checkAdmin() // isi adminRole untuk badge Super Admin/Admin
  sidebarOpen.value = false
  startAnnouncementPolling(60_000)
})

onUnmounted(() => {
  stopAnnouncementPolling()
  // Jangan bawa profil (avatar/nama) ke halaman/sesi berikutnya
  useUserProfile().resetProfile()
})

watch(() => route.path, () => {
  sidebarOpen.value = false
})

const navGroups = [
  {
    label: 'Utama',
    items: [
      { label: 'Dashboard', href: '/admin', icon: LayoutDashboard },
      { label: 'Pengguna', href: '/admin/users', icon: Users },
      { label: 'Review & Rating', href: '/admin/feedback', icon: MessageSquare },
    ],
  },
  {
    label: 'Kelola Data Tanaman',
    items: [
      { label: 'Data Tanaman', href: '/admin/plants', icon: Sprout },
    ],
  },
  {
    label: 'Menu Tugas',
    items: [
      { label: 'Kelola Tugas', href: '/admin/tasks', icon: ListChecks },
    ],
  },
  {
    label: 'Kelola Pengetahuan',
    items: [
      { label: 'Artikel', href: '/admin/knowledge/artikel', icon: BookOpen },
      { label: 'Panduan Tanaman', href: '/admin/knowledge/panduan', icon: BookMarked },
    ],
  },
  {
    label: 'Chat AI',
    items: [
      { label: 'Kelola Chat AI', href: '/admin/chat', icon: BotMessageSquare },
    ],
  },
  {
    label: 'Menu Settings ',
    items: [
      { label: 'Kelola Settings', href: '/admin/settings', icon: Settings },
      { label: 'Pengumuman', href: '/admin/announcements', icon: Megaphone },
    ],
  },
]

function isActive(href: string): boolean {
  if (href === '/admin') return route.path === '/admin'
  // Modul Artikel mencakup list + editor (new/[id]) — tapi bukan modul panduan
  if (href === '/admin/knowledge/artikel') return route.path.startsWith('/admin/knowledge') && route.path !== '/admin/knowledge/panduan'
  if (href === '/admin/knowledge/panduan') return route.path === '/admin/knowledge/panduan'
  if (href === '/admin/plants') return route.path.startsWith('/admin/plants')
  if (href === '/admin/tasks') return route.path.startsWith('/admin/tasks')
  if (href === '/admin/chat') return route.path.startsWith('/admin/chat')
  if (href === '/admin/announcements') return route.path.startsWith('/admin/announcements')
  if (href === '/admin/users') return route.path.startsWith('/admin/users')
  return route.path === href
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
        <NuxtLink to="/admin" class="flex min-w-0 items-center" aria-label="LangkahTani - Admin">
          <BrandLogo variant="primary" img-class="h-12" />
        </NuxtLink>
        <span
          class="shrink-0 rounded-md border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-widest"
          :class="adminRole === 'super_admin'
            ? 'border-forest-600 bg-forest-600 text-white'
            : 'border-forest-100 bg-forest-50 text-forest-700'"
        >{{ adminRole === 'super_admin' ? 'Super Admin' : 'Admin' }}</span>
        <button
          type="button"
          class="ml-auto lg:hidden w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
          @click="sidebarOpen = false"
        >
          <X :size="18" />
        </button>
      </div>

      <!-- Navigation -->
      <nav class="flex-1 overflow-y-auto py-4 px-3 space-y-5">
        <div v-for="group in navGroups" :key="group.label">
          <p class="px-3 mb-2 text-[10px] font-bold text-gray-400 uppercase tracking-widest">
            {{ group.label }}
          </p>
          <div class="space-y-0.5">
            <NuxtLink
              v-for="item in group.items"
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
              <div
                v-if="isActive(item.href)"
                class="ml-auto w-1.5 h-1.5 bg-forest-500 rounded-full"
              />
            </NuxtLink>
          </div>
        </div>
      </nav>

      <!-- Footer -->
      <div class="px-3 py-4 border-t border-gray-100 space-y-0.5">
        <NuxtLink
          to="/dashboard"
          class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-50 hover:text-gray-900 transition-all duration-150"
        >
          <ArrowLeft :size="18" class="text-gray-400" />
          Kembali ke Dashboard
        </NuxtLink>
        <button
          type="button"
          class="flex items-center gap-3 w-full px-3 py-2.5 rounded-xl text-sm font-medium text-gray-500 hover:bg-red-50 hover:text-red-600 transition-all duration-150"
          @click="logout"
        >
          <LogOut :size="18" />
          Keluar
        </button>
      </div>
    </aside>

    <!-- Main Area -->
    <div class="flex-1 lg:ml-[260px] min-h-screen flex flex-col">
      <!-- Global banners: offline + pengumuman admin -->
      <AppStatusBanners />

      <!-- Topbar -->
      <header class="sticky top-0 z-30 h-16 bg-white/80 backdrop-blur-md border-b border-gray-100 flex items-center px-4 lg:px-6 shrink-0">
        <button
          type="button"
          class="lg:hidden w-9 h-9 rounded-lg flex items-center justify-center text-gray-600 hover:bg-gray-100 transition-colors mr-3"
          @click="sidebarOpen = true"
        >
          <Menu :size="20" />
        </button>

        <!-- Mobile: Logo -->
        <NuxtLink to="/admin" class="lg:hidden flex items-center gap-2" aria-label="LangkahTani - Admin">
          <BrandLogo variant="primary" img-class="h-10" />
          <span
            class="rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white"
            :class="adminRole === 'super_admin' ? 'bg-forest-800' : 'bg-forest-600'"
          >{{ adminRole === 'super_admin' ? 'Super Admin' : 'Admin' }}</span>
        </NuxtLink>

        <div class="hidden lg:flex items-center gap-2 text-sm text-gray-500">
          <ShieldCheck :size="16" class="text-forest-600" />
          Panel Admin LangkahTani
        </div>

        <div class="flex-1" />

        <!-- Profile -->
        <div class="flex items-center gap-2">
          <NuxtLink
            to="/dashboard"
            class="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-gray-500 hover:bg-gray-100 hover:text-gray-700 transition-colors"
          >
            <Layers :size="14" />
            Lihat Dashboard Publik
          </NuxtLink>
          <div class="flex items-center gap-2 pl-3 border-l border-gray-200">
            <div class="w-8 h-8 rounded-lg overflow-hidden flex items-center justify-center shrink-0" :class="displayAvatar ? '' : 'bg-forest-100'">
              <img v-if="displayAvatar" :src="displayAvatar" alt="Avatar" class="w-full h-full object-cover" @error="handleAvatarError" />
              <span v-else class="text-xs font-bold text-forest-700">{{ initials }}</span>
            </div>
            <div class="hidden sm:block leading-tight">
              <p class="text-sm font-semibold text-gray-800 max-w-[140px] truncate">{{ displayName }}</p>
            </div>
          </div>
        </div>
      </header>

      <!-- Content -->
      <main class="flex-1 pb-16 lg:pb-8">
        <slot />
      </main>
    </div>

    <!-- Global toast -->
    <AdminToast />
    <AppAchievementToast />
  </div>
</template>