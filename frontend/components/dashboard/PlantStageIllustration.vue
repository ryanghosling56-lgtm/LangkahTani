<script setup lang="ts">
/**
 * PlantStageIllustration - Ilustrasi tanaman satu tahap (reusable).
 * ================================================================
 * Dipakai oleh:
 *   - KARTU tanaman di Kebun Saya   (size kecil, animasi nonaktif)
 *   - MODAL Detail Progress Tanaman (size besar, animasi transisi antar fase)
 *
 * Sumber ilustrasi (urut prioritas):
 *   1. Aset fase khusus tanaman (path dari DB `master_plants.phase_images`
 *      atau manifest aset statis) - dirender lewat <NuxtImg> supaya bisa
 *      dikonversi WebP/AVIF + lazy loading + dimensi eksplisit.
 *   2. Ilustrasi parametrik bawaan (SVG, growth form x tahap) - selalu ada,
 *      jadi tidak pernah menampilkan gambar rusak/404.
 *
 * Container selalu menahan aspect ratio & ukuran yang sama antar tahap
 * supaya pergantian ilustrasi tidak menggeser layout (no layout shift).
 */
import { computed } from 'vue'
import { buildPlantScene } from '~/utils/plantIllustration'
import { resolveGrowthForm, resolvePlantDetail, STAGE_LABEL } from '~/utils/plantPhases'
import type { GrowthStage } from '~/utils/plantPhases'
import type { Part } from '~/utils/plantIllustration'

const props = withDefaults(defineProps<{
  stage: GrowthStage
  plantName?: string | null
  /** Kategori tanaman (fallback growth form kalau nama tidak dikenali). */
  category?: string | null
  /** Path aset fase dari DB/backend. Kalau kosong -> ilustrasi parametrik. */
  imagePath?: string | null
  size?: number
  /** Nonaktifkan animasi (kartu kecil / prefers-reduced-motion). */
  animated?: boolean
  /** Alt text deskriptif untuk aksesibilitas. */
  title?: string | null
}>(), {
  size: 200,
  animated: true,
  imagePath: null,
})

const form = computed(() => resolveGrowthForm({ name: props.plantName, category: props.category }))
/** Karakteristik visual per tanaman (bentuk daun/buah/motif/bunga). */
const detail = computed(() => resolvePlantDetail({ name: props.plantName, category: props.category }))

const scene = computed(() => buildPlantScene({
  form: form.value.form,
  stage: props.stage,
  accent: form.value.accent,
  plantName: props.plantName,
  detail: detail.value,
}))

/** Part SVG -> elemen <path>/<ellipse>/... (template berisi v-for atas ini). */
function partKey(part: Part, i: number): string {
  return `${part.kind}-${i}`
}

const altText = computed(() =>
  props.title || `Ilustrasi tanaman fase ${STAGE_LABEL[props.stage] || props.stage}`,
)

/** Ilustrasi utama di atas lipatan: tidak lazy; sisanya lazy. */
const isPriority = computed(() => props.size >= 160)
</script>

<template>
  <div
    class="relative inline-flex items-center justify-center shrink-0"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <!-- Aset fase khusus tanaman (jika tersedia) -->
    <NuxtImg
      v-if="imagePath"
      :src="imagePath"
      :alt="altText"
      :width="size"
      :height="size"
      format="webp"
      :quality="80"
      :loading="isPriority ? 'eager' : 'lazy'"
      :preload="isPriority"
      class="w-full h-full object-contain select-none"
      draggable="false"
    />

    <!-- Fallback parametrik: selalu tersedia, konsisten pot/kamera/skala -->
    <svg
      v-else
      :width="size"
      :height="size"
      :viewBox="scene.viewBox"
      role="img"
      :aria-label="altText"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      class="w-full h-full select-none"
    >
      <template v-for="(part, i) in scene.parts" :key="partKey(part, i)">
        <path
          v-if="part.kind === 'path'"
          :d="part.d"
          :fill="part.fill || 'none'"
          :stroke="part.stroke || 'none'"
          :stroke-width="part.sw || 0"
          :opacity="part.opacity ?? 1"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <ellipse
          v-else-if="part.kind === 'ellipse'"
          :cx="part.cx"
          :cy="part.cy"
          :rx="part.rx"
          :ry="part.ry"
          :fill="part.fill || 'none'"
          :stroke="part.stroke || 'none'"
          :stroke-width="part.sw || 0"
          :opacity="part.opacity ?? 1"
          :transform="part.rotate ? `rotate(${part.rotate} ${part.cx} ${part.cy})` : undefined"
        />
        <circle
          v-else-if="part.kind === 'circle'"
          :cx="part.cx"
          :cy="part.cy"
          :r="part.r"
          :fill="part.fill || 'none'"
          :stroke="part.stroke || 'none'"
          :stroke-width="part.sw || 0"
          :opacity="part.opacity ?? 1"
        />
        <line
          v-else
          :x1="part.x1"
          :y1="part.y1"
          :x2="part.x2"
          :y2="part.y2"
          :stroke="part.stroke"
          :stroke-width="part.sw || 2"
          :opacity="part.opacity ?? 1"
          stroke-linecap="round"
        />
      </template>
    </svg>
  </div>
</template>
