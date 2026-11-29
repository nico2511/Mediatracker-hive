<script setup lang="ts">
import { inject } from "vue";

import { formatBytes } from "../../diskFormat";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const { libraryConfirm, closeLibraryConfirm, confirmLibraryAction } = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <Teleport to="body">
    <div v-if="libraryConfirm?.open" class="library-confirm-root" data-library-confirm>
      <button type="button" class="library-confirm-backdrop" aria-label="Fermer" @click="closeLibraryConfirm" />
      <dialog
        open
        class="library-confirm-dialog panel stack"
        :aria-labelledby="libraryConfirm.dialogTitleId"
        role="alertdialog"
      >
        <h2 :id="libraryConfirm.dialogTitleId" class="library-confirm-title">{{ libraryConfirm.title }}</h2>
        <p class="hint library-confirm-summary">{{ libraryConfirm.summary }}</p>
        <ul v-if="libraryConfirm.moves.length" class="library-confirm-moves">
          <li v-for="(move, index) in libraryConfirm.moves" :key="`${move.src}-${index}`">
            <template v-if="move.lineOnly">
              <span class="library-confirm-line">{{ move.src }}</span>
            </template>
            <template v-else>
              <span class="library-confirm-from">{{ move.src }}</span>
              <span class="library-confirm-arrow" aria-hidden="true">→</span>
              <span class="library-confirm-to" :class="{ trash: move.trash }">{{ move.dest }}</span>
            </template>
            <span v-if="move.size != null" class="hint library-confirm-size">{{ formatBytes(move.size) }}</span>
            <span v-if="move.otherSize != null" class="hint library-confirm-size">
              conservé {{ formatBytes(move.otherSize) }}
            </span>
          </li>
        </ul>
        <p v-if="libraryConfirm.footerNote" class="hint library-confirm-footer">{{ libraryConfirm.footerNote }}</p>
        <p class="actions library-confirm-actions">
          <button type="button" @click="closeLibraryConfirm">Annuler</button>
          <button type="button" class="primary" :disabled="libraryConfirm.busy" @click="confirmLibraryAction">
            {{ libraryConfirm.primaryLabel }}
          </button>
        </p>
      </dialog>
    </div>
  </Teleport>
</template>