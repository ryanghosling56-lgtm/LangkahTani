<script setup lang="ts">
/**
 * LangkahTani - Sambutan Panduan Awal (Tahap 26)
 * =================================================
 * Muncul PERTAMA KALI setelah onboarding selesai (gerbang onboarding sudah
 * terbuka) saat user membuka dashboard, dengan dua pilihan:
 *   - "Mulai Panduan" -> started_at tersimpan, checklist terbuka
 *   - "Nanti Saja"    -> dismissed_at tersimpan, sambutan TIDAK muncul
 *                        lagi pada kunjungan berikutnya (persisten di DB,
 *                        lintas perangkat via RLS per-user).
 * Komponen ini hanya dirender saat useInitialGuide().shouldShowWelcome.
 */
import { Play, Clock, User, Sprout, ListChecks, BookOpen } from '@lucide/vue'
import type { Component } from 'vue'

const { startGuide, dismissWelcome, steps } = useInitialGuide()

const busy = ref(false)

const stepIcons: Record<string, Component> = {
  '1': User,
  '2': Sprout,
  '3': ListChecks,
  '4': BookOpen,
}

async function handleStart() {
  if (busy.value) return
  busy.value = true
  try {
    await startGuide()
  } finally {
    busy.value = false
  }
}

async function handleLater() {
  if (busy.value) return
  busy.value = true
  try {
    await dismissWelcome()
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div
    class="fixed inset-0 z-[70] flex items-end sm:items-center justify-center bg-black/50 backdrop-blur-sm p-0 sm:p-4"
    role="dialog"
    aria-modal="true"
    aria-label="Sambutan Panduan Awal"
  >
    <div
      class="bg-white w-full sm:max-w-md rounded-t-3xl sm:rounded-2xl shadow-xl max-h-[92vh] overflow-y-auto p-5 sm:p-6"
    >
      <!-- Header -->
      <div class="flex items-start gap-3 mb-4">
        <div class="w-11 h-11 bg-forest-50 border border-forest-100 rounded-xl flex items-center justify-center shrink-0">
          <Sprout :size="22" class="text-forest-600" />
        </div>
        <div class="min-w-0">
          <p class="text-[10px] font-bold uppercase tracking-widest text-forest-600 mb-0.5">
            Panduan Awal
          </p>
          <h2 class="text-lg font-bold text-gray-900 leading-snug">
            Halo! Kenali LangkahTani dulu, yuk
          </h2>
        </div>
      </div>

      <p class="text-sm text-gray-500 leading-relaxed mb-4">
        Empat langkah singkat untuk mulai bertani digital. Progresnya dihitung
        otomatis dari aktivitasmu — tidak perlu centang apa pun.
      </p>

      <!-- Preview 4 langkah -->
      <ul class="space-y-2 mb-5">
        <li
          v-for="s in steps"
          :key="s.step"
          class="flex items-center gap-3 p-2.5 bg-gray-50 rounded-xl"
        >
          <div class="w-8 h-8 bg-white rounded-lg flex items-center justify-center border border-gray-100 shrink-0">
            <component :is="stepIcons[s.step]" :size="15" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <!-- JANGAN pakai truncate (nowrap) di sini: teks panjang membuat
                 min-content kartu melebihi viewport mobile -> overflow & tombol
                 tidak bisa diklik. line-clamp-2 tetap merapikan tanpa nowrap. -->
            <p class="text-xs font-semibold text-gray-900 line-clamp-2">{{ s.label }}</p>
            <p class="text-[11px] text-gray-500 line-clamp-2">{{ s.description }}</p>
          </div>
        </li>
      </ul>

      <!-- Aksi -->
      <div class="flex flex-col sm:flex-row gap-2">
        <button
          type="button"
          :disabled="busy"
          class="flex-1 inline-flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-colors shadow-eco disabled:opacity-60"
          @click="handleStart"
        >
          <Play :size="15" />
          Mulai Panduan
        </button>
        <button
          type="button"
          :disabled="busy"
          class="flex-1 inline-flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-gray-600 bg-gray-100 rounded-xl hover:bg-gray-200 transition-colors disabled:opacity-60"
          @click="handleLater"
        >
          <Clock :size="15" />
          Nanti Saja
        </button>
      </div>

      <p class="text-[11px] text-gray-400 text-center mt-3">
        Status panduan tersimpan di akunmu — bisa dilanjutkan kapan saja.
      </p>
    </div>
  </div>
</template>
