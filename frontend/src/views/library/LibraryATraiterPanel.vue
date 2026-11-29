<script setup lang="ts">
import LibraryARangerBlock from "./LibraryARangerBlock.vue";
import LibraryUnrecognizedBlock from "./LibraryUnrecognizedBlock.vue";
import LibrarySuspectBlock from "./LibrarySuspectBlock.vue";
import LibraryJellyfinBlock from "./LibraryJellyfinBlock.vue";
import LibraryRecentMovesBlock from "./LibraryRecentMovesBlock.vue";
import LibraryStatusMessages from "./LibraryStatusMessages.vue";
</script>

<template>
  <div class="library-tab-panel stack" data-library-tab-panel="a-traiter">
    <LibraryStatusMessages />
    <LibraryARangerBlock />
    <LibraryUnrecognizedBlock />
    <LibrarySuspectBlock />
    <LibraryJellyfinBlock />
    <LibraryRecentMovesBlock />
  </div>
</template>