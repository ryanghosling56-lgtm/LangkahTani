<script setup lang="ts">
/**
 * PlantAnalysisHistory - Riwayat Analisis Tanaman (accordion content)
 * ===================================================================
 * Daftar hasil AI per tanaman, TERPISAH dari riwayat catatan pertumbuhan
 * (GrowthHistoryList menampilkan pengukuran manual — tidak diduplikasi).
 *
 * Membuka riwayat ini TIDAK mengubah fase aktif tanaman.
 * Aksi per baris:
 *   - klik baris      -> buka detail hasil di PlantAnalysisPanel (emit open)
 *   - hapus           -> DELETE endpoint (backend juga menghapus foto)
 */
import { computed, ref } from 'vue'
import {
  ScanSearch,
  Trash2,
  AlertTriangle,
  Loader2,
  CheckCircle2,
  ChevronDown,
} from '@lucide/vue'
import type { PlantAnalysis } from '~/types/growth'

const props = defineProps<{
  cropId: string
  /** Judul baris dibat dibagian induk (accordion) — tidak perlu heading sendiri. */
  analyses?: PlantAnalysis[]
  loading?: boolean
  error?: string | null
}>()

const emit = defineEmits<{
  (e: 'open', analysis: PlantAnalysis): void
}>()

const {
  deleteAnalysis,
  confirmingId,
} = usePlantAnalysis()

const rows = computed<PlantAnalysis[]>(() => props.analyses || [])

const confirmDelete = ref<string | null>(null)
function askDelete(a: PlantAnalysis) {
  confirmDelete.value = a.id
}
function cancelDelete() {
  confirmDelete.value = null
}
function doDelete(a: PlantAnalysis) {
  confirmDelete.value = null
  deleteAnalysis(props.cropId, a.id)
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  try {
    return new Date(iso).toLocaleDateString('id-ID', {
      day: 'numeric', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    })
  } catch {
    return iso
  }
}

const CONDITION_LABEL: Record<string, string> = {
  healthy: 'Sehat',
  mild_issue: 'Masalah ringan',
  moderate_issue: 'Masalah sedang',
  severe_issue: 'Kondisi buruk',
  uncertain: 'Perlu pemeriksaan lanjut',
}
const CONDITION_COLOR: Record<string, string> = {
  healthy: 'bg-forest-50 text-forest-700 border-forest-200',
  mild_issue: 'bg-amber-50 text-amber-700 border-amber-200',
  moderate_issue: 'bg-orange-50 text-orange-700 border-orange-200',
  severe_issue: 'bg-red-50 text-red-700 border-red-200',
  uncertain: 'bg-gray-50 text-gray-600 border-gray-200',
}
</script>

<template>
  <div aria-label="Riwayat analisis tanaman">
    <!-- Loading -->
    <div v-if="loading" class="space-y-2">
      <div v-for="i in 2" :key="i" class="h-16 rounded-2xl bg-gray-100 animate-pulse" />
    </div>

    <!-- Error -->
    <p
      v-else-if="error"
      class="flex items-start gap-1.5 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
      role="alert"
    >
      <AlertTriangle :size="13" class="mt-0.5 shrink-0" />
      {{ error }}
    </p>

    <!-- Kosong -->
    <div v-else-if="!rows.length" class="rounded-xl border border-gray-100 bg-mint-light/30 px-4 py-5 text-center">
      <div class="w-9 h-9 mx-auto rounded-xl bg-white shadow-sm flex items-center justify-center mb-2">
        <ScanSearch :size="16" class="text-forest-600" />
      </div>
      <p class="text-xs font-bold text-charcoal">Belum ada analisis</p>
      <p class="text-[11px] text-slate mt-0.5">
        Hasil Analisis Tanaman (AI) akan muncul di sini — terpisah dari
        catatan pertumbuhan manual.
      </p>
    </div>

    <!-- Daftar -->
    <ul v-else class="space-y-2">
      <li
        v-for="a in rows"
        :key="a.id"
        class="rounded-2xl border border-gray-100 bg-white overflow-hidden"
      >
        <button
          type="button"
          class="flex w-full items-center gap-3 px-3 py-2.5 text-left
                 hover:bg-mint-light/30 transition-colors
                 focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-300"
          :aria-label="`Buka detail analisis ${fmtDate(a.created_at)}`"
          @click="emit('open', a)"
        >
          <img
            :src="a.photo_url"
            :alt="`Foto analisis ${fmtDate(a.created_at)}`"
            class="w-12 h-12 rounded-xl object-cover border border-gray-100 shrink-0"
            loading="lazy"
          >
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="inline-flex items-center rounded-full border px-1.5 py-0.5 text-[9px] font-bold"
                :class="CONDITION_COLOR[a.overall_condition || 'uncertain']"
              >
                {{ CONDITION_LABEL[a.overall_condition || 'uncertain'] }}
              </span>
              <span
                v-if="a.is_confirmed"
                class="inline-flex items-center gap-0.5 rounded-full bg-forest-600 text-white px-1.5 py-0.5 text-[9px] font-bold"
              >
                <CheckCircle2 :size="9" />
                Terkonfirmasi
              </span>
              <span
                v-if="a.needs_better_photo"
                class="inline-flex items-center rounded-full border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[9px] font-bold text-amber-700"
              >
                butuh foto ulang
              </span>
            </div>
            <p class="mt-0.5 truncate text-xs font-semibold text-charcoal">
              {{ a.headline || a.result?.headline || 'Hasil analisis' }}
            </p>
            <p class="text-[10px] text-gray-400">
              {{ fmtDate(a.created_at) }}
              <template v-if="a.phase_estimate_name">
                · dugaan fase: {{ a.phase_estimate_name }}
              </template>
              <template v-if="a.confidence != null">
                · yakin {{ a.confidence }}%
              </template>
            </p>
          </div>
          <ChevronDown :size="14" class="text-gray-300 shrink-0" />
        </button>

        <!-- Hapus (konfirmasi dua langkah, pola GrowthHistoryList) -->
        <div class="px-3 pb-2">
          <template v-if="confirmDelete === a.id">
            <div class="flex items-center justify-between gap-2 rounded-lg bg-red-50 border border-red-100 px-2.5 py-1.5">
              <p class="text-[10px] text-red-700">Hapus analisis ini beserta fotonya?</p>
              <div class="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  class="text-[10px] font-bold text-slate hover:underline"
                  @click="cancelDelete"
                >
                  Batal
                </button>
                <button
                  type="button"
                  class="text-[10px] font-bold text-red-700 hover:underline disabled:opacity-50"
                  :disabled="confirmingId === a.id"
                  @click="doDelete(a)"
                >
                  Hapus
                </button>
              </div>
            </div>
          </template>
          <div v-else class="flex justify-end">
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[10px] font-semibold
                     text-gray-300 hover:text-red-600 hover:bg-red-50 transition-colors
                     focus:outline-none focus-visible:ring-2 focus-visible:ring-red-200"
              aria-label="Hapus analisis ini"
              @click="askDelete(a)"
            >
              <Loader2 v-if="confirmingId === a.id" :size="11" class="animate-spin" />
              <Trash2 v-else :size="11" />
              Hapus
            </button>
          </div>
        </div>
      </li>
    </ul>

    <p class="mt-1.5 text-[10px] text-gray-400 leading-snug">
      Riwayat analisis terpisah dari catatan pertumbuhan. Menghapus/membuka
      entri di sini tidak mengubah fase aktif tanaman.
    </p>
  </div>
</template>
