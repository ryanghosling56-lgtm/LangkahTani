<script setup lang="ts">
/**
 * Admin - Notifikasi/Pengumuman Manual
 * Dev mengirim pengumuman ke seluruh user (maintenance, kendala, info)
 * tanpa deploy ulang. Banner tampil di semua halaman dashboard user.
 */
import {
  Megaphone,
  Plus,
  Pencil,
  Trash2,
  Loader2,
  Info,
  AlertTriangle,
  Wrench,
  ShieldAlert,
  Power,
  PowerOff,
  X,
  Search,
} from '@lucide/vue'
import type { AppAnnouncement, AnnouncementType } from '~/composables/useAdmin'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Notifikasi Manual - Admin LangkahTani' })

const {
  fetchAnnouncementsAdmin,
  saveAnnouncement,
  deleteAnnouncement,
  toggleAnnouncementActive,
  showToast,
} = useAdmin()

// List state
const announcements = ref<AppAnnouncement[]>([])
const loading = ref(true)
const statusFilter = ref<'all' | 'active' | 'inactive'>('all')
const searchQuery = ref('')
const typeFilter = ref<'' | AnnouncementType>('')

// Form state
const showForm = ref(false)
const editingId = ref<string | null>(null)
const saving = ref(false)
const formError = ref<string | null>(null)

const form = ref<{
  title: string
  message: string
  type: AnnouncementType
  is_active: boolean
  show_modal: boolean
  use_schedule: boolean
  starts_at: string
  ends_at: string
}>({
  title: '',
  message: '',
  type: 'info',
  is_active: true,
  show_modal: false,
  use_schedule: false,
  starts_at: '',
  ends_at: '',
})

// Delete state
const deleteTarget = ref<AppAnnouncement | null>(null)
const deleting = ref(false)

const TYPE_OPTIONS: { value: AnnouncementType; label: string; desc: string; icon: any }[] = [
  { value: 'info', label: 'Info', desc: 'Informasi umum / update fitur', icon: Info },
  { value: 'warning', label: 'Peringatan', desc: 'Kendala yang perlu diperhatikan user', icon: AlertTriangle },
  { value: 'maintenance', label: 'Maintenance', desc: 'Server/sistem sedang diperbaiki', icon: Wrench },
  { value: 'critical', label: 'Kritis', desc: 'Gangguan besar, butuh perhatian segera', icon: ShieldAlert },
]

const hasFilter = computed(() =>
  statusFilter.value !== 'all' || !!typeFilter.value || !!searchQuery.value.trim(),
)

function resetFilters() {
  statusFilter.value = 'all'
  typeFilter.value = ''
  searchQuery.value = ''
}

const filtered = computed(() => {
  let list = announcements.value
  if (statusFilter.value === 'active') list = list.filter(a => a.is_active)
  if (statusFilter.value === 'inactive') list = list.filter(a => !a.is_active)
  if (typeFilter.value) list = list.filter(a => a.type === typeFilter.value)
  const q = searchQuery.value.trim().toLowerCase()
  if (q) {
    list = list.filter(a =>
      a.title.toLowerCase().includes(q) || (a.message || '').toLowerCase().includes(q),
    )
  }
  return list
})

const activeCount = computed(() => announcements.value.filter(a => a.is_active).length)

async function load() {
  loading.value = true
  const data = await fetchAnnouncementsAdmin()
  announcements.value = data
  loading.value = false
}

onMounted(load)

function openCreate() {
  editingId.value = null
  form.value = {
    title: '',
    message: '',
    type: 'info',
    is_active: true,
    show_modal: false,
    use_schedule: false,
    starts_at: '',
    ends_at: '',
  }
  formError.value = null
  showForm.value = true
}

function openEdit(a: AppAnnouncement) {
  editingId.value = a.id
  form.value = {
    title: a.title,
    message: a.message,
    type: a.type,
    is_active: a.is_active,
    show_modal: a.show_modal,
    use_schedule: !!(a.starts_at || a.ends_at),
    starts_at: a.starts_at ? toLocalInput(a.starts_at) : '',
    ends_at: a.ends_at ? toLocalInput(a.ends_at) : '',
  }
  formError.value = null
  showForm.value = true
}

