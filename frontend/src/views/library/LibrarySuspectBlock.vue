<script setup lang="ts">
import { inject } from "vue";

import LibraryBlock from "./LibraryBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const { suspectFiles, suspectSummary } = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <LibraryBlock
    block-id="suspect"
    title="Fichiers suspects"
    :summary="suspectSummary"
    :count="suspectFiles.length"
    :visible="suspectFiles.length > 0"
    data-library-section="suspect"
    data-library-suspect-files
  >
    <ul class="entry-list library-verify-problems">
      <li v-for="file in suspectFiles" :key="file.path">
        <div class="entry-main">
          <span class="entry-copy">
            <strong>{{ file.name }}</strong>
            <span class="hint">{{ file.message }}</span>
          </span>
        </div>
        <div v-if="file.media_id" class="entry-actions">
          <router-link class="button" :to="`/medias/${file.media_id}`">Ouvrir la fiche</router-link>
        </div>
      </li>
    </ul>
  </LibraryBlock>
</template>