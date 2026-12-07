<script setup lang="ts">
import type { DuplicatePreviewOut } from "../mediaDuplicates/types";

defineProps<{
  open: boolean;
  busy: boolean;
  preview: DuplicatePreviewOut | null;
  keeperLabel: string;
  loserLabel: string;
}>();

const emit = defineEmits<{
  close: [];
  confirm: [];
}>();
</script>

<template>
  <dialog
    v-if="open"
    open
    class="media-duplicates-preview-dialog panel"
    data-testid="media-duplicates-preview-dialog"
    @click.self="emit('close')"
  >
    <header>
      <h2>Aperçu avant corbeille</h2>
      <p class="hint">Dry-run : rien n'est écrit tant que vous n'avez pas confirmé avec TRASH.</p>
    </header>

    <p class="media-duplicates-preview-intro">
      Fiche gardée : <strong>{{ keeperLabel }}</strong><br />
      Fiche à la corbeille : <strong>{{ loserLabel }}</strong>
    </p>

    <ul v-if="preview?.sentences?.length" class="media-duplicates-preview-sentences">
      <li v-for="(line, idx) in preview.sentences" :key="idx">{{ line }}</li>
    </ul>

    <p v-if="preview" class="hint media-duplicates-preview-notes">{{ preview.jellyfin_single_fiche_warning }}</p>
    <p v-if="preview" class="hint media-duplicates-preview-notes">{{ preview.hive_note }}</p>

    <footer class="media-duplicates-preview-actions">
      <button type="button" class="btn secondary" :disabled="busy" @click="emit('close')">Annuler</button>
      <button type="button" class="btn danger" :disabled="busy || !preview" @click="emit('confirm')">
        Confirmer (TRASH)
      </button>
    </footer>
  </dialog>
</template>

<style scoped>
.media-duplicates-preview-dialog {
  position: fixed;
  inset: 0;
  margin: auto;
  max-width: min(42rem, calc(100vw - 2rem));
  max-height: calc(100vh - 2rem);
  overflow: auto;
  z-index: 40;
  border: 1px solid var(--line);
  padding: var(--space-4);
}
.media-duplicates-preview-sentences {
  margin: var(--space-3) 0;
  padding-left: 1.25rem;
  line-height: 1.45;
}
.media-duplicates-preview-notes {
  margin: var(--space-2) 0;
}
.media-duplicates-preview-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  justify-content: flex-end;
  margin-top: var(--space-3);
}
</style>