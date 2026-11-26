<script setup lang="ts">
/**
 * AppTooltip - Tooltip pure CSS untuk elemen apapun.
 * - label   : teks tooltip
 * - side    : arah kemunculan (top | bottom | left | right), default bottom
 * - Murni CSS (opacity + transform), delay 350ms, tanpa dependency.
 * - Muncul juga via keyboard (focus-within). Wrapper: inline-flex.
 */
withDefaults(defineProps<{
  label: string
  side?: 'top' | 'bottom' | 'left' | 'right'
}>(), {
  side: 'bottom',
})
</script>

<template>
  <span class="relative inline-flex group/tt">
    <slot />
    <span
      class="app-tooltip pointer-events-none absolute z-50 whitespace-nowrap rounded-lg bg-charcoal px-2.5 py-1.5 text-[11px] font-semibold leading-none text-white opacity-0 shadow-lg transition-opacity delay-[350ms] duration-150 group-hover/tt:opacity-100 group-focus-within/tt:opacity-100"
      :class="{
        'left-1/2 top-full mt-2.5 -translate-x-1/2 -translate-y-1 group-hover/tt:-translate-y-0.5 group-focus-within/tt:-translate-y-0.5': side === 'bottom',
        'left-1/2 bottom-full mb-2.5 -translate-x-1/2 translate-y-1 group-hover/tt:translate-y-0.5 group-focus-within/tt:translate-y-0.5': side === 'top',
        'right-full top-1/2 mr-2.5 -translate-y-1/2 translate-x-1 group-hover/tt:translate-x-0.5 group-focus-within/tt:translate-x-0.5': side === 'left',
        'left-full top-1/2 ml-2.5 -translate-y-1/2 -translate-x-1 group-hover/tt:-translate-x-0.5 group-focus-within/tt:-translate-x-0.5': side === 'right',
      }"
      role="tooltip"
    >{{ label }}</span>
  </span>
</template>

<style scoped>
/* Hormati preferensi reduce-motion */
@media (prefers-reduced-motion: reduce) {
  .app-tooltip {
    transition: none;
  }
}
</style>
