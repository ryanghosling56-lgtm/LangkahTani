<script setup lang="ts">
import {
  Check,
  Loader2,
  CloudRain,
  CloudSun,
  Droplets,
  Scissors,
  Bug,
  Leaf,
  Shovel,
  Package,
  Thermometer,
  Sprout,
  Wrench,
  Lightbulb,
  BookOpen,
  Calendar,
  ChevronDown,
  ChevronUp,
} from '@lucide/vue'
import { ref, computed } from 'vue'
import type { DailyTaskWithMeta } from '~/composables/useDashboard'

const props = defineProps<{
  task: DailyTaskWithMeta
  saving: boolean
  stepNumber?: number
}>()

const emit = defineEmits<{
  (e: 'toggle', taskId: string, currentValue: boolean): void
}>()

const isCompleted = computed(() => props.task.is_completed)
const isSkipped = computed(() => props.task.skipped_by_weather)

// Transisi cuaca (badge sementara, di-set oleh recheckWateringSkips):
//   'released' = skip dilepas otomatis (hujan -> cerah)
//   'skipped'  = baru terskip otomatis (cerah -> hujan)
const { weatherTransitions } = useDashboard()
const weatherTransition = computed(() => weatherTransitions.value[props.task.id] || null)
const expanded = ref(false)
const showCelebration = ref(false)

// Watch for completion to trigger celebration
watch(isCompleted, (newVal, oldVal) => {
  if (newVal && !oldVal) {
    showCelebration.value = true
    setTimeout(() => { showCelebration.value = false }, 1200)
  }
})

// Auto-detect task category from text
interface TaskCategory {
  icon: typeof Droplets
  label: string
  color: string
  bgColor: string
}

function detectCategory(taskText: string): TaskCategory {
  const lower = taskText.toLowerCase()

  if (/siram|penyiraman|air|basahi|watering/.test(lower)) {
    return { icon: Droplets, label: 'Penyiraman', color: 'text-blue-500', bgColor: 'bg-blue-50' }
  }
  if (/pupuk|pemupukan|npk|kompos|nutrisi/.test(lower)) {
    return { icon: Sprout, label: 'Pemupukan', color: 'text-emerald-500', bgColor: 'bg-emerald-50' }
  }
  if (/pangkas|gunting|pruning|daun/.test(lower)) {
    return { icon: Scissors, label: 'Pemangkasan', color: 'text-orange-500', bgColor: 'bg-orange-50' }
  }
  if (/hama|penyakit|insektisida|pestisida|kontrol/.test(lower)) {
    return { icon: Bug, label: 'Pengendalian Hama', color: 'text-red-500', bgColor: 'bg-red-50' }
  }
  if (/tanam|bibit|benih|semai/.test(lower)) {
    return { icon: Leaf, label: 'Penanaman', color: 'text-forest-500', bgColor: 'bg-forest-50' }
  }
  if (/siapkan|media|wadah|alat|persiapan/.test(lower)) {
    return { icon: Shovel, label: 'Persiapan', color: 'text-amber-500', bgColor: 'bg-amber-50' }
  }
  if (/panen|kadar|kematang/.test(lower)) {
    return { icon: Package, label: 'Panen', color: 'text-purple-500', bgColor: 'bg-purple-50' }
  }
  if (/suhu|monitor|pantau|periksa/.test(lower)) {
    return { icon: Thermometer, label: 'Monitoring', color: 'text-cyan-500', bgColor: 'bg-cyan-50' }
  }
  if (/gulma|cabut|weeding/.test(lower)) {
    return { icon: Leaf, label: 'Pembersihan', color: 'text-lime-500', bgColor: 'bg-lime-50' }
  }
  if (/ajir|stake|tali|pasang/.test(lower)) {
    return { icon: Wrench, label: 'Pemasangan', color: 'text-indigo-500', bgColor: 'bg-indigo-50' }
  }

  // Default
  return { icon: Leaf, label: 'Perawatan', color: 'text-forest-500', bgColor: 'bg-forest-50' }
}

