<script setup lang="ts">
/**
 * Admin - Modul Settings
 * Kelola konten dinamis modul Settings user (Profil Saya, Notifikasi, Keamanan,
 * Metode Login, Informasi Akun). Data akun pengguna tetap berasal dari sistem.
 * Konten dikelola lewat form (toggle/angka/teks), bukan raw JSON.
 */
import {
  Loader2,
  Settings,
  User,
  Bell,
  ShieldCheck,
  LogIn,
  Info,
  Pencil,
  AlertCircle,
  Save,
  X,
  Plus,
} from '@lucide/vue'
import { ADMIN_SETTING_MODULES } from '~/composables/useAdmin'
import type { AppSetting } from '~/composables/useAdmin'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Modul Settings - Admin LangkahTani' })

const { fetchSettingsAdmin, saveSetting, deleteSetting, showToast } = useAdmin()

const settings = ref<AppSetting[]>([])
const loading = ref(true)

const moduleIcons: Record<string, any> = {
  profil_saya: User,
  notifikasi: Bell,
  keamanan: ShieldCheck,
  metode_login: LogIn,
  informasi_akun: Info,
}

async function load() {
  loading.value = true
  settings.value = await fetchSettingsAdmin()
  loading.value = false
}

onMounted(load)

// =====================
// Edit modal
// =====================
const editOpen = ref(false)
const editing = ref<AppSetting | null>(null)
const editForm = reactive({
  title: '',
  description: '',
  is_active: true,
  content: {} as Record<string, any>,
})
const formError = ref('')
const saving = ref(false)

function openEdit(setting: AppSetting) {
  editing.value = setting
  editForm.title = setting.title
  editForm.description = setting.description || ''
  editForm.is_active = !!setting.is_active
  editForm.content = JSON.parse(JSON.stringify(setting.content || {}))
  formError.value = ''
  editOpen.value = true
}

function closeEdit() {
  editOpen.value = false
  editing.value = null
}

function contentType(value: any): 'boolean' | 'number' | 'text' {
  if (typeof value === 'boolean') return 'boolean'
  if (typeof value === 'number') return 'number'
  return 'text'
}

// =====================
// Tambah / hapus key konfigurasi
// =====================
const newKey = ref('')
const newKeyType = ref<'boolean' | 'number' | 'text'>('boolean')

function addKey() {
  const key = newKey.value.trim()
  if (!key) {
    formError.value = 'Nama pengaturan wajib diisi'
    return
  }
  if (key in editForm.content) {
    formError.value = `Pengaturan "${key}" sudah ada`
    return
  }
  if (newKeyType.value === 'boolean') editForm.content[key] = true
  else if (newKeyType.value === 'number') editForm.content[key] = 0
  else editForm.content[key] = ''
  newKey.value = ''
  formError.value = ''
}

function removeKey(key: string) {
  delete editForm.content[key]
}

async function saveEdit() {
  formError.value = ''
  if (!editForm.title.trim()) {
    formError.value = 'Judul modul wajib diisi'
    return
  }

  if (!editing.value) return

  // Normalisasi: pastikan angka tersimpan sebagai angka
  const content: Record<string, any> = {}
  for (const [key, value] of Object.entries(editForm.content)) {
    content[key] = value
  }

  saving.value = true
  const ok = await saveSetting({
    title: editForm.title.trim(),
    description: editForm.description.trim() || null,
    is_active: editForm.is_active,
    content,
  }, editing.value.id)
  saving.value = false

  if (ok) {
    showToast('Modul settings berhasil disimpan')
    closeEdit()
    load()
  } else {
    formError.value = 'Gagal menyimpan. Pastikan akun Anda berperan admin.'
  }
}

async function removeSetting(setting: AppSetting) {
  const ok = await deleteSetting(setting.id)
  if (ok) {
    showToast('Modul settings berhasil dihapus')
    load()
  } else {
    showToast('Gagal menghapus modul', 'error')
  }
}
</script>

