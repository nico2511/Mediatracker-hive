<script setup lang="ts">
import { inject } from "vue";

import LibraryBlock from "./LibraryBlock.vue";
import { formatBatchDetail, formatBatchHeadline, TRASH_FOOTER } from "./libraryBatchFormat";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const { busy, recentBatches, recentMovesCount, recentMovesSummary, undoRecentBatch } = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <LibraryBlock
    block-id="recent-moves"
    title="Derniers déplacements"
    :summary="recentMovesSummary"
    :count="recentMovesCount"
    data-library-section="recent-moves"
  >
    <ul class="entry-list">
      <li
        v-for="batch in recentBatches"
        :key="batch.id"
        :class="{ undone: Boolean(batch.undone_at) }"
        data-library-batch
      >
        <div class="entry-main">
          <span class="entry-copy">
            <strong>{{ formatBatchHeadline(batch) }}</strong>
            <span class="hint">{{ formatBatchDetail(batch) }}</span>
          </span>
        </div>
        <div v-if="batch.can_undo" class="entry-actions">
          <button type="button" :disabled="busy" @click="undoRecentBatch(batch.id)">Annuler ce lot</button>
        </div>
        <span v-else-if="batch.undone_at" class="badge muted">Annulé</span>
      </li>
    </ul>
    <p class="hint library-recent-moves-footer">{{ TRASH_FOOTER }}</p>
  </LibraryBlock>
</template>