<script setup lang="ts">
import { computed, ref } from "vue";

import ActionMenuRichEntry from "./ActionMenuRichEntry.vue";
import {
  candidateProposalLine,
  jellyfinEpisodeLabel,
  jellyfinFailedClock,
  jellyfinShowsSynchronisedPill,
  jellyfinUiState,
  type JellyfinFicheDiag,
  type JellyfinSeriesCandidate,
} from "../views/ficheJellyfinHelpers";

interface JellyfinSeriesHit {
  id: string;
  name: string;
  year: number | null;
  original_title?: string | null;
}

const props = defineProps<{
  diag: JellyfinFicheDiag;
  failed: boolean;
  syncFailedSince: string | null;
  formatDateTime: (value: string | null) => string;
}>();

const emit = defineEmits<{
  resync: [];
  validateLink: [seriesId: string];
  search: [query: string];
  link: [seriesId: string];
}>();

const uiState = computed(() => jellyfinUiState(props.diag, props.failed));
const showSyncedPill = computed(() => jellyfinShowsSynchronisedPill(uiState.value));
const unmatchedRows = computed(() => props.diag.unmatched ?? []);
const unmatchedCount = computed(() => props.diag.unmatched_count ?? unmatchedRows.value.length);
const watchedCount = computed(() => props.diag.watched_count ?? props.diag.episodes.filter((row) => row.played).length);
const presentCount = computed(() => props.diag.present_count ?? props.diag.episodes.filter((row) => !row.played).length);
const showUnmatchedDetail = ref(false);
const jellyfinQuery = ref("");
const searchHits = ref<JellyfinSeriesHit[]>([]);
const linkError = ref("");

const lastSyncLine = computed(() => {
  const name = props.diag.series_name || "—";
  const sync = props.diag.synced_at ? props.formatDateTime(props.diag.synced_at) : "jamais";
  return `Série Jellyfin : ${name} · dernière synchro ${sync}`;
});

const failedSinceLabel = computed(() => jellyfinFailedClock(props.syncFailedSince, props.formatDateTime));

const candidate = computed<JellyfinSeriesCandidate | null>(() => props.diag.candidate ?? null);

const linkedSeriesId = computed(() => props.diag.manual_series_id || props.diag.series_id);

function onSearch() {
  linkError.value = "";
  searchHits.value = [];
  const query = jellyfinQuery.value.trim();
  if (!query) {
    linkError.value = "Saisissez un nom de série.";
    return;
  }
  emit("search", query);
}

function setHits(items: JellyfinSeriesHit[]) {
  searchHits.value = items;
  if (!items.length) {
    linkError.value = "Aucune série Jellyfin pour ce nom.";
  }
}

function setSearchError(message: string) {
  linkError.value = message;
}

function validateCandidate() {
  if (candidate.value) {
    emit("validateLink", candidate.value.id);
  }
}

defineExpose({ setHits, setSearchError });
</script>