<template>
  <div class="max-w-4xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <PageHeader
      title="Modul Settings"
      subtitle="Kelola konten dinamis halaman Pengaturan user. Data akun pengguna tetap berasal dari sistem."
    />

    <div v-if="loading" class="flex items-center justify-center py-24">
      <Loader2 :size="24" class="text-forest-600 animate-spin" />
    </div>

    <!-- Empty -->
    <div v-else-if="settings.length === 0" class="bg-white rounded-2xl border border-gray-100 shadow-sm py-16 text-center">
      <div class="w-14 h-14 bg-gray-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
        <Settings :size="26" class="text-gray-400" />
      </div>
      <h3 class="text-base font-bold text-gray-900 mb-1">Belum ada modul settings</h3>
      <p class="text-sm text-gray-500">Jalankan migration 016 untuk membuat modul default.</p>
    </div>

    <!-- Module cards -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div
        v-for="setting in settings"
        :key="setting.id"
        class="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 hover:shadow-md transition-all"
      >
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 rounded-xl bg-forest-50 flex items-center justify-center shrink-0">
            <component :is="moduleIcons[setting.module_key] || Settings" :size="18" class="text-forest-600" />
          </div>
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2">
              <h3 class="text-sm font-bold text-gray-900">{{ setting.title }}</h3>
              <span
                class="px-1.5 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wide"
                :class="setting.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-400'"
              >
                {{ setting.is_active ? 'Aktif' : 'Nonaktif' }}
              </span>
            </div>
            <p class="text-[11px] text-gray-400 mt-0.5">{{ setting.module_key }}</p>
            <p class="text-xs text-gray-500 mt-2 leading-relaxed line-clamp-2">{{ setting.description }}</p>
          </div>
        </div>

        <div class="flex items-center justify-between mt-4 pt-3 border-t border-gray-50">
          <p class="text-[11px] text-gray-400">
            {{ Object.keys(setting.content || {}).length }} pengaturan konfigurasi
          </p>
          <div class="flex items-center gap-1.5">
            <button
              type="button"
              class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-forest-600 bg-forest-50 hover:bg-forest-100 transition-colors"
              @click="openEdit(setting)"
            >
              <Pencil :size="12" />
              Edit
            </button>
            <button
              v-if="!ADMIN_SETTING_MODULES.some(m => m.key === setting.module_key)"
              type="button"
              class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-red-600 bg-red-50 hover:bg-red-100 transition-colors"
              @click="removeSetting(setting)"
            >
              <X :size="12" />
              Hapus
            </button>
          </div>
        </div>
      </div>
    </div>

    <p class="text-xs text-gray-400 mt-4 leading-relaxed">
      Catatan: modul default (Profil Saya, Notifikasi, Keamanan, Metode Login, Informasi Akun) tidak dapat dihapus.
      Pengaturan konfigurasi di bawah setiap modul dipakai oleh halaman Pengaturan user.
    </p>

    <!-- Edit Modal -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        leave-active-class="transition-opacity duration-150"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div
          v-if="editOpen"
          class="fixed inset-0 z-[90] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm"
          @click.self="closeEdit"
        >
          <Transition
            enter-active-class="transition duration-200 ease-out"
            leave-active-class="transition duration-150 ease-in"
            enter-from-class="opacity-0 scale-95 translate-y-2"
            enter-to-class="opacity-100 scale-100 translate-y-0"
            leave-from-class="opacity-100 scale-100 translate-y-0"
            leave-to-class="opacity-0 scale-95 translate-y-2"
          >
            <div
              v-if="editOpen"
              class="w-full max-w-lg bg-white rounded-2xl shadow-xl border border-gray-200 overflow-hidden"
            >
              <div class="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
                <h3 class="text-sm font-bold text-gray-900">Edit Modul Settings</h3>
                <button
                  type="button"
                  class="p-1 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
                  @click="closeEdit"
                >
                  <X :size="16" />
                </button>
              </div>

              <div class="p-5 space-y-4 max-h-[70vh] overflow-y-auto">
                <div
                  v-if="formError"
                  class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
                  role="alert"
                >
                  <AlertCircle :size="16" class="text-red-500 mt-0.5 shrink-0" />
                  <p class="text-sm text-red-700">{{ formError }}</p>
                </div>

                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Judul Modul</label>
                  <input
                    v-model="editForm.title"
                    type="text"
                    class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                  />
                </div>

                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Deskripsi</label>
                  <textarea
                    v-model="editForm.description"
                    rows="2"
                    class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors resize-none"
                  />
                </div>

                <label class="flex items-center gap-2.5 cursor-pointer select-none">
                  <input
                    v-model="editForm.is_active"
                    type="checkbox"
                    class="w-4 h-4 rounded border-gray-300 text-forest-600 focus:ring-forest-500"
                  />
                  <span class="text-sm text-gray-700">Modul aktif (ditampilkan di Settings user)</span>
                </label>

                <!-- Konfigurasi form (toggle / angka / teks) -->
                <div>
                  <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
                    Pengaturan Konfigurasi
                  </label>

                  <div v-if="Object.keys(editForm.content).length === 0" class="p-4 bg-gray-50 border border-dashed border-gray-200 rounded-xl text-center">
                    <p class="text-xs text-gray-400">Belum ada pengaturan. Tambahkan di bawah.</p>
                  </div>

                  <div v-else class="space-y-2">
                    <div
                      v-for="(value, key) in editForm.content"
                      :key="key"
                      class="flex items-center justify-between gap-3 p-3 bg-gray-50 border border-gray-100 rounded-xl"
                    >
                      <div class="min-w-0">
                        <p class="text-sm font-medium text-gray-800 truncate">{{ key }}</p>
                        <p class="text-[10px] text-gray-400 uppercase tracking-wide">
                          {{ contentType(value) === 'boolean' ? 'Toggle' : contentType(value) === 'number' ? 'Angka' : 'Teks' }}
                        </p>
                      </div>

                      <!-- Toggle untuk boolean -->
                      <button
                        v-if="contentType(value) === 'boolean'"
                        type="button"
                        role="switch"
                        :aria-checked="value"
                        class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-forest-500 focus:ring-offset-2"
                        :class="value ? 'bg-forest-600' : 'bg-gray-300'"
                        @click="editForm.content[key] = !editForm.content[key]"
                      >
                        <span
                          class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform"
                          :class="value ? 'translate-x-6' : 'translate-x-1'"
                        />
                      </button>

                      <!-- Input angka untuk number -->
                      <input
                        v-else-if="contentType(value) === 'number'"
                        v-model.number="editForm.content[key]"
                        type="number"
                        class="w-24 px-3 py-1.5 bg-white border border-gray-200 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                      />

                      <!-- Input teks untuk string -->
                      <input
                        v-else
                        v-model="editForm.content[key]"
                        type="text"
                        class="w-40 px-3 py-1.5 bg-white border border-gray-200 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                      />

                      <button
                        type="button"
                        class="p-1.5 rounded-lg text-gray-400 hover:bg-red-50 hover:text-red-600 transition-colors shrink-0"
                        title="Hapus pengaturan"
                        @click="removeKey(key)"
                      >
                        <X :size="13" />
                      </button>
                    </div>
                  </div>

                  <!-- Tambah pengaturan baru -->
                  <div class="mt-3 p-3 border border-gray-100 rounded-xl bg-white">
                    <p class="text-[11px] font-semibold text-gray-500 mb-2">Tambah pengaturan baru</p>
                    <div class="flex flex-wrap items-center gap-2">
                      <input
                        v-model="newKey"
                        type="text"
                        placeholder="nama_pengaturan"
                        class="flex-1 min-w-[140px] px-3 py-2 bg-white border border-gray-200 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                        @keyup.enter="addKey"
                      />
                      <select
                        v-model="newKeyType"
                        class="px-3 py-2 bg-white border border-gray-200 rounded-lg text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
                      >
                        <option value="boolean">Toggle</option>
                        <option value="number">Angka</option>
                        <option value="text">Teks</option>
                      </select>
                      <button
                        type="button"
                        class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-semibold text-forest-600 bg-forest-50 hover:bg-forest-100 transition-colors"
                        @click="addKey"
                      >
                        <Plus :size="13" />
                        Tambah
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <div class="px-5 py-4 border-t border-gray-100 flex items-center justify-end gap-2">
                <button
                  type="button"
                  class="px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
                  @click="closeEdit"
                >
                  Batal
                </button>
                <button
                  type="button"
                  :disabled="saving"
                  class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
                  @click="saveEdit"
                >
                  <Loader2 v-if="saving" :size="14" class="animate-spin" />
                  <Save v-else :size="14" />
                  {{ saving ? 'Menyimpan...' : 'Simpan' }}
                </button>
              </div>
            </div>
          </Transition>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>