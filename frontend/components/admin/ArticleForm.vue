<script setup lang="ts">
/**
 * Admin - Article Form dengan Editor Ramah Admin
 * ============================================================
 * Admin TIDAK perlu hafal simbol markdown:
 *   - Toolbar format visual: Judul Bagian, Sub-judul, Tebal,
 *     Bullet, Numbering — bekerja pada teks terpilih / baris kursor.
 *   - Kerangka siap-pakai sekali klik ("Gunakan Kerangka").
 *   - Pratinjau live = persis tampilan pembaca (pakai util bersama).
 */
import { Loader2, Save, ArrowLeft, AlertCircle, Heading2, Heading3, Bold, List, ListOrdered, Eye, PencilLine, LayoutTemplate, IndentIncrease, IndentDecrease, Info, X } from '@lucide/vue'
import type { KnowledgeArticle, KnowledgeCategory, MasterPlant } from '~/types/database.types'
import { renderContent } from '~/utils/renderContent'

const props = defineProps<{
  articleId?: string
}>()

const { saveArticle, fetchArticlesAdmin, fetchPlantsAdmin, deleteImage, showToast } = useAdmin()

const loading = ref(true)
const saving = ref(false)
const error = ref('')
// Gambar awal saat form dimuat (untuk cleanup file lama di bucket saat diganti)
const originalImageUrl = ref<string | null>(null)

const form = reactive({
  title: '',
  status: 'published',
  category: 'tips' as KnowledgeCategory,
  summary: '',
  content: '',
  image_url: null as string | null,
  plant_id: null as string | null,
  related_phase: '',
  read_time_minutes: 5,
  difficulty: 'pemula',
  tagsText: '',
  is_featured: false,
})

const plants = ref<MasterPlant[]>([])

const CATEGORIES: { key: KnowledgeCategory; label: string }[] = [
  { key: 'penanaman', label: 'Penanaman' },
  { key: 'perawatan', label: 'Perawatan' },
  { key: 'hama_penyakit', label: 'Hama & Penyakit' },
  { key: 'pemupukan', label: 'Pemupukan' },
  { key: 'panen', label: 'Panen' },
  { key: 'tips', label: 'Tips & FAQ' },
]

const PHASES = ['persiapan', 'penanaman', 'vegetatif', 'generatif', 'panen']
const DIFFICULTIES = ['pemula', 'menengah', 'lanjut']

// ============================================================
// EDITOR KONTEN — toolbar + kerangka + pratinjau
// ============================================================
const contentArea = ref<HTMLTextAreaElement | null>(null)
const showPreview = ref(false)
const showHelp = ref(false)

const previewHtml = computed(() => renderContent(form.content))

/** Baris panduan format untuk panel bantuan di samping editor */
const FORMAT_GUIDE = [
  { label: 'Judul', syntax: '## Teks' },
  { label: 'Sub-judul', syntax: '### Teks' },
  { label: 'Tebal', syntax: '**teks**' },
  { label: 'Bullet', syntax: '- item' },
  { label: 'Nomor', syntax: '1. item' },
]

/**
 * Sisipkan/menerapkan format pada posisi kursor atau teks terpilih.
 * prefix/suffix dibungkus di sekitar seleksi; untuk list, prefix
 * diletakkan di awal baris-baris yang tersentuh seleksi.
 */
