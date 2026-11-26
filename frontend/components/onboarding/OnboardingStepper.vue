<script setup lang="ts">
import { computed } from 'vue'
import { ClipboardList, Sprout, CheckCircle } from '@lucide/vue'

const props = defineProps<{
  currentStep: number
}>()

// 3 langkah: profil kebun -> pilih tanaman -> selesai
// (lokasi kebun kini bagian dari profil kebun di langkah 1)
const steps = [
  { num: 1, label: 'Profil Kebun', icon: ClipboardList },
  { num: 2, label: 'Tanaman', icon: Sprout },
  { num: 3, label: 'Selesai', icon: CheckCircle },
]

const progressPercent = computed(() => ((props.currentStep - 1) / (steps.length - 1)) * 100)
</script>

<template>
  <div class="w-full mb-8">
    <!-- Progress Bar -->
    <div class="relative h-1.5 bg-gray-200 rounded-full mb-4">
      <div
        class="absolute inset-y-0 left-0 bg-forest-500 rounded-full transition-all duration-500 ease-out"
        :style="{ width: `${progressPercent}%` }"
      />
    </div>

    <!-- Step Indicators -->
    <div class="flex items-center justify-between">
      <div
        v-for="s in steps"
        :key="s.num"
        class="flex flex-col items-center gap-1.5"
      >
        <div
          :class="[
            'w-9 h-9 rounded-full flex items-center justify-center text-sm font-semibold transition-all duration-300',
            currentStep === s.num
              ? 'bg-forest-600 text-white shadow-eco-md ring-4 ring-forest-100'
              : currentStep > s.num
                ? 'bg-forest-500 text-white'
                : 'bg-gray-200 text-slate',
          ]"
        >
          <component :is="s.icon" v-if="currentStep > s.num" :size="16" />
          <span v-else>{{ s.num }}</span>
        </div>
        <span
          :class="[
            'text-xs font-medium transition-colors duration-200 hidden sm:block',
            currentStep >= s.num ? 'text-forest-600' : 'text-slate',
          ]"
        >
          {{ s.label }}
        </span>
      </div>
    </div>
  </div>
</template>
