<script setup lang="ts">
import {
  BookOpen,
  Lightbulb,
  ChevronRight,
  Loader2,
  Leaf,
  CloudRain,
  Sun,
  Bug,
  Droplets,
  Sprout,
} from '@lucide/vue'
import type { KnowledgeArticle, RoadmapPhase } from '~/types/database.types'

interface Props {
  knowledge: KnowledgeArticle[]
  loading: boolean
  cropName?: string
  /** Fase aktif saat ini dari roadmap tanaman (sumber insight per tanaman) */
  phase?: RoadmapPhase | null
  /** 'hujan' | 'tidak hujan' | '' (belum ada data cuaca) */
  weatherCondition?: string
}

const props = withDefaults(defineProps<Props>(), {
  phase: null,
  weatherCondition: '',
})

const emit = defineEmits<{
  learnMore: [articleId: string]
}>()

// Get category icon
function getCategoryIcon(category: string): any {
  const icons: Record<string, any> = {
    penanaman: Sprout,
    perawatan: Droplets,
    hama_penyakit: Bug,
    pemupukan: Leaf,
    cuaca: CloudRain,
    panen: Sun,
    tips: Lightbulb,
    dasar: BookOpen,
  }
  return icons[category] || BookOpen
}

// Get category color
function getCategoryColor(category: string): string {
  const colors: Record<string, string> = {
    penanaman: 'bg-emerald-100 text-emerald-700',
    perawatan: 'bg-blue-100 text-blue-700',
    hama_penyakit: 'bg-red-100 text-red-700',
    pemupukan: 'bg-amber-100 text-amber-700',
    cuaca: 'bg-sky-100 text-sky-700',
    panen: 'bg-purple-100 text-purple-700',
    tips: 'bg-teal-100 text-teal-700',
    dasar: 'bg-slate-100 text-slate-700',
  }
  return colors[category] || 'bg-slate-100 text-slate-700'
}

/**
 * Insight per tanaman - dibangun dari data roadmap aktual (bukan hardcoded).
 *
 * Prioritas sumber:
 * 1. tips khusus tugas hari ini (task_tips milik fase, diindeks per tugas)
 * 2. tips fase aktif (phase.tips dari roadmap AI/template admin)
 * 3. tugas pertama fase aktif (dari roadmap per tanaman)
 * 4. catatan cuaca (hanya saat hujan - relevan untuk semua tanaman)
 * 5. fallback generik
 */
const insightMessage = computed<string>(() => {
  const phase = props.phase
  const isRainy = props.weatherCondition === 'hujan'

  // 1. Tips per-tugas dari fase aktif (dihasilkan AI/admin per tanaman)
  const taskTip = phase?.task_tips?.find(tips => tips && tips.length > 0)?.[0]
  if (taskTip) return taskTip

  // 2. Tips umum fase aktif
  const phaseTip = phase?.tips?.find(t => !!t)
  if (phaseTip) return phaseTip

  // 3. Fokus tugas berikutnya dari fase aktif
  const nextTask = phase?.tasks?.find(t => !!t)
  if (nextTask) return `Fokus fase ${phase?.name}: ${nextTask}.`

  // 4. Konteks cuaca (hanya bila hujan)
  if (isRainy) {
    return 'Cuaca hujan hari ini - kurangi penyiraman dan perhatikan tanda serangan jamur pada daun.'
  }

  // 5. Fallback: belum ada data roadmap
  return 'Panduan perawatan akan muncul di sini setelah roadmap tanaman siap.'
})
</script>

<template>
  <div class="bg-gradient-to-br from-amber-50 via-orange-50 to-amber-50 border border-amber-200/60 rounded-2xl overflow-hidden">
    <!-- Header -->
    <div class="px-4 py-3 flex items-center gap-3 border-b border-amber-200/40">
      <div class="w-9 h-9 bg-gradient-to-br from-amber-400 to-orange-400 rounded-xl flex items-center justify-center shadow-sm">
        <Lightbulb :size="18" class="text-white" />
      </div>
      <div class="flex-1">
        <h3 class="text-sm font-bold text-charcoal">Insight Hari Ini</h3>
        <p class="text-xs text-slate">
          <template v-if="cropName">
            Untuk <span class="font-medium text-forest-600">{{ cropName }}</span>
            <template v-if="phase?.name">
              · Fase <span class="font-medium">{{ phase.name }}</span>
            </template>
          </template>
          <template v-else>
            Tips untuk kebun Anda
          </template>
        </p>
      </div>
      <BookOpen :size="16" class="text-amber-500" />
    </div>

    <!-- Insight Content -->
    <div class="px-4 py-3">
        <!-- Main Insight Message (dari roadmap per tanaman) -->
        <p class="text-sm text-charcoal leading-relaxed mb-3">
          {{ insightMessage }}
        </p>

      <!-- Loading State -->
      <div v-if="loading" class="flex items-center gap-2 py-4">
        <Loader2 :size="16" class="text-amber-500 animate-spin" />
        <span class="text-xs text-slate">Memuat insight...</span>
      </div>

      <!-- Knowledge Cards -->
      <div v-else-if="knowledge.length > 0" class="space-y-2">
        <button
          v-for="article in knowledge.slice(0, 2)"
          :key="article.id"
          type="button"
          class="w-full flex items-center gap-3 p-3 bg-white/70 hover:bg-white rounded-xl border border-amber-100 hover:border-amber-200 transition-all duration-200 group text-left"
          @click="emit('learnMore', article.id)"
        >
          <!-- Category Icon -->
          <div
            class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
            :class="getCategoryColor(article.category)"
          >
            <component :is="getCategoryIcon(article.category)" :size="16" />
          </div>

          <!-- Content -->
          <div class="flex-1 min-w-0">
            <!-- line-clamp-2, BUKAN truncate: nowrap membuat min-content judul
                 melebihi viewport mobile (layout 511px -> zoom-out). -->
            <p class="text-sm font-semibold text-charcoal line-clamp-2 group-hover:text-forest-600 transition-colors">
              {{ article.title }}
            </p>
            <p class="text-xs text-slate mt-0.5 line-clamp-1">
              {{ article.summary }}
            </p>
          </div>

          <!-- Arrow -->
          <ChevronRight
            :size="16"
            class="text-amber-400 group-hover:text-forest-500 group-hover:translate-x-0.5 transition-all shrink-0"
          />
        </button>
      </div>

      <!-- Empty State -->
      <div v-else class="text-center py-3">
        <p class="text-xs text-slate">Belum ada insight untuk saat ini.</p>
      </div>

      <!-- View All Link -->
      <NuxtLink
        v-if="knowledge.length > 0"
        to="/dashboard/knowledge"
        class="mt-3 flex items-center justify-center gap-1.5 text-xs font-medium text-amber-600 hover:text-amber-700 transition-colors"
      >
        <BookOpen :size="12" />
        <span>Lihat Semua Pengetahuan</span>
        <ChevronRight :size="12" />
      </NuxtLink>
    </div>
  </div>
</template>