const category = computed(() => detectCategory(props.task.task_text))

// Rentang hari fase tugas ini dari roadmap tanamannya (mis. Hari 8-21).
// Dicari via phase_number yang tersimpan saat tugas dibuat; fallback:
// fase yang memuat day_number (untuk data lama).
const { roadmaps } = useDashboard()

const phaseDayRange = computed<{ start: number; end: number } | null>(() => {
  const roadmap = roadmaps.value[props.task.crop_id || '']
  if (!roadmap?.phases?.length) return null
  const phase =
    roadmap.phases.find(p => p.phase === props.task.phase_number) ||
    roadmap.phases.find(p => props.task.day_number >= p.start_day && props.task.day_number <= p.end_day)
  if (!phase) return null
  return { start: phase.start_day, end: phase.end_day }
})

// Tugas jenis "pelajari artikel" mengarahkan ke artikel terkait dan
// tidak menampilkan daftar alat (alat tidak relevan untuk belajar).
const isLearnArticle = computed(() => props.task.task_type === 'learn_article')
const articleUrl = computed(() => {
  return props.task.knowledge_id ? `/dashboard/knowledge/${props.task.knowledge_id}` : null
})

// Alat khusus tugas ini (dari data per-tugas, bukan data fase yang dibagikan)
const uniqueTools = computed(() => {
  if (isLearnArticle.value) return []
  return [...new Set(props.task.tools || [])]
})

// Tips khusus tugas ini
const uniqueTips = computed(() => {
  return [...new Set(props.task.tips || [])]
})

const hasExtras = computed(() => {
  return uniqueTools.value.length > 0 || uniqueTips.value.length > 0 || (isLearnArticle.value && !!articleUrl.value)
})
</script>

