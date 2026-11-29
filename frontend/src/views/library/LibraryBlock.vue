<script setup lang="ts">
import { inject, nextTick, ref, watch } from "vue";

import { LIBRARY_PAGE_KEY } from "./libraryContext";

const props = withDefaults(
  defineProps<{
    blockId: string;
    title: string;
    summary: string;
    count: number;
    visible?: boolean;
  }>(),
  { visible: true },
);

const { openLibraryBlock, sectionExpanded, toggleLibraryBlock, toggleSection } = inject(LIBRARY_PAGE_KEY)!;

const A_TRAITER_BLOCKS = new Set(["a-ranger", "unrecognized", "suspect", "align", "recent-moves"]);

const bodyEl = ref<HTMLElement | null>(null);

const expanded = () => sectionExpanded(props.blockId, props.blockId.startsWith("etat-"));

watch(
  () => openLibraryBlock.value,
  async (id) => {
    if (id !== props.blockId || !bodyEl.value) {
      return;
    }
    await nextTick();
    bodyEl.value.scrollIntoView({ behavior: "smooth", block: "start" });
  },
);

function onToggle() {
  if (A_TRAITER_BLOCKS.has(props.blockId)) {
    toggleLibraryBlock(props.blockId);
    return;
  }
  toggleSection(props.blockId, sectionExpanded(props.blockId, false));
}
</script>

<template>
  <section
    v-if="visible"
    class="library-block panel stack"
    :data-library-block="blockId"
    :class="{ 'is-zero': count === 0 }"
  >
    <h2 class="library-block-heading">
      <button
        type="button"
        class="library-block-toggle"
        :aria-expanded="expanded()"
        :data-library-block-toggle="blockId"
        @click="onToggle"
      >
        <span class="library-block-chevron" aria-hidden="true" />
        <span class="library-block-titles">
          <span class="library-block-label">{{ title }}</span>
          <span class="hint library-block-summary">{{ summary }}</span>
        </span>
        <span class="library-block-count" :class="{ muted: count === 0 }">{{ count }}</span>
      </button>
    </h2>
    <div v-show="expanded()" ref="bodyEl" class="library-block-body stack">
      <slot />
    </div>
  </section>
</template>