<script setup lang="ts">
import { inject } from "vue";

import { LIBRARY_PAGE_KEY } from "./libraryContext";

const { activeTab, error, message } = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <template v-if="activeTab === 'a-traiter' || activeTab === 'etat'">
    <p v-if="error" class="error" data-library-status-error>{{ error }}</p>
    <p v-if="message" class="hint" data-library-status-message>{{ message }}</p>
  </template>
</template>