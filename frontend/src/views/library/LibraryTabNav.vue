<script setup lang="ts">
import { inject } from "vue";

import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  LIBRARY_TABS,
  activeTab,
  setLibraryTab,
  tabCount
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
<nav class="library-tabs" role="tablist" aria-label="Segments bibliothèque">
      <button
        v-for="entry in LIBRARY_TABS"
        :key="entry.id"
        type="button"
        role="tab"
        :class="{ active: activeTab === entry.id }"
        :aria-selected="activeTab === entry.id"
        :data-library-tab="entry.id"
        @click="setLibraryTab(entry.id)"
      >
        {{ entry.label }} · {{ tabCount(entry.id) }}
      </button>
    </nav>
</template>
