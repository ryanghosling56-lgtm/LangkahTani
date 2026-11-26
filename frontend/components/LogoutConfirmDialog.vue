<script setup lang="ts">
/**
 * LogoutConfirmDialog - Standalone logout confirmation dialog.
 * Uses its own local state to avoid conflicts with layout state.
 */
import { LogOut } from '@lucide/vue'

const show = defineModel<boolean>({ default: false })
const { logout } = useAuth()

function confirm() {
  show.value = false
  logout()
}

function cancel() {
  show.value = false
}
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-opacity duration-200"
      leave-active-class="transition-opacity duration-150"
      enter-from-class="opacity-0"
      leave-to-class="opacity-0"
    >
      <div
        v-if="show"
        class="fixed inset-0 z-[60] bg-black/40 backdrop-blur-sm flex items-center justify-center p-4"
        @click="cancel"
      >
        <div
          class="bg-white rounded-2xl shadow-xl max-w-sm w-full p-5 max-h-[85vh] overflow-y-auto"
          @click.stop
        >
          <div class="flex items-center gap-3 mb-4">
            <div class="w-10 h-10 bg-amber-100 rounded-xl flex items-center justify-center shrink-0">
              <LogOut :size="18" class="text-amber-600" />
            </div>
            <div>
              <h3 class="text-sm font-bold text-gray-900">Keluar dari Akun?</h3>
              <p class="text-xs text-gray-500 mt-0.5">Anda perlu login kembali untuk mengakses aplikasi.</p>
            </div>
          </div>
          <div class="flex gap-2">
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-gray-100 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-200 transition-colors"
              @click="cancel"
            >
              Batal
            </button>
            <button
              type="button"
              class="flex-1 px-4 py-2.5 bg-red-600 text-white text-sm font-semibold rounded-xl hover:bg-red-500 transition-colors"
              @click="confirm"
            >
              Ya, Keluar
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