<template>
  <div
    class="relative rounded-2xl border-2 overflow-visible transition-all duration-300"
    :class="[
      isCompleted
        ? 'bg-gradient-to-br from-forest-50 to-mint border-forest-200 shadow-sm'
        : isSkipped
          ? 'bg-gray-50 border-gray-200 opacity-60'
          : 'bg-white border-gray-100 hover:border-forest-300 hover:shadow-md shadow-sm', 
    ]"
  >
    <!-- Celebration animation -->
    <TaskCelebration :show="showCelebration" />
    <!-- Main Row -->
    <div class="flex items-start gap-3 p-4">
      <!-- Illustration + Checkbox -->
      <div class="flex flex-col items-center gap-1.5 shrink-0">
        <!-- Illustration or Completed -->
        <div v-if="isCompleted" class="w-12 h-12 bg-forest-600 rounded-2xl flex items-center justify-center shadow-sm">
          <Check :size="20" class="text-white" />
        </div>
        <div v-else class="w-12 h-12 rounded-2xl flex items-center justify-center bg-white border-2 shadow-sm transition-all duration-300 hover:scale-105" :class="[category.bgColor, 'border-current', category.color]">
          <TaskIllustration :category="category.label" :size="36" />
        </div>
        <!-- Connector line -->
        <div v-if="!isCompleted" class="w-0.5 h-3 bg-gray-200 rounded-full" /> 
      </div> 

      <!-- Task Content -->
      <div class="flex-1 min-w-0">
        <!-- Category Badge + Task Text -->
        <div class="flex items-start gap-2">
          <span
            class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold shrink-0 mt-0.5"
            :class="[category.bgColor, category.color]"
          >
            <component :is="category.icon" :size="10" />
            {{ category.label }}
          </span>
        </div>

        <p
          class="text-sm font-medium leading-relaxed mt-1.5"
          :class="[
            isCompleted ? 'text-forest-700 line-through decoration-forest-300' : isSkipped ? 'text-gray-400 line-through' : 'text-charcoal',
          ]"
        >
          {{ task.task_text }}
        </p>

        <!-- Crop + Phase info -->
        <div class="flex items-center gap-2 mt-1.5 flex-wrap">
          <span v-if="task.crop_name" class="inline-flex items-center gap-1 text-[11px] text-slate bg-gray-100 px-1.5 py-0.5 rounded-md">
            <Leaf :size="9" />
            {{ task.crop_name }}
          </span>
          <span
            v-if="task.day_number"
            class="inline-flex items-center gap-1 text-[11px] font-medium text-forest-700 bg-forest-50 px-1.5 py-0.5 rounded-md"
            title="Hari ke- ini sesuai posisi di roadmap tanaman"
          >
            <Calendar :size="9" />
            Hari ke-{{ task.day_number }}
          </span>
          <span v-if="task.phase_name" class="text-[11px] text-slate bg-gray-100 px-1.5 py-0.5 rounded-md">
            Fase {{ task.phase_name }}<template v-if="phaseDayRange"> &middot; Hari {{ phaseDayRange.start }}-{{ phaseDayRange.end }}</template>
          </span>
          <!-- Badge transisi cuaca: skip baru dilepas (hujan -> cerah) -->
          <span
            v-if="weatherTransition === 'released'"
            class="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-700 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded-md"
            title="Skip cuaca dilepas otomatis karena prakiraan terbaru cerah"
          >
            <CloudSun :size="9" />
            Cuaca cerah — bisa disiram
          </span>
        </div>

        <!-- Skip Reason -->
        <div v-if="isSkipped" class="flex items-center gap-1.5 mt-2 px-2.5 py-1.5 bg-blue-50 border border-blue-100 rounded-xl">
          <CloudRain :size="14" class="text-blue-500 shrink-0" />
          <p class="text-xs text-blue-600 font-medium">{{ task.skip_reason }}</p>
          <!-- Penanda baru: task baru otomatis terskip oleh recheck cuaca -->
          <span
            v-if="weatherTransition === 'skipped'"
            class="ml-auto inline-flex items-center gap-1 text-[10px] font-semibold text-blue-500"
          >
            <span class="relative flex h-2 w-2">
              <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75" />
              <span class="relative inline-flex rounded-full h-2 w-2 bg-blue-500" />
            </span>
            baru
          </span>
        </div>
      </div>

      <!-- Right side: Expand + Checkbox -->
      <div class="flex flex-col items-center gap-2 shrink-0">
        <!-- Expand Button -->
        <button
          v-if="hasExtras"
          type="button"
          class="w-7 h-7 rounded-lg flex items-center justify-center transition-colors"
          :class="expanded ? 'text-forest-600 bg-mint' : 'text-gray-400 hover:text-forest-600 hover:bg-mint'"
          @click="expanded = !expanded"
        >
          <ChevronDown v-if="!expanded" :size="16" />
          <ChevronUp v-else :size="16" />
        </button>

        <!-- Checkbox -->
        <button
          type="button"
          :disabled="saving || isSkipped"
          class="w-7 h-7 rounded-xl border-2 flex items-center justify-center transition-all duration-200"
          :class="[
            isCompleted
              ? 'bg-forest-600 border-forest-600 text-white shadow-md shadow-forest-200'
              : isSkipped
                ? 'bg-gray-200 border-gray-300 text-gray-400 cursor-not-allowed'
                : 'bg-white border-gray-300 hover:border-forest-500 hover:shadow-md',
          ]"
          @click="emit('toggle', task.id, task.is_completed)"
        >
          <Check v-if="isCompleted && !saving" :size="14" class="text-white" />
          <Loader2 v-if="saving" :size="14" class="animate-spin text-forest-600" />
        </button>
      </div>
    </div>

    <!-- Expanded Section: Illustration + Tools + Tips -->
    <Transition
      enter-active-class="transition-all duration-300 ease-out"
      leave-active-class="transition-all duration-200 ease-in"
      enter-from-class="max-h-0 opacity-0"
      enter-to-class="max-h-96 opacity-100"
      leave-from-class="max-h-96 opacity-100"
      leave-to-class="max-h-0 opacity-0"
    >
      <div v-if="expanded && !isCompleted && !isSkipped" class="border-t border-gray-100 overflow-hidden">
        <div class="p-4">
          <!-- Illustration -->
          <div class="flex justify-center mb-4">
            <TaskIllustration :category="category.label" :size="72" />
          </div>

          <div class="space-y-3">
            <!-- Knowledge Link: langsung ke artikel terkait (jika ada) atau pencarian panduan -->
            <NuxtLink
              v-if="articleUrl"
              :to="articleUrl"
              class="flex items-center gap-2 p-2.5 bg-gradient-to-r from-emerald-50 to-mint border border-emerald-200 rounded-xl hover:border-emerald-300 transition-all group"
            >
              <div class="w-7 h-7 bg-emerald-100 rounded-lg flex items-center justify-center">
                <BookOpen :size="14" class="text-emerald-600" />
              </div>
              <div class="flex-1">
                <p class="text-xs font-semibold text-emerald-700 group-hover:text-emerald-800">Buka artikel panduan</p>
                <p class="text-[10px] text-emerald-500">Panduan khusus untuk tugas ini</p>
              </div>
              <ChevronRight :size="14" class="text-emerald-400 group-hover:text-emerald-600 group-hover:translate-x-0.5 transition-all" />
            </NuxtLink>
            <NuxtLink
              v-else
              :to="`/dashboard/knowledge?search=${encodeURIComponent(task.task_text.split(' ').slice(0, 3).join(' '))}`"
              class="flex items-center gap-2 p-2.5 bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 rounded-xl hover:border-amber-300 transition-all group"
            >
              <div class="w-7 h-7 bg-amber-100 rounded-lg flex items-center justify-center">
                <Lightbulb :size="14" class="text-amber-600" />
              </div>
              <div class="flex-1">
                <p class="text-xs font-semibold text-amber-700 group-hover:text-amber-800">Pelajari cara melakukannya</p>
                <p class="text-[10px] text-amber-500">Tips dan panduan lengkap</p>
              </div>
              <ChevronRight :size="14" class="text-amber-400 group-hover:text-amber-600 group-hover:translate-x-0.5 transition-all" />
            </NuxtLink>

            <!-- Tools -->
            <div v-if="uniqueTools.length > 0">
              <div class="flex items-center gap-1.5 mb-2">
                <Wrench :size="12" class="text-amber-500" />
                <span class="text-[11px] font-semibold text-charcoal uppercase tracking-wide">Alat yang Dibutuhkan</span>
              </div>
              <div class="flex flex-wrap gap-1.5">
                <span
                  v-for="tool in uniqueTools"
                  :key="tool"
                  class="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-amber-50 to-white border border-amber-200 rounded-xl text-xs text-amber-700 font-medium shadow-sm"
                >
                  <component :is="getToolIcon(tool)" :size="11" />
                  {{ tool }}
                </span>
              </div>
            </div>

            <!-- Tips -->
            <div v-if="uniqueTips.length > 0">
              <div class="flex items-center gap-1.5 mb-2">
                <Lightbulb :size="12" class="text-emerald-500" />
                <span class="text-[11px] font-semibold text-charcoal uppercase tracking-wide">Tips</span>
              </div>
              <div class="space-y-1.5">
                <p
                  v-for="(tip, i) in uniqueTips"
                  :key="i"
                  class="text-xs text-slate leading-relaxed pl-3 border-l-2 border-emerald-300 bg-emerald-50/50 py-1 rounded-r-lg"
                >
                  {{ tip }}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script lang="ts">
function getToolIcon(toolName: string): typeof Wrench {
  const lower = toolName.toLowerCase()
  if (/cangkul|sekop|shovel/.test(lower)) return Shovel
  if (/gunting|scissor|pruner/.test(lower)) return Scissors
  if (/sprayer|semprot/.test(lower)) return Droplets
  if (/tali|raffia|stake/.test(lower)) return Wrench
  if (/pot|wadah|polybag/.test(lower)) return Package
  if (/timbangan|scale/.test(lower)) return Thermometer
  return Wrench
}
</script>