<template>
  <article class="fiche-jellyfin-card stack" data-testid="fiche-jellyfin-card">
    <div class="top">
      <h3>Jellyfin</h3>
      <span v-if="uiState === 'failed'" class="pill bad">Synchro en échec</span>
      <span v-else-if="uiState === 'unmatched'" class="pill warn">Non rapprochée</span>
      <span v-else-if="showSyncedPill" class="pill ok">Synchronisé</span>
    </div>

    <template v-if="uiState === 'failed'">
      <p class="hint">Jellyfin ne répond pas depuis {{ failedSinceLabel }}.</p>
      <p class="hint">Les &quot;vu&quot; déjà reçus sont conservés.</p>
      <div class="acts">
        <button type="button" class="primary" data-testid="jellyfin-retry" @click="emit('resync')">Réessayer</button>
      </div>
    </template>

    <template v-else-if="uiState === 'unmatched'">
      <p class="hint">Aucune série Jellyfin n'est liée à cette fiche.</p>
      <p v-if="candidate" class="fiche-jellyfin-proposal">
        {{ candidateProposalLine(candidate) }}
      </p>
      <p class="hint fiche-jellyfin-guard">Rien n'est associé tant que le lien n'est pas validé.</p>
      <div class="acts fiche-jellyfin-actions">
        <button v-if="candidate" type="button" class="primary" data-testid="jellyfin-validate-link" @click="validateCandidate">
          Valider le lien
        </button>
        <button type="button" @click="jellyfinQuery = diag.series_name || ''; onSearch()">Choisir une autre série…</button>
        <button type="button" @click="emit('resync')">Resynchroniser</button>
      </div>
    </template>

    <template v-else>
      <p class="hint">{{ lastSyncLine }}</p>
      <div class="jellyfin-bar" aria-label="Compteurs Jellyfin">
        <span class="jellyfin-chip watched">{{ watchedCount === 1 ? "1 vu" : `${watchedCount} vus` }}</span>
        <span class="jellyfin-chip present">{{ presentCount === 1 ? "1 présent" : `${presentCount} présents` }}</span>
        <span v-if="unmatchedCount > 0" class="jellyfin-chip problem">
          {{ unmatchedCount === 1 ? "1 non rapproché" : `${unmatchedCount} non rapprochés` }}
        </span>
      </div>
      <div class="acts fiche-jellyfin-actions">
        <button
          v-if="unmatchedCount > 0"
          type="button"
          data-testid="jellyfin-show-unmatched"
          @click="showUnmatchedDetail = !showUnmatchedDetail"
        >
          {{ showUnmatchedDetail ? "Masquer les non rapprochés" : `Voir les ${unmatchedCount} non rapprochés` }}
        </button>
        <button type="button" @click="emit('resync')">Resynchroniser</button>
      </div>
    </template>

    <div
      v-if="(uiState === 'matched-partial' && showUnmatchedDetail) || uiState === 'unmatched'"
      class="fiche-jellyfin-detail-grid"
    >
      <section v-if="unmatchedCount > 0" class="fiche-jellyfin-detail-col">
        <h4>Non rapprochés ({{ unmatchedCount }})</h4>
        <ul class="entry-list">
          <li v-for="row in unmatchedRows" :key="row.item_id">
            <span class="entry-copy">
              <strong>{{ jellyfinEpisodeLabel(row.season, row.episode) }}</strong>
              · {{ row.reason }}
            </span>
          </li>
        </ul>
      </section>
      <section class="fiche-jellyfin-detail-col">
        <h4>Lier à une autre série Jellyfin</h4>
        <label class="stack tight">
          <span class="hint">Recherche</span>
          <input v-model="jellyfinQuery" placeholder="Nom de la série" @keydown.enter.prevent="onSearch" />
        </label>
        <button type="button" @click="onSearch">Chercher</button>
        <p v-if="linkError" class="error">{{ linkError }}</p>
        <ul v-if="searchHits.length" class="entry-list">
          <li v-for="hit in searchHits" :key="hit.id">
            <div class="entry-main">
              <span class="entry-copy">
                <strong>{{ hit.name }}</strong>
                <span v-if="hit.year" class="hint"> ({{ hit.year }})</span>
              </span>
            </div>
            <div class="entry-actions">
              <button v-if="linkedSeriesId === hit.id" type="button" class="muted" disabled>Liée</button>
              <button v-else type="button" class="primary" @click="emit('link', hit.id)">Valider</button>
            </div>
          </li>
        </ul>
        <ul v-else-if="uiState === 'unmatched'" class="entry-list">
          <ActionMenuRichEntry
            v-if="candidate"
            icon="link"
            icon-label="Valider le lien"
            :title="candidate.name"
            :description="candidateProposalLine(candidate)"
            @click="validateCandidate"
          />
        </ul>
      </section>
    </div>
  </article>
</template>

<style scoped>
.fiche-jellyfin-card .top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
}

.fiche-jellyfin-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.fiche-jellyfin-detail-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  width: 100%;
}

@media (min-width: 900px) {
  .fiche-jellyfin-detail-grid {
    grid-template-columns: 1fr 1fr;
  }
}

.fiche-jellyfin-detail-col h4 {
  margin: 0 0 0.35rem;
  font-size: 0.95rem;
  font-weight: 500;
}

.fiche-jellyfin-proposal {
  margin: 0.25rem 0;
}

.fiche-jellyfin-guard {
  font-size: 0.9rem;
}

.pill.bad {
  color: var(--danger);
  border-color: var(--danger);
}
</style>