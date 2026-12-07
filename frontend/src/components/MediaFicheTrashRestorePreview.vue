<script setup lang="ts">
export type FicheRestorePreview = {
  sentences: string[];
  restore_blocked: boolean;
  dry_run: boolean;
};

defineProps<{
  busy: boolean;
  preview: FicheRestorePreview | null;
}>();

const emit = defineEmits<{
  cancel: [];
  confirm: [];
}>();
</script>

<template>
  <section class="media-fiche-trash-restore-preview panel" data-testid="media-fiche-trash-restore-preview">
    <p class="hint">Aperçu : aucune modification tant que vous n'avez pas confirmé.</p>
    <ul v-if="preview?.sentences?.length" class="media-fiche-trash-restore-sentences">
      <li v-for="(line, idx) in preview.sentences" :key="idx">{{ line }}</li>
    </ul>
    <footer class="media-fiche-trash-restore-actions">
      <button type="button" class="btn secondary" :disabled="busy" @click="emit('cancel')">Annuler</button>
      <button
        type="button"
        class="btn primary"
        :disabled="busy || !preview || preview.restore_blocked"
        data-testid="confirm-fiche-restore"
        @click="emit('confirm')"
      >
        Confirmer et rétablir
      </button>
    </footer>
  </section>
</template>

<style scoped>
.media-fiche-trash-restore-preview {
  margin-top: var(--space-3);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--card) 92%, var(--bg));
}
.media-fiche-trash-restore-sentences {
  margin: var(--space-3) 0;
  padding-left: 1.25rem;
  line-height: 1.45;
}
.media-fiche-trash-restore-actions {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-top: var(--space-3);
}
@media (min-width: 900px) {
  .media-fiche-trash-restore-actions {
    flex-direction: row;
    justify-content: flex-end;
  }
}
</style>