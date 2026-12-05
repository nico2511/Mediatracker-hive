<script setup lang="ts">
import { computed, ref } from "vue";

import TmdbIdentifyMediaCard, { type IdentifyMediaRow } from "./TmdbIdentifyMediaCard.vue";
import { resolveTmdbIdentifyMotif } from "../tmdbIdentify/resolveMotif";
import {
  MOTIF_CHIP_LABELS,
  type TmdbIdentifyMotif,
} from "../tmdbIdentify/types";

const props = withDefaults(
  defineProps<{
    items: IdentifyMediaRow[];
    ownerByTmdbId: Record<string, string>;
  }>(),
  {
    items: () => [],
  },
);

const emit = defineEmits<{
  reload: [];
}>();

const motifFilter = ref<TmdbIdentifyMotif | "all">("all");

const sourceItems = computed(() => (Array.isArray(props.items) ? props.items : []));

const counts = computed(() => {
  const tally: Partial<Record<TmdbIdentifyMotif | "all", number>> = {};
  for (const row of sourceItems.value) {
    const motif = resolveTmdbIdentifyMotif(row);
    tally[motif] = (tally[motif] ?? 0) + 1;
  }
  tally.all = sourceItems.value.length;
  return tally;
});

const chipMotifs: (TmdbIdentifyMotif | "all")[] = [
  "all",
  "pending",
  "year_plus_minus_one",
  "year_different",
  "multiple_years",
  "no_results",
  "no_token",
  "ignored",
];

const visible = computed(() => {
  if (motifFilter.value === "all") {
    return sourceItems.value;
  }
  return sourceItems.value.filter((row) => resolveTmdbIdentifyMotif(row) === motifFilter.value);
});

function chipLabel(key: TmdbIdentifyMotif | "all"): string {
  const count = counts.value[key] ?? 0;
  return `${MOTIF_CHIP_LABELS[key]} ${count}`;
}
</script>

<template>
  <div class="tmdb-identify-panel" data-testid="tmdb-identify-panel">
    <p class="hint panel tmdb-identify-banner">
      Ces fiches n'ont pas d'identifiant TMDB. Validez un candidat pour associer la fiche :
      <strong>rien n'est associé automatiquement.</strong>
    </p>

    <div class="tmdb-identify-chips" role="tablist" aria-label="Motifs d'identification">
      <button
        v-for="key in chipMotifs"
        :key="key"
        type="button"
        role="tab"
        :class="{ active: motifFilter === key }"
        @click="motifFilter = key"
      >
        {{ chipLabel(key) }}
      </button>
    </div>

    <p v-if="!visible.length" class="hint">Aucune fiche pour ce motif.</p>

    <div class="tmdb-identify-list">
      <TmdbIdentifyMediaCard
        v-for="row in visible"
        :key="row.id"
        :item="row"
        :owner-by-tmdb-id="props.ownerByTmdbId"
        @updated="emit('reload')"
      />
    </div>
  </div>
</template>

<style scoped>
.tmdb-identify-banner {
  padding: var(--space-3);
  margin-bottom: var(--space-4);
}
.tmdb-identify-chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-4);
}
.tmdb-identify-chips button {
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 4px 12px;
  background: var(--card);
  font-size: 0.85rem;
}
.tmdb-identify-chips button.active {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 12%, var(--card));
}
.tmdb-identify-list {
  display: grid;
  gap: var(--space-4);
  align-items: start;
}
@media (min-width: 900px) {
  .tmdb-identify-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>