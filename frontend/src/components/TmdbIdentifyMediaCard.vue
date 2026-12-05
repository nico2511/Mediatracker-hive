<script setup lang="ts">
import { computed, ref } from "vue";

import TmdbPosterImg from "./TmdbPosterImg.vue";
import TmdbIdentifyAssociateDialog from "./TmdbIdentifyAssociateDialog.vue";
import { api, userFacingApiError, ApiError } from "../api";
import { mediaKind } from "../labels";
import { normalizeTitle } from "../tmdbIdentify/normalizeTitle";
import { mediaOriginLabel } from "../tmdbIdentify/originLabel";
import { readTmdbIdConflictLabel } from "../tmdbIdentify/tmdbIdConflict";
import { useTmdbMetadataSearch } from "../tmdbIdentify/useTmdbMetadataSearch";
import { resolveTmdbIdentifyMotif } from "../tmdbIdentify/resolveMotif";
import {
  MOTIF_BADGE_LABELS,
  type TmdbIdentifyBrief,
  type TmdbIdentifyCandidate,
} from "../tmdbIdentify/types";

export interface IdentifyMediaRow {
  id: number;
  type: string;
  title: string;
  year: number | null;
  poster_url?: string | null;
  progress?: { watched: number; total: number };
  tmdb_identify_status?: string | null;
  tmdb_identify_brief?: TmdbIdentifyBrief | null;
  follow_origin?: string | null;
}

const props = defineProps<{
  item: IdentifyMediaRow;
  ownerByTmdbId: Record<string, string>;
}>();

const emit = defineEmits<{
  updated: [];
}>();

const { busy: searchBusy, error: searchError, results: searchResults, search } = useTmdbMetadataSearch();
const alternateOpen = ref(false);
const alternateQuery = ref("");
const note = ref("");
const error = ref("");
const actionBusy = ref(false);

const assocOpen = ref(false);
const assocCandidate = ref<TmdbIdentifyCandidate | null>(null);
const blockedOwnerOverride = ref<string | null>(null);

const brief = computed(() => props.item.tmdb_identify_brief);
const motif = computed(() => resolveTmdbIdentifyMotif(props.item));
const showYearGapHint = computed(
  () =>
    props.item.year == null &&
    Boolean((brief.value?.proposed?.length ?? 0) + (brief.value?.others?.length ?? 0)),
);
const badge = computed(() => MOTIF_BADGE_LABELS[motif.value] ?? "À identifier TMDB");

const showFetchCandidates = computed(() => {
  if (props.item.tmdb_identify_status === "ignored" || props.item.tmdb_identify_status === "no_token") {
    return false;
  }
  const count = (brief.value?.proposed?.length ?? 0) + (brief.value?.others?.length ?? 0);
  return count === 0 && motif.value === "pending";
});

const progressLine = computed(() => {
  const p = props.item.progress;
  if (!p?.total) {
    return props.item.year == null ? "année inconnue" : null;
  }
  return `${p.watched} épisode${p.watched > 1 ? "s" : ""} vu${p.watched > 1 ? "s" : ""}`;
});

const originLine = computed(() => mediaOriginLabel(props.item.follow_origin));

const blockedOwner = computed(() => {
  if (blockedOwnerOverride.value) {
    return blockedOwnerOverride.value;
  }
  const cand = assocCandidate.value;
  if (!cand) {
    return null;
  }
  const key = `${cand.media_type}:${cand.tmdb_id}`;
  return props.ownerByTmdbId[key] ?? null;
});

function openValidate(candidate: TmdbIdentifyCandidate) {
  blockedOwnerOverride.value = null;
  assocCandidate.value = candidate;
  assocOpen.value = true;
}

function openAlternate() {
  alternateOpen.value = true;
  alternateQuery.value = props.item.title;
  void search(alternateQuery.value, props.item.type === "series" ? "series" : "film");
}

function closeAlternate() {
  alternateOpen.value = false;
  searchResults.value = [];
}

