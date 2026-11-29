<script setup lang="ts">
import { inject } from "vue";

import LibraryATraiterPanel from "./LibraryATraiterPanel.vue";
import LibraryCleanupSection from "./LibraryCleanupSection.vue";
import LibraryConfirmDialog from "./LibraryConfirmDialog.vue";
import LibraryEtatTab from "./LibraryEtatTab.vue";
import LibraryHeader from "./LibraryHeader.vue";
import LibraryIncompleteSection from "./LibraryIncompleteSection.vue";
import LibraryQuickViewHost from "./LibraryQuickViewHost.vue";
import LibraryTabNav from "./LibraryTabNav.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const { activeTab } = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <section class="stack library-page">
    <LibraryHeader />
    <div class="library-sticky-tabs" data-library-sticky-tabs>
      <LibraryTabNav />
    </div>
    <LibraryATraiterPanel v-show="activeTab === 'a-traiter'" />
    <div v-show="activeTab === 'nettoyage'" class="library-tab-panel stack" data-library-tab-panel="nettoyage">
      <LibraryIncompleteSection />
      <LibraryCleanupSection />
    </div>
    <LibraryEtatTab />
    <LibraryConfirmDialog />
    <LibraryQuickViewHost />
  </section>
</template>