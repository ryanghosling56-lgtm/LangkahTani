<script setup lang="ts">
/**
 * PlantGrowthVisual - SVG illustration that grows based on progress.
 * 5 stages: seed, sprout, young plant, mature plant, fruiting.
 */
import { computed } from 'vue'

interface Props {
  progress: number // 0-100
  size?: number
}

const props = withDefaults(defineProps<Props>(), {
  size: 120,
})

// Growth stage based on progress
const stage = computed(() => {
  const p = props.progress
  if (p < 20) return 'seed'
  if (p < 40) return 'sprout'
  if (p < 60) return 'young'
  if (p < 85) return 'mature'
  return 'fruiting'
})

// Colors for each stage
const stageColors = computed(() => {
  const map: Record<string, { stem: string; leaf: string; pot: string; accent: string }> = {
    seed: { stem: '#8B6F47', leaf: '#A3BE8C', pot: '#8B6F47', accent: '#D08770' },
    sprout: { stem: '#5E8B5D', leaf: '#A3BE8C', pot: '#8B6F47', accent: '#EBCB8B' },
    young: { stem: '#3B7A3A', leaf: '#66BF6A', pot: '#8B6F47', accent: '#EBCB8B' },
    mature: { stem: '#2D6A2D', leaf: '#4CAF50', pot: '#8B6F47', accent: '#A3BE8C' },
    fruiting: { stem: '#2D6A2D', leaf: '#4CAF50', pot: '#8B6F47', accent: '#E05D44' },
  }
  return map[stage.value]
})
</script>

<template>
  <div
    class="plant-growth-visual flex items-center justify-center"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <svg
      :width="size"
      :height="size"
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <!-- Pot -->
      <path
        d="M35 95 L40 110 L80 110 L85 95 Z"
        :fill="stageColors.pot"
        rx="3"
      />
      <rect x="32" y="90" width="56" height="8" rx="4" :fill="stageColors.pot" />

      <!-- Soil -->
      <ellipse cx="60" cy="93" rx="24" ry="4" fill="#5C4A3A" />

      <!-- Seed stage -->
      <template v-if="stage === 'seed'">
        <ellipse cx="60" cy="88" rx="5" ry="4" fill="#8B6F47" stroke="#6B5A3E" stroke-width="0.5" />
        <path d="M58 86 Q60 82 62 86" fill="none" stroke="#A3BE8C" stroke-width="1" stroke-dasharray="2 2" opacity="0.5" />
      </template>

      <!-- Sprout stage -->
      <template v-if="stage === 'sprout'">
        <line x1="60" y1="90" x2="60" y2="72" :stroke="stageColors.stem" stroke-width="2.5" stroke-linecap="round" />
        <ellipse cx="54" cy="70" rx="6" ry="4" :fill="stageColors.leaf" transform="rotate(-30 54 70)" />
        <ellipse cx="66" cy="72" rx="5" ry="3.5" :fill="stageColors.leaf" transform="rotate(25 66 72)" opacity="0.8" />
      </template>

      <!-- Young plant -->
      <template v-if="stage === 'young'">
        <line x1="60" y1="90" x2="60" y2="50" :stroke="stageColors.stem" stroke-width="3" stroke-linecap="round" />
        <ellipse cx="48" cy="58" rx="9" ry="5" :fill="stageColors.leaf" transform="rotate(-35 48 58)" />
        <ellipse cx="72" cy="55" rx="8" ry="5" :fill="stageColors.leaf" transform="rotate(30 72 55)" />
        <ellipse cx="52" cy="48" rx="7" ry="4" :fill="stageColors.leaf" transform="rotate(-20 52 48)" opacity="0.9" />
      </template>

      <!-- Mature plant -->
      <template v-if="stage === 'mature'">
        <line x1="60" y1="90" x2="60" y2="35" :stroke="stageColors.stem" stroke-width="3.5" stroke-linecap="round" />
        <!-- Branches -->
        <line x1="60" y1="65" x2="45" y2="55" :stroke="stageColors.stem" stroke-width="2" stroke-linecap="round" />
        <line x1="60" y1="55" x2="75" y2="45" :stroke="stageColors.stem" stroke-width="2" stroke-linecap="round" />
        <!-- Leaves -->
        <ellipse cx="42" cy="52" rx="10" ry="5" :fill="stageColors.leaf" transform="rotate(-35 42 52)" />
        <ellipse cx="78" cy="42" rx="9" ry="5" :fill="stageColors.leaf" transform="rotate(30 78 42)" />
        <ellipse cx="50" cy="40" rx="8" ry="4.5" :fill="stageColors.leaf" transform="rotate(-25 50 40)" />
        <ellipse cx="68" cy="33" rx="7" ry="4" :fill="stageColors.leaf" transform="rotate(15 68 33)" />
      </template>

      <!-- Fruiting plant -->
      <template v-if="stage === 'fruiting'">
        <line x1="60" y1="90" x2="60" y2="30" :stroke="stageColors.stem" stroke-width="4" stroke-linecap="round" />
        <!-- Branches -->
        <line x1="60" y1="60" x2="40" y2="48" :stroke="stageColors.stem" stroke-width="2.5" stroke-linecap="round" />
        <line x1="60" y1="50" x2="80" y2="38" :stroke="stageColors.stem" stroke-width="2.5" stroke-linecap="round" />
        <line x1="60" y1="42" x2="48" y2="32" :stroke="stageColors.stem" stroke-width="2" stroke-linecap="round" />
        <!-- Leaves -->
        <ellipse cx="36" cy="44" rx="10" ry="5" :fill="stageColors.leaf" transform="rotate(-35 36 44)" />
        <ellipse cx="84" cy="35" rx="9" ry="5" :fill="stageColors.leaf" transform="rotate(30 84 35)" />
        <ellipse cx="44" cy="30" rx="8" ry="4" :fill="stageColors.leaf" transform="rotate(-20 44 30)" />
        <!-- Fruits -->
        <circle cx="38" cy="50" r="5" :fill="stageColors.accent" />
        <circle cx="82" cy="40" r="4.5" :fill="stageColors.accent" />
        <circle cx="46" cy="35" r="4" :fill="stageColors.accent" opacity="0.9" />
        <circle cx="72" cy="28" r="3.5" :fill="stageColors.accent" opacity="0.85" />
      </template>
    </svg>
  </div>
</template>

<style scoped>
.plant-growth-visual {
  transition: all 0.3s ease;
}
.plant-growth-visual svg {
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.08));
}
</style>
