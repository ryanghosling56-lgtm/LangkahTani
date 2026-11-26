<script setup lang="ts">
/**
 * AppAchievementToast - Toast celebrasi "Achievement Terbuka!" 🎉
 * ============================================================
 * Ditampilkan oleh layout (dashboard + admin + default) — dipicu dari
 * halaman mana pun via useAchievementToast().showAchievementToasts([...]).
 * Ikon mengikuti master achievement (ICON_MAP sama dgn halaman Panen).
 *
 * Confetti: pure CSS (tanpa library baru) — kepingan jatuh + ikon pop.
 * Hormati prefers-reduced-motion (aksesibilitas).
 */
import { PartyPopper, Trophy, Award, Medal, ShoppingBasket, Wheat, BookOpen, Sprout, X } from '@lucide/vue'

const { queue, dismissAchievementToast } = useAchievementToast()

const ICON_MAP: Record<string, any> = {
  Sprout, Trophy, ShoppingBasket, Wheat, BookOpen, Award, Medal,
}
function achievementIcon(icon?: string) {
  return (icon && ICON_MAP[icon]) || Award
}

// ---- Confetti (deterministic per piece — stabil, tanpa hydration mismatch) ----
const CONFETTI_COLORS = ['#16a34a', '#10b981', '#f59e0b', '#fbbf24', '#ef4444', '#0ea5e9']
const CONFETTI_COUNT = 14

interface Piece {
  left: number        // % posisi horizontal
  delay: number       // s sebelum mulai
  duration: number    // s durasi jatuh
  color: string
  rotation: number    // derajat putar awal
  size: number        // px
  round: boolean      // bentuk bulat vs persegi
  drift: number       // px goyang kiri-kanan (CSS var)
}

function confettiPieces(seed: number): Piece[] {
  const pieces: Piece[] = []
  for (let i = 0; i < CONFETTI_COUNT; i++) {
    // pseudo-random deterministik dari seed + index
    const r = (n: number) => ((Math.sin(seed * 12.9898 + i * 78.233 + n * 37.719) * 43758.5453) % 1 + 1) % 1
    pieces.push({
      left: 4 + r(1) * 92,
      delay: r(2) * 0.5,
      duration: 1.6 + r(3) * 1.2,
      color: CONFETTI_COLORS[Math.floor(r(4) * CONFETTI_COLORS.length)],
      rotation: Math.floor(r(5) * 360),
      size: 5 + Math.floor(r(6) * 4),
      round: r(7) > 0.5,
      drift: Math.round((r(8) - 0.5) * 36),
    })
  }
  return pieces
}
</script>

<template>
  <Teleport to="body">
    <div class="fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5 pointer-events-none">
      <TransitionGroup
        enter-active-class="transition duration-300 ease-out"
        enter-from-class="opacity-0 translate-y-3 scale-95"
        enter-to-class="opacity-100 translate-y-0 scale-100"
        leave-active-class="transition duration-200 ease-in"
        leave-from-class="opacity-100 translate-y-0 scale-100"
        leave-to-class="opacity-0 translate-y-2 scale-95"
      >
        <div
          v-for="t in queue"
          :key="t.key"
          class="pointer-events-auto relative overflow-hidden flex items-start gap-3 w-[320px] max-w-[calc(100vw-2.5rem)] rounded-2xl border border-amber-200 bg-gradient-to-br from-amber-50 to-yellow-50 shadow-lg p-4"
          role="status"
        >
          <!-- Confetti jatuh (dekoratif, tidak mengganggu interaksi) -->
          <div class="confetti-layer" aria-hidden="true">
            <span
              v-for="(p, i) in confettiPieces(t.key)"
              :key="i"
              class="confetti-piece"
              :class="{ 'confetti-round': p.round }"
              :style="{
                left: p.left + '%',
                width: p.size + 'px',
                height: (p.round ? p.size : p.size * 1.6) + 'px',
                background: p.color,
                animationDelay: p.delay + 's',
                animationDuration: p.duration + 's',
                '--rot': p.rotation + 'deg',
                '--drift': p.drift + 'px',
              }"
            />
          </div>

          <!-- Ikon achievement (pop + wiggle sekali saat muncul) -->
          <div class="achv-icon w-11 h-11 rounded-xl bg-gradient-to-br from-amber-400 to-yellow-500 shadow-sm flex items-center justify-center shrink-0">
            <component :is="achievementIcon(t.icon)" :size="22" class="text-white" />
          </div>

          <div class="flex-1 min-w-0">
            <p class="text-[11px] font-bold uppercase tracking-wide text-amber-600 flex items-center gap-1">
              <PartyPopper :size="12" />
              Achievement Terbuka!
            </p>
            <p class="text-sm font-bold text-gray-900 mt-0.5 truncate">{{ t.name }}</p>
            <p v-if="t.description" class="text-xs text-gray-600 mt-0.5 line-clamp-2">{{ t.description }}</p>
          </div>

          <button
            type="button"
            class="p-1 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-amber-100 transition-colors shrink-0"
            aria-label="Tutup notifikasi"
            @click="dismissAchievementToast(t.key)"
          >
            <X :size="14" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
/* ---- Layer confetti ---- */
.confetti-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
  border-radius: inherit;
}

.confetti-piece {
  position: absolute;
  top: -10px;
  opacity: 0;
  border-radius: 2px;
  animation-name: confetti-fall;
  animation-timing-function: ease-in;
  animation-iteration-count: infinite;
  will-change: transform, opacity;
}

.confetti-round {
  border-radius: 9999px;
}

@keyframes confetti-fall {
  0% {
    transform: translate(0, 0) rotate(0deg);
    opacity: 0;
  }
  10% {
    opacity: 0.9;
  }
  60% {
    opacity: 0.9;
  }
  100% {
    transform: translate(var(--drift, 0px), 150px) rotate(var(--rot, 180deg));
    opacity: 0;
  }
}

/* ---- Ikon pop saat toast muncul ---- */
.achv-icon {
  animation: icon-pop 0.7s cubic-bezier(0.34, 1.56, 0.64, 1) 1;
}

@keyframes icon-pop {
  0% {
    transform: scale(0.4) rotate(-14deg);
  }
  55% {
    transform: scale(1.18) rotate(6deg);
  }
  80% {
    transform: scale(0.96) rotate(-2deg);
  }
  100% {
    transform: scale(1) rotate(0deg);
  }
}

/* ---- Aksesibilitas: hormati preferensi reduced motion ---- */
@media (prefers-reduced-motion: reduce) {
  .confetti-piece {
    animation: none;
    opacity: 0;
  }
  .achv-icon {
    animation: none;
  }
}
</style>