async function confirmAssociate() {
  if (!assocCandidate.value) {
    return;
  }
  actionBusy.value = true;
  error.value = "";
  blockedOwnerOverride.value = null;
  try {
    await api(`/api/v1/media/${props.item.id}`, {
      method: "PATCH",
      body: JSON.stringify({ tmdb_id: assocCandidate.value.tmdb_id }),
    });
    note.value = "Fiche associée à TMDB.";
    assocOpen.value = false;
    assocCandidate.value = null;
    emit("updated");
  } catch (err) {
    const problem =
      (err instanceof ApiError ? err.problem : (err as { problem?: Record<string, unknown> })?.problem) ?? undefined;
    if ((err as ApiError)?.status === 409) {
      const conflict = readTmdbIdConflictLabel(problem);
      if (conflict) {
        blockedOwnerOverride.value = conflict;
        return;
      }
    }
    error.value = userFacingApiError(err, "Association impossible.");
  } finally {
    actionBusy.value = false;
  }
}

async function fetchCandidates() {
  actionBusy.value = true;
  error.value = "";
  try {
    await api(`/api/v1/media/${props.item.id}/tmdb-identify-search`, { method: "POST" });
    note.value = "Candidats TMDB mis à jour.";
    emit("updated");
  } catch (err) {
    error.value = userFacingApiError(err, "Recherche impossible.");
  } finally {
    actionBusy.value = false;
  }
}

async function unignoreCard() {
  actionBusy.value = true;
  error.value = "";
  try {
    await api(`/api/v1/media/${props.item.id}`, {
      method: "PATCH",
      body: JSON.stringify({ tmdb_identify_status: "pending" }),
    });
    note.value = "Fiche à identifier de nouveau.";
    emit("updated");
  } catch (err) {
    error.value = userFacingApiError(err, "Action impossible.");
  } finally {
    actionBusy.value = false;
  }
}

async function ignoreCard() {
  actionBusy.value = true;
  error.value = "";
  try {
    await api(`/api/v1/media/${props.item.id}`, {
      method: "PATCH",
      body: JSON.stringify({ tmdb_identify_status: "ignored" }),
    });
    note.value = "Fiche ignorée.";
    emit("updated");
  } catch (err) {
    error.value = userFacingApiError(err, "Action impossible.");
  } finally {
    actionBusy.value = false;
  }
}

function classifySearchRow(hit: TmdbIdentifyCandidate): TmdbIdentifyCandidate {
  const recordYear = props.item.year;
  const delta =
    recordYear != null && hit.year != null ? hit.year - recordYear : null;
  const titleMatch = normalizeTitle(props.item.title) === normalizeTitle(hit.title);
  let year_label: string | null = null;
  if (recordYear == null) {
    year_label = null;
  } else if (delta === 0) {
    year_label = "même année";
  } else if (delta === 1) {
    year_label = "+1 an";
  } else if (delta === -1) {
    year_label = "−1 an";
  } else if (delta !== null) {
    const sign = delta > 0 ? "+" : "−";
    year_label = `${sign}${Math.abs(delta)} an${Math.abs(delta) > 1 ? "s" : ""} · hors tolérance`;
  }
  const proposed =
    titleMatch && recordYear != null && hit.year != null && delta !== null && Math.abs(delta) <= 1;
  return { ...hit, year_delta: delta, year_label, title_match: titleMatch, proposed };
}

const searchRows = computed(() => searchResults.value.map(classifySearchRow));

function formatYear(year: number | null): string {
  return year == null ? "—" : String(year);
}

function showCandidateYearTag(row: TmdbIdentifyCandidate): boolean {
  return props.item.year != null && Boolean(row.year_label);
}
</script>