function toLocalInput(iso: string): string {
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function closeForm() {
  showForm.value = false
  editingId.value = null
}

async function handleSave() {
  // Validasi form
  if (!form.value.title.trim()) {
    formError.value = 'Judul wajib diisi.'
    return
  }
  if (!form.value.message.trim()) {
    formError.value = 'Pesan wajib diisi.'
    return
  }
  if (form.value.message.length > 500) {
    formError.value = 'Pesan maksimal 500 karakter.'
    return
  }
  if (form.value.use_schedule && form.value.starts_at && form.value.ends_at) {
    if (new Date(form.value.ends_at) <= new Date(form.value.starts_at)) {
      formError.value = 'Waktu selesai harus setelah waktu mulai.'
      return
    }
  }

  saving.value = true
  formError.value = null

  const payload: Partial<AppAnnouncement> = {
    title: form.value.title.trim(),
    message: form.value.message.trim(),
    type: form.value.type,
    is_active: form.value.is_active,
    show_modal: form.value.show_modal,
    starts_at: form.value.use_schedule && form.value.starts_at
      ? new Date(form.value.starts_at).toISOString()
      : null,
    ends_at: form.value.use_schedule && form.value.ends_at
      ? new Date(form.value.ends_at).toISOString()
      : null,
  }

  const ok = await saveAnnouncement(payload, editingId.value || undefined)
  saving.value = false

  if (ok) {
    showToast(editingId.value ? 'Pengumuman diperbarui' : 'Pengumuman dibuat', 'success')
    closeForm()
    await load()
  } else {
    formError.value = 'Gagal menyimpan. Pastikan Anda login sebagai admin dan coba lagi.'
  }
}

async function handleToggle(a: AppAnnouncement) {
  const ok = await toggleAnnouncementActive(a)
  if (ok) {
    showToast(a.is_active ? 'Pengumuman dinonaktifkan' : 'Pengumuman diaktifkan', 'info')
    await load()
  } else {
    showToast('Gagal mengubah status', 'error')
  }
}

async function handleDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  const ok = await deleteAnnouncement(deleteTarget.value.id)
  deleting.value = false
  if (ok) {
    showToast('Pengumuman dihapus', 'success')
    deleteTarget.value = null
    await load()
  } else {
    showToast('Gagal menghapus', 'error')
  }
}

