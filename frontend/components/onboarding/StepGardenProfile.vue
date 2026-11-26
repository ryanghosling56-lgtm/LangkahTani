<script setup lang="ts">
import { ClipboardList, Leaf, Droplets, Home, MapPin, MapPinned, Navigation, Loader2, AlertTriangle, Sprout, Trophy } from '@lucide/vue'

const props = defineProps<{
  mediaTanam: string
  budget: number
  luasLahan: number
  experienceLevel: string
  location: { latitude: number; longitude: number; locationName: string } | null
  locationLoading: boolean
  locationError: string | null
}>()

const emit = defineEmits<{
  (e: 'update:mediaTanam', value: string): void
  (e: 'update:budget', value: number): void
  (e: 'update:luasLahan', value: number): void
  (e: 'update:experienceLevel', value: string): void
  (e: 'requestLocation'): void
  (e: 'pickOnMap'): void
}>()

const mediaOptions = [
  { value: 'pot_polybag', label: 'Pot / Polybag', description: 'Cocok untuk lahan terbatas', icon: Home },
  { value: 'tanah_direct', label: 'Tanah Langsung', description: 'Menanam langsung di tanah', icon: Leaf },
  { value: 'hidroponik', label: 'Hidroponik', description: 'Tanpa media tanah', icon: Droplets },
]

const budgetOptions = [
  { value: 50, label: 'Di bawah Rp 50.000' },
  { value: 150, label: 'Rp 50.000 - 150.000' },
  { value: 300, label: 'Rp 150.000 - 300.000' },
  { value: 500, label: 'Di atas Rp 300.000' },
]

const luasOptions = [
  { value: 2, label: 'Di bawah 2 m²' },
  { value: 5, label: '2 - 5 m²' },
  { value: 10, label: '5 - 10 m²' },
  { value: 20, label: '10 - 20 m²' },
  { value: 50, label: 'Di atas 20 m²' },
]

const experienceOptions = [
  { value: 'pemula', label: 'Pemula', description: 'Baru mulai bertani', icon: Sprout },
  { value: 'menengah', label: 'Menengah', description: 'Pernah menanam beberapa kali', icon: Leaf },
  { value: 'ahli', label: 'Berpengalaman', description: 'Sudah rutin bertani/berkebun', icon: Trophy },
]

// Lokasi kebun opsional; pengalaman punya default 'pemula'.
const isValid = computed(() => props.mediaTanam && props.budget > 0 && props.luasLahan > 0)
</script>

