<script setup lang="ts">
/**
 * TaskIllustration - Custom SVG illustrations for each task category.
 * Provides visually rich, hand-crafted SVGs instead of generic icons.
 */

const props = defineProps<{
  category: string
  size?: number
}>()

const size = computed(() => props.size || 48)
</script>

<template>
  <!-- ==================== -->
  <!-- PENYIRAMAN (Watering) -->
  <!-- ==================== -->
  <svg v-if="category === 'Penyiraman'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <!-- Background circle -->
    <circle cx="32" cy="32" r="30" fill="#EFF6FF" />
    <circle cx="32" cy="32" r="30" stroke="#BFDBFE" stroke-width="1.5" />

    <!-- Watering can -->
    <path d="M18 28h20v14a4 4 0 0 1-4 4H22a4 4 0 0 1-4-4V28z" fill="#60A5FA" />
    <path d="M18 28h20" stroke="#3B82F6" stroke-width="2" stroke-linecap="round" />
    <rect x="22" y="22" width="4" height="6" rx="2" fill="#3B82F6" />

    <!-- Spout -->
    <path d="M38 30l6-6 2 2-6 6" stroke="#3B82F6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
    <path d="M44 24l3-4" stroke="#3B82F6" stroke-width="2" stroke-linecap="round" />

    <!-- Water drops -->
    <path d="M44 28c0 0 2 3 2 4.5a2 2 0 1 1-4 0c0-1.5 2-4.5 2-4.5z" fill="#93C5FD" opacity="0.8">
      <animate attributeName="opacity" values="0.8;0.3;0.8" dur="1.5s" repeatCount="indefinite" />
    </path>
    <path d="M40 32c0 0 1.5 2.5 1.5 3.5a1.5 1.5 0 1 1-3 0c0-1 1.5-3.5 1.5-3.5z" fill="#93C5FD" opacity="0.6">
      <animate attributeName="opacity" values="0.6;0.2;0.6" dur="2s" repeatCount="indefinite" />
    </path>
    <path d="M48 30c0 0 1.5 2.5 1.5 3.5a1.5 1.5 0 1 1-3 0c0-1 1.5-3.5 1.5-3.5z" fill="#93C5FD" opacity="0.7">
      <animate attributeName="opacity" values="0.7;0.25;0.7" dur="1.8s" repeatCount="indefinite" />
    </path>

    <!-- Small plant being watered -->
    <path d="M28 46v4" stroke="#22C55E" stroke-width="2" stroke-linecap="round" />
    <path d="M28 46c-2-2-5-2-5 0s3 3 5 0z" fill="#4ADE80" />
    <path d="M28 46c2-2 5-2 5 0s-3 3-5 0z" fill="#22C55E" />
  </svg>

  <!-- ==================== -->
  <!-- PEMUPUKAN (Fertilizing) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Pemupukan'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#ECFDF5" />
    <circle cx="32" cy="32" r="30" stroke="#A7F3D0" stroke-width="1.5" />

    <!-- Soil mound -->
    <ellipse cx="32" cy="48" rx="16" ry="4" fill="#92400E" />
    <ellipse cx="32" cy="47" rx="14" ry="3" fill="#A16207" />

    <!-- Growing plant -->
    <path d="M32 47V32" stroke="#16A34A" stroke-width="2.5" stroke-linecap="round" />
    <path d="M32 38c-3-3-8-2-7 1s5 4 7 1z" fill="#22C55E" />
    <path d="M32 38c3-3 8-2 7 1s-5 4-7 1z" fill="#4ADE80" />
    <path d="M32 32c-2-2-5-1-4 1s3 3 4 1z" fill="#22C55E" />
    <path d="M32 32c2-2 5-1 4 1s-3 3-4 1z" fill="#4ADE80" />

    <!-- Fertilizer granules -->
    <circle cx="24" cy="45" r="1.5" fill="#EAB308" opacity="0.9">
      <animate attributeName="cy" values="45;43;45" dur="2s" repeatCount="indefinite" />
    </circle>
    <circle cx="30" cy="43" r="1" fill="#F59E0B" opacity="0.8">
      <animate attributeName="cy" values="43;41;43" dur="2.5s" repeatCount="indefinite" />
    </circle>
    <circle cx="36" cy="44" r="1.5" fill="#EAB308" opacity="0.9">
      <animate attributeName="cy" values="44;42;44" dur="1.8s" repeatCount="indefinite" />
    </circle>
    <circle cx="40" cy="45" r="1" fill="#F59E0B" opacity="0.7">
      <animate attributeName="cy" values="45;43;45" dur="2.2s" repeatCount="indefinite" />
    </circle>

    <!-- NPK sparkle -->
    <text x="18" y="28" font-size="8" font-weight="bold" fill="#16A34A" opacity="0.7">NPK</text>

    <!-- Sparkles -->
    <circle cx="42" cy="28" r="1" fill="#FBBF24">
      <animate attributeName="opacity" values="0;1;0" dur="1.5s" repeatCount="indefinite" />
    </circle>
    <circle cx="20" cy="34" r="0.8" fill="#FBBF24">
      <animate attributeName="opacity" values="0;1;0" dur="2s" repeatCount="indefinite" />
    </circle>
  </svg>

  <!-- ==================== -->
  <!-- PEMANGKASAN (Pruning) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Pemangkasan'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#FFF7ED" />
    <circle cx="32" cy="32" r="30" stroke="#FED7AA" stroke-width="1.5" />

    <!-- Branch -->
    <path d="M12 44c8-4 14-10 20-18" stroke="#92400E" stroke-width="3" stroke-linecap="round" />
    <path d="M32 26c2-4 4-8 6-10" stroke="#16A34A" stroke-width="2" stroke-linecap="round" />
    <path d="M32 26c-2-4-4-8-6-10" stroke="#16A34A" stroke-width="2" stroke-linecap="round" />

    <!-- Leaves on branch -->
    <ellipse cx="28" cy="32" rx="4" ry="2.5" transform="rotate(-30 28 32)" fill="#4ADE80" />
    <ellipse cx="36" cy="22" rx="3" ry="2" transform="rotate(20 36 22)" fill="#22C55E" />

    <!-- Scissors -->
    <g transform="translate(34, 30) rotate(45)">
      <!-- Handle 1 -->
      <ellipse cx="0" cy="10" rx="4" ry="3" fill="none" stroke="#6B7280" stroke-width="1.5" />
      <!-- Handle 2 -->
      <ellipse cx="10" cy="0" rx="3" ry="4" fill="none" stroke="#6B7280" stroke-width="1.5" />
      <!-- Blades -->
      <path d="M2 8l6-6" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" />
      <path d="M8 2l-6 6" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" />
      <!-- Pivot -->
      <circle cx="5" cy="5" r="1" fill="#6B7280" />
    </g>

    <!-- Cut leaf falling -->
    <ellipse cx="44" cy="38" rx="3" ry="2" transform="rotate(60 44 38)" fill="#86EFAC" opacity="0.6">
      <animate attributeName="cy" values="38;44;38" dur="3s" repeatCount="indefinite" />
      <animate attributeName="opacity" values="0.6;0.2;0.6" dur="3s" repeatCount="indefinite" />
    </ellipse>
  </svg>

  <!-- ==================== -->
  <!-- PENGENDALIAN HAMA (Pest Control) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Pengendalian Hama'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#FEF2F2" />
    <circle cx="32" cy="32" r="30" stroke="#FECACA" stroke-width="1.5" />

    <!-- Shield -->
    <path d="M32 12L16 20v12c0 10 7 18 16 22 9-4 16-12 16-22V20L32 12z" fill="#EF4444" opacity="0.15" />
    <path d="M32 14L18 21v11c0 9 6 16 14 20 8-4 14-11 14-20V21L32 14z" stroke="#EF4444" stroke-width="2" fill="none" />

    <!-- Bug -->
    <ellipse cx="32" cy="30" rx="5" ry="6" fill="#DC2626" />
    <circle cx="32" cy="24" r="3" fill="#DC2626" />
    <!-- Eyes -->
    <circle cx="31" cy="23" r="1" fill="white" />
    <circle cx="33" cy="23" r="1" fill="white" />
    <!-- Antennae -->
    <path d="M30 21l-2-3" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M34 21l2-3" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <!-- Legs -->
    <path d="M27 28l-3-1" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M27 31l-3 0" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M27 34l-3 1" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M37 28l3-1" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M37 31l3 0" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />
    <path d="M37 34l3 1" stroke="#991B1B" stroke-width="1" stroke-linecap="round" />

    <!-- X mark -->
    <path d="M26 38l12 8M38 38l-12 8" stroke="#EF4444" stroke-width="2.5" stroke-linecap="round" opacity="0.8" />
  </svg>

  <!-- ==================== -->
  <!-- PENANAMAN (Planting) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Penanaman'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#F0FDF4" />
    <circle cx="32" cy="32" r="30" stroke="#BBF7D0" stroke-width="1.5" />

    <!-- Soil -->
    <ellipse cx="32" cy="48" rx="18" ry="5" fill="#92400E" />
    <ellipse cx="32" cy="47" rx="16" ry="4" fill="#A16207" />
    <path d="M16 46c4-2 8 0 16-1s12 2 16 0" stroke="#854D0E" stroke-width="1" fill="none" />

    <!-- Hole in soil -->
    <ellipse cx="32" cy="46" rx="5" ry="2" fill="#78350F" />

    <!-- Seedling being planted by hand -->
    <path d="M32 46V30" stroke="#16A34A" stroke-width="2.5" stroke-linecap="round" />
    <path d="M32 34c-3-3-7-2-6 1s4 3 6 1z" fill="#22C55E" />
    <path d="M32 34c3-3 7-2 6 1s-4 3-6 1z" fill="#4ADE80" />
    <path d="M32 30c-2-2-4-1-3 1s2 2 3 1z" fill="#22C55E" />
    <path d="M32 30c2-2 4-1 3 1s-2 2-3 1z" fill="#4ADE80" />

    <!-- Hand -->
    <path d="M22 42c0-2 2-4 4-4s3 1 3 3" stroke="#FBBF24" stroke-width="2.5" stroke-linecap="round" fill="none" />

    <!-- Sparkles of life -->
    <circle cx="42" cy="26" r="1.5" fill="#4ADE80" opacity="0.6">
      <animate attributeName="opacity" values="0.6;0.1;0.6" dur="2s" repeatCount="indefinite" />
    </circle>
    <circle cx="22" cy="30" r="1" fill="#22C55E" opacity="0.5">
      <animate attributeName="opacity" values="0.5;0.1;0.5" dur="2.5s" repeatCount="indefinite" />
    </circle>
  </svg>

  <!-- ==================== -->
  <!-- PERSIAPAN (Preparation) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Persiapan'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#FFFBEB" />
    <circle cx="32" cy="32" r="30" stroke="#FDE68A" stroke-width="1.5" />

    <!-- Pot -->
    <path d="M20 34h24l-3 14H23L20 34z" fill="#F59E0B" />
    <path d="M20 34h24" stroke="#D97706" stroke-width="2" />
    <rect x="18" y="32" width="28" height="4" rx="2" fill="#D97706" />

    <!-- Soil in pot -->
    <ellipse cx="32" cy="36" rx="10" ry="2" fill="#92400E" />

    <!-- Tools - Shovel -->
    <g transform="translate(42, 16) rotate(15)">
      <rect x="-1" y="0" width="2" height="14" rx="1" fill="#92400E" />
      <path d="M-4 14c0 3 2 4 5 4s5-1 5-4H-4z" fill="#6B7280" />
    </g>

    <!-- Seeds -->
    <ellipse cx="26" cy="40" rx="2" ry="1.5" fill="#854D0E" transform="rotate(-20 26 40)" />
    <ellipse cx="30" cy="39" rx="2" ry="1.5" fill="#854D0E" transform="rotate(10 30 39)" />
    <ellipse cx="34" cy="40" rx="2" ry="1.5" fill="#854D0E" transform="rotate(-5 34 40)" />

    <!-- Star sparkle -->
    <path d="M20 22l1 2 2 1-2 1-1 2-1-2-2-1 2-1z" fill="#FBBF24" opacity="0.7">
      <animate attributeName="opacity" values="0.7;0.2;0.7" dur="1.5s" repeatCount="indefinite" />
    </path>
  </svg>

  <!-- ==================== -->
  <!-- PANEN (Harvest) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Panen'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#FAF5FF" />
    <circle cx="32" cy="32" r="30" stroke="#E9D5FF" stroke-width="1.5" />

    <!-- Basket -->
    <path d="M16 30h32v4c0 8-6 16-16 18S16 42 16 34V30z" fill="#D97706" />
    <path d="M16 30h32" stroke="#B45309" stroke-width="2" />
    <!-- Basket weave -->
    <path d="M18 34h28M18 38h28M18 42h28" stroke="#B45309" stroke-width="0.8" opacity="0.5" />
    <!-- Handle -->
    <path d="M22 30c0-8 4-12 10-12s10 4 10 12" stroke="#B45309" stroke-width="2" fill="none" />

    <!-- Vegetables in basket -->
    <!-- Tomato -->
    <circle cx="26" cy="32" r="4" fill="#EF4444" />
    <path d="M24 28c1-1 3-1 4 0" stroke="#16A34A" stroke-width="1" fill="none" />
    <!-- Carrot -->
    <path d="M36 34l2-6 2 6z" fill="#F97316" />
    <path d="M37 28c0-2 1-3 2-3" stroke="#16A34A" stroke-width="1" stroke-linecap="round" />
    <!-- Leaf -->
    <path d="M32 30c-1-2-3-3-2-4s3 0 2 4z" fill="#22C55E" />

    <!-- Sparkles -->
    <circle cx="18" cy="20" r="1.5" fill="#A855F7" opacity="0.6">
      <animate attributeName="opacity" values="0.6;0.1;0.6" dur="1.5s" repeatCount="indefinite" />
    </circle>
    <circle cx="46" cy="22" r="1" fill="#EC4899" opacity="0.5">
      <animate attributeName="opacity" values="0.5;0.1;0.5" dur="2s" repeatCount="indefinite" />
    </circle>
    <circle cx="42" cy="16" r="1.2" fill="#FBBF24" opacity="0.7">
      <animate attributeName="opacity" values="0.7;0.2;0.7" dur="1.8s" repeatCount="indefinite" />
    </circle>
  </svg>

  <!-- ==================== -->
  <!-- MONITORING -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Monitoring'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#ECFEFF" />
    <circle cx="32" cy="32" r="30" stroke="#A5F3FC" stroke-width="1.5" />

    <!-- Magnifying glass -->
    <circle cx="28" cy="28" r="12" fill="white" fill-opacity="0.5" stroke="#0891B2" stroke-width="2.5" />
    <path d="M37 37l10 10" stroke="#0891B2" stroke-width="3" stroke-linecap="round" />

    <!-- Leaf inside magnifier -->
    <path d="M24 28c4-6 10-6 10-2s-6 6-10 2z" fill="#22C55E" opacity="0.8" />
    <path d="M24 28l5-2" stroke="#16A34A" stroke-width="1" />

    <!-- Warning dots (pests/disease indicators) -->
    <circle cx="30" cy="24" r="1.5" fill="#EF4444" opacity="0.7" />
    <circle cx="26" cy="30" r="1" fill="#F59E0B" opacity="0.6" />

    <!-- Magnifier reflection -->
    <path d="M22 22c2-2 5-2 6 0" stroke="white" stroke-width="1.5" stroke-linecap="round" opacity="0.6" />
  </svg>

  <!-- ==================== -->
  <!-- PEMBERSIHAN (Cleaning) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Pembersihan'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#F7FEE7" />
    <circle cx="32" cy="32" r="30" stroke="#D9F99D" stroke-width="1.5" />

    <!-- Broom handle -->
    <path d="M20 18l20 20" stroke="#92400E" stroke-width="3" stroke-linecap="round" />

    <!-- Broom bristles -->
    <path d="M38 36l6 8c1 1 0 3-1 3H29c-1 0-2-2-1-3l6-8" fill="#F59E0B" />
    <path d="M38 36l6 8" stroke="#D97706" stroke-width="1" />
    <path d="M32 38l0 8" stroke="#D97706" stroke-width="1" />
    <path d="M36 37l3 8" stroke="#D97706" stroke-width="1" />

    <!-- Weeds/leaves being swept -->
    <ellipse cx="22" cy="44" rx="3" ry="2" fill="#86EFAC" transform="rotate(-30 22 44)">
      <animate attributeName="cx" values="22;26;22" dur="3s" repeatCount="indefinite" />
    </ellipse>
    <ellipse cx="44" cy="42" rx="2" ry="1.5" fill="#4ADE80" transform="rotate(20 44 42)">
      <animate attributeName="cx" values="44;40;44" dur="2.5s" repeatCount="indefinite" />
    </ellipse>
    <ellipse cx="46" cy="46" rx="2.5" ry="1.5" fill="#86EFAC" transform="rotate(45 46 46)">
      <animate attributeName="cx" values="46;42;46" dur="2.8s" repeatCount="indefinite" />
    </ellipse>
  </svg>

  <!-- ==================== -->
  <!-- PEMASANGAN (Installation) -->
  <!-- ==================== -->
  <svg v-else-if="category === 'Pemasangan'" :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#EEF2FF" />
    <circle cx="32" cy="32" r="30" stroke="#C7D2FE" stroke-width="1.5" />

    <!-- Stake/post -->
    <rect x="30" y="16" width="4" height="32" rx="2" fill="#92400E" />
    <rect x="30" y="16" width="4" height="4" rx="1" fill="#78350F" />

    <!-- String/tie -->
    <path d="M32 24c-4-2-8 0-8 4" stroke="#EC4899" stroke-width="1.5" fill="none" stroke-dasharray="2 2" />
    <path d="M32 24c4-2 8 0 8 4" stroke="#EC4899" stroke-width="1.5" fill="none" stroke-dasharray="2 2" />

    <!-- Plant tied to stake -->
    <path d="M32 38V30" stroke="#16A34A" stroke-width="2" stroke-linecap="round" />
    <path d="M32 34c-3-2-6-1-5 1s4 2 5 0z" fill="#22C55E" />
    <path d="M32 34c3-2 6-1 5 1s-4 2-5 0z" fill="#4ADE80" />

    <!-- Soil -->
    <ellipse cx="32" cy="48" rx="8" ry="3" fill="#92400E" />

    <!-- Wrench icon small -->
    <g transform="translate(44, 18) rotate(30)">
      <rect x="-1" y="0" width="2" height="8" rx="1" fill="#6B7280" />
      <path d="M-3 0c0-2 1-3 3-3s3 1 3 3c0 1-1 2-3 2s-3 1-3 2" stroke="#6B7280" stroke-width="1.5" fill="none" />
    </g>
  </svg>

  <!-- ==================== -->
  <!-- DEFAULT (Perawatan) -->
  <!-- ==================== -->
  <svg v-else :width="size" :height="size" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
    <circle cx="32" cy="32" r="30" fill="#F0FDF4" />
    <circle cx="32" cy="32" r="30" stroke="#BBF7D0" stroke-width="1.5" />

    <!-- Plant pot -->
    <path d="M22 36h20l-2 10H24L22 36z" fill="#D97706" />
    <rect x="20" y="34" width="24" height="4" rx="2" fill="#B45309" />

    <!-- Healthy plant -->
    <path d="M32 34V20" stroke="#16A34A" stroke-width="2.5" stroke-linecap="round" />
    <path d="M32 26c-4-3-9-2-8 1s6 4 8 1z" fill="#22C55E" />
    <path d="M32 26c4-3 9-2 8 1s-6 4-8 1z" fill="#4ADE80" />
    <path d="M32 20c-2-3-6-2-5 1s4 3 5 0z" fill="#22C55E" />
    <path d="M32 20c2-3 6-2 5 1s-4 3-5 0z" fill="#4ADE80" />

    <!-- Heart/love -->
    <path d="M42 18c1-2 3-2 3 0s-3 3-3 3-3-1-3-3 2-2 3 0z" fill="#EF4444" opacity="0.5">
      <animate attributeName="opacity" values="0.5;0.8;0.5" dur="2s" repeatCount="indefinite" />
    </path>
  </svg>
</template>