function formatDate(iso: string | null): string {
  if (!iso) return '-'
  return new Date(iso).toLocaleString('id-ID', {
    day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

function getTypeMeta(type: AnnouncementType) {
  return TYPE_OPTIONS.find(t => t.value === type) || TYPE_OPTIONS[0]
}
</script>

<template>
  <div class="p-4 lg:p-8 max-w-5xl mx-auto">
    <!-- Header -->
    <div class="flex items-start justify-between gap-4 mb-6">
      <div>
        <h1 class="text-xl font-display font-bold text-charcoal flex items-center gap-2">
          <Megaphone :size="22" class="text-forest-600" />
          Notifikasi Manual
        </h1>
        <p class="text-sm text-gray-500 mt-1">
          Kirim pengumuman ke seluruh user (maintenance, kendala, info) tanpa deploy ulang.
        </p>
      </div>
      <button
        type="button"
        class="flex items-center gap-2 px-4 py-2.5 bg-forest-600 text-white text-sm font-semibold rounded-xl hover:bg-forest-500 transition-colors shadow-sm shrink-0"
        @click="openCreate"
      >
        <Plus :size="16" />
        Buat Pengumuman
      </button>
    </div>

    <!-- Active banner indicator -->
    <div
      v-if="activeCount > 0"
      class="flex items-center gap-2 p-3 bg-amber-50 border border-amber-200 rounded-xl mb-5"
    >
      <span class="relative flex h-2.5 w-2.5">
        <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
        <span class="relative inline-flex rounded-full h-2.5 w-2.5 bg-amber-500" />
      </span>
      <p class="text-xs font-semibold text-amber-800">
        {{ activeCount }} pengumuman aktif - sedang tampil di aplikasi user
      </p>
    </div>

    <!-- Search + Filter -->
    <div class="flex flex-col sm:flex-row gap-3 mb-3">
      <div class="relative flex-1">
        <Search :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Cari judul atau isi pengumuman..."
          class="w-full pl-10 pr-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
        />
      </div>
      <select
        v-model="typeFilter"
        class="px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
      >
        <option value="">Semua Tipe</option>
        <option v-for="t in TYPE_OPTIONS" :key="t.value" :value="t.value">{{ t.label }}</option>
      </select>
    </div>

    <div class="flex items-center justify-between gap-3 mb-5">
      <div class="inline-flex items-center gap-1 p-1 bg-gray-100 rounded-xl">
        <button
          v-for="f in [
            { key: 'all' as const, label: 'Semua' },
            { key: 'active' as const, label: 'Aktif' },
            { key: 'inactive' as const, label: 'Nonaktif' },
          ]"
          :key="f.key"
          type="button"
          class="px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all"
          :class="statusFilter === f.key ? 'bg-white text-forest-700 shadow-sm' : 'text-gray-500 hover:text-gray-700'"
          @click="statusFilter = f.key"
        >
          {{ f.label }}
        </button>
      </div>
      <button
        v-if="hasFilter"
        type="button"
        class="text-xs font-semibold text-forest-700 hover:underline"
        @click="resetFilters"
      >
        Reset filter
      </button>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center py-20">
      <Loader2 :size="24" class="text-forest-500 animate-spin" />
    </div>

    <!-- Empty -->
    <div v-else-if="filtered.length === 0" class="flex flex-col items-center justify-center py-20">
      <div class="w-16 h-16 bg-gray-100 rounded-2xl flex items-center justify-center mb-4">
        <Megaphone :size="28" class="text-gray-300" />
      </div>
      <h3 class="text-sm font-bold text-gray-700 mb-1">
        {{ hasFilter ? 'Tidak ada pengumuman yang cocok' : 'Belum ada pengumuman' }}
      </h3>
      <p class="text-xs text-gray-500">
        {{ hasFilter ? 'Coba ubah kata kunci atau filter.' : 'Buat pengumuman untuk menginformasikan user saat ada kendala atau maintenance.' }}
      </p>
    </div>

    <!-- List -->
    <div v-else class="space-y-3">
      <div
        v-for="a in filtered"
        :key="a.id"
        class="bg-white rounded-2xl border p-4 transition-all"
        :class="a.is_active ? 'border-forest-200 shadow-sm' : 'border-gray-100 opacity-75'"
      >
        <div class="flex items-start gap-3">
          <!-- Type icon -->
          <div
            class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
            :class="{
              'bg-blue-100 text-blue-600': a.type === 'info',
              'bg-amber-100 text-amber-600': a.type === 'warning',
              'bg-amber-100 text-amber-700': a.type === 'maintenance',
              'bg-red-100 text-red-600': a.type === 'critical',
            }"
          >
            <component :is="getTypeMeta(a.type).icon" :size="18" />
          </div>

          <!-- Content -->
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 flex-wrap mb-1">
              <span
                class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wide"
                :class="{
                  'bg-blue-50 text-blue-700': a.type === 'info',
                  'bg-amber-50 text-amber-700': a.type === 'warning' || a.type === 'maintenance',
                  'bg-red-50 text-red-700': a.type === 'critical',
                }"
              >
                {{ getTypeMeta(a.type).label }}
              </span>
              <span
                v-if="a.show_modal"
                class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold bg-purple-50 text-purple-700"
              >
                Modal
              </span>
              <span
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold"
                :class="a.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-500'"
              >
                <span class="w-1.5 h-1.5 rounded-full" :class="a.is_active ? 'bg-emerald-500' : 'bg-gray-400'" />
                {{ a.is_active ? 'Aktif' : 'Nonaktif' }}
              </span>
            </div>
            <h3 class="text-sm font-bold text-gray-900">{{ a.title }}</h3>
            <p class="text-xs text-gray-600 mt-1 leading-relaxed whitespace-pre-line">{{ a.message }}</p>

            <!-- Schedule info -->
            <div v-if="a.starts_at || a.ends_at" class="flex items-center gap-3 mt-2 text-[11px] text-gray-400">
              <span v-if="a.starts_at">Mulai: {{ formatDate(a.starts_at) }}</span>
              <span v-if="a.ends_at">Berakhir: {{ formatDate(a.ends_at) }}</span>
            </div>
            <p class="text-[11px] text-gray-400 mt-1">Dibuat: {{ formatDate(a.created_at) }}</p>
          </div>

          <!-- Actions -->
          <div class="flex items-center gap-1 shrink-0">
            <button
              type="button"
              class="p-2 rounded-lg transition-colors"
              :class="a.is_active
                ? 'text-amber-600 hover:bg-amber-50'
                : 'text-emerald-600 hover:bg-emerald-50'"
              :title="a.is_active ? 'Nonaktifkan' : 'Aktifkan'"
              @click="handleToggle(a)"
            >
              <PowerOff v-if="a.is_active" :size="16" />
              <Power v-else :size="16" />
            </button>
            <button
              type="button"
              class="p-2 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700 transition-colors"
              title="Edit"
              @click="openEdit(a)"
            >
              <Pencil :size="16" />
            </button>
            <button
              type="button"
              class="p-2 rounded-lg text-red-500 hover:bg-red-50 hover:text-red-600 transition-colors"
              title="Hapus"
              @click="deleteTarget = a"
            >
              <Trash2 :size="16" />
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Form Modal -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        leave-active-class="transition-opacity duration-150"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div
          v-if="showForm"
          class="fixed inset-0 z-[90] bg-black/40 backdrop-blur-sm flex items-start justify-center p-4 overflow-y-auto"
          @click.self="closeForm"
        >
          <div class="bg-white rounded-2xl shadow-xl max-w-lg w-full p-5 my-8">
            <div class="flex items-center justify-between mb-4">
              <h3 class="text-sm font-bold text-gray-900">
                {{ editingId ? 'Edit Pengumuman' : 'Buat Pengumuman Baru' }}
              </h3>
              <button
                type="button"
                class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
                @click="closeForm"
              >
                <X :size="16" />
              </button>
            </div>

            <div class="space-y-4">
              <!-- Type -->
              <div>
                <label class="block text-xs font-semibold text-gray-700 mb-2">Tipe Pengumuman</label>
                <div class="grid grid-cols-2 gap-2">
                  <button
                    v-for="t in TYPE_OPTIONS"
                    :key="t.value"
                    type="button"
                    class="flex items-start gap-2 p-2.5 rounded-xl border-2 text-left transition-all"
                    :class="form.type === t.value
                      ? 'border-forest-500 bg-forest-50'
                      : 'border-gray-200 hover:border-gray-300'"
                    @click="form.type = t.value"
                  >
                    <component :is="t.icon" :size="15" class="mt-0.5 shrink-0" :class="form.type === t.value ? 'text-forest-600' : 'text-gray-400'" />
                    <div class="min-w-0">
                      <p class="text-xs font-bold" :class="form.type === t.value ? 'text-forest-700' : 'text-gray-700'">{{ t.label }}</p>
                      <p class="text-[10px] text-gray-500 leading-snug">{{ t.desc }}</p>
                    </div>
                  </button>
                </div>
              </div>

              <!-- Title -->
              <div>
                <label class="block text-xs font-semibold text-gray-700 mb-1.5">Judul</label>
                <input
                  v-model="form.title"
                  type="text"
                  maxlength="100"
                  placeholder="Misal: Maintenance Server Terjadwal"
                  class="w-full px-3 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
                />
              </div>

              <!-- Message -->
              <div>
                <div class="flex items-center justify-between mb-1.5">
                  <label class="block text-xs font-semibold text-gray-700">Pesan</label>
                  <span class="text-[10px] text-gray-400">{{ form.message.length }}/500</span>
                </div>
                <textarea
                  v-model="form.message"
                  rows="4"
                  maxlength="500"
                  placeholder="Jelaskan kondisi yang sedang terjadi dan apa yang perlu dilakukan user..."
                  class="w-full px-3 py-2.5 rounded-xl border border-gray-200 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
                />
              </div>

              <!-- Options -->
              <div class="space-y-2">
                <label class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl cursor-pointer">
                  <input v-model="form.is_active" type="checkbox" class="w-4 h-4 accent-forest-600" />
                  <div>
                    <p class="text-xs font-semibold text-gray-700">Aktifkan sekarang</p>
                    <p class="text-[10px] text-gray-500">Pengumuman langsung tampil di aplikasi user</p>
                  </div>
                </label>
                <label class="flex items-center gap-2.5 p-3 bg-gray-50 rounded-xl cursor-pointer">
                  <input v-model="form.show_modal" type="checkbox" class="w-4 h-4 accent-forest-600" />
                  <div>
                    <p class="text-xs font-semibold text-gray-700">Tampilkan sebagai modal</p>
                    <p class="text-[10px] text-gray-500">User harus klik "Saya Mengerti" (untuk maintenance besar)</p>
                  </div>
                </label>
              </div>

              <!-- Schedule -->
              <div class="border border-gray-100 rounded-xl p-3">
                <label class="flex items-center gap-2.5 cursor-pointer">
                  <input v-model="form.use_schedule" type="checkbox" class="w-4 h-4 accent-forest-600" />
                  <p class="text-xs font-semibold text-gray-700">Jadwalkan waktu tampil</p>
                </label>
                <div v-if="form.use_schedule" class="grid grid-cols-2 gap-3 mt-3">
                  <div>
                    <label class="block text-[10px] font-semibold text-gray-500 mb-1">Mulai (opsional)</label>
                    <input
                      v-model="form.starts_at"
                      type="datetime-local"
                      class="w-full px-2.5 py-2 rounded-lg border border-gray-200 text-xs focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
                    />
                  </div>
                  <div>
                    <label class="block text-[10px] font-semibold text-gray-500 mb-1">Berakhir (opsional)</label>
                    <input
                      v-model="form.ends_at"
                      type="datetime-local"
                      class="w-full px-2.5 py-2 rounded-lg border border-gray-200 text-xs focus:outline-none focus:ring-2 focus:ring-forest-100 focus:border-forest-400"
                    />
                  </div>
                </div>
              </div>

              <!-- Error -->
              <div v-if="formError" class="p-3 bg-red-50 border border-red-200 rounded-xl">
                <p class="text-xs text-red-700">{{ formError }}</p>
              </div>

              <!-- Actions -->
              <div class="flex gap-2 pt-1">
                <button
                  type="button"
                  class="flex-1 px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
                  @click="closeForm"
                >
                  Batal
                </button>
                <button
                  type="button"
                  :disabled="saving"
                  class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-500 transition-colors disabled:opacity-60"
                  @click="handleSave"
                >
                  <Loader2 v-if="saving" :size="14" class="animate-spin" />
                  {{ editingId ? 'Simpan Perubahan' : 'Buat Pengumuman' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- Delete Confirmation -->
    <ConfirmDialog
      :open="!!deleteTarget"
      title="Hapus Pengumuman?"
      :message="`Pengumuman '${deleteTarget?.title}' akan dihapus permanen dan tidak lagi tampil di aplikasi user.`"
      confirm-text="Ya, Hapus"
      :loading="deleting"
      @confirm="handleDelete"
      @cancel="deleteTarget = null"
    />

  </div>
</template>