function applyFormat(type: 'h2' | 'h3' | 'bold' | 'ul' | 'ol') {
  const el = contentArea.value
  if (!el) return

  const start = el.selectionStart
  const end = el.selectionEnd
  const text = form.content

  let sel = text.slice(start, end)
  const before = text.slice(0, start)
  const after = text.slice(end)

  let insert = ''
  let caretOffset = 0

  if (type === 'bold') {
    if (!sel) sel = 'teks tebal'
    insert = `**${sel}**`
    caretOffset = start + insert.length
    form.content = before + insert + after
  } else if (type === 'h2' || type === 'h3') {
    // Format diterapkan pada baris tempat kursor/seleksi berada
    const lineStart = before.lastIndexOf('\n') + 1
    const lineEndIdx = after.indexOf('\n')
    const lineEnd = lineEndIdx === -1 ? text.length : start + lineEndIdx
    const lineText = text.slice(lineStart, lineEnd).replace(/^#{2,3}\s*/, '')
    const prefix = type === 'h2' ? '## ' : '### '
    const newLine = prefix + lineText
    form.content = text.slice(0, lineStart) + newLine + text.slice(lineEnd)
    caretOffset = lineStart + newLine.length
  } else {
    // Bullet / Numbering — terapkan pada baris yang tersentuh seleksi.
    // Nomor/bullet lama dibersihkan dulu agar tidak dobel.
    const lineStart = before.lastIndexOf('\n') + 1
    const afterNL = after.indexOf('\n')
    const lineEnd = afterNL === -1 ? text.length : end + afterNL
    const rows = text.slice(lineStart, lineEnd).split('\n')
    const numbered = type === 'ol'
    const newBlock = rows
      .map((r, i) => {
        const clean = r.replace(/^-\s*/, '').replace(/^\d+\.\s*/, '')
        return numbered ? `${i + 1}. ${clean}` : `- ${clean}`
      })
      .join('\n')
    form.content = text.slice(0, lineStart) + newBlock + text.slice(lineEnd)
    caretOffset = lineStart + newBlock.length
  }

  // Kembalikan fokus + posisi kursor
  nextTick(() => {
    el.focus()
    el.setSelectionRange(caretOffset, caretOffset)
  })
}

/**
 * Tab  = indentasi baris (2 spasi) → jadi sub-list bertingkat
 *        (1. → a. → i. persis seperti multilevel list di Word)
 * Shift+Tab = kurangi indentasi
 * Diterapkan pada baris yang tersentuh kursor/seleksi.
 */
function handleTabKey(shift: boolean) {
  const el = contentArea.value
  if (!el) return

  const start = el.selectionStart
  const end = el.selectionEnd
  const text = form.content

  const lineStart = text.lastIndexOf('\n', start - 1) + 1
  const afterNL = text.indexOf('\n', end)
  const lineEnd = afterNL === -1 ? text.length : afterNL

  const rows = text.slice(lineStart, lineEnd).split('\n')
  const newRows = rows.map((r) => {
    if (shift) {
      // Outdent: buang maksimal 2 spasi di awal
      return r.replace(/^ {1,2}/, '')
    }
    // Indent: tambah 2 spasi (maks 3 level = 4 spasi, cukup untuk sub-list)
    return r.match(/^ {5,}/) ? r : `  ${r}`
  })
  const newBlock = newRows.join('\n')

  form.content = text.slice(0, lineStart) + newBlock + text.slice(lineEnd)

  nextTick(() => {
    el.focus()
    const delta = newBlock.length - (lineEnd - lineStart)
    el.setSelectionRange(start + (shift ? -2 : 2) < lineStart ? lineStart : start, end + delta)
  })
}

/** Kerangka siap-pakai — admin tinggal mengganti isinya */
const TEMPLATE = `## Pendahuluan

Tulis pengantar singkat di sini.

## Langkah-Langkah

1. Langkah pertama
2. Langkah kedua
3. Langkah ketiga

## Tips Perawatan

- Tip pertama
- Tip kedua

## Kesalahan yang Harus Dihindari

- Kesalahan umum pertama
- Kesalahan umum kedua
`

function useTemplate() {
  if (form.content.trim()) {
    const yes = confirm('Isi artikel saat ini akan DIGANTI dengan kerangka baru. Lanjutkan?')
    if (!yes) return
  }
  form.content = TEMPLATE
  nextTick(() => contentArea.value?.focus())
}

// ============================================================
// DATA & SIMPAN (perilaku existing, tidak berubah)
// ============================================================
onMounted(async () => {
  plants.value = await fetchPlantsAdmin()

  if (props.articleId) {
    const all = await fetchArticlesAdmin()
    const article = all.find((a: any) => a.id === props.articleId)
    if (article) {
      form.title = article.title
      form.status = (article as any).status || 'published'
      form.category = article.category
      form.summary = article.summary
      form.content = article.content
      form.image_url = article.image_url
      form.plant_id = article.plant_id
      form.related_phase = article.related_phase || ''
      form.read_time_minutes = article.read_time_minutes || 5
      form.difficulty = article.difficulty || 'pemula'
      form.tagsText = (article.tags || []).join(', ')
      form.is_featured = !!article.is_featured
      // Track gambar awal untuk cleanup saat diganti
      originalImageUrl.value = article.image_url
    } else {
      error.value = 'Artikel tidak ditemukan'
    }
  }
  loading.value = false
})

async function save() {
  error.value = ''

  if (!form.title.trim()) {
    error.value = 'Judul artikel wajib diisi'
    return
  }
  if (!form.summary.trim()) {
    error.value = 'Ringkasan artikel wajib diisi'
    return
  }
  if (!form.content.trim()) {
    error.value = 'Isi artikel wajib diisi'
    return
  }

  saving.value = true
  try {
    const payload: Partial<KnowledgeArticle> & { status?: string } = {
      title: form.title.trim(),
      summary: form.summary.trim(),
      content: form.content.trim(),
      category: form.category,
      image_url: form.image_url,
      plant_id: form.plant_id,
      related_phase: form.related_phase || null,
      read_time_minutes: Math.max(1, Number(form.read_time_minutes) || 5),
      difficulty: form.difficulty as KnowledgeArticle['difficulty'],
      tags: form.tagsText.split(',').map((t: string) => t.trim()).filter(Boolean),
      is_featured: form.is_featured,
      status: form.status as KnowledgeArticle['status'],
    }

    const ok = await saveArticle(payload, props.articleId)
    if (!ok) {
      error.value = 'Gagal menyimpan artikel. Pastikan akun Anda berperan admin.'
      return
    }
    // Ganti gambar saat edit: bersihkan file lama di bucket (bukan URL eksternal)
    if (
      props.articleId
      && originalImageUrl.value
      && originalImageUrl.value !== form.image_url
      && originalImageUrl.value.includes('/storage/v1/object/public/content/')
    ) {
      await deleteImage(originalImageUrl.value)
    }
    showToast(props.articleId ? 'Artikel berhasil diperbarui' : 'Artikel berhasil dibuat')
    await navigateTo('/admin/knowledge/artikel')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-4xl mx-auto px-4 lg:px-8 py-6 lg:py-8">
    <div class="flex items-center gap-3 mb-6">
      <NuxtLink
        to="/admin/knowledge/artikel"
        class="w-9 h-9 rounded-lg flex items-center justify-center text-gray-500 hover:bg-gray-100 transition-colors"
        title="Kembali ke daftar Artikel"
      >
        <ArrowLeft :size="18" />
      </NuxtLink>
      <div>
        <h1 class="text-xl font-display font-bold text-gray-900">
          {{ articleId ? 'Edit Artikel' : 'Tambah Artikel' }}
        </h1>
        <p class="text-sm text-gray-500">Kelola konten pengetahuan LangkahTani</p>
      </div>
    </div>

    <div v-if="loading" class="flex items-center justify-center py-24">
      <Loader2 :size="24" class="text-forest-600 animate-spin" />
    </div>

    <form v-else class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 space-y-5" @submit.prevent="save">
      <!-- Error -->
      <div
        v-if="error"
        class="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl"
        role="alert"
      >
        <AlertCircle :size="16" class="text-red-500 mt-0.5 shrink-0" />
        <p class="text-sm text-red-700">{{ error }}</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
        <!-- Title -->
        <div class="md:col-span-2">
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Judul <span class="text-red-500">*</span>
          </label>
          <input
            v-model="form.title"
            type="text"
            placeholder="Contoh: Panduan Menanam Cabai untuk Pemula"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors"
          />
        </div>

        <!-- Category -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
            Kategori <span class="text-red-500">*</span>
          </label>
          <select
            v-model="form.category"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option v-for="cat in CATEGORIES" :key="cat.key" :value="cat.key">{{ cat.label }}</option>
          </select>
        </div>

        <!-- Status -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Status</label>
          <select
            v-model="form.status"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option value="published">Published</option>
            <option value="draft">Draft</option>
          </select>
        </div>

        <!-- Plant -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Tanaman Terkait</label>
          <select
            v-model="form.plant_id"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option :value="null">Umum (tidak terikat tanaman)</option>
            <option v-for="plant in plants" :key="plant.id" :value="plant.id">{{ plant.name }}</option>
          </select>
        </div>

        <!-- Phase -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Fase Pertumbuhan</label>
          <select
            v-model="form.related_phase"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option value="">Tidak spesifik</option>
            <option v-for="phase in PHASES" :key="phase" :value="phase" class="capitalize">{{ phase }}</option>
          </select>
        </div>

        <!-- Difficulty -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Tingkat Kesulitan</label>
          <select
            v-model="form.difficulty"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          >
            <option v-for="d in DIFFICULTIES" :key="d" :value="d" class="capitalize">{{ d }}</option>
          </select>
        </div>

        <!-- Read time -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Estimasi Baca (menit)</label>
          <input
            v-model.number="form.read_time_minutes"
            type="number"
            min="1"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>

        <!-- Tags -->
        <div>
          <label class="text-xs font-semibold text-gray-700 mb-1.5 block">Tags</label>
          <input
            v-model="form.tagsText"
            type="text"
            placeholder="cabai, hama, organik (pisahkan dengan koma)"
            class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 transition-colors"
          />
        </div>
      </div>

      <!-- Featured -->
      <label class="flex items-center gap-2.5 cursor-pointer select-none">
        <input
          v-model="form.is_featured"
          type="checkbox"
          class="w-4 h-4 rounded border-gray-300 text-forest-600 focus:ring-forest-500"
        />
        <span class="text-sm text-gray-700">Jadikan artikel unggulan (tampil di Insight Dashboard)</span>
      </label>

      <!-- Image -->
      <div>
        <ImageUpload v-model="form.image_url" folder="articles" label="Gambar / Thumbnail" />
      </div>

      <!-- Summary -->
      <div>
        <label class="text-xs font-semibold text-gray-700 mb-1.5 block">
          Ringkasan <span class="text-red-500">*</span>
        </label>
        <textarea
          v-model="form.summary"
          rows="3"
          placeholder="Ringkasan singkat yang tampil di kartu artikel"
          class="w-full px-3.5 py-2.5 bg-white border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-none"
        />
      </div>

      <!-- Content: editor ramah admin -->
      <div>
        <div class="flex items-center justify-between mb-1.5 gap-2 flex-wrap">
          <label class="text-xs font-semibold text-gray-700">
            Isi Artikel <span class="text-red-500">*</span>
          </label>
          <div class="flex items-center gap-2">
            <button
              type="button"
              class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-forest-700 bg-forest-50 border border-forest-100 hover:bg-forest-100 transition-colors"
              title="Isi kerangka siap-pakai, tinggal ganti isinya"
              @click="useTemplate"
            >
              <LayoutTemplate :size="12" />
              Gunakan Kerangka
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-gray-600 bg-gray-50 border border-gray-200 hover:bg-gray-100 transition-colors"
              :title="showPreview ? 'Kembali menulis' : 'Lihat tampilan untuk pembaca'"
              @click="showPreview = !showPreview"
            >
              <component :is="showPreview ? PencilLine : Eye" :size="12" />
              {{ showPreview ? 'Tulis' : 'Pratinjau' }}
            </button>
            <button
              type="button"
              class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold transition-colors"
              :class="showHelp ? 'text-forest-700 bg-forest-50 border border-forest-200' : 'text-gray-600 bg-gray-50 border border-gray-200 hover:bg-gray-100'"
              title="Tampilkan panduan format di samping editor"
              @click="showHelp = !showHelp"
            >
              <Info :size="12" />
              Bantuan
            </button>
          </div>
        </div>

        <div class="flex flex-col lg:flex-row gap-3 lg:items-start">
          <div class="flex-1 min-w-0">

        <!-- Toolbar format visual -->
        <div
          v-if="!showPreview"
          class="flex items-center gap-1 flex-wrap px-2 py-1.5 bg-gray-50 border border-gray-200 border-b-0 rounded-t-xl"
        >
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-bold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Judul Bagian (besar)"
            @click="applyFormat('h2')"
          >
            <Heading2 :size="14" class="text-forest-600" />
            Judul
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Sub-judul"
            @click="applyFormat('h3')"
          >
            <Heading3 :size="14" class="text-forest-500" />
            Sub-judul
          </button>
          <span class="w-px h-5 bg-gray-200 mx-0.5" />
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Tebal (pada teks terpilih)"
            @click="applyFormat('bold')"
          >
            <Bold :size="13" />
            Tebal
          </button>
          <span class="w-px h-5 bg-gray-200 mx-0.5" />
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Daftar bullet"
            @click="applyFormat('ul')"
          >
            <List :size="14" />
            Bullet
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Daftar bernomor"
            @click="applyFormat('ol')"
          >
            <ListOrdered :size="14" />
            Nomor
          </button>
          <span class="w-px h-5 bg-gray-200 mx-0.5" />
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Indentasi (sub-list bertingkat) — sama dengan Tab"
            @click="handleTabKey(false)"
          >
            <IndentIncrease :size="14" />
            Masuk
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-white hover:shadow-sm transition-all"
            title="Kurangi indentasi — sama dengan Shift+Tab"
            @click="handleTabKey(true)"
          >
            <IndentDecrease :size="14" />
            Keluar
          </button>
        </div>

        <!-- Textarea / Pratinjau -->
        <textarea
          v-if="!showPreview"
          ref="contentArea"
          v-model="form.content"
          rows="14"
          placeholder="Tulis isi artikel, atau klik &quot;Gunakan Kerangka&quot; untuk memulai dari template."
          class="w-full px-3.5 py-3 bg-white border border-gray-200 rounded-b-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-forest-500 focus:border-forest-500 transition-colors resize-y leading-relaxed font-mono"
          @keydown.ctrl.b.prevent="applyFormat('bold')"
          @keydown.meta.b.prevent="applyFormat('bold')"
          @keydown.tab.prevent="handleTabKey($event.shiftKey)"
        />
        <div
          v-else
          class="w-full min-h-[22rem] max-h-[36rem] overflow-y-auto px-3.5 py-3 bg-white border border-gray-200 rounded-xl text-sm"
        >
          <div
            class="max-w-none text-[15px] text-gray-700 [&>*:first-child]:mt-0"
            v-html="previewHtml"
          />
        </div>
        <p class="text-[11px] text-gray-400 mt-1">
          Pakai tombol di atas untuk Judul, Sub-judul, Tebal, Bullet &amp; Nomor — tanpa perlu hafal simbol.
          Tekan <kbd class="px-1 py-0.5 bg-gray-100 border border-gray-200 rounded text-[10px] font-semibold">Tab</kbd>
          untuk membuat sub-list bertingkat (1. → a. → i.),
          <kbd class="px-1 py-0.5 bg-gray-100 border border-gray-200 rounded text-[10px] font-semibold">Shift+Tab</kbd>
          untuk mundur. Klik &quot;Pratinjau&quot; untuk melihat tampilan pembaca.
        </p>
          </div>

          <!-- Panel bantuan format — di samping editor (di bawah pada mobile) -->
          <aside
            v-if="showHelp"
            class="lg:w-64 shrink-0 bg-forest-50/60 border border-forest-100 rounded-xl p-3.5 space-y-3"
          >
            <div class="flex items-center justify-between">
              <h3 class="flex items-center gap-1.5 text-xs font-bold text-forest-800">
                <Info :size="13" />
                Panduan Format
              </h3>
              <button
                type="button"
                class="w-6 h-6 rounded-lg flex items-center justify-center text-gray-400 hover:bg-white hover:text-gray-600 transition-colors"
                title="Tutup panduan"
                @click="showHelp = false"
              >
                <X :size="14" />
              </button>
            </div>

            <ul class="space-y-1.5">
              <li v-for="g in FORMAT_GUIDE" :key="g.label" class="flex items-center gap-2">
                <span class="w-[4.2rem] shrink-0 text-[11px] font-semibold text-gray-700">{{ g.label }}</span>
                <code class="bg-white border border-gray-200 rounded px-1.5 py-0.5 font-mono text-[10px] text-forest-700">{{ g.syntax }}</code>
              </li>
            </ul>

            <div class="bg-white border border-gray-200 rounded-lg p-2.5">
              <p class="text-[10px] font-semibold text-gray-700 mb-1">
                Sub-list bertingkat — indent 2 spasi per level:
              </p>
              <pre class="font-mono text-[10px] leading-relaxed text-gray-600 whitespace-pre">1. Metode Dasar
  a. Campur / Tabur
  b. Kocor
    i. Dosis rendah</pre>
              <p class="text-[10px] text-gray-500 mt-1.5">
                Tampil otomatis: <span class="font-semibold text-forest-700">1. → a. → i.</span> seperti Word.
              </p>
            </div>

            <p class="text-[10px] leading-relaxed text-gray-500">
              Atau blok baris lalu klik <span class="font-semibold">Masuk/Keluar</span> di toolbar — hasilnya sama dengan Tab.
            </p>
          </aside>
        </div>
      </div>

      <!-- Actions -->
      <div class="flex items-center justify-end gap-2 pt-2 border-t border-gray-100">
        <NuxtLink
          to="/admin/knowledge/artikel"
          class="px-4 py-2.5 rounded-xl text-sm font-semibold bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
        >
          Batal
        </NuxtLink>
        <button
          type="submit"
          :disabled="saving"
          class="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-forest-600 text-white hover:bg-forest-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
        >
          <Loader2 v-if="saving" :size="14" class="animate-spin" />
          <Save v-else :size="14" />
          {{ saving ? 'Menyimpan...' : 'Simpan Artikel' }}
        </button>
      </div>
    </form>
  </div>
</template>
