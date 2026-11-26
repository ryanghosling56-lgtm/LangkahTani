<script setup lang="ts">
/**
 * AppStatusBanners - Popup notifikasi melayang (floating toast):
 * 1. Popup offline (tidak ada internet)
 * 2. Popup pengumuman admin (info/warning/maintenance/critical)
 * 3. Modal fullscreen untuk pengumuman show_modal (maintenance besar)
 *
 * Posisi: melayang di TENGAH-ATAS layar, di bawah area topbar -
 * seperti toast Notion/Vercel. Tidak menempel di header,
 * tidak menutupi konten penting, bisa ditutup.
 *
 * Dipasang sekali di layouts/dashboard.vue & layouts/admin.vue.
 */
import {
  WifiOff,
  Info,
  AlertTriangle,
  Wrench,
  ShieldAlert,
  Sprout,
  X,
} from '@lucide/vue'
import type { AppAnnouncement } from '~/composables/useAnnouncements'

const {
  bannerAnnouncements,
  modalAnnouncement,
  isOnline,
  dismissAnnouncement,
  acknowledgeModal,
} = useAnnouncements()

// Toast penolakan batas tanaman aktif (dari useAddPlant.saveCrop)
const { cropLimitMessage, dismissCropLimitToast } = useCropLimitToast()

function getTypeStyle(type: AppAnnouncement['type']): { bg: string; border: string; text: string; iconBg: string; bar: string } {
  switch (type) {
    case 'critical':
      return {
        bg: 'bg-white',
        border: 'border-red-200',
        text: 'text-red-800',
        iconBg: 'bg-red-100 text-red-600',
        bar: 'bg-red-500',
      }
    case 'warning':
      return {
        bg: 'bg-white',
        border: 'border-amber-200',
        text: 'text-amber-800',
        iconBg: 'bg-amber-100 text-amber-600',
        bar: 'bg-amber-500',
      }
    case 'maintenance':
      return {
        bg: 'bg-white',
        border: 'border-amber-300',
        text: 'text-amber-800',
        iconBg: 'bg-amber-100 text-amber-700',
        bar: 'bg-amber-600',
      }
    default:
      return {
        bg: 'bg-white',
        border: 'border-blue-200',
        text: 'text-blue-800',
        iconBg: 'bg-blue-100 text-blue-600',
        bar: 'bg-blue-500',
      }
  }
}

function getTypeIcon(type: AppAnnouncement['type']) {
  switch (type) {
    case 'critical': return ShieldAlert
    case 'maintenance': return Wrench
    case 'warning': return AlertTriangle
    default: return Info
  }
}

function getTypeLabel(type: AppAnnouncement['type']): string {
  switch (type) {
    case 'critical': return 'Penting'
    case 'maintenance': return 'Maintenance'
    case 'warning': return 'Perhatian'
    default: return 'Info'
  }
}
</script>