<template>
  <div class="space-y-6">
    <div class="text-center">
      <div class="w-14 h-14 bg-mint rounded-2xl flex items-center justify-center mx-auto mb-4">
        <ClipboardList :size="28" class="text-forest-600" />
      </div>
      <h2 class="text-xl font-display font-bold text-charcoal mb-2">Ceritakan Kebun Anda</h2>
      <p class="text-sm text-slate max-w-sm mx-auto">
        Beri tahu kami tentang kondisi kebun Anda. Profil ini tersimpan dan otomatis dipakai saat menambah tanaman berikutnya.
      </p>
    </div>

    <!-- Lokasi Kebun (opsional, pilih via Maps) -->
    <div>
      <label class="mb-2 block text-sm font-medium text-charcoal">
        Lokasi Kebun <span class="text-xs text-slate font-normal">(opsional)</span>
      </label>

      <!-- Location found -->
      <div v-if="location" class="p-4 bg-mint border border-forest-200 rounded-xl">
        <div class="flex items-start gap-3">
          <div class="w-10 h-10 bg-forest-100 rounded-xl flex items-center justify-center shrink-0">
            <MapPin :size="18" class="text-forest-600" />
          </div>
          <div class="min-w-0">
            <p class="text-sm font-semibold text-charcoal">{{ location.locationName }}</p>
            <p class="text-xs text-slate mt-0.5">
              {{ location.latitude.toFixed(4) }}, {{ location.longitude.toFixed(4) }}
            </p>
          </div>
        </div>
        <div class="mt-3 pt-3 border-t border-forest-100 flex items-center gap-2">
          <button
            type="button"
            class="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold text-forest-700 bg-white border border-forest-200 rounded-lg hover:bg-forest-50 transition-all duration-200 disabled:opacity-50"
            @click="emit('pickOnMap')"
          >
            <MapPinned :size="13" />
            Pilih di Peta
          </button>
          <button
            type="button"
            :disabled="locationLoading"
            class="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold text-forest-700 bg-white border border-forest-200 rounded-lg hover:bg-forest-50 transition-all duration-200 disabled:opacity-50"
            @click="emit('requestLocation')"
          >
            <Loader2 v-if="locationLoading" :size="13" class="animate-spin" />
            <Navigation v-else :size="13" />
            {{ locationLoading ? 'Memperbarui...' : 'Deteksi Ulang' }}
          </button>
        </div>
      </div>

      <!-- Location error -->
      <div v-else-if="locationError" class="p-3 bg-amber-50 border border-amber-200 rounded-xl mb-3">
        <div class="flex items-start gap-2">
          <AlertTriangle :size="16" class="text-amber-600 mt-0.5 shrink-0" />
          <div>
            <p class="text-xs font-medium text-amber-800">{{ locationError }}</p>
            <p class="text-[11px] text-amber-600 mt-0.5">Anda dapat memilih lokasi lewat peta atau melanjutkan tanpa lokasi.</p>
          </div>
        </div>
      </div>

      <!-- No location yet -->
      <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <button
          type="button"
          :disabled="locationLoading"
          class="flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-white bg-forest-600 rounded-xl hover:bg-forest-500 transition-all duration-200 shadow-sm disabled:opacity-50"
          @click="emit('requestLocation')"
        >
          <Loader2 v-if="locationLoading" :size="16" class="animate-spin" />
          <Navigation v-else :size="16" />
          {{ locationLoading ? 'Mendeteksi...' : 'Deteksi Lokasi Saya' }}
        </button>
        <button
          type="button"
          class="flex items-center justify-center gap-2 px-4 py-3 text-sm font-semibold text-forest-600 bg-white border-2 border-forest-600 rounded-xl hover:bg-forest-50 transition-all duration-200"
          @click="emit('pickOnMap')"
        >
          <MapPinned :size="16" />
          Pilih Daerah di Peta
        </button>
      </div>
    </div>

    <!-- Media Tanam -->
    <div>
      <label class="mb-2 block text-sm font-medium text-charcoal">
        Media Tanam <span class="text-red-500 ml-0.5">*</span>
      </label>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <button
          v-for="opt in mediaOptions"
          :key="opt.value"
          type="button"
          :class="[
            'flex flex-col items-center gap-2 p-4 rounded-xl border-2 transition-all duration-200 text-center',
            mediaTanam === opt.value
              ? 'border-forest-500 bg-forest-50 ring-2 ring-forest-100'
              : 'border-gray-200 hover:border-gray-300 bg-white',
          ]"
          @click="emit('update:mediaTanam', opt.value)"
        >
          <component
            :is="opt.icon"
            :size="24"
            :class="mediaTanam === opt.value ? 'text-forest-600' : 'text-slate'"
          />
          <div>
            <p
              :class="[
                'text-sm font-semibold',
                mediaTanam === opt.value ? 'text-forest-600' : 'text-charcoal',
              ]"
            >
              {{ opt.label }}
            </p>
            <p class="text-xs text-slate mt-0.5">{{ opt.description }}</p>
          </div>
        </button>
      </div>
    </div>

    <!-- Budget -->
    <div>
      <label class="mb-2 block text-sm font-medium text-charcoal">
        Estimasi Budget <span class="text-red-500 ml-0.5">*</span>
      </label>
      <div class="grid grid-cols-2 gap-3">
        <button
          v-for="opt in budgetOptions"
          :key="opt.value"
          type="button"
          :class="[
            'px-4 py-3 rounded-xl border-2 text-sm font-medium transition-all duration-200 text-center',
            budget === opt.value
              ? 'border-forest-500 bg-forest-50 text-forest-600 ring-2 ring-forest-100'
              : 'border-gray-200 hover:border-gray-300 text-charcoal bg-white',
          ]"
          @click="emit('update:budget', opt.value)"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Luas Lahan -->
    <div>
      <label class="mb-2 block text-sm font-medium text-charcoal">
        Luas Lahan <span class="text-red-500 ml-0.5">*</span>
      </label>
      <div class="grid grid-cols-2 sm:grid-cols-3 gap-3">
        <button
          v-for="opt in luasOptions"
          :key="opt.value"
          type="button"
          :class="[
            'px-4 py-3 rounded-xl border-2 text-sm font-medium transition-all duration-200 text-center',
            luasLahan === opt.value
              ? 'border-forest-500 bg-forest-50 text-forest-600 ring-2 ring-forest-100'
              : 'border-gray-200 hover:border-gray-300 text-charcoal bg-white',
          ]"
          @click="emit('update:luasLahan', opt.value)"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Pengalaman Bertani -->
    <div>
      <label class="mb-2 block text-sm font-medium text-charcoal">
        Pengalaman Bertani <span class="text-xs text-slate font-normal">(opsional)</span>
      </label>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <button
          v-for="opt in experienceOptions"
          :key="opt.value"
          type="button"
          :class="[
            'flex items-center gap-3 p-4 rounded-xl border-2 transition-all duration-200 text-left',
            experienceLevel === opt.value
              ? 'border-forest-500 bg-forest-50 ring-2 ring-forest-100'
              : 'border-gray-200 hover:border-gray-300 bg-white',
          ]"
          @click="emit('update:experienceLevel', opt.value)"
        >
          <component
            :is="opt.icon"
            :size="20"
            :class="experienceLevel === opt.value ? 'text-forest-600' : 'text-slate'"
            class="shrink-0"
          />
          <div class="min-w-0">
            <p
              :class="[
                'text-sm font-semibold',
                experienceLevel === opt.value ? 'text-forest-600' : 'text-charcoal',
              ]"
            >
              {{ opt.label }}
            </p>
            <p class="text-xs text-slate mt-0.5">{{ opt.description }}</p>
          </div>
        </button>
      </div>
    </div>

    <!-- Validation hint -->
    <p v-if="!isValid" class="text-xs text-center text-slate">
      Silakan lengkapi pilihan wajib di atas untuk melanjutkan.
    </p>
  </div>
</template>
