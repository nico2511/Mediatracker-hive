<script setup lang="ts">
import { provide } from "vue";

import LibraryPageShell from "./library/LibraryPageShell.vue";
import { LIBRARY_PAGE_KEY } from "./library/libraryContext";
import { useLibraryPage } from "./library/useLibraryPage";

const libraryPage = useLibraryPage();
provide(LIBRARY_PAGE_KEY, libraryPage);
</script>

<template>
  <LibraryPageShell />
</template>
