<script setup lang="ts">
/**
 * Admin - Kelola Chat AI (HUB, gaya Kelola Pengetahuan/Tasks)
 * 5 modul dalam satu halaman dengan tab:
 *   Overview · Percakapan · Model & Provider · Knowledge & Prompt · Penggunaan & Limit
 * Read-only untuk percakapan user; CRUD untuk model/provider/settings.
 */
import {
  BotMessageSquare, LayoutDashboard, MessagesSquare, Boxes, BookMarked, Gauge,
  Loader2, RefreshCw, Search, MessageSquare, Camera, X, Plus, Pencil, Trash2,
  Power, Save, CheckCircle2, XCircle, AlertCircle, Image as ImageIcon, Play,
} from '@lucide/vue'
import type { AvailableModel } from '~/composables/useAdminAI'

definePageMeta({
  layout: 'admin',
  middleware: 'admin',
})

useHead({ title: 'Kelola Chat AI - Admin LangkahTani' })

const {
  fetchOverview, fetchConversations, fetchConversationDetail,
  fetchProviders, fetchAvailableModels, createProvider, updateProvider, deleteProvider,
  createModel, updateModel, deleteModel,
  fetchCredentials, createCredential, updateCredential, deleteCredential,
  fetchAISettings, updateAISettings, fetchUsage, bootstrapEnvCredentials, testProvider,
  syncModels, pruneModels,
} = useAdminAI()

type Tab = 'overview' | 'conversations' | 'models' | 'knowledge' | 'usage'
const activeTab = ref<Tab>('overview')
const tabs: { id: Tab; label: string; icon: any }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'conversations', label: 'Percakapan', icon: MessagesSquare },
  { id: 'models', label: 'Model & Provider', icon: Boxes },
  { id: 'knowledge', label: 'Knowledge & Prompt', icon: BookMarked },
  { id: 'usage', label: 'Penggunaan & Limit', icon: Gauge },
]

const loading = ref(false)
const toast = ref<{ ok: boolean; msg: string } | null>(null)
function notify(ok: boolean, msg: string) {
  toast.value = { ok, msg }
  setTimeout(() => (toast.value = null), 3500)
}

const nf = new Intl.NumberFormat('id-ID')
function fmtNum(n: number | null | undefined) { return nf.format(n ?? 0) }
function fmtDate(s: string | null | undefined) {
  if (!s) return '—'
  return new Date(s).toLocaleString('id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

// Waktu relatif utk last_used_at & last_error ("3 jam lalu")
function fmtRel(s: string | null | undefined) {
  if (!s) return ''
  const t = new Date(s).getTime()
  if (Number.isNaN(t)) return ''
  const diff = Math.max(0, Date.now() - t)
  const m = Math.floor(diff / 60_000)
  if (m < 1) return 'baru saja'
  if (m < 60) return `${m} menit lalu`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h} jam lalu`
  const d = Math.floor(h / 24)
  return `${d} hari lalu`
}

// Status LIVE credential dari backend (healthy / cooldown + sisa detik)
function credStatus(c: any) {
  if (c.status === 'cooldown') {
    const kind = c.cooldown_kind === 'auth' ? 'key ditolak (auth)' : 'rate limit'
    const sisa = c.cooldown_remaining_s > 0 ? ` · coba lagi ${c.cooldown_remaining_s}s` : ''
    return { text: `Cooldown: ${kind}${sisa}`, cls: 'bg-amber-50 text-amber-700 border-amber-200', dot: 'bg-amber-500' }
  }
  return { text: 'Sehat', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', dot: 'bg-emerald-500' }
}

// ===================== 1. OVERVIEW =====================
const overview = ref<any>(null)
async function loadOverview() {
  loading.value = true
  overview.value = await fetchOverview()
  loading.value = false
  if (!overview.value) notify(false, 'Gagal memuat overview')
}

// ===================== 2. PERCAKAPAN =====================
const convs = ref<any[]>([])
const convSearch = ref('')
const convType = ref('')
const convDetail = ref<any>(null)
const convDetailOpen = ref(false)
const convLoadingDetail = ref(false)
let convSearchTimer: any = null

async function loadConversations() {
  loading.value = true
  const res = await fetchConversations({
    type: convType.value || undefined,
    search: convSearch.value || undefined,
    limit: 50,
  })
  convs.value = res?.data ?? []
  loading.value = false
}
function onConvSearch() {
  clearTimeout(convSearchTimer)
  convSearchTimer = setTimeout(loadConversations, 400)
}
async function openConvDetail(id: string) {
  convLoadingDetail.value = true
  convDetail.value = await fetchConversationDetail(id)
  convLoadingDetail.value = false
  convDetailOpen.value = true
}

// ===================== 3. MODEL & PROVIDER =====================
const providers = ref<any[]>([])
const envFallback = ref<any[]>([])
const showProviderForm = ref(false)
const editProvider = ref<any>(null)
const showModelForm = ref(false)
const editModel = ref<any>(null)

const emptyProvider = () => ({
  name: '', slug: '', api_key_env: '', priority: 100, is_active: true,
})
const emptyModel = (providerId = '') => ({
  provider_id: providerId, name: '', label: '', supports_text: true,
  supports_image: false, supports_streaming: true, notes: '', priority: 100, is_active: true,
})
const providerForm = ref(emptyProvider())
const modelForm = ref(emptyModel())
const availableModels = ref<AvailableModel[]>([])
const loadingModels = ref(false)
const availableError = ref('')

// ---- API Keys / Credential (Tahap 4 — backend enkripsi, UI hanya masked) ----
const credentials = ref<any[]>([])
const credPending = ref(false) // true = migrasi 040 belum dijalankan
const showCredForm = ref(false)
const editCred = ref<any>(null)
const emptyCred = (providerId = '') => ({
  provider_id: providerId, name: '', api_key: '', project_id: '', priority: 100, is_active: true,
})
const credForm = ref(emptyCred())
function credsByProvider(pid: string) {
  return credentials.value.filter((c) => c.provider_id === pid)
}

async function loadAvailableModels() {
  const pid = modelForm.value.provider_id
  if (!pid) return
  loadingModels.value = true
  availableError.value = ''
  const list = await fetchAvailableModels(pid)
  availableModels.value = list
  loadingModels.value = false
  if (!list.length) availableError.value = 'Daftar tidak bisa diambil (cek API key env provider ini) — isi nama model manual.'
}
function pickAvailable(m: any) {
  modelForm.value.name = m.name
  modelForm.value.label = m.label || m.name
  if (m.supports_image) modelForm.value.supports_image = true
}
function openNewModel(providerId: string) {
  editModel.value = null
  modelForm.value = emptyModel(providerId)
  availableModels.value = []
  availableError.value = ''
  showModelForm.value = true
  loadAvailableModels()
}
function openEditModel(m: any) {
  editModel.value = m
  modelForm.value = { ...m }
  availableModels.value = []
  availableError.value = ''
  showModelForm.value = true
  loadAvailableModels()
}

async function loadProviders() {
  loading.value = true
  const res = await fetchProviders()
  providers.value = res?.data ?? []
  envFallback.value = res?.env_fallback ?? []
  credPending.value = Boolean(res?.credentials_migrasi_pending)
  const credRes = await fetchCredentials()
  credentials.value = credRes?.data ?? []
  if (credRes?.migrasi_pending) credPending.value = true
  loading.value = false
}
function openNewProvider() { editProvider.value = null; providerForm.value = emptyProvider(); showProviderForm.value = true }
function openEditProvider(p: any) { editProvider.value = p; providerForm.value = { ...p }; showProviderForm.value = true }
async function saveProvider() {
  try {
    if (editProvider.value) await updateProvider(editProvider.value.id, providerForm.value)
    else await createProvider(providerForm.value)
    showProviderForm.value = false
    notify(true, editProvider.value ? 'Provider diperbarui' : 'Provider ditambahkan')
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || e?.message || 'Gagal menyimpan provider')
  }
}
async function toggleProvider(p: any) {
  try {
    await updateProvider(p.id, { ...p, is_active: !p.is_active })
    await loadProviders()
  } catch { notify(false, 'Gagal mengubah status provider') }
}

// ===== T29: Sinkron model SELEKTIF (bukan seluruh katalog provider) =====
const syncSummaries = ref<Record<string, any>>({})
const syncErrors = ref<Record<string, string>>({})

const showSyncModal = ref(false)
const syncProvider = ref<any>(null)
const syncCatalog = ref<AvailableModel[]>([])
const syncLoading = ref(false)
const syncSaving = ref(false)
const syncSearch = ref('')
const syncCategory = ref<'all' | 'chat_teks' | 'analisis_foto' | 'keduanya'>('all')
const syncSelected = ref<string[]>([])
const SYNC_MIN = 5
const SYNC_MAX = 60

const syncMin = computed(() => {
  const total = syncCatalog.value.length
  return total ? Math.min(SYNC_MIN, total) : SYNC_MIN
})
const syncFiltered = computed(() => {
  const q = syncSearch.value.trim().toLowerCase()
  return syncCatalog.value.filter((m) => {
    if (syncCategory.value !== 'all' && m.category !== syncCategory.value) return false
    if (!q) return true
    return `${m.name} ${m.label || ''}`.toLowerCase().includes(q)
  })
})
const syncExistingNames = computed(
  () => new Set((syncProvider.value?.models || []).map((m: any) => m.name)),
)
const syncCanSave = computed(
  () =>
    syncCatalog.value.length > 0 &&
    syncSelected.value.length >= syncMin.value &&
    syncSelected.value.length <= SYNC_MAX,
)

function toggleSyncModel(name: string) {
  const i = syncSelected.value.indexOf(name)
  if (i >= 0) syncSelected.value.splice(i, 1)
  else if (syncSelected.value.length < SYNC_MAX) syncSelected.value.push(name)
}

async function openSyncModels(p: any) {
  syncProvider.value = p
  // Mulai KOSONG: admin memilih sendiri model yang dipakai (minimal 5).
  // Ini mencegah perilaku lama mengimpor seluruh katalog provider.
  syncSelected.value = []
  syncSearch.value = ''
  syncCategory.value = 'all'
  syncCatalog.value = []
  showSyncModal.value = true
  syncLoading.value = true
  try {
    syncCatalog.value = await fetchAvailableModels(p.id)
  } finally {
    syncLoading.value = false
  }
}

function closeSyncModal() {
  if (syncSaving.value) return
  showSyncModal.value = false
}

async function confirmSyncModels() {
  const p = syncProvider.value
  if (!p || !syncCanSave.value || syncSaving.value) return
  syncSaving.value = true
  delete syncErrors.value[p.id]
  try {
    const res = await syncModels(p.id, syncSelected.value)
    syncSummaries.value[p.id] = res
    notify(
      true,
      `Sinkron ${p.name}: ${res.selected ?? syncSelected.value.length} model dipilih, `
        + `+${res.added} baru, ${res.updated} diperbarui`,
    )
    showSyncModal.value = false
    await loadProviders()
  } catch (e: any) {
    const msg = e?.data?.detail || e?.message || 'Gagal menyinkronkan model'
    syncErrors.value[p.id] = msg
    notify(false, msg)
  } finally {
    syncSaving.value = false
  }
}

// Kategori 3 (eksklusif) — kunci sama dengan backend model_catalog
const CATEGORY_LABELS: Record<string, string> = {
  keduanya: 'Chat & Foto',
  chat_teks: 'Chat Teks',
  analisis_foto: 'Analisis Foto',
}
const modelSearch = ref('')

function groupedModels(p: any) {
  const groups = [
    { key: 'keduanya', items: [] as any[] },
    { key: 'chat_teks', items: [] as any[] },
    { key: 'analisis_foto', items: [] as any[] },
  ]
  const q = modelSearch.value.trim().toLowerCase()
  const models = q
    ? (p.models || []).filter((m: any) =>
        `${m.name} ${m.label || ''}`.toLowerCase().includes(q),
      )
    : (p.models || [])
  for (const m of models) {
    const cat = m.category
      || (m.supports_text && m.supports_image ? 'keduanya'
        : m.supports_image ? 'analisis_foto' : 'chat_teks')
    const g = groups.find((x) => x.key === cat) || groups[1]
    g.items.push(m)
  }
  return groups
    .filter((g) => g.items.length)
    .map((g) => ({ ...g, label: CATEGORY_LABELS[g.key] || g.key }))
}

// ---- Tes Provider: kirim pesan uji nyata ke model aktif provider ----
const testingProvider = ref<string | null>(null)
const providerTestResult = ref<{ id: string; ok: boolean; model?: string | null; latency_ms?: number; sample?: string; error?: string } | null>(null)

async function runProviderTest(p: any) {
  if (testingProvider.value) return
  testingProvider.value = p.id
  providerTestResult.value = null
  const res = await testProvider(p.id)
  providerTestResult.value = { id: p.id, ...res }
  testingProvider.value = null
  // Refresh status key (last_used_at berubah setelah tes)
  const credRes = await fetchCredentials()
  credentials.value = credRes?.data ?? []
}
function inactiveModelCount(p: any): number {
  return (p.models || []).filter((m: any) => !m.is_active).length
}

/** Bersihkan sisa impor massal lama (mis. OpenRouter 300+ model nonaktif). */
async function pruneInactiveModels(p: any) {
  const n = inactiveModelCount(p)
  if (!n) return
  if (!confirm(
    `Hapus ${n} model NONAKTIF dari "${p.name}"?\n\n`
    + 'Model yang aktif TIDAK akan dihapus. Tindakan ini tidak bisa dibatalkan.',
  )) return
  try {
    const res = await pruneModels(p.id)
    notify(true, `${res.deleted} model nonaktif dihapus`)
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || e?.message || 'Gagal membersihkan model nonaktif')
  }
}

async function removeProvider(p: any) {
  if (!confirm(`Hapus provider "${p.name}" beserta semua modelnya?`)) return
  try {
    await deleteProvider(p.id)
    notify(true, 'Provider dihapus')
    await loadProviders()
  } catch (e: any) { notify(false, e?.data?.detail || 'Gagal menghapus provider') }
}

function openNewCredential(providerId: string) {
  editCred.value = null
  credForm.value = emptyCred(providerId)
  showCredForm.value = true
}
function openEditCredential(c: any) {
  editCred.value = c
  credForm.value = { ...c, api_key: '' } // kosong = tidak dirotasi
  showCredForm.value = true
}
async function saveCredential() {
  try {
    if (editCred.value) {
      const body: any = {
        name: credForm.value.name,
        project_id: credForm.value.project_id || '',
        priority: Number(credForm.value.priority) || 100,
        is_active: credForm.value.is_active,
      }
      if (credForm.value.api_key) body.api_key = credForm.value.api_key // rotasi
      await updateCredential(editCred.value.id, body)
    } else {
      await createCredential({
        provider_id: credForm.value.provider_id,
        name: credForm.value.name,
        api_key: credForm.value.api_key,
        project_id: credForm.value.project_id || '',
        priority: Number(credForm.value.priority) || 100,
        is_active: credForm.value.is_active,
      })
    }
    showCredForm.value = false
    notify(true, editCred.value ? 'Credential diperbarui' : 'API key tersimpan (terenkripsi)')
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || e?.message || 'Gagal menyimpan credential')
  }
}
async function toggleCredential(c: any) {
  try {
    await updateCredential(c.id, { is_active: !c.is_active })
    await loadProviders()
  } catch { notify(false, 'Gagal mengubah status credential') }
}
async function removeCredential(c: any) {
  if (!confirm(`Hapus API key "${c.name}" (${c.key_masked})?`)) return
  try {
    await deleteCredential(c.id)
    notify(true, 'Credential dihapus')
    await loadProviders()
  } catch (e: any) { notify(false, e?.data?.detail || 'Gagal menghapus credential') }
}

// ===== Credential Registry: env = utama, admin = backup =====
const bootstrapping = ref(false)
async function syncEnvCredentials() {
  bootstrapping.value = true
  try {
    const res = await bootstrapEnvCredentials()
    const s = res?.summary
    const reg = s?.registered?.length ?? 0
    notify(
      true,
      reg > 0
        ? `Sinkron .env selesai — ${reg} credential environment terdaftar`
        : `Sinkron .env selesai — semuanya sudah terdaftar`,
    )
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || 'Gagal sinkron .env')
  } finally {
    bootstrapping.value = false
  }
}
const isEnvCred = (c: any) => (c?.source || 'admin') === 'environment'

async function saveModel() {
  try {
    if (editModel.value) await updateModel(editModel.value.id, modelForm.value)
    else await createModel(modelForm.value)
    showModelForm.value = false
    notify(true, editModel.value ? 'Model diperbarui' : 'Model ditambahkan')
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || e?.message || 'Gagal menyimpan model')
  }
}
async function removeModel(m: any) {
  if (!confirm(`Hapus model "${m.name}"?`)) return
  try {
    await deleteModel(m.id)
    notify(true, 'Model dihapus')
    await loadProviders()
  } catch { notify(false, 'Gagal menghapus model') }
}

/** Aktif/nonaktifkan model — hanya model aktif yang dipakai gateway.
 * Nonaktifkan model mahal/jarang dipakai untuk menghemat token. */
async function toggleModel(m: any) {
  try {
    await updateModel(m.id, {
      provider_id: m.provider_id,
      name: m.name,
      label: m.label || '',
      supports_text: !!m.supports_text,
      supports_image: !!m.supports_image,
      supports_streaming: !!m.supports_streaming,
      notes: m.notes || null,
      priority: Number(m.priority) || 100,
      is_active: !m.is_active,
    })
    notify(true, !m.is_active ? 'Model diaktifkan' : 'Model dinonaktifkan')
    await loadProviders()
  } catch (e: any) {
    notify(false, e?.data?.detail || 'Gagal mengubah status model')
  }
}

// ===================== 4. KNOWLEDGE & PROMPT =====================
const aiSettings = ref<any>(null)
const KNOWLEDGE_LABELS: Record<string, string> = {
  plant_guide: 'Buku Panduan Tanaman',
  articles: 'Artikel Pengetahuan',
  plant_data: 'Data Tanaman User',
  plant_tasks: 'Tugas Tanaman (fase)',
}
async function loadSettings() {
  loading.value = true
  aiSettings.value = await fetchAISettings()
  if (aiSettings.value) {
    aiSettings.value = {
      ...aiSettings.value,
      system_prompt: aiSettings.value.system_prompt ?? '',
      image_analysis_prompt: aiSettings.value.image_analysis_prompt ?? '',
    }
  }
  loading.value = false
}
async function saveSettings() {
  try {
    await updateAISettings({
      system_prompt: aiSettings.value.system_prompt || null,
      image_analysis_prompt: aiSettings.value.image_analysis_prompt || null,
      knowledge_sources: aiSettings.value.knowledge_sources,
    })
    notify(true, 'Pengaturan AI disimpan (aktif ≤30 detik)')
    await loadSettings()
  } catch (e: any) {
    notify(false, e?.data?.detail || 'Gagal menyimpan pengaturan')
  }
}

// ===================== 5. PENGGUNAAN & LIMIT =====================
const usage = ref<any>(null)
const usageDays = ref(14)
async function loadUsage() {
  loading.value = true
  usage.value = await fetchUsage(usageDays.value)
  loading.value = false
}
async function saveLimits() {
  try {
    await updateAISettings({
      limits: {
        rpm: Number(usage.value.limits.rpm) || 10,
        daily: Number(usage.value.limits.daily) || 100,
        image_daily: Number(usage.value.limits.image_daily) || 20,
      },
    })
    notify(true, 'Limit disimpan (aktif ≤30 detik)')
  } catch (e: any) {
    notify(false, e?.data?.detail || 'Gagal menyimpan limit')
  }
}

// ===================== Load per tab =====================
const loaded = ref<Record<string, boolean>>({})
watch(activeTab, async (t) => {
  if (loaded.value[t]) return
  loaded.value[t] = true
  if (t === 'overview') await loadOverview()
  else if (t === 'conversations') await loadConversations()
  else if (t === 'models') await loadProviders()
  else if (t === 'knowledge') await loadSettings()
  else if (t === 'usage') await loadUsage()
}, { immediate: true })

function refreshTab() {
  loaded.value[activeTab.value] = false
  // trigger ulang
  const t = activeTab.value
  if (t === 'overview') loadOverview()
  else if (t === 'conversations') loadConversations()
  else if (t === 'models') loadProviders()
  else if (t === 'knowledge') loadSettings()
  else if (t === 'usage') loadUsage()
  loaded.value[t] = true
}
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-6">
    <!-- Header -->
    <div class="flex items-start justify-between gap-3 mb-6">
      <div class="flex items-center gap-3 min-w-0">
        <div class="w-11 h-11 rounded-xl bg-forest-700 text-white flex items-center justify-center shrink-0">
          <BotMessageSquare :size="22" />
        </div>
        <div class="min-w-0">
          <h1 class="text-xl lg:text-2xl font-display font-bold text-gray-900">Kelola Chat AI</h1>
          <p class="text-sm text-gray-500">Monitoring & konfigurasi asisten AI LangkahTani</p>
        </div>
      </div>
      <button
        class="p-2.5 rounded-xl border border-gray-200 bg-white text-gray-600 hover:bg-gray-50 transition"
        title="Segarkan"
        @click="refreshTab"
      >
        <RefreshCw :size="18" :class="{ 'animate-spin': loading }" />
      </button>
    </div>

    <!-- Tabs -->
    <div class="flex gap-1.5 mb-6 overflow-x-auto pb-1">
      <button
        v-for="t in tabs" :key="t.id"
        class="flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium whitespace-nowrap transition"
        :class="activeTab === t.id
          ? 'bg-forest-700 text-white shadow-sm'
          : 'bg-white text-gray-600 border border-gray-200 hover:bg-gray-50'"
        @click="activeTab = t.id"
      >
        <component :is="t.icon" :size="16" />
        {{ t.label }}
      </button>
    </div>

    <!-- Toast -->
    <Transition enter-active-class="transition duration-200" enter-from-class="opacity-0 -translate-y-1" leave-active-class="transition duration-150" leave-to-class="opacity-0">
      <div
        v-if="toast"
        class="mb-4 flex items-center gap-2 px-4 py-3 rounded-xl text-sm font-medium"
        :class="toast.ok ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' : 'bg-red-50 text-red-800 border border-red-200'"
      >
        <CheckCircle2 v-if="toast.ok" :size="16" />
        <AlertCircle v-else :size="16" />
        {{ toast.msg }}
      </div>
    </Transition>

    <!-- ===================== OVERVIEW ===================== -->
    <div v-if="activeTab === 'overview'">
      <div v-if="loading && !overview" class="flex items-center justify-center py-20 text-gray-400">
        <Loader2 :size="28" class="animate-spin" />
      </div>
      <template v-else-if="overview">
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Total Percakapan</p>
            <p class="text-2xl font-bold text-gray-900">{{ fmtNum(overview.totals.conversations) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Total Request</p>
            <p class="text-2xl font-bold text-gray-900">{{ fmtNum(overview.totals.requests) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Analisis Gambar</p>
            <p class="text-2xl font-bold text-gray-900">{{ fmtNum(overview.totals.image_analysis) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Pengguna Aktif</p>
            <p class="text-2xl font-bold text-gray-900">{{ fmtNum(overview.totals.users) }}</p>
          </div>
        </div>

        <div class="grid md:grid-cols-3 gap-3 mb-4">
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-2">Model / Provider Dipakai</p>
            <div v-if="overview.models_in_use.length" class="space-y-1.5">
              <div v-for="m in overview.models_in_use" :key="m.provider + m.name" class="flex items-center gap-2 text-sm">
                <span class="px-2 py-0.5 rounded-md bg-forest-50 text-forest-700 text-xs font-medium capitalize">{{ m.provider }}</span>
                <span class="text-gray-700 truncate">{{ m.label || m.name }}</span>
              </div>
            </div>
            <p v-else class="text-sm text-gray-400">Default env (registry kosong)</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-2">Status Request ({{ overview.daily.length }} hari)</p>
            <div class="space-y-1.5 text-sm">
              <div class="flex justify-between"><span class="text-emerald-600 flex items-center gap-1.5"><CheckCircle2 :size="14" /> Berhasil</span><span class="font-semibold">{{ fmtNum(overview.totals.success) }}</span></div>
              <div class="flex justify-between"><span class="text-red-600 flex items-center gap-1.5"><XCircle :size="14" /> Gagal</span><span class="font-semibold">{{ fmtNum(overview.totals.error) }}</span></div>
              <div class="flex justify-between"><span class="text-amber-600 flex items-center gap-1.5"><AlertCircle :size="14" /> Rate-limited</span><span class="font-semibold">{{ fmtNum(overview.totals.rate_limited) }}</span></div>
            </div>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-2">Token (tercatat)</p>
            <div class="space-y-1.5 text-sm">
              <div class="flex justify-between"><span class="text-gray-600">Input</span><span class="font-semibold">{{ fmtNum(overview.totals.input_tokens) }}</span></div>
              <div class="flex justify-between"><span class="text-gray-600">Output</span><span class="font-semibold">{{ fmtNum(overview.totals.output_tokens) }}</span></div>
            </div>
          </div>
        </div>

        <!-- Status Circuit Breaker (kuota provider) -->
        <div v-if="overview.breaker_status && Object.keys(overview.breaker_status).length" class="bg-white rounded-2xl border border-gray-100 p-5 mb-4">
          <p class="text-sm font-semibold text-gray-800 mb-1">Status Provider</p>
          <p class="text-xs text-gray-400 mb-3">Provider yang kehabisan kuota dilumpuhkan sementara — request langsung ke fallback tanpa retry.</p>
          <div class="flex flex-wrap gap-2">
            <div
              v-for="(st, slug) in overview.breaker_status" :key="slug"
              class="flex items-center gap-2 rounded-xl border px-3.5 py-2 text-sm"
              :class="st.state === 'open' ? 'border-amber-200 bg-amber-50' : 'border-emerald-100 bg-emerald-50/60'"
            >
              <span class="w-2 h-2 rounded-full" :class="st.state === 'open' ? 'bg-amber-500 animate-pulse' : 'bg-emerald-500'" />
              <span class="font-medium capitalize text-gray-700">{{ slug }}</span>
              <span class="text-xs text-gray-500">
                {{ st.state === 'open' ? `dilumpuhkan · ${Math.ceil(st.remaining_seconds / 60)} mnt lagi` : st.state === 'half_open' ? 'probing…' : 'sehat' }}
              </span>
            </div>
          </div>
        </div>

        <!-- Grafik 14 hari (bar CSS sederhana) -->
        <div class="bg-white rounded-2xl border border-gray-100 p-5">
          <p class="text-sm font-semibold text-gray-800 mb-4">Grafik Penggunaan (14 hari)</p>
          <div class="flex items-end gap-1.5 h-32">
            <div v-for="d in overview.daily" :key="d.date" class="flex-1 flex flex-col items-center gap-1 group relative">
              <div class="w-full bg-forest-600/85 rounded-t-md min-h-[3px] transition-all group-hover:bg-forest-700" :style="{ height: Math.max(3, (d.requests / Math.max(1, Math.max(...overview.daily.map((x: any) => x.requests)))) * 100) + '%' }" />
              <span class="text-[10px] text-gray-400">{{ d.date.slice(8) }}</span>
              <div class="absolute -top-8 hidden group-hover:block bg-gray-900 text-white text-[10px] px-2 py-1 rounded whitespace-nowrap z-10">
                {{ d.requests }} req · {{ d.errors }} err
              </div>
            </div>
          </div>
        </div>
      </template>
      <div v-else class="bg-white rounded-2xl border border-gray-100 p-10 text-center text-gray-400 text-sm">
        Data overview belum tersedia. Pastikan migrasi 039 sudah dijalankan.
      </div>
    </div>

    <!-- ===================== PERCAKAPAN ===================== -->
    <div v-else-if="activeTab === 'conversations'">
      <div class="flex flex-col sm:flex-row gap-2 mb-4">
        <div class="relative flex-1">
          <Search :size="16" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            v-model="convSearch"
            placeholder="Cari judul percakapan…"
            class="w-full pl-10 pr-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30 focus:border-forest-600"
            @input="onConvSearch"
          />
        </div>
        <select
          v-model="convType"
          class="px-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30"
          @change="loadConversations"
        >
          <option value="">Semua Tipe</option>
          <option value="chat">Chat</option>
          <option value="image">Analisis Foto</option>
        </select>
      </div>

      <div v-if="loading" class="flex items-center justify-center py-16 text-gray-400"><Loader2 :size="28" class="animate-spin" /></div>
      <div v-else-if="!convs.length" class="bg-white rounded-2xl border border-gray-100 p-10 text-center text-gray-400 text-sm">
        Belum ada percakapan.
      </div>
      <div v-else class="bg-white rounded-2xl border border-gray-100 divide-y divide-gray-50 overflow-hidden">
        <button
          v-for="c in convs" :key="c.id"
          class="w-full flex items-center gap-3 px-4 py-3.5 text-left hover:bg-gray-50 transition"
          @click="openConvDetail(c.id)"
        >
          <div class="w-9 h-9 rounded-lg shrink-0 flex items-center justify-center" :class="c.type === 'image' ? 'bg-sky-50 text-sky-600' : 'bg-emerald-50 text-emerald-600'">
            <Camera v-if="c.type === 'image'" :size="16" />
            <MessageSquare v-else :size="16" />
          </div>
          <div class="flex-1 min-w-0">
            <p class="text-sm font-medium text-gray-900 truncate">{{ c.title }}</p>
            <p class="text-xs text-gray-400 truncate">{{ c.user_email }} · {{ fmtNum(c.messages) }} pesan · {{ fmtDate(c.updated_at) }}</p>
          </div>
          <span class="text-xs px-2 py-1 rounded-md shrink-0" :class="c.type === 'image' ? 'bg-sky-50 text-sky-700' : 'bg-gray-100 text-gray-600'">
            {{ c.type === 'image' ? 'Analisis Foto' : 'Chat' }}
          </span>
        </button>
      </div>

      <!-- Detail modal -->
      <Teleport to="body">
        <div v-if="convDetailOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/50" @click="convDetailOpen = false" />
          <div class="relative bg-white rounded-2xl w-full max-w-2xl max-h-[85vh] flex flex-col shadow-2xl">
            <div class="flex items-start justify-between gap-3 p-5 border-b border-gray-100">
              <div class="min-w-0">
                <h3 class="font-bold text-gray-900 truncate">{{ convDetail?.conversation?.title }}</h3>
                <p class="text-xs text-gray-400 mt-0.5">
                  {{ convDetail?.user?.email }} · {{ fmtDate(convDetail?.conversation?.created_at) }}
                </p>
              </div>
              <button class="p-1.5 rounded-lg hover:bg-gray-100 text-gray-500" @click="convDetailOpen = false"><X :size="18" /></button>
            </div>
            <div class="flex-1 overflow-y-auto p-5 space-y-3">
              <div v-if="convLoadingDetail" class="flex justify-center py-10 text-gray-400"><Loader2 :size="24" class="animate-spin" /></div>
              <template v-else>
                <div v-for="(m, i) in convDetail?.messages || []" :key="i" class="flex" :class="m.role === 'user' ? 'justify-end' : 'justify-start'">
                  <div class="max-w-[80%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap break-words"
                    :class="m.role === 'user' ? 'bg-forest-700 text-white' : 'bg-gray-100 text-gray-800'">
                    <div v-if="m.message_type === 'image_analysis'" class="flex items-center gap-1.5 text-xs font-semibold mb-1 opacity-80">
                      <ImageIcon :size="13" /> Hasil Analisis Tanaman
                    </div>
                    <div v-if="m.image_url" class="mb-1.5">
                      <img :src="m.image_url" class="rounded-lg max-h-48 object-cover" alt="Foto tanaman" @error="($event.target as HTMLImageElement).style.display='none'" />
                    </div>
                    {{ m.content }}
                    <div v-if="m.provider" class="text-[10px] mt-1 opacity-60 capitalize">{{ m.provider }}</div>
                  </div>
                </div>
              </template>
            </div>
            <div class="px-5 py-3 border-t border-gray-100 text-[11px] text-gray-400">
              Pemantauan read-only — admin tidak dapat mengedit percakapan user.
            </div>
          </div>
        </div>
      </Teleport>
    </div>

    <!-- ===================== MODEL & PROVIDER ===================== -->
    <div v-else-if="activeTab === 'models'">
      <!-- Fallback env note -->
      <div v-if="!providers.length && envFallback.length" class="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        Registry belum diisi — AI memakai konfigurasi env:
        <span v-for="f in envFallback" :key="f.provider" class="font-semibold">{{ f.provider }} / {{ f.name }}<span v-if="f !== envFallback[envFallback.length-1]">, </span></span>.
        Daftarkan provider di bawah untuk mengelola lewat admin.
      </div>

      <div v-if="credPending" class="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        Migrasi <code class="font-mono">040_ai_credentials.sql</code> belum dijalankan — pengelolaan API Key (enkripsi) belum aktif dan simpan akan ditolak (503). Chat AI tetap berjalan memakai API key env (.env). Jalankan migrasi di SQL Editor lalu muat ulang.
      </div>

      <div class="flex flex-col sm:flex-row sm:items-center gap-3 mb-3">
        <div class="relative flex-1">
          <Search :size="15" class="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            v-model="modelSearch"
            type="text"
            placeholder="Cari nama model di semua provider..."
            class="w-full pl-10 pr-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30 focus:border-forest-600"
          />
        </div>
        <button class="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800 transition" @click="openNewProvider">
          <Plus :size="16" /> Tambah Provider
        </button>
      </div>

      <div v-if="loading" class="flex items-center justify-center py-16 text-gray-400"><Loader2 :size="28" class="animate-spin" /></div>
      <div v-else-if="!providers.length" class="bg-white rounded-2xl border border-gray-100 p-10 text-center text-gray-400 text-sm">
        Belum ada provider terdaftar.
      </div>
      <div v-else class="space-y-4">
        <div v-for="p in providers" :key="p.id" class="bg-white rounded-2xl border border-gray-100 overflow-hidden">
          <div class="flex items-center gap-3 px-5 py-4 border-b border-gray-50">
            <span class="w-2.5 h-2.5 rounded-full shrink-0" :class="p.is_active && (p.env_key_available || p.credentials_active) ? 'bg-emerald-500' : 'bg-gray-300'" :title="p.env_key_available === false && !p.credentials_active ? 'API key env belum terpasang' : ''" />
            <div class="flex-1 min-w-0">
              <p class="font-semibold text-gray-900">{{ p.name }} <span class="text-xs text-gray-400 font-normal">/{{ p.slug }}/</span></p>
              <p class="text-xs text-gray-400">
                Prioritas {{ p.priority }}<span v-if="p.api_key_env"> · key: <code class="font-mono">{{ p.api_key_env }}</code></span>
                <span v-if="p.credentials_active" class="text-emerald-600">· {{ p.credentials_active }} API key aktif (terenkripsi)</span>
                <span v-if="p.env_key_available === false && !p.credentials_active" class="text-amber-600">· API key env belum terpasang</span>
                <span v-if="p.env_key_available == null && !p.credentials_active && p.is_active" class="text-amber-600">· Belum ada credential — klik Tambah Key</span>
              </p>
            </div>
            <button
              class="flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium transition"
              :class="testingProvider === p.id ? 'bg-forest-50 text-forest-700' : 'text-gray-500 hover:bg-forest-50 hover:text-forest-700'"
              :disabled="testingProvider === p.id"
              title="Kirim pesan uji ke model aktif provider ini"
              @click="runProviderTest(p)"
            >
              <Loader2 v-if="testingProvider === p.id" :size="14" class="animate-spin" />
              <Play v-else :size="14" />
              {{ testingProvider === p.id ? 'Menguji…' : 'Tes' }}
            </button>
            <button class="p-2 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-gray-600 transition" title="Aktif/Nonaktif" @click="toggleProvider(p)">
              <Power :size="16" :class="p.is_active ? 'text-emerald-600' : ''" />
            </button>
            <button class="p-2 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-forest-700 transition" title="Edit" @click="openEditProvider(p)"><Pencil :size="16" /></button>
            <button class="p-2 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-red-600 transition" title="Hapus" @click="removeProvider(p)"><Trash2 :size="16" /></button>
          </div>
          <!-- Hasil tes provider (inline, hilang saat kartu lain dites) -->
          <div v-if="providerTestResult && providerTestResult.id === p.id" class="px-5 pb-3">
            <div
              class="flex items-start gap-2.5 px-3.5 py-2.5 rounded-xl text-xs"
              :class="providerTestResult.ok ? 'bg-emerald-50 border border-emerald-200 text-emerald-800' : 'bg-red-50 border border-red-200 text-red-700'"
            >
              <CheckCircle2 v-if="providerTestResult.ok" :size="14" class="mt-0.5 shrink-0" />
              <AlertCircle v-else :size="14" class="mt-0.5 shrink-0" />
              <div class="min-w-0 flex-1">
                <p class="font-semibold">
                  {{ providerTestResult.ok ? 'Tes BERHASIL' : 'Tes GAGAL' }}
                  <span v-if="providerTestResult.latency_ms != null" class="font-normal">· {{ providerTestResult.latency_ms }}ms</span>
                  <span v-if="providerTestResult.model" class="font-normal font-mono">· {{ providerTestResult.model }}</span>
                </p>
                <p v-if="providerTestResult.ok && providerTestResult.sample" class="mt-0.5 truncate font-mono">"{{ providerTestResult.sample }}"</p>
                <p v-if="!providerTestResult.ok" class="mt-0.5 break-words">{{ providerTestResult.error }}</p>
              </div>
            </div>
          </div>

          <!-- API Keys / Credential (Tahap 4 — nilai key terenkripsi, tampil masked) -->
          <div class="px-5 py-3 border-b border-gray-50">
            <div class="flex items-center justify-between mb-2">
              <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                API Keys <span class="normal-case font-normal text-gray-400">(terenkripsi · masked)</span>
              </p>
              <button class="text-xs font-medium text-forest-700 hover:underline flex items-center gap-1" :disabled="bootstrapping" @click="syncEnvCredentials">
                <RefreshCw :size="13" :class="bootstrapping ? 'animate-spin' : ''" /> Sinkron .env
              </button>
              <button class="text-xs font-medium text-forest-700 hover:underline flex items-center gap-1" @click="openNewCredential(p.id)">
                <Plus :size="13" /> Tambah Key
              </button>
            </div>
            <div v-if="!credsByProvider(p.id).length" class="text-sm text-gray-400 py-2">
              Belum ada credential — jalankan <b>Sinkron .env</b> untuk mendaftarkan key utama, atau gateway memakai API key env<code v-if="p.api_key_env" class="font-mono"> {{ p.api_key_env }}</code> langsung.
            </div>
            <div v-else class="space-y-2">
              <div v-for="c in credsByProvider(p.id)" :key="c.id" class="flex items-center gap-3 rounded-xl border px-3.5 py-2.5" :class="credStatus(c).text.startsWith('Cooldown') ? 'border-amber-200 bg-amber-50/40' : 'border-gray-100'">
                <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="!c.is_active ? 'bg-gray-300' : credStatus(c).dot" />
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-medium text-gray-800 truncate">
                    {{ c.name }}
                    <code class="ml-1.5 font-mono text-[11px] text-gray-500">{{ c.key_masked }}</code>
                    <span class="ml-1.5 text-[10px] px-1.5 py-0.5 rounded align-middle" :class="isEnvCred(c) ? 'bg-sky-50 text-sky-700' : 'bg-violet-50 text-violet-700'">
                      {{ isEnvCred(c) ? 'Source: Environment (.env)' : 'Source: Admin' }}
                    </span>
                    <span
                      v-if="c.is_active"
                      class="ml-1.5 text-[10px] px-1.5 py-0.5 rounded border align-middle font-medium"
                      :class="credStatus(c).cls"
                      :title="c.status === 'cooldown' ? 'Credential sedang di-cooldown gateway setelah error — otomatis pulih' : 'Tidak sedang cooldown — siap dipakai gateway'"
                    >
                      {{ credStatus(c).text }}
                    </span>
                  </p>
                  <p class="text-[11px] text-gray-400 truncate">
                    Prioritas {{ c.priority }}<span v-if="c.project_id"> · {{ c.project_id }}</span>
                    · dipakai: <span :title="c.last_used_at ? fmtDate(c.last_used_at) : ''">{{ c.last_used_at ? `${fmtRel(c.last_used_at)} (${fmtDate(c.last_used_at)})` : 'belum pernah' }}</span>
                    <span v-if="c.last_error" class="text-red-500" :title="c.last_error">· error terakhir {{ c.last_used_at ? fmtRel(c.last_used_at) : '' }}: {{ c.last_error.slice(0, 40) }}…</span>
                    <span v-if="isEnvCred(c)" class="text-sky-600">· nilai key dikelola di .env — tidak dapat dirotasi/dihapus di sini</span>
                  </p>
                </div>
                <button class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-gray-600 transition" title="Aktif/Nonaktif credential" @click="toggleCredential(c)">
                  <Power :size="14" :class="c.is_active ? 'text-emerald-600' : ''" />
                </button>
                <button v-if="c.editable !== false" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-forest-700 transition" title="Edit / rotasi key" @click="openEditCredential(c)"><Pencil :size="14" /></button>
                <button v-if="c.deletable !== false" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-red-600 transition" title="Hapus credential" @click="removeCredential(c)"><Trash2 :size="14" /></button>
              </div>
            </div>
          </div>
          <div class="px-5 py-3">
            <div class="flex items-center justify-between mb-2">
              <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide">Model</p>
              <div class="flex items-center gap-3">
                <button
                  class="flex items-center gap-1 text-xs font-medium text-forest-700 hover:underline"
                  title="Pilih model yang akan diimpor (tidak lagi mengambil seluruh katalog)"
                  @click="openSyncModels(p)"
                >
                  <RefreshCw :size="13" />
                  Sinkron Model
                </button>
                <button
                  v-if="inactiveModelCount(p)"
                  class="flex items-center gap-1 text-xs font-medium text-amber-700 hover:underline"
                  :title="`Hapus ${inactiveModelCount(p)} model nonaktif (bersihkan impor massal lama)`"
                  @click="pruneInactiveModels(p)"
                >
                  <Trash2 :size="13" />
                  Bersihkan Nonaktif ({{ inactiveModelCount(p) }})
                </button>
                <button class="text-xs font-medium text-forest-700 hover:underline flex items-center gap-1" @click="openNewModel(p.id)"><Plus :size="13" /> Tambah Model</button>
              </div>
            </div>
            <!-- Ringkasan sinkron terakhir (T29) — hanya angka, tanpa nilai key -->
            <div v-if="syncSummaries[p.id]" class="mb-2 rounded-xl bg-forest-50/70 border border-forest-100 px-3.5 py-2.5 text-[11px] text-forest-800">
              <p class="font-semibold">
                Sinkron {{ syncSummaries[p.id].selected ?? '—' }} model terpilih dari katalog {{ syncSummaries[p.id].total_catalog }} model
                <span class="font-normal">· {{ syncSummaries[p.id].categories?.chat_teks ?? 0 }} chat teks · {{ syncSummaries[p.id].categories?.analisis_foto ?? 0 }} analisis foto · {{ syncSummaries[p.id].categories?.keduanya ?? 0 }} keduanya</span>
              </p>
              <p class="mt-0.5">
                +{{ syncSummaries[p.id].added }} model baru (nonaktif — aktifkan manual) · {{ syncSummaries[p.id].updated }} diperbarui
                <span v-if="syncSummaries[p.id].ignored?.length" class="text-amber-700"> · {{ syncSummaries[p.id].ignored.length }} nama tidak dikenali</span>
                <span v-if="syncSummaries[p.id].missing?.length" class="text-amber-700"> · {{ syncSummaries[p.id].missing.length }} model di DB tak lagi ada di provider (tidak dihapus)</span>
              </p>
            </div>
            <div v-if="syncErrors[p.id]" class="mb-2 rounded-xl bg-red-50 border border-red-200 px-3.5 py-2.5 text-[11px] text-red-700">
              Sinkron gagal: {{ syncErrors[p.id] }}
            </div>
            <p class="text-[11px] text-gray-400 mb-2">
              Hanya model <b>aktif</b> yang dipakai AI Gateway. Nonaktifkan model yang tidak perlu agar hemat token.
            </p>
            <div v-if="!p.models?.length" class="text-sm text-gray-400 py-2">Belum ada model.</div>
            <div v-else-if="!groupedModels(p).length" class="text-sm text-gray-400 py-2">
              Tidak ada model yang cocok dengan “{{ modelSearch }}”.
            </div>
            <div v-else class="space-y-3">
              <div v-for="grp in groupedModels(p)" :key="grp.key">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-gray-400 mb-1.5">
                  {{ grp.label }} <span class="font-normal">({{ grp.items.length }})</span>
                </p>
                <div class="space-y-2">
                  <div v-for="m in grp.items" :key="m.id" class="flex items-center gap-3 rounded-xl border border-gray-100 px-3.5 py-2.5">
                    <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="m.is_active ? 'bg-emerald-500' : 'bg-gray-300'" />
                    <div class="flex-1 min-w-0">
                      <p class="text-sm font-medium text-gray-800 truncate">{{ m.label || m.name }}</p>
                      <p class="text-[11px] text-gray-400 truncate">{{ m.name }}<span v-if="m.notes"> · {{ m.notes }}</span></p>
                    </div>
                    <div class="flex gap-1 shrink-0">
                      <span class="text-[10px] px-1.5 py-0.5 rounded" :class="m.supports_text ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-300'">Teks</span>
                      <span class="text-[10px] px-1.5 py-0.5 rounded" :class="m.supports_image ? 'bg-sky-50 text-sky-700' : 'bg-gray-100 text-gray-300'">Gambar</span>
                      <span class="text-[10px] px-1.5 py-0.5 rounded" :class="m.supports_streaming ? 'bg-violet-50 text-violet-700' : 'bg-gray-100 text-gray-300'">Stream</span>
                    </div>
                    <button
                      class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50"
                      :title="m.is_active ? 'Nonaktifkan model' : 'Aktifkan model'"
                      @click="toggleModel(m)"
                    >
                      <Power :size="14" :class="m.is_active ? 'text-emerald-600' : 'text-gray-300'" />
                    </button>
                    <button class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-forest-700" title="Edit" @click="openEditModel(m)"><Pencil :size="14" /></button>
                    <button class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-50 hover:text-red-600" title="Hapus" @click="removeModel(m)"><Trash2 :size="14" /></button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Smart Router (info: keputusan AI Gateway — tanpa konfigurasi tambahan) -->
      <div class="mt-4 bg-white rounded-2xl border border-gray-100 p-5">
        <p class="text-sm font-semibold text-gray-800 mb-1">Smart Router (AI Gateway)</p>
        <p class="text-xs text-gray-400 mb-3">Urutan keputusan otomatis gateway per request — provider &amp; model cukup diaktifkan di atas, tanpa konfigurasi routing tambahan:</p>
        <div class="grid sm:grid-cols-2 gap-2 text-xs text-gray-600">
          <div class="rounded-xl bg-forest-50/70 px-3 py-2"><span class="font-semibold">Foto / Analisis</span> → Gemini (capability image)</div>
          <div class="rounded-xl bg-forest-50/70 px-3 py-2"><span class="font-semibold">Super Cepat</span> → Groq (teks ringan)</div>
          <div class="rounded-xl bg-forest-50/70 px-3 py-2"><span class="font-semibold">Otomatis ringan</span> → Groq</div>
          <div class="rounded-xl bg-forest-50/70 px-3 py-2"><span class="font-semibold">Otomatis kompleks</span> → Gemini</div>
          <div class="rounded-xl bg-amber-50 px-3 py-2 sm:col-span-2">
            <span class="font-semibold">Gagal / kuota habis</span> → retry primer, lalu fallback ke provider sehat; circuit breaker ditampilkan di tab Penggunaan &amp; Limit.
          </div>
        </div>
      </div>

      <!-- Form provider modal -->
      <Teleport to="body">
        <div v-if="showProviderForm" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/50" @click="showProviderForm = false" />
          <div class="relative bg-white rounded-2xl w-full max-w-md shadow-2xl p-6 max-h-[90vh] overflow-y-auto">
            <h3 class="font-bold text-gray-900 mb-1">{{ editProvider ? 'Edit Provider' : 'Tambah Provider' }}</h3>
            <p class="text-xs text-gray-400 mb-4">API key tetap dari backend env (.env) — tidak disimpan di database.</p>
            <div class="mb-4 rounded-xl bg-amber-50 border border-amber-100 p-3 text-[11px] text-amber-800 leading-relaxed">
              <p class="font-semibold mb-0.5">Catatan cara kerja:</p>
              <p>• Provider bawaan <code class="font-mono">gemini</code> / <code class="font-mono">groq</code> sudah terhubung ke Chat AI — tak perlu ditambah ulang; cukup kelola key &amp; modelnya.</p>
              <p>• Provider yang sudah didukung adapter: <b>Gemini, Groq, dan OpenRouter</b> — untuk OpenRouter cukup buat provider dengan slug <code>openrouter</code>, lalu isi <b>Tambah Key</b> &amp; <b>Tambah Model</b> (tanpa API key di .env). Merek AI lain di luar ketiganya butuh adapter kode di backend sebelum dipakai Chat AI.</p>
            </div>
            <div class="space-y-3">
              <div>
                <label class="text-xs font-medium text-gray-600">Nama</label>
                <input v-model="providerForm.name" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="Gemini" />
              </div>
              <div>
                <label class="text-xs font-medium text-gray-600">Slug (huruf kecil, tanpa spasi)</label>
                <input v-model="providerForm.slug" :disabled="!!editProvider" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30 disabled:bg-gray-50" placeholder="gemini" />
              </div>
              <div>
                <label class="text-xs font-medium text-gray-600">Nama env var API key</label>
                <input v-model="providerForm.api_key_env" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="GEMINI_API_KEY" />
                <p class="text-[11px] text-gray-400 mt-1">Hanya NAMA variabel di backend .env — nilai key tidak pernah disimpan di database.</p>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="text-xs font-medium text-gray-600">Prioritas</label>
                  <input v-model.number="providerForm.priority" type="number" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
                </div>
                <div class="flex items-end">
                  <label class="flex items-center gap-2 text-sm text-gray-700 pb-2.5">
                    <input v-model="providerForm.is_active" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Aktif
                  </label>
                </div>
              </div>
            </div>
            <div class="flex justify-end gap-2 mt-5">
              <button class="px-4 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-100" @click="showProviderForm = false">Batal</button>
              <button class="px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800" @click="saveProvider">Simpan</button>
            </div>
          </div>
        </div>
      </Teleport>

      <!-- Form credential (API key) modal — nilai key HANYA dikirim sekali saat simpan -->
      <Teleport to="body">
        <div v-if="showCredForm" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/50" @click="showCredForm = false" />
          <div class="relative bg-white rounded-2xl w-full max-w-md shadow-2xl p-6 max-h-[90vh] overflow-y-auto">
            <h3 class="font-bold text-gray-900 mb-1">{{ editCred ? 'Edit Credential' : 'Tambah API Key' }}</h3>
            <p class="text-xs text-gray-400 mb-4">Key dienkripsi di backend (Fernet) &amp; tidak pernah ditampilkan penuh — browser hanya menerima bentuk masked.</p>
            <div class="mb-4 rounded-xl bg-gray-50 border border-gray-100 p-3 text-[11px] text-gray-600 leading-relaxed">
              <p>• Key dari <code class="font-mono">.env</code> tetap jalan selama belum ada key tambahan di sini.</p>
              <p>• Key yang ditambahkan <b>langsung dipakai gateway</b> (urut prioritas) — tanpa restart; menang atas key env. Hanya tampil sebagai samaran (mis. <code class="font-mono">AIzaS…abcd</code>).</p>
            </div>
            <div class="space-y-3">
              <div>
                <label class="text-xs font-medium text-gray-600">Provider</label>
                <input :value="(providers.find((x: any) => x.id === credForm.provider_id)?.name) || credForm.provider_id" disabled class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm bg-gray-50 text-gray-500" />
              </div>
              <div>
                <label class="text-xs font-medium text-gray-600">Nama credential</label>
                <input v-model="credForm.name" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="Gemini utama" />
              </div>
              <div>
                <label class="text-xs font-medium text-gray-600">API key</label>
                <input v-model="credForm.api_key" type="password" autocomplete="new-password" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-forest-600/30" :placeholder="editCred ? 'Biarkan kosong jika tidak dirotasi' : 'AIza… / gsk_…'" />
                <p class="text-[11px] text-gray-400 mt-1">Nilai tidak pernah dikirim balik ke browser — setelah disimpan hanya tampil masked.</p>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="text-xs font-medium text-gray-600">Project ID (opsional)</label>
                  <input v-model="credForm.project_id" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="my-project" />
                </div>
                <div>
                  <label class="text-xs font-medium text-gray-600">Prioritas</label>
                  <input v-model.number="credForm.priority" type="number" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
                </div>
              </div>
              <label class="flex items-center gap-2 text-sm text-gray-700">
                <input v-model="credForm.is_active" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Aktif (dipakai gateway)
              </label>
            </div>
            <div class="flex justify-end gap-2 mt-5">
              <button class="px-4 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-100" @click="showCredForm = false">Batal</button>
              <button class="px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800" @click="saveCredential">Simpan</button>
            </div>
          </div>
        </div>
      </Teleport>

      <!-- Form model modal -->
      <Teleport to="body">
        <div v-if="showModelForm" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/50" @click="showModelForm = false" />
          <div class="relative bg-white rounded-2xl w-full max-w-md shadow-2xl p-6 max-h-[90vh] overflow-y-auto">
            <h3 class="font-bold text-gray-900 mb-1">{{ editModel ? 'Edit Model' : 'Tambah Model' }}</h3>
            <p class="text-xs text-gray-400 mb-4">Daftar model diambil langsung dari API provider dengan API key Anda — jadi pasti didukung.</p>

            <!-- Pilih dari daftar model yang didukung API key -->
            <div class="mb-4 rounded-xl border border-gray-100 bg-gray-50/60 p-3">
              <div class="flex items-center justify-between mb-2">
                <p class="text-xs font-semibold text-gray-600">Model didukung API key Anda</p>
                <button
                  class="text-xs font-medium text-forest-700 hover:underline flex items-center gap-1 disabled:opacity-50"
                  :disabled="loadingModels"
                  @click="loadAvailableModels"
                >
                  <Loader2 v-if="loadingModels" :size="12" class="animate-spin" />
                  <RefreshCw v-else :size="12" /> Muat ulang
                </button>
              </div>
              <div v-if="loadingModels" class="text-xs text-gray-400 py-2 flex items-center gap-2">
                <Loader2 :size="13" class="animate-spin" /> Mengambil daftar dari API provider…
              </div>
              <div v-else-if="availableError" class="text-xs text-amber-700 bg-amber-50 rounded-lg px-3 py-2">{{ availableError }}</div>
              <div v-else-if="availableModels.length" class="max-h-44 overflow-y-auto space-y-1">
                <button
                  v-for="m in availableModels" :key="m.name"
                  type="button"
                  class="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left text-xs transition"
                  :class="modelForm.name === m.name ? 'bg-forest-700 text-white' : 'bg-white border border-gray-100 text-gray-700 hover:border-forest-300'"
                  @click="pickAvailable(m)"
                >
                  <span class="flex-1 min-w-0 truncate font-medium">{{ m.label || m.name }}</span>
                  <span v-if="m.category" class="shrink-0 px-1.5 py-0.5 rounded text-[10px]" :class="modelForm.name === m.name ? 'bg-white/20' : m.category === 'keduanya' ? 'bg-sky-50 text-sky-700' : m.category === 'analisis_foto' ? 'bg-amber-50 text-amber-700' : 'bg-emerald-50 text-emerald-700'">{{ CATEGORY_LABELS[m.category] || m.category }}</span>
                </button>
              </div>
            </div>

            <div class="space-y-3">
              <div>
                <label class="text-xs font-medium text-gray-600">Nama model (persis dari provider)</label>
                <input v-model="modelForm.name" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="gemini-2.0-flash" />
              </div>
              <div>
                <label class="text-xs font-medium text-gray-600">Label tampilan (opsional)</label>
                <input v-model="modelForm.label" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="Gemini Flash" />
              </div>
              <div class="flex flex-wrap gap-4">
                <label class="flex items-center gap-2 text-sm text-gray-700"><input v-model="modelForm.supports_text" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Teks</label>
                <label class="flex items-center gap-2 text-sm text-gray-700"><input v-model="modelForm.supports_image" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Gambar (vision)</label>
                <label class="flex items-center gap-2 text-sm text-gray-700"><input v-model="modelForm.supports_streaming" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Streaming</label>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="text-xs font-medium text-gray-600">Prioritas</label>
                  <input v-model.number="modelForm.priority" type="number" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
                </div>
                <div>
                  <label class="text-xs font-medium text-gray-600">Catatan (opsional)</label>
                  <input v-model="modelForm.notes" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" placeholder="murah / mahal" />
                </div>
              </div>
              <label class="flex items-center gap-2 text-sm text-gray-700">
                <input v-model="modelForm.is_active" type="checkbox" class="w-4 h-4 accent-[#1E4620]" /> Aktif
              </label>
            </div>
            <div class="flex justify-end gap-2 mt-5">
              <button class="px-4 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-100" @click="showModelForm = false">Batal</button>
              <button class="px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800" @click="saveModel">Simpan</button>
            </div>
          </div>
        </div>
      </Teleport>

      <!-- Modal Sinkron Model — pilih model (bukan impor seluruh katalog) -->
      <Teleport to="body">
        <div v-if="showSyncModal" class="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div class="absolute inset-0 bg-black/50" @click="closeSyncModal" />
          <div class="relative bg-white rounded-2xl w-full max-w-xl shadow-2xl p-6 max-h-[90vh] flex flex-col">
            <div class="flex items-start justify-between gap-3 mb-1">
              <div>
                <h3 class="font-bold text-gray-900">Sinkron Model — {{ syncProvider?.name }}</h3>
                <p class="text-xs text-gray-400 mt-0.5">
                  Pilih model yang akan dipakai Chat/Scan. Minimal
                  <b>{{ syncMin }}</b> model, maks {{ SYNC_MAX }}.
                  Model baru masuk <b>nonaktif</b> agar tidak memakai token sampai diaktifkan.
                </p>
              </div>
              <button class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100" @click="closeSyncModal">
                <X :size="16" />
              </button>
            </div>

            <div class="flex flex-col sm:flex-row gap-2 mt-3 mb-2">
              <div class="relative flex-1">
                <Search :size="14" class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  v-model="syncSearch"
                  type="search"
                  placeholder="Cari model..."
                  class="w-full pl-8 pr-3 py-2 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30"
                />
              </div>
              <select
                v-model="syncCategory"
                class="px-3 py-2 rounded-xl border border-gray-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-forest-600/30"
              >
                <option value="all">Semua kategori</option>
                <option value="keduanya">Chat &amp; Foto</option>
                <option value="chat_teks">Chat Teks</option>
                <option value="analisis_foto">Analisis Foto</option>
              </select>
            </div>

            <div class="flex-1 overflow-y-auto min-h-[180px] max-h-[45vh] rounded-xl border border-gray-100 divide-y divide-gray-50">
              <div v-if="syncLoading" class="flex items-center justify-center py-10 text-gray-400 text-sm gap-2">
                <Loader2 :size="16" class="animate-spin" /> Mengambil katalog model dari provider…
              </div>
              <div v-else-if="!syncCatalog.length" class="py-10 text-center text-sm text-gray-400">
                Tidak ada model Chat/Scan yang bisa dipakai (cek API key provider).
              </div>
              <div v-else-if="!syncFiltered.length" class="py-10 text-center text-sm text-gray-400">
                Tidak ada model yang cocok dengan pencarian.
              </div>
              <label
                v-for="m in syncFiltered"
                :key="m.name"
                class="flex items-center gap-3 px-3.5 py-2.5 cursor-pointer hover:bg-gray-50 transition"
              >
                <input
                  type="checkbox"
                  class="w-4 h-4 accent-[#1E4620] shrink-0"
                  :checked="syncSelected.includes(m.name)"
                  @change="toggleSyncModel(m.name)"
                />
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-medium text-gray-800 truncate">{{ m.label || m.name }}</p>
                  <p class="text-[11px] text-gray-400 truncate font-mono">{{ m.name }}</p>
                </div>
                <span
                  v-if="syncExistingNames.has(m.name)"
                  class="text-[10px] px-1.5 py-0.5 rounded bg-gray-100 text-gray-500 shrink-0"
                >Sudah ada</span>
                <span
                  class="text-[10px] px-1.5 py-0.5 rounded shrink-0"
                  :class="m.category === 'keduanya' ? 'bg-sky-50 text-sky-700' : m.category === 'analisis_foto' ? 'bg-amber-50 text-amber-700' : 'bg-emerald-50 text-emerald-700'"
                >{{ CATEGORY_LABELS[m.category || 'chat_teks'] || m.category }}</span>
              </label>
            </div>

            <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mt-3">
              <p class="text-xs" :class="syncCanSave ? 'text-gray-500' : 'text-amber-700'">
                Terpilih {{ syncSelected.length }} · minimal {{ syncMin }}
                <span v-if="syncSelected.length >= SYNC_MAX" class="text-gray-400"> · batas maks tercapai</span>
              </p>
              <div class="flex gap-2">
                <button class="px-4 py-2.5 rounded-xl text-sm font-medium text-gray-600 hover:bg-gray-100" @click="closeSyncModal">Batal</button>
                <button
                  class="px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
                  :disabled="!syncCanSave || syncSaving"
                  @click="confirmSyncModels"
                >
                  <Loader2 v-if="syncSaving" :size="14" class="animate-spin" />
                  {{ syncSaving ? 'Menyinkronkan…' : `Impor ${syncSelected.length} Model` }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </Teleport>
    </div>

    <!-- ===================== KNOWLEDGE & PROMPT ===================== -->
    <div v-else-if="activeTab === 'knowledge'">
      <div v-if="loading && !aiSettings" class="flex items-center justify-center py-16 text-gray-400"><Loader2 :size="28" class="animate-spin" /></div>
      <template v-else-if="aiSettings">
        <div class="grid lg:grid-cols-2 gap-4">
          <!-- System prompt -->
          <div class="bg-white rounded-2xl border border-gray-100 p-5">
            <div class="flex items-center justify-between mb-1">
              <p class="text-sm font-semibold text-gray-800">System Prompt</p>
              <span v-if="aiSettings.is_default_prompt" class="text-[10px] px-2 py-0.5 rounded bg-gray-100 text-gray-500">default kode</span>
            </div>
            <p class="text-xs text-gray-400 mb-3">Perilaku dasar AI LangkahTani (Bahasa Indonesia, gaya jawaban).</p>
            <textarea v-model="aiSettings.system_prompt" rows="10" class="w-full px-3.5 py-3 rounded-xl border border-gray-200 text-sm font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-forest-600/30 focus:border-forest-600" />
          </div>
          <!-- Image analysis prompt -->
          <div class="bg-white rounded-2xl border border-gray-100 p-5">
            <p class="text-sm font-semibold text-gray-800 mb-1">Image Analysis Prompt</p>
            <p class="text-xs text-gray-400 mb-3">Instruksi tambahan saat analisis foto tanaman (format diagnosis, solusi).</p>
            <textarea v-model="aiSettings.image_analysis_prompt" rows="10" class="w-full px-3.5 py-3 rounded-xl border border-gray-200 text-sm font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-forest-600/30 focus:border-forest-600" />
          </div>
        </div>

        <!-- Knowledge sources -->
        <div class="bg-white rounded-2xl border border-gray-100 p-5 mt-4">
          <p class="text-sm font-semibold text-gray-800 mb-1">Sumber Knowledge</p>
          <p class="text-xs text-gray-400 mb-4">Aktifkan sumber informasi yang boleh dipakai AI (Knowledge First).</p>
          <div class="grid sm:grid-cols-2 gap-3">
            <label v-for="(label, key) in KNOWLEDGE_LABELS" :key="key" class="flex items-center justify-between rounded-xl border border-gray-100 px-4 py-3 cursor-pointer hover:bg-gray-50 transition">
              <span class="text-sm text-gray-700">{{ label }}</span>
              <button
                type="button"
                class="relative w-10 h-5.5 rounded-full transition-colors shrink-0"
                :class="aiSettings.knowledge_sources[key] ? 'bg-emerald-500' : 'bg-gray-300'"
                style="height: 22px"
                @click="aiSettings.knowledge_sources[key] = !aiSettings.knowledge_sources[key]"
              >
                <span class="absolute top-0.5 w-4.5 h-4.5 bg-white rounded-full shadow transition-all" :style="{ left: aiSettings.knowledge_sources[key] ? '20px' : '2px', width: '18px', height: '18px' }" />
              </button>
            </label>
          </div>
        </div>

        <div class="flex justify-end mt-4">
          <button class="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800 transition" @click="saveSettings">
            <Save :size="16" /> Simpan Pengaturan
          </button>
        </div>
      </template>
    </div>

    <!-- ===================== PENGGUNAAN & LIMIT ===================== -->
    <div v-else-if="activeTab === 'usage'">
      <div v-if="loading && !usage" class="flex items-center justify-center py-16 text-gray-400"><Loader2 :size="28" class="animate-spin" /></div>
      <template v-else-if="usage">
        <!-- Limit editor -->
        <div class="bg-white rounded-2xl border border-gray-100 p-5 mb-4">
          <p class="text-sm font-semibold text-gray-800 mb-1">Batas Penggunaan</p>
          <p class="text-xs text-gray-400 mb-4">Diterapkan ≤30 detik setelah disimpan. 0 = tetap pakai default env.</p>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label class="text-xs font-medium text-gray-600">Chat / user / menit</label>
              <input v-model.number="usage.limits.rpm" type="number" min="1" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
            </div>
            <div>
              <label class="text-xs font-medium text-gray-600">Chat / user / hari</label>
              <input v-model.number="usage.limits.daily" type="number" min="1" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
            </div>
            <div>
              <label class="text-xs font-medium text-gray-600">Analisis gambar / user / hari</label>
              <input v-model.number="usage.limits.image_daily" type="number" min="1" class="mt-1 w-full px-3.5 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-forest-600/30" />
            </div>
          </div>
          <div class="flex justify-end mt-3">
            <button class="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-forest-700 text-white text-sm font-medium hover:bg-forest-800 transition" @click="saveLimits">
              <Save :size="15" /> Simpan Limit
            </button>
          </div>
        </div>

        <!-- Totals -->
        <div class="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-4">
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Request {{ usage.period_days }} hari</p>
            <p class="text-xl font-bold text-gray-900">{{ fmtNum(usage.totals.requests) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Token Input</p>
            <p class="text-xl font-bold text-gray-900">{{ fmtNum(usage.totals.input_tokens) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Token Output</p>
            <p class="text-xl font-bold text-gray-900">{{ fmtNum(usage.totals.output_tokens) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Gagal</p>
            <p class="text-xl font-bold text-red-600">{{ fmtNum(usage.totals.error) }}</p>
          </div>
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-xs text-gray-500 mb-1">Rate-limited</p>
            <p class="text-xl font-bold text-amber-600">{{ fmtNum(usage.totals.rate_limited) }}</p>
          </div>
        </div>

        <div class="grid lg:grid-cols-2 gap-4">
          <!-- By model -->
          <div class="bg-white rounded-2xl border border-gray-100 p-5">
            <p class="text-sm font-semibold text-gray-800 mb-3">Penggunaan per Model / Provider</p>
            <div v-if="!usage.by_model.length" class="text-sm text-gray-400 py-4 text-center">Belum ada data (usage events tercatat mulai migrasi 039).</div>
            <div v-else class="space-y-2.5">
              <div v-for="m in usage.by_model" :key="m.model">
                <div class="flex justify-between text-xs mb-1">
                  <span class="font-medium text-gray-700 truncate">{{ m.model }}</span>
                  <span class="text-gray-500 shrink-0 ml-2">{{ fmtNum(m.requests) }} req · {{ fmtNum(m.input_tokens + m.output_tokens) }} tok</span>
                </div>
                <div class="h-2 bg-gray-100 rounded-full overflow-hidden">
                  <div class="h-full bg-forest-600 rounded-full" :style="{ width: Math.max(2, (m.requests / Math.max(1, usage.by_model[0].requests)) * 100) + '%' }" />
                </div>
              </div>
            </div>
          </div>

          <!-- Top users -->
          <div class="bg-white rounded-2xl border border-gray-100 p-5">
            <p class="text-sm font-semibold text-gray-800 mb-3">Pengguna Teratas</p>
            <div v-if="!usage.top_users.length" class="text-sm text-gray-400 py-4 text-center">Belum ada data.</div>
            <div v-else class="space-y-2">
              <div v-for="(u, i) in usage.top_users" :key="u.user_id" class="flex items-center gap-3 text-sm">
                <span class="w-6 h-6 rounded-full bg-forest-50 text-forest-700 text-xs font-bold flex items-center justify-center shrink-0">{{ Number(i) + 1 }}</span>
                <span class="flex-1 truncate text-gray-700">{{ u.email || u.user_id }}</span>
                <span class="text-gray-500 shrink-0">{{ fmtNum(u.requests) }} req</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Recent errors -->
        <div v-if="usage.recent_errors.length" class="bg-white rounded-2xl border border-gray-100 p-5 mt-4">
          <p class="text-sm font-semibold text-gray-800 mb-3">Error & Rate-limit Terakhir</p>
          <div class="space-y-2">
            <div v-for="(e, i) in usage.recent_errors" :key="i" class="flex items-center gap-3 text-xs">
              <span class="px-2 py-0.5 rounded font-medium" :class="e.status === 'error' ? 'bg-red-50 text-red-700' : 'bg-amber-50 text-amber-700'">{{ e.status }}</span>
              <span class="text-gray-600 capitalize">{{ e.provider || '?' }} · {{ e.request_type }}</span>
              <span class="text-gray-400 ml-auto">{{ fmtDate(e.created_at) }}</span>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>
