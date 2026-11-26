<script setup lang="ts">
/**
 * LangkahTani - Checklist Panduan Awal (Tahap 26)
 * =================================================
 * Kartu di dashboard berisi 4 langkah panduan dengan:
 *   - ikon Lucide, deskripsi singkat, tombol navigasi per langkah
 *   - status selesai yang DIHITUNG otomatis dari data aktual pengguna
 *     (bukan centang manual) oleh useInitialGuide
 *   - progres x/4 + indikator "Selesai" bila keempat langkah terpenuhi
 *   - opsi lanjutkan / buka kembali panduan (persisten di Supabase)
 * Sengaja NON-DESTRUKTIF terhadap konten dashboard: kartu ini hanya blok
 * tambahan di atas konten yang sudah ada.
 */
import { User, Sprout, ListChecks, BookOpen, ChevronDown, CheckCircle2, Play, ArrowRight, BookMarked, RotateCcw } from '@lucide/vue'
import type { Component } from 'vue'

const {
  ready,
  steps,
  doneCount,
  allDone,
  guideActive,
  completed,
  expanded,
  startGuide,
  reopenGuide,
  collapseGuide,
  toggleExpanded,
} = useInitialGuide()

const stepIcons: Record<string, Component> = {
  '1': User,
  '2': Sprout,
  '3': ListChecks,
  '4': BookOpen,
}

const progressPct = computed(() =>
  steps.value.length ? Math.round((doneCount.value / steps.value.length) * 100) : 0,
)

const starting = ref(false)
async function handleStart() {
  if (starting.value) return
  starting.value = true
  try {
    await startGuide()
  } finally {
    starting.value = false
  }
}
</script>