<template>
  <div>
    <!--
      Stack popup: TENGAH-ATAS layar (di bawah topbar).
      Offline selalu paling atas dari stack.
    -->
    <div class="fixed top-20 lg:top-[76px] inset-x-0 z-[70] flex flex-col gap-2.5 items-center px-3 pointer-events-none">
      <!-- Popup offline -->
      <Transition
        enter-active-class="transition-all duration-300 ease-out"
        leave-active-class="transition-all duration-200 ease-in"
        enter-from-class="opacity-0 -translate-y-3 scale-95"
        enter-to-class="opacity-100 translate-y-0 scale-100"
        leave-from-class="opacity-100 translate-y-0 scale-100"
        leave-to-class="opacity-0 -translate-y-3 scale-95"
      >
        <div
          v-if="!isOnline"
          class="pointer-events-auto w-full max-w-[420px] bg-gray-900 text-white rounded-2xl shadow-xl border border-gray-800 overflow-hidden"
          role="alert"
        >
          <div class="p-4 flex items-start gap-3">
            <div class="w-9 h-9 rounded-xl bg-red-500/20 flex items-center justify-center shrink-0">
              <WifiOff :size="16" class="text-red-400" />
            </div>
            <div class="flex-1 min-w-0">
              <p class="text-sm font-bold">Tidak ada koneksi internet</p>
              <p class="text-xs text-gray-400 mt-1 leading-relaxed">
                Data mungkin tidak tersimpan. Periksa jaringan Anda, lalu refresh halaman.
              </p>
            </div>
          </div>
        </div>
      </Transition>

      <!-- Popup: batas tanaman aktif tercapai -->
      <Transition
        enter-active-class="transition-all duration-300 ease-out"
        leave-active-class="transition-all duration-200 ease-in"
        enter-from-class="opacity-0 -translate-y-3 scale-95"
        enter-to-class="opacity-100 translate-y-0 scale-100"
        leave-from-class="opacity-100 translate-y-0 scale-100"
        leave-to-class="opacity-0 -translate-y-3 scale-95"
      >
        <div
          v-if="cropLimitMessage"
          class="pointer-events-auto w-full max-w-[420px] bg-white rounded-2xl shadow-xl border border-amber-200 overflow-hidden"
          role="alert"
        >
          <div class="h-1 bg-amber-500" />
          <div class="p-4 flex items-start gap-3">
            <div class="w-9 h-9 rounded-xl bg-amber-100 flex items-center justify-center shrink-0">
              <Sprout :size="16" class="text-amber-600" />
            </div>
            <div class="flex-1 min-w-0">
              <p class="text-sm font-bold text-gray-900">Kebun Anda Penuh</p>
              <p class="text-xs text-gray-600 mt-1 leading-relaxed">
                {{ cropLimitMessage }}
              </p>
              <NuxtLink
                to="/dashboard/kebun"
                class="inline-flex items-center gap-1 mt-2 text-xs font-semibold text-forest-600 hover:text-forest-500 transition-colors"
                @click="dismissCropLimitToast"
              >
                Kelola tanaman di Kebun Saya
              </NuxtLink>
            </div>
            <button
              type="button"
              class="p-1 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors shrink-0"
              aria-label="Tutup notifikasi"
              @click="dismissCropLimitToast"
            >
              <X :size="14" />
            </button>
          </div>
        </div>
      </Transition>

      <!-- Popup pengumuman admin (stacked) -->
      <TransitionGroup
        enter-active-class="transition-all duration-300 ease-out"
        leave-active-class="transition-all duration-200 ease-in"
        enter-from-class="opacity-0 -translate-y-3 scale-95"
        enter-to-class="opacity-100 translate-y-0 scale-100"
        leave-from-class="opacity-100 translate-y-0 scale-100"
        leave-to-class="opacity-0 -translate-y-3 scale-95"
      >
        <div
          v-for="announcement in bannerAnnouncements"
          :key="announcement.id"
          class="pointer-events-auto w-full max-w-[420px] rounded-2xl shadow-xl border overflow-hidden"
          :class="[getTypeStyle(announcement.type).bg, getTypeStyle(announcement.type).border]"
          role="status"
        >
          <!-- Bar warna tipis di atas -->
          <div class="h-1" :class="getTypeStyle(announcement.type).bar" />
          <div class="p-4 flex items-start gap-3">
            <div
              class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0"
              :class="getTypeStyle(announcement.type).iconBg"
            >
              <component :is="getTypeIcon(announcement.type)" :size="16" />
            </div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-1.5 flex-wrap">
                <span
                  class="inline-flex items-center px-1.5 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wide"
                  :class="getTypeStyle(announcement.type).iconBg"
                >
                  {{ getTypeLabel(announcement.type) }}
                </span>
                <p class="text-sm font-bold text-gray-900 truncate">{{ announcement.title }}</p>
              </div>
              <p class="text-xs text-gray-600 mt-1 leading-relaxed whitespace-pre-line">
                {{ announcement.message }}
              </p>
              <p v-if="announcement.ends_at" class="text-[10px] text-gray-400 mt-1.5">
                Sampai {{ new Date(announcement.ends_at).toLocaleString('id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) }}
              </p>
            </div>
            <button
              type="button"
              class="p-1 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors shrink-0"
              aria-label="Tutup pengumuman"
              @click="dismissAnnouncement(announcement.id)"
            >
              <X :size="14" />
            </button>
          </div>
        </div>
      </TransitionGroup>
    </div>

    <!-- Modal announcement (critical / maintenance besar) -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        leave-active-class="transition-opacity duration-150"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div
          v-if="modalAnnouncement"
          class="fixed inset-0 z-[100] bg-black/50 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <Transition
            enter-active-class="transition duration-200 ease-out"
            leave-active-class="transition duration-150 ease-in"
            enter-from-class="opacity-0 scale-95 translate-y-2"
            enter-to-class="opacity-100 scale-100 translate-y-0"
            appear
          >
            <div class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-6 max-h-[85vh] overflow-y-auto">
              <div
                class="w-12 h-12 rounded-xl flex items-center justify-center mb-4"
                :class="getTypeStyle(modalAnnouncement.type).iconBg"
              >
                <component :is="getTypeIcon(modalAnnouncement.type)" :size="24" />
              </div>
              <span
                class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wide mb-2"
                :class="getTypeStyle(modalAnnouncement.type).iconBg"
              >
                {{ getTypeLabel(modalAnnouncement.type) }}
              </span>
              <h3 class="text-base font-bold text-gray-900">{{ modalAnnouncement.title }}</h3>
              <p class="text-sm text-gray-600 mt-2 leading-relaxed">{{ modalAnnouncement.message }}</p>
              <p v-if="modalAnnouncement.ends_at" class="text-xs text-gray-400 mt-3">
                Estimasi selesai: {{ new Date(modalAnnouncement.ends_at).toLocaleString('id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) }}
              </p>
              <button
                type="button"
                class="mt-5 w-full px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-forest-600 hover:bg-forest-500 transition-colors"
                @click="acknowledgeModal(modalAnnouncement.id)"
              >
                Saya Mengerti
              </button>
            </div>
          </Transition>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
