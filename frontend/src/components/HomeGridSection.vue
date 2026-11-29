<script setup lang="ts">
import { computed, onUnmounted, provide, ref, watch } from "vue";

import {
  hiddenHomeItemCount,
  HOME_MOBILE_POSTER_CAP,
  homeDesktopPostersPerRowFromGrid,
  visibleHomeItemCount,
} from "../homeSectionLimits";
import { HOME_SECTION_GRID_MEASURE_KEY } from "../homeSectionGridMeasure";

const props = withDefaults(
  defineProps<{
    title: string;
    hint?: string;
    count?: number;
    itemsLength: number;
    expanded: boolean;
    collapsedMobile?: number;
    wide: boolean;
    sectionId?: string;
  }>(),
  {
    collapsedMobile: HOME_MOBILE_POSTER_CAP,
  },
);

const emit = defineEmits<{
  toggle: [];
}>();

const gridRef = ref<HTMLElement | null>(null);
const desktopRowCap = ref(1);

let resizeObserver: ResizeObserver | null = null;

function syncDesktopCap() {
  if (!props.wide || !gridRef.value) {
    return;
  }
  desktopRowCap.value = homeDesktopPostersPerRowFromGrid(gridRef.value);
}

function setGridMeasureTarget(el: HTMLElement | null) {
  gridRef.value = el;
  if (props.wide && el) {
    syncDesktopCap();
    attachMeasure();
  } else {
    detachMeasure();
  }
}

provide(HOME_SECTION_GRID_MEASURE_KEY, setGridMeasureTarget);

function attachMeasure() {
  detachMeasure();
  if (!props.wide || !gridRef.value) {
    return;
  }
  syncDesktopCap();
  resizeObserver = new ResizeObserver(() => syncDesktopCap());
  resizeObserver.observe(gridRef.value);
}

function detachMeasure() {
  resizeObserver?.disconnect();
  resizeObserver = null;
}

watch(
  () => props.wide,
  (wide) => {
    if (wide && gridRef.value) {
      attachMeasure();
    } else {
      detachMeasure();
    }
  },
);

onUnmounted(() => {
  detachMeasure();
});

const collapsedDesktop = computed(() => (props.wide ? desktopRowCap.value : HOME_MOBILE_POSTER_CAP));

const visibleCount = computed(() =>
  visibleHomeItemCount(
    props.itemsLength,
    props.expanded,
    props.wide,
    collapsedDesktop.value,
    props.collapsedMobile,
  ),
);

const hiddenCount = computed(() =>
  hiddenHomeItemCount(
    props.itemsLength,
    props.expanded,
    props.wide,
    collapsedDesktop.value,
    props.collapsedMobile,
  ),
);

const showToggle = computed(() => props.expanded || hiddenCount.value > 0);
</script>

<template>
  <article :id="sectionId" class="panel home-section">
    <header class="home-section-header">
      <div class="home-section-titles">
        <h2>{{ title }}</h2>
        <p v-if="hint || count != null" class="hint home-section-hint">
          <template v-if="count != null">{{ count }}</template>
          <template v-if="hint">
            <template v-if="count != null"> · </template>
            {{ hint }}
          </template>
        </p>
      </div>
      <div class="home-section-actions">
        <slot name="actions" />
      </div>
    </header>
    <slot :limit="visibleCount" />
    <p v-if="showToggle" class="home-section-more">
      <button type="button" class="link-button" @click="emit('toggle')">
        {{ expanded ? "Voir moins" : `Voir plus (${hiddenCount})` }}
      </button>
    </p>
  </article>
</template>