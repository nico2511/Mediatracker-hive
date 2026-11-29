<script setup lang="ts">
import { inject } from "vue";
import StatusIcon from "../../components/StatusIcon.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  analyze,
  busy,
  lastReadLabel,
  libraryHeadStats,
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
<header class="library-head">
      <div class="library-head-copy">
        <h1>Bibliothèque</h1>
        <p class="hint library-head-intro">
          Fichiers sur le disque uniquement. Rien n'est déplacé sans confirmation.
        </p>
        <p class="hint library-head-stats">{{ libraryHeadStats }}</p>
      </div>
      <div class="actions library-head-actions library-verify-toolbar" aria-label="Actions bibliothèque">
        <button type="button" :disabled="busy" data-library-analyze @click="analyze">
          <StatusIcon name="search" label="Actualiser" />
          Actualiser
          <span v-if="lastReadLabel" class="hint">{{ lastReadLabel }}</span>
        </button>
      </div>
    </header>
</template>