<template>
  <div
    v-if="ready"
    class="bg-white rounded-xl border border-gray-100 p-4 shadow-sm"
  >
    <!-- Header (klik untuk buka/tutup) -->
    <button
      type="button"
      class="w-full flex items-center gap-3 text-left"
      :aria-expanded="expanded"
      @click="toggleExpanded"
    >
      <div class="w-9 h-9 rounded-xl flex items-center justify-center shrink-0" :class="completed ? 'bg-emerald-50' : 'bg-forest-50'">
        <BookMarked :size="17" :class="completed ? 'text-emerald-600' : 'text-forest-600'" />
      </div>
      <div class="flex-1 min-w-0">
        <div class="flex items-center gap-2">
          <h3 class="text-sm font-bold text-gray-900">Panduan Awal</h3>
          <span
            v-if="completed"
            class="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded-full"
          >
            <CheckCircle2 :size="10" />
            Selesai
          </span>
        </div>
        <p class="text-[11px] text-gray-500 mt-0.5">
          {{ completed
            ? 'Semua langkah terpenuhi — panduan tidak akan muncul lagi.'
            : `${doneCount}/${steps.length} langkah selesai — progres otomatis dari aktivitasmu` }}
        </p>
      </div>
      <div class="shrink-0 flex items-center gap-2">
        <span
          v-if="!completed"
          class="text-[11px] font-bold text-forest-700 bg-forest-50 px-2 py-0.5 rounded-full"
        >{{ progressPct }}%</span>
        <ChevronDown
          :size="16"
          class="text-gray-400 transition-transform duration-200"
          :class="expanded ? 'rotate-180' : ''"
        />
      </div>
    </button>

    <!-- Progress bar (selalu tampil) -->
    <div class="mt-3 h-1.5 bg-gray-100 rounded-full overflow-hidden">
      <div
        class="h-full rounded-full transition-all duration-500"
        :class="completed ? 'bg-emerald-500' : 'bg-forest-500'"
        :style="{ width: `${progressPct}%` }"
      />
    </div>

    <!-- Daftar langkah -->
    <div v-if="expanded" class="mt-4 space-y-2.5">
      <div
        v-for="s in steps"
        :key="s.step"
        class="flex items-start gap-3 p-3 rounded-xl border transition-colors"
        :class="s.done ? 'bg-emerald-50/60 border-emerald-100' : 'bg-gray-50/60 border-gray-100'"
      >
        <div
          class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border"
          :class="s.done ? 'bg-white border-emerald-200' : 'bg-white border-gray-200'"
        >
          <CheckCircle2 v-if="s.done" :size="15" class="text-emerald-600" />
          <component :is="stepIcons[s.step]" v-else :size="15" class="text-gray-500" />
        </div>
        <div class="flex-1 min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <p class="text-xs font-bold" :class="s.done ? 'text-emerald-800' : 'text-gray-900'">
              {{ s.label }}
            </p>
            <span
              v-if="s.done"
              class="text-[10px] font-bold text-emerald-700 bg-emerald-100 px-1.5 py-0.5 rounded-full"
            >Selesai</span>
          </div>
          <p class="text-[11px] text-gray-500 leading-relaxed mt-0.5">{{ s.description }}</p>
        </div>
        <NuxtLink
          :to="s.route"
          class="shrink-0 inline-flex items-center gap-1 text-[11px] font-semibold text-forest-700 bg-forest-50 hover:bg-forest-100 border border-forest-100 px-2 py-1 rounded-lg transition-colors"
          :aria-label="`${s.actionLabel} — buka ${s.route}`"
        >
          {{ s.actionLabel }}
          <ArrowRight :size="11" />
        </NuxtLink>
      </div>

      <!-- Footer sesuai status -->
      <div class="pt-1">
        <!-- Belum dimulai / ditunda -->
        <div v-if="!guideActive && !completed" class="flex flex-col sm:flex-row gap-2">
          <button
            type="button"
            :disabled="starting"
            class="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors disabled:opacity-60"
            @click="handleStart"
          >
            <Play :size="13" />
            Mulai Panduan
          </button>
          <button
            type="button"
            class="px-4 py-2.5 text-xs font-semibold text-gray-500 bg-gray-100 rounded-xl hover:bg-gray-200 transition-colors"
            @click="collapseGuide"
          >
            Tutup
          </button>
        </div>

        <!-- Sedang berjalan -->
        <div v-else-if="guideActive && !completed" class="flex items-center justify-between gap-2">
          <p class="text-[11px] text-gray-500 leading-snug">
            Kerjakan langkah di atas — progres tersimpan otomatis di akunmu.
          </p>
          <button
            type="button"
            class="shrink-0 text-[11px] font-semibold text-gray-400 hover:text-gray-600 transition-colors"
            @click="collapseGuide"
          >
            Sembunyikan
          </button>
        </div>

        <!-- Selesai, panduan dibuka kembali -->
        <div v-else class="flex items-center justify-between gap-2">
          <p class="text-[11px] text-emerald-700 font-medium">
            🎉 Panduan awal selesai. Kamu siap bertani!
          </p>
          <button
            type="button"
            class="shrink-0 text-[11px] font-semibold text-gray-400 hover:text-gray-600 transition-colors"
            @click="collapseGuide"
          >
            Tutup
          </button>
        </div>
      </div>
    </div>

    <!-- Versi ringkas saat tertutup -->
    <div v-else class="mt-3 flex items-center justify-between gap-3">
      <template v-if="completed">
        <p class="text-[11px] text-emerald-700 font-medium flex items-center gap-1.5">
          <CheckCircle2 :size="13" class="text-emerald-600" />
          Panduan awal selesai
        </p>
        <button
          type="button"
          class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-forest-700 bg-forest-50 hover:bg-forest-100 border border-forest-100 px-2.5 py-1 rounded-lg transition-colors"
          @click="reopenGuide"
        >
          <RotateCcw :size="11" />
          Buka kembali panduan
        </button>
      </template>
      <template v-else>
        <p class="text-[11px] text-gray-500">
          {{ doneCount }}/{{ steps.length }} langkah terpenuhi
        </p>
        <button
          type="button"
          :disabled="starting"
          class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-forest-700 bg-forest-50 hover:bg-forest-100 border border-forest-100 px-2.5 py-1 rounded-lg transition-colors disabled:opacity-60"
          @click="handleStart"
        >
          <Play :size="11" />
          {{ guideActive ? 'Lanjutkan Panduan' : 'Mulai Panduan' }}
        </button>
      </template>
    </div>
  </div>
</template>
