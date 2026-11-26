<script setup lang="ts">
/**
 * TaskCelebration - Lightweight confetti burst animation
 * Triggered when a task is completed. Pure CSS animations, no dependencies.
 */

const props = defineProps<{
  show: boolean
}>()

// Generate confetti particles
interface Particle {
  id: number
  color: string
  x: number
  y: number
  rotation: number
  scale: number
  delay: number
  duration: number
  shape: 'circle' | 'square' | 'star'
}

const CONFETTI_COLORS = [
  '#22C55E', // green
  '#3B82F6', // blue
  '#F59E0B', // amber
  '#EC4899', // pink
  '#8B5CF6', // purple
  '#06B6D4', // cyan
  '#EF4444', // red
  '#10B981', // emerald
]

const shapes: Particle['shape'][] = ['circle', 'square', 'star']

function generateParticles(count: number): Particle[] {
  return Array.from({ length: count }, (_, i) => ({
    id: i,
    color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
    x: (Math.random() - 0.5) * 160, // -80 to 80
    y: -(Math.random() * 100 + 40), // -40 to -140 (upward)
    rotation: Math.random() * 720 - 360, // -360 to 360
    scale: Math.random() * 0.5 + 0.5, // 0.5 to 1
    delay: Math.random() * 200, // 0 to 200ms
    duration: Math.random() * 400 + 600, // 600 to 1000ms
    shape: shapes[Math.floor(Math.random() * shapes.length)],
  }))
}

const particles = ref<Particle[]>([])

watch(() => props.show, (val) => {
  if (val) {
    particles.value = generateParticles(18)
  }
}, { immediate: true })
</script>

<template>
  <div
    v-if="show"
    class="absolute inset-0 pointer-events-none overflow-visible z-20"
  >
    <!-- Confetti particles -->
    <div
      v-for="p in particles"
      :key="p.id"
      class="absolute top-1/2 left-1/2"
      :style="{
        '--x': `${p.x}px`,
        '--y': `${p.y}px`,
        '--rotation': `${p.rotation}deg`,
        '--scale': p.scale,
        '--delay': `${p.delay}ms`,
        '--duration': `${p.duration}ms`,
        '--color': p.color,
      }"
    >
      <!-- Circle -->
      <div
        v-if="p.shape === 'circle'"
        class="w-2 h-2 rounded-full celebration-particle"
      />
      <!-- Square -->
      <div
        v-else-if="p.shape === 'square'"
        class="w-2 h-2 rounded-sm celebration-particle"
      />
      <!-- Star -->
      <svg
        v-else
        class="w-3 h-3 celebration-particle"
        viewBox="0 0 16 16"
        fill="currentColor"
      >
        <path d="M8 0l2 6h6l-5 4 2 6-5-4-5 4 2-6-5-4h6z" />
      </svg>
    </div>

    <!-- Ring burst -->
    <div class="absolute inset-0 flex items-center justify-center">
      <div class="celebration-ring" />
    </div>

    <!-- Checkmark pulse -->
    <div class="absolute inset-0 flex items-center justify-center">
      <div class="celebration-check">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="20 6 9 17 4 12" />
        </svg>
      </div>
    </div>
  </div>
</template>

<style scoped>
.celebration-particle {
  background-color: var(--color);
  animation: confetti-burst var(--duration) ease-out var(--delay) forwards;
  opacity: 0;
  transform: translate(-50%, -50%) scale(0);
}

.celebration-ring {
  width: 48px;
  height: 48px;
  border: 3px solid #22C55E;
  border-radius: 50%;
  animation: ring-expand 600ms ease-out forwards;
  opacity: 0;
}

.celebration-check {
  width: 36px;
  height: 36px;
  background: #22C55E;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: check-pop 500ms cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards;
  transform: scale(0);
  box-shadow: 0 4px 12px rgba(34, 197, 94, 0.4);
}

@keyframes confetti-burst {
  0% {
    opacity: 1;
    transform: translate(-50%, -50%) translate(0, 0) rotate(0deg) scale(var(--scale));
  }
  100% {
    opacity: 0;
    transform: translate(-50%, -50%) translate(var(--x), var(--y)) rotate(var(--rotation)) scale(0);
  }
}

@keyframes ring-expand {
  0% {
    opacity: 0.8;
    transform: scale(0.5);
  }
  100% {
    opacity: 0;
    transform: scale(2.5);
  }
}

@keyframes check-pop {
  0% {
    transform: scale(0) rotate(-45deg);
    opacity: 0;
  }
  50% {
    transform: scale(1.2) rotate(0deg);
    opacity: 1;
  }
  100% {
    transform: scale(1) rotate(0deg);
    opacity: 1;
  }
}
</style>
