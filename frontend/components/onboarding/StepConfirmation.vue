<script setup lang="ts">
import { CheckCircle, MapPin, Leaf, Wallet, Ruler, Loader2, Sprout } from '@lucide/vue'
import type { MasterPlant } from '~/types/database.types'

defineProps<{
  plant: MasterPlant
  location: { latitude: number; longitude: number; locationName: string } | null
  mediaTanam: string
  budget: number
  luasLahan: number
  saving: boolean
}>()

const emit = defineEmits<{
  (e: 'save'): void
}>()

function formatBudget(val: number): string {
  // Budget is stored in RIBU (thousands), multiply by 1000 for display
  return new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(val * 1000)
}
</script>

<template>
  <div class="space-y-6">
    <div class="text-center">
      <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
        <CheckCircle :size="28" class="text-forest-600" />
      </div>
      <h2 class="text-xl font-display font-bold text-charcoal mb-2">Konfirmasi Rencana</h2>
      <p class="text-sm text-slate max-w-sm mx-auto">
        Pastikan semua data sudah benar sebelum memulai.
      </p>
    </div>

    <!-- Summary Card -->
    <div class="bg-white rounded-2xl border border-gray-200 overflow-hidden">
      <!-- Plant Header -->
      <div class="p-4 bg-mint border-b border-forest-100">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center">
            <Leaf :size="20" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <h3 class="text-sm font-bold text-charcoal">{{ plant.name }}</h3>
            <p v-if="plant.scientific_name" class="text-xs text-slate italic">
              {{ plant.scientific_name }}
            </p>
          </div>
        </div>
      </div>

      <!-- Details -->
      <div class="p-4 space-y-3">
        <!-- Location -->
        <div class="flex items-start gap-3">
          <MapPin :size="16" class="text-slate mt-0.5 shrink-0" />
          <div>
            <p class="text-xs font-medium text-slate uppercase tracking-wide">Lokasi</p>
            <p class="text-sm text-charcoal">
              {{ location ? location.locationName : 'Tidak ada lokasi' }}
            </p>
          </div>
        </div>

        <!-- Media Tanam -->
        <div class="flex items-start gap-3">
          <Leaf :size="16" class="text-slate mt-0.5 shrink-0" />
          <div>
            <p class="text-xs font-medium text-slate uppercase tracking-wide">Media Tanam</p>
            <p class="text-sm text-charcoal">
              {{ mediaTanam === 'pot_polybag' ? 'Pot / Polybag' : mediaTanam === 'tanah_direct' ? 'Tanah Langsung' : 'Hidroponik' }}
            </p>
          </div>
        </div>

        <!-- Budget -->
        <div class="flex items-start gap-3">
          <Wallet :size="16" class="text-slate mt-0.5 shrink-0" />
          <div>
            <p class="text-xs font-medium text-slate uppercase tracking-wide">Budget</p>
            <p class="text-sm text-charcoal">{{ formatBudget(budget) }}</p>
          </div>
        </div>

        <!-- Luas Lahan -->
        <div class="flex items-start gap-3">
          <Ruler :size="16" class="text-slate mt-0.5 shrink-0" />
          <div>
            <p class="text-xs font-medium text-slate uppercase tracking-wide">Luas Lahan</p>
            <p class="text-sm text-charcoal">{{ luasLahan }} m2</p>
          </div>
        </div>
      </div>
    </div>

    <!-- CTA -->
    <button
      type="button"
      :disabled="saving"
      class="w-full flex items-center justify-center gap-2 px-5 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 active:bg-forest-700 transition-all duration-200 shadow-eco hover:shadow-eco-md disabled:opacity-50 disabled:cursor-not-allowed"
      @click="emit('save')"
    >
      <Loader2 v-if="saving" :size="16" class="animate-spin" />
      <Sprout v-else :size="16" />
      <span v-if="saving">Menyimpan...</span>
      <span v-else>Mulai Tanam</span>
    </button>
  </div>
</template>
