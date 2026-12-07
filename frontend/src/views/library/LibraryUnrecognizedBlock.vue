<script setup lang="ts">
import { computed, inject } from "vue";

import { candidateFacts } from "../../labels";
import { cleanDisplayTitle } from "../../titles";
import { bindActionLabel } from "./helpers";
import LibraryBlock from "./LibraryBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  busy,
  identify,
  manual,
  problemFilms,
  problemSeries,
  regroup,
  unrecognizedSummary,
  unrecognizedCount,
  applyFolder,
  searchManual,
} = inject(LIBRARY_PAGE_KEY)!;

const unmatchedGroups = computed(() =>
  [...problemSeries.value, ...problemFilms.value].filter((row) => row.problem === "unmatched"),
);
</script>

<template>
  <LibraryBlock
    block-id="unrecognized"
    title="Dossiers non reconnus"
    :summary="unrecognizedSummary"
    :count="unrecognizedCount"
    :visible="unrecognizedCount > 0"
    data-library-section="unrecognized"
  >
    <article v-for="group in unmatchedGroups" :key="group.key" class="stack">
      <strong>{{ cleanDisplayTitle(group.title) }}</strong>
      <p class="actions">
        <button type="button" class="primary" :disabled="busy" @click="identify(group.folders[0])">Identifier</button>
      </p>
      <div
        v-if="manual !== null && group.folders.some((folder) => folder.path === manual!.path)"
        class="manual-panel"
      >
        <template v-if="manual">
        <h3>Identification manuelle</h3>
        <form class="inline" @submit.prevent="searchManual">
          <label>
            <span>Nom sur TMDB</span>
            <input v-model="manual.query" minlength="2" />
          </label>
          <label>
            <span>Type</span>
            <select v-model="manual.type">
              <option value="series">Série</option>
              <option value="film">Film</option>
            </select>
          </label>
          <button type="submit" class="primary" :disabled="manual.searching">Chercher</button>
        </form>
        <ul v-if="manual.results.length" class="entry-list">
          <li v-for="hit in manual.results" :key="`${hit.media_type}-${hit.tmdb_id}`">
            <span class="entry-copy">
              <strong>{{ hit.title }}</strong>
              <span class="hint">{{ candidateFacts(hit) }}</span>
            </span>
            <button
              type="button"
              class="primary"
              :disabled="busy"
              @click="applyFolder(group.folders[0], hit.tmdb_id, hit.media_type)"
            >
              {{ bindActionLabel(hit.title, hit.year, true) }}
            </button>
          </li>
        </ul>
        </template>
      </div>
    </article>
    <p v-if="regroup?.unmatched.length" class="hint">Sans fiche suivie : {{ regroup.unmatched.join(" · ") }}</p>
  </LibraryBlock>
</template>