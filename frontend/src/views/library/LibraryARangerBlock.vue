<script setup lang="ts">
import { computed, inject } from "vue";

import { formatBytes } from "../../diskFormat";
import { cleanDisplayTitle } from "../../titles";
import TmdbPosterImg from "../../components/TmdbPosterImg.vue";
import StatusIcon from "../../components/StatusIcon.vue";
import { mediaKind, tmdbPage } from "../../labels";
import {
  actionButtonLabel,
  causeLabel,
  type ARangerFilter,
} from "./aRangerModel";
import LibraryBlock from "./LibraryBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";
import { fileApplyLabel, fileMoves, openMoves, trashMoves } from "./helpers";

const {
  aRangerFilter,
  aRangerRows,
  aRangerSummaryText,
  applyARangerRow,
  applyRegroupBulk,
  busy,
  expandedARangerKey,
  filteredARangerRows,
  regroup,
  rowARangerResult,
  setARangerFilter,
  toggleARangerRow,
  undoARangerRow,
  aRangerRegroupableCount,
} = inject(LIBRARY_PAGE_KEY)!;

const filters = computed(() => {
  const rows = aRangerRows.value;
  const all = rows.length;
  const hors = rows.filter((row) => row.cause === "hors-norme").length;
  const doublons = rows.filter((row) => row.cause === "doublon").length;
  const mismatch = rows.filter((row) => row.cause === "mauvaise-serie").length;
  return [
    { id: "all" as ARangerFilter, label: "Tout", count: all },
    { id: "hors-norme" as ARangerFilter, label: "Hors norme", count: hors },
    { id: "doublon" as ARangerFilter, label: "Doublons", count: doublons },
    { id: "mauvaise-serie" as ARangerFilter, label: "Mauvaise série", count: mismatch },
  ].filter((row) => row.id === "all" || row.count > 0);
});
</script>

<template>
  <LibraryBlock
    block-id="a-ranger"
    title="À ranger"
    :summary="aRangerSummaryText"
    :count="aRangerRows.length"
    :visible="aRangerRows.length > 0 || Boolean(regroup)"
  >
    <p class="actions library-a-ranger-filters" data-library-a-ranger-filters>
      <button
        v-for="chip in filters"
        :key="chip.id"
        type="button"
        :class="{ active: aRangerFilter === chip.id }"
        @click="setARangerFilter(chip.id)"
      >
        {{ chip.label }} {{ chip.count }}
      </button>
      <button
        v-if="aRangerRegroupableCount"
        type="button"
        class="library-a-ranger-bulk"
        :disabled="busy"
        @click="applyRegroupBulk()"
      >
        Tout regrouper ({{ aRangerRegroupableCount }})
      </button>
    </p>
    <ul class="library-a-ranger-list entry-list" data-library-a-ranger-list>
      <li
        v-for="row in filteredARangerRows"
        :key="row.key"
        class="library-a-ranger-row"
        :class="{ expanded: expandedARangerKey === row.key, done: Boolean(rowARangerResult[row.key]) }"
        :data-library-a-ranger-row="row.key"
      >
        <template v-if="rowARangerResult[row.key]">
          <p class="library-a-ranger-result success-line">
            <span class="health-dot health-dot-ok" aria-hidden="true" />
            <strong>{{ cleanDisplayTitle(row.title) }}</strong>
            {{ rowARangerResult[row.key]?.line }}
            <button type="button" :disabled="busy" @click="undoARangerRow(row.key)">Annuler</button>
          </p>
        </template>
        <template v-else>
          <div class="library-a-ranger-row-head entry-row">
            <div class="entry-main">
              <button
                v-if="row.reviewGroup?.poster_url"
                type="button"
                class="entry-poster-button"
                @click="toggleARangerRow(row.key)"
              >
                <TmdbPosterImg class="entry-poster" :url="row.reviewGroup.poster_url" thumb />
              </button>
              <span v-else class="entry-poster entry-poster-empty" aria-hidden="true" />
              <span class="entry-copy">
                <strong>
                  {{ cleanDisplayTitle(row.title) }}
                  <template v-if="row.year"> ({{ row.year }})</template>
                </strong>
                <span class="hint">{{ row.subtext }}</span>
              </span>
            </div>
            <div class="entry-actions library-a-ranger-actions">
              <span class="library-cause-tag" :data-cause="row.cause">{{ causeLabel(row.cause) }}</span>
              <button type="button" class="library-row-action" :disabled="busy" @click="applyARangerRow(row)">
                {{ actionButtonLabel(row) }}
              </button>
              <button
                type="button"
                class="library-row-expand"
                :aria-expanded="expandedARangerKey === row.key"
                @click="toggleARangerRow(row.key)"
              >
                <span aria-hidden="true">{{ expandedARangerKey === row.key ? "⌄" : "›" }}</span>
              </button>
            </div>
          </div>
          <div v-if="expandedARangerKey === row.key" class="library-a-ranger-detail stack" data-library-a-ranger-detail>
            <template v-if="row.regroupGroup">
              <table class="library-preview-table">
                <thead>
                  <tr>
                    <th>Avant</th>
                    <th>Après</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="move in row.regroupGroup.moves.filter((m) => !m.blocked)" :key="move.src">
                    <td>
                      {{ move.original_name || move.name }}
                      <span class="hint release-name">{{ move.src }}</span>
                    </td>
                    <td>
                      <template v-if="move.action === 'trash'">
                        Corbeille
                        <span class="hint">
                          {{ formatBytes(move.size || 0) }}
                          <template v-if="move.other_size != null"> · copie gardée {{ formatBytes(move.other_size) }}</template>
                        </span>
                      </template>
                      <template v-else>{{ move.name }}</template>
                    </td>
                  </tr>
                </tbody>
              </table>
              <p class="hint">Dossier cible : {{ row.regroupGroup.canonical }}</p>
              <p class="actions">
                <button
                  type="button"
                  class="primary"
                  :disabled="busy || !openMoves(row.regroupGroup).length"
                  @click="applyARangerRow(row)"
                >
                  Regrouper cette fiche
                </button>
              </p>
            </template>
            <template v-else-if="row.reviewGroup">
              <span class="hint icon-line">
                {{ mediaKind(row.reviewGroup.media_type) }}
                <StatusIcon v-if="row.reviewGroup.duplicate" name="missing" label="Dossiers en double" />
              </span>
              <ul class="library-preview-table as-list">
                <li v-for="file in row.reviewGroup.files" :key="file.path">
                  <strong>{{ file.name }}</strong>
                  <span class="hint">{{ file.target_name || file.reason }}</span>
                </li>
              </ul>
              <p class="actions">
                <button
                  v-for="file in row.reviewGroup.files.filter((f) => !f.blocked).slice(0, 1)"
                  :key="file.path"
                  type="button"
                  class="primary"
                  :disabled="busy"
                  @click="applyARangerRow(row)"
                >
                  {{ fileApplyLabel(file) }}
                </button>
                <button
                  v-if="trashMoves(row.reviewGroup).length"
                  type="button"
                  :disabled="busy"
                  @click="applyARangerRow(row)"
                >
                  Mettre à la corbeille
                </button>
                <button
                  v-if="fileMoves(row.reviewGroup).length > 1"
                  type="button"
                  :disabled="busy"
                  @click="applyARangerRow(row)"
                >
                  Déplacer {{ fileMoves(row.reviewGroup).length }} fichiers
                </button>
              </p>
            </template>
          </div>
        </template>
      </li>
    </ul>
  </LibraryBlock>
</template>