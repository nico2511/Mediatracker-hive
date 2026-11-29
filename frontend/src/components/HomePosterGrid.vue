<script setup lang="ts">
import { inject, onMounted, onUnmounted, ref } from "vue";

import { HOME_SECTION_GRID_MEASURE_KEY } from "../homeSectionGridMeasure";

defineOptions({ inheritAttrs: false });

const root = ref<HTMLElement | null>(null);
const register = inject(HOME_SECTION_GRID_MEASURE_KEY, null);

onMounted(() => {
  register?.(root.value);
});

onUnmounted(() => {
  register?.(null);
});
</script>

<template>
  <div ref="root" class="poster-grid pc-grid pc-grid--home" v-bind="$attrs">
    <slot />
  </div>
</template>