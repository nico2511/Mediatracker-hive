<script setup lang="ts">
import { computed, inject } from "vue";

import {
  contentFilterPillLabel,
  contentPaginationWindow,
  contentPrimaryPath,
  contentRangeLabel,
  contentRowTitle,
  contentSortHint,
} from "./contentEtatHelpers";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

defineProps<{ embedded?: boolean }>();

const {
  calmFilms,
  calmSeries,
  contentFilter,
  contentPage,
  contentPageCount,
  contentQuery,
  contentSort,
  contentFilteredTotal,
  contentRangeStart,
  contentRangeEnd,
  countContentForFilter,
  pagedContentSections,
} = inject(LIBRARY_PAGE_KEY)!;

const calmAll = computed(() => [...calmFilms.value, ...calmSeries.value]);

const filterPills = computed(() =>
  (["all", "verified", "missing", "unidentified"] as const).map((key) => ({
    key,
    label: contentFilterPillLabel(key, countContentForFilter(key, calmAll.value)),
  })),
);

const paginationPages = computed(() => contentPaginationWindow(contentPage.value, contentPageCount.value));

const rangeSummary = computed(() =>
  contentRangeLabel(contentRangeStart.value, contentRangeEnd.value, contentFilteredTotal.value),
);
</script>

<template>
  <div class="stack library-content-embed" data-library-content-embedded>
    <p class="actions library-content-filters" data-library-content-filters>
      <button
        v-for="pill in filterPills"
        :key="pill.key"
        type="button"
        :class="{ active: contentFilter === pill.key }"
        :data-library-content-filter="pill.key"
        @click="contentFilter = pill.key"
      >
        {{ pill.label }}
      </button>
    </p>
    <form class="filters library-content-toolbar" data-library-content-toolbar @submit.prevent>
      <label class="library-content-search">
        <span class="visually-hidden">Recherche</span>
        <input v-model="contentQuery" type="search" placeholder="Titre ou dossier" data-library-content-search />
      </label>
      <p class="hint library-content-sort-hint">{{ contentSortHint(contentSort) }}</p>
      <label class="library-content-sort-select">
        <span class="visually-hidden">Tri</span>
        <select v-model="contentSort" aria-label="Tri">
          <option value="alpha">Alphabétique</option>
          <option value="added">Date d'ajout</option>
        </select>
      </label>
    </form>
    <ul v-if="pagedContentSections.length" class="entry-list library-content-list" data-library-content-list>
      <li v-for="group in pagedContentSections" :key="group.key" class="library-content-row">
        <span class="entry-copy">
          <strong>
            <router-link v-if="group.media_id != null" :to="`/medias/${group.media_id}`">
              {{ contentRowTitle(group) }}
            </router-link>
            <template v-else>{{ contentRowTitle(group) }}</template>
          </strong>
          <span class="hint library-content-path">{{ contentPrimaryPath(group) }}</span>
        </span>
      </li>
    </ul>
    <p v-else class="hint" data-library-content-empty>Aucun élément dans ce filtre.</p>
    <nav class="library-content-pagination" data-library-content-pagination aria-label="Pagination du contenu">
      <p class="hint library-content-pagination-summary">
        {{ rangeSummary }} · états de suivi dans la page
        <RouterLink to="/medias">Médias</RouterLink>
      </p>
      <p v-if="contentPageCount > 1" class="actions library-content-pagination-controls">
        <button type="button" :disabled="contentPage <= 1" aria-label="Page précédente" @click="contentPage -= 1">
          ‹
        </button>
        <template v-for="(page, index) in paginationPages" :key="`page-${index}-${page}`">
          <span v-if="page === 'gap'" class="hint" aria-hidden="true">…</span>
          <button
            v-else
            type="button"
            :class="{ active: page === contentPage }"
            :aria-current="page === contentPage ? 'page' : undefined"
            @click="contentPage = page"
          >
            {{ page }}
          </button>
        </template>
        <button
          type="button"
          :disabled="contentPage >= contentPageCount"
          aria-label="Page suivante"
          @click="contentPage += 1"
        >
          ›
        </button>
      </p>
    </nav>
  </div>
</template>