<script setup lang="ts">
/**
 * CropDetailForm - Detail tanaman yang dirawat (langkah terakhir Tambah Tanaman).
 * Fokus per-tanaman: tanggal tanam, jumlah tanaman, media tanam (default dari
 * profil kebun, bisa diubah), lokasi tanaman (default lokasi kebun, bisa
 * diubah), dan catatan opsional.
 *
 * TIDAK menanyakan budget / luas lahan / pengalaman — itu profil kebun
 * (onboarding), bukan detail tanaman.
 */
import { CalendarDays, Sprout, Leaf, MapPin, MapPinned, Navigation, Loader2, StickyNote, Minus, Plus } from '@lucide/vue'
import type { LocationData } from '~/composables/useAddPlant'

const props = defineProps<{
  plantName: string
  plantedAt: string
  plantCount: number
  notes: string
  mediaTanam: string
  location: LocationData | null
  locationLoading: boolean
}>()

const emit = defineEmits<{
  (e: 'update:plantedAt', value: string): void
  (e: 'update:plantCount', value: number): void
  (e: 'update:notes', value: string): void
  (e: 'update:mediaTanam', value: string): void
  (e: 'pickOnMap'): void
  (e: 'detectLocation'): void
}>()

const today = new Date().toISOString().slice(0, 10)
/** Tanggal maksimal = hari ini (tidak boleh tanam di masa depan) */
const maxDate = today

const mediaOptions = [
  { value: 'pot_polybag', label: 'Pot / Polybag', icon: Leaf },
  { value: 'tanah_direct', label: 'Tanah Langsung', icon: Sprout },
  { value: 'hidroponik', label: 'Hidroponik', icon: Leaf },
]

function mediaLabel(val: string): string {
  return mediaOptions.find(m => m.value === val)?.label || val
}

function decCount() {
  if (props.plantCount > 1) emit('update:plantCount', props.plantCount - 1)
}

function incCount() {
  if (props.plantCount < 999) emit('update:plantCount', props.plantCount + 1)
}
</script>

<template>
  <div class="space-y-6">
    <div class="text-center">
      <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
        <Sprout :size="28" class="text-forest-600" />
      </div>
      <h2 class="text-xl font-display font-bold text-charcoal mb-2">Detail Tanaman</h2>
      <p class="text-sm text-slate max-w-sm mx-auto">
        Lengkapi detail untuk <strong class="text-forest-600">{{ plantName }}</strong> yang akan Anda rawat.
      </p>
    </div>

    <!-- Tanggal Mulai Tanam -->
    <div>
      <label class="mb-2 flex items-center gap-1.5 text-sm font-medium text-charcoal">
        <CalendarDays :size="15" class="text-forest-600" />
        Tanggal Mulai Tanam <span class="text-red-500 ml-0.5">*</span>
      </label>
      <input
        type="date"
        :value="plantedAt"
        :max="maxDate"
        class="w-full px-4 py-3 text-sm border-2 rounded-xl transition-colors focus:outline-none focus:ring-2 focus:ring-forest-100"
        :class="plantedAt ? 'border-gray-200 focus:border-forest-500' : 'border-red-200 focus:border-forest-500'"
        @input="emit('update:plantedAt', ($event.target as HTMLInputElement).value)"
      >
      <p class="text-xs text-slate mt-1.5">
        Hari ke-1 roadmap dihitung dari tanggal ini. Roadmap akan menyesuaikan otomatis.
      </p>
    </div>

    <!-- Jumlah Tanaman -->
    <div>
      <label class="mb-2 flex items-center gap-1.5 text-sm font-medium text-charcoal">
        <Sprout :size="15" class="text-forest-600" />
        Jumlah Tanaman <span class="text-red-500 ml-0.5">*</span>
      </label>
      <div class="flex items-center gap-3">
        <button
          type="button"
          :disabled="plantCount <= 1"
          class="w-11 h-11 flex items-center justify-center rounded-xl border-2 border-gray-200 text-charcoal hover:border-forest-300 hover:bg-forest-50 transition-all disabled:opacity-40 disabled:cursor-not-allowed"
          aria-label="Kurangi jumlah"
          @click="decCount"
        >
          <Minus :size="16" />
        </button>
        <input
          type="number"
          min="1"
          max="999"
          :value="plantCount"
          class="flex-1 text-center px-4 py-3 text-sm font-semibold border-2 border-gray-200 rounded-xl focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100"
          @input="emit('update:plantCount', Math.max(1, Math.min(999, Number(($event.target as HTMLInputElement).value) || 1)))"
        >
        <button
          type="button"
          class="w-11 h-11 flex items-center justify-center rounded-xl border-2 border-gray-200 text-charcoal hover:border-forest-300 hover:bg-forest-50 transition-all"
          aria-label="Tambah jumlah"
          @click="incCount"
        >
          <Plus :size="16" />
        </button>
      </div>
    </div>

    <!-- Media Tanam (default dari profil kebun, bisa diubah) -->
    <div>
      <label class="mb-2 flex items-center gap-1.5 text-sm font-medium text-charcoal">
        <Leaf :size="15" class="text-forest-600" />
        Media Tanam
        <span class="text-xs text-slate font-normal">— default dari profil kebun Anda, bisa diubah</span>
      </label>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <button
          v-for="opt in mediaOptions"
          :key="opt.value"
          type="button"
          :class="[
            'flex items-center justify-center gap-2 px-4 py-3 rounded-xl border-2 text-sm font-medium transition-all duration-200',
            mediaTanam === opt.value
              ? 'border-forest-500 bg-forest-50 text-forest-600 ring-2 ring-forest-100'
              : 'border-gray-200 hover:border-gray-300 text-charcoal bg-white',
          ]"
          @click="emit('update:mediaTanam', opt.value)"
        >
          <component :is="opt.icon" :size="16" />
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Lokasi Tanaman (default lokasi kebun, bisa diubah) -->
    <div>
      <label class="mb-2 flex items-center gap-1.5 text-sm font-medium text-charcoal">
        <MapPin :size="15" class="text-forest-600" />
        Lokasi Tanaman
        <span class="text-xs text-slate font-normal">— default lokasi kebun Anda, bisa diubah</span>
      </label>

      <div v-if="location" class="p-4 bg-mint border border-forest-200 rounded-xl">
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center shrink-0">
            <MapPin :size="18" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <p class="text-sm font-semibold text-charcoal">{{ location.locationName || 'Lokasi terpilih' }}</p>
            <p class="text-xs text-slate mt-0.5">
              {{ location.latitude.toFixed(4) }}, {{ location.longitude.toFixed(4) }}
            </p>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-3">
        <button
          type="button"
          class="flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-forest-600 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 transition-all duration-200"
          @click="emit('pickOnMap')"
        >
          <MapPinned :size="16" />
          Pilih Lokasi di Peta
        </button>
        <button
          type="button"
          :disabled="locationLoading"
          class="flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-charcoal bg-white border-2 border-gray-200 rounded-xl hover:border-gray-300 hover:bg-gray-50 transition-all duration-200 disabled:opacity-50"
          @click="emit('detectLocation')"
        >
          <Loader2 v-if="locationLoading" :size="16" class="animate-spin" />
          <Navigation v-else :size="16" />
          {{ locationLoading ? 'Mendeteksi...' : 'Deteksi Lokasi Saya' }}
        </button>
      </div>
    </div>

    <!-- Catatan Tanaman (opsional) -->
    <div>
      <label class="mb-2 flex items-center gap-1.5 text-sm font-medium text-charcoal">
        <StickyNote :size="15" class="text-forest-600" />
        Catatan Tanaman <span class="text-xs text-slate font-normal">(opsional)</span>
      </label>
      <textarea
        :value="notes"
        rows="3"
        maxlength="500"
        placeholder="Contoh: bibit dari penggalan, tanam di pot sisi timur, dll."
        class="w-full px-4 py-3 text-sm border-2 border-gray-200 rounded-xl focus:outline-none focus:border-forest-500 focus:ring-2 focus:ring-forest-100 resize-none"
        @input="emit('update:notes', ($event.target as HTMLTextAreaElement).value)"
      />
      <p class="text-xs text-slate mt-1 text-right">{{ notes.length }}/500</p>
    </div>
  </div>
</template>