<template>
  <article class="panel tmdb-identify-card" :data-motif="motif">
    <header class="tmdb-identify-card-head">
      <TmdbPosterImg class="tmdb-identify-card-poster" :url="item.poster_url" :alt="item.title" />
      <div>
        <h3 class="tmdb-identify-card-title">{{ item.title }} ({{ formatYear(item.year) }})</h3>
        <p class="hint">
          {{ mediaKind(item.type) }} · {{ originLine }}
          <template v-if="progressLine"> · {{ progressLine }}</template>
        </p>
        <span class="tmdb-identify-badge">{{ badge }}</span>
      </div>
    </header>

    <p v-if="brief?.why" class="tmdb-identify-why"><strong>Pourquoi :</strong> {{ brief.why }}</p>
    <p v-if="showYearGapHint" class="hint tmdb-identify-gap-hint">Écart non calculable (fiche sans année).</p>
    <p v-if="note" class="hint">{{ note }}</p>
    <p v-if="error" class="error">{{ error }}</p>

    <section v-if="brief?.proposed?.length" class="tmdb-identify-sec">
      <h4 class="tmdb-identify-sec-title">Candidats proposés (±1 an)</h4>
      <ul class="tmdb-identify-candidates">
        <li v-for="row in brief.proposed" :key="row.tmdb_id">
          <span class="tmdb-identify-cand-poster">
            <TmdbPosterImg thumb :url="row.poster_url" :alt="row.title" :fallback="row.title.slice(0, 2)" />
          </span>
          <div class="tmdb-identify-cand-body">
            <p class="tmdb-identify-cand-title">{{ row.title }} ({{ formatYear(row.year) }})</p>
            <span v-if="showCandidateYearTag(row)" class="tmdb-identify-year-tag">{{ row.year_label }}</span>
          </div>
          <button type="button" class="primary" :disabled="actionBusy" @click="openValidate(row)">Valider</button>
        </li>
      </ul>
    </section>

    <section v-if="brief?.others?.length" class="tmdb-identify-sec">
      <h4 class="tmdb-identify-sec-title">Autres résultats TMDB</h4>
      <ul class="tmdb-identify-candidates">
        <li v-for="row in brief.others" :key="row.tmdb_id">
          <span class="tmdb-identify-cand-poster">
            <TmdbPosterImg thumb :url="row.poster_url" :alt="row.title" :fallback="row.title.slice(0, 2)" />
          </span>
          <div class="tmdb-identify-cand-body">
            <p class="tmdb-identify-cand-title">{{ row.title }} ({{ formatYear(row.year) }})</p>
            <span v-if="showCandidateYearTag(row)" class="tmdb-identify-year-tag">{{ row.year_label }}</span>
          </div>
          <button type="button" :disabled="actionBusy" @click="openValidate(row)">Valider</button>
        </li>
      </ul>
    </section>

    <section v-if="alternateOpen" class="tmdb-identify-sec tmdb-identify-search">
      <h4 class="tmdb-identify-sec-title">Rechercher autrement</h4>
      <p class="hint">
        Recherche libre sur TMDB. Les écarts d'année sont calculés par rapport à la fiche ({{
          formatYear(item.year)
        }}).
      </p>
      <form class="tmdb-identify-search-form" @submit.prevent="search(alternateQuery, item.type === 'series' ? 'series' : 'film')">
        <input v-model="alternateQuery" type="search" autocomplete="off" />
        <button type="submit" class="primary" :disabled="searchBusy">Chercher</button>
      </form>
      <p v-if="searchError" class="error">{{ searchError }}</p>
      <ul v-if="searchRows.length" class="tmdb-identify-candidates">
        <li v-for="row in searchRows" :key="`s-${row.tmdb_id}`">
          <span class="tmdb-identify-cand-poster">
            <TmdbPosterImg thumb :url="row.poster_url" :alt="row.title" :fallback="row.title.slice(0, 2)" />
          </span>
          <div class="tmdb-identify-cand-body">
            <p class="tmdb-identify-cand-title">{{ row.title }} ({{ formatYear(row.year) }})</p>
            <span v-if="showCandidateYearTag(row)" class="tmdb-identify-year-tag">{{ row.year_label }}</span>
          </div>
          <button
            type="button"
            :class="{ primary: row.proposed }"
            :disabled="actionBusy"
            @click="openValidate(row)"
          >
            Valider
          </button>
        </li>
      </ul>
      <button type="button" class="linkish" @click="closeAlternate">Annuler la recherche</button>
    </section>

    <footer class="tmdb-identify-card-foot">
      <button
        v-if="showFetchCandidates"
        type="button"
        class="primary"
        data-testid="tmdb-identify-fetch-candidates"
        :disabled="actionBusy"
        @click="fetchCandidates"
      >
        Chercher des candidats
      </button>
      <button
        v-if="motif === 'no_results' || !alternateOpen"
        type="button"
        :class="{ primary: motif === 'no_results' }"
        :disabled="actionBusy"
        @click="openAlternate"
      >
        Rechercher autrement
      </button>
      <button
        v-if="item.tmdb_identify_status === 'ignored'"
        type="button"
        class="linkish"
        :disabled="actionBusy"
        @click="unignoreCard"
      >
        Ne plus ignorer
      </button>
      <button
        v-else
        type="button"
        class="linkish"
        :disabled="actionBusy"
        @click="ignoreCard"
      >
        Ignorer
      </button>
    </footer>

    <TmdbIdentifyAssociateDialog
      :open="assocOpen"
      :record-title="item.title"
      :record-year="item.year"
      :record-type="item.type"
      :record-progress="progressLine"
      :record-follow-origin="item.follow_origin"
      :candidate="assocCandidate"
      :blocked-owner-title="blockedOwner"
      :busy="actionBusy"
      @cancel="assocOpen = false"
      @confirm="confirmAssociate"
    />
  </article>
</template>

<style scoped>
.tmdb-identify-card {
  padding: var(--space-4);
  align-self: start;
}
.tmdb-identify-card-head {
  display: flex;
  gap: var(--space-3);
}
.tmdb-identify-card-poster {
  width: 4rem;
  flex-shrink: 0;
  border-radius: var(--radius-sm);
}
.tmdb-identify-card-title {
  margin: 0 0 var(--space-1);
}
.tmdb-identify-badge {
  display: inline-block;
  margin-top: var(--space-2);
  font-size: 0.75rem;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--card-2);
  border: 1px solid var(--line);
}
.tmdb-identify-why {
  margin: var(--space-3) 0 0;
}
.tmdb-identify-sec {
  margin-top: var(--space-4);
}
.tmdb-identify-sec-title {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
  margin: 0 0 var(--space-2);
}
.tmdb-identify-candidates {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: var(--space-2);
}
.tmdb-identify-candidates li {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--card-2);
}
.tmdb-identify-cand-poster {
  flex: 0 0 46px;
  display: block;
  width: 46px;
  height: 69px;
  overflow: hidden;
  border-radius: var(--radius-sm);
}
.tmdb-identify-cand-poster :deep(img) {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: var(--radius-sm);
}
.tmdb-identify-cand-poster :deep(.poster-fallback),
.tmdb-identify-cand-poster :deep(.poster-ghost) {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  font-size: 0.62rem;
  line-height: 1;
  text-align: center;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--muted) 22%, var(--card-2));
}
.tmdb-identify-cand-body {
  flex: 1 1 auto;
  min-width: 0;
}
.tmdb-identify-cand-title {
  margin: 0;
  font-size: 0.875rem;
  line-height: 1.25;
}
.tmdb-identify-year-tag {
  font-size: 0.75rem;
  color: var(--muted);
}
.tmdb-identify-gap-hint {
  margin: var(--space-2) 0 0;
}
@media (max-width: 480px) {
  .tmdb-identify-cand-poster {
    flex: 0 0 40px;
    width: 40px;
    height: 60px;
  }
}
.tmdb-identify-card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-4);
}
.tmdb-identify-search-form {
  display: flex;
  gap: var(--space-2);
  margin: var(--space-2) 0;
}
.tmdb-identify-search-form input {
  flex: 1;
}
</style>