<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { api, userFacingApiError } from "../api";
import type { HiveShareUiState } from "../hive/hiveBadges";
import { formatHiveSeriesScopeRecap } from "../hive/formatHiveBulkShareResult";
import {
  buildScopeSeasons,
  diffSharedSetsForMode,
  initialSharedItemIds,
  inferInitialScopeMode,
  itemIsShared,
  selectedIdsForMode,
  type HiveScopeMode,
  type ScopeEpisodeInput,
} from "../hive/hiveSeriesShareScope";
import type { SharingScope } from "../hive/hiveEmpreintes";

const props = defineProps<{
  open: boolean;
  mediaId: number;
  mediaTitle: string;
}>();

const emit = defineEmits<{
  close: [];
  done: [recap: { primary: string; secondary: string }];
}>();

interface ItemsResponse {
  seasons: {
    number: number | null;
    episodes: ScopeEpisodeInput[];
  }[];
}

const loading = ref(false);
const busy = ref(false);
const error = ref("");
const scope = ref<SharingScope | null>(null);
const seasons = ref<ReturnType<typeof buildScopeSeasons>>([]);
const shareStates = ref<Record<number, HiveShareUiState>>({});
const initialShared = ref<Set<number>>(new Set());
const mode = ref<HiveScopeMode>("series");
const seasonPick = ref<number | null>(null);
const episodePick = ref<Set<number>>(new Set());
const seriesChecked = ref(true);

const onDiskCount = computed(() => seasons.value.reduce((acc, s) => acc + s.episodes.length, 0));
const hadSharing = computed(() => initialShared.value.size > 0);

const targetShared = computed(() => {
  if (mode.value === "series") {
    return seriesChecked.value
      ? selectedIdsForMode("series", seasons.value, null, episodePick.value)
      : new Set<number>();
  }
  if (mode.value === "season") {
    return selectedIdsForMode("season", seasons.value, seasonPick.value, episodePick.value);
  }
  return selectedIdsForMode("episodes", seasons.value, seasonPick.value, episodePick.value);
});

const diff = computed(() =>
  diffSharedSetsForMode(mode.value, seasons.value, seasonPick.value, initialShared.value, targetShared.value),
);

const submitLabel = computed(() => {
  if (!hadSharing.value) {
    const n = targetShared.value.size;
    return n ? `Partager ${n} fichier${n > 1 ? "s" : ""}` : "Partager";
  }
  return "Mettre à jour le partage";
});

const recapHint = computed(() => {
  const { toShare, toUnshare } = diff.value;
  if (!hadSharing.value || (!toShare.length && !toUnshare.length)) {
    return "";
  }
  return formatHiveSeriesScopeRecap(toShare.length, toUnshare.length);
});

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [scopeOut, itemsBody] = await Promise.all([
      api<SharingScope>(`/api/v1/hive/media/${props.mediaId}/sharing-scope`),
      api<ItemsResponse>(`/api/v1/media/${props.mediaId}/items`),
    ]);
    scope.value = scopeOut;
    const flat: ScopeEpisodeInput[] = [];
    for (const group of itemsBody.seasons ?? []) {
      for (const ep of group.episodes ?? []) {
        flat.push(ep);
      }
    }
    seasons.value = buildScopeSeasons(flat);
    const onDiskIds = seasons.value.flatMap((s) => s.episodes.map((e) => e.id));
    if (!onDiskIds.length) {
      shareStates.value = {};
      initialShared.value = new Set();
      return;
    }
    const batch = await api<(HiveShareUiState & { media_item_id: number })[]>(
      `/api/v1/hive/items/sharing?ids=${onDiskIds.join(",")}`,
    );
    const states: Record<number, HiveShareUiState> = {};
    for (const row of batch) {
      states[row.media_item_id] = row;
    }
    shareStates.value = states;
    const shared = initialSharedItemIds(onDiskIds, states);
    initialShared.value = shared;
    const inferred = inferInitialScopeMode(seasons.value, shared);
    mode.value = inferred.mode;
    seasonPick.value = inferred.season ?? seasons.value[0]?.number ?? null;
    episodePick.value = new Set(shared);
    seriesChecked.value = shared.size > 0 && onDiskIds.every((id) => shared.has(id));
  } catch (err) {
    error.value = userFacingApiError(err, "Impossible de charger le partage.");
    seasons.value = [];
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.open, props.mediaId] as const,
  ([open]) => {
    if (open) {
      void load();
    }
  },
  { immediate: true },
);

watch(mode, (next) => {
  if (next === "season" && seasonPick.value == null) {
    seasonPick.value = seasons.value[0]?.number ?? null;
  }
  if (next === "episodes" && !episodePick.value.size && initialShared.value.size) {
    episodePick.value = new Set(initialShared.value);
  }
});

function close() {
  if (!busy.value) {
    emit("close");
  }
}

async function patchItem(itemId: number, excludeAll: boolean) {
  await api(`/api/v1/hive/items/${itemId}/sharing`, {
    method: "PATCH",
    body: JSON.stringify({ exclude_all: excludeAll, excluded_ruche_ids: [] }),
  });
}

async function patchMediaScope(excludeAll: boolean) {
  await api(`/api/v1/hive/media/${props.mediaId}/sharing`, {
    method: "PATCH",
    body: JSON.stringify({ exclude_all: excludeAll, excluded_ruche_ids: [] }),
  });
}

async function patchSeasonScope(season: number, excludeAll: boolean) {
  await api(`/api/v1/hive/media/${props.mediaId}/seasons/${season}/sharing`, {
    method: "PATCH",
    body: JSON.stringify({ exclude_all: excludeAll, excluded_ruche_ids: [] }),
  });
}

async function submit() {
  const { toShare, toUnshare } = diff.value;
  if (!toShare.length && !toUnshare.length) {
    close();
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    const allOnDisk = seasons.value.flatMap((s) => s.episodes.map((e) => e.id));
    const target = targetShared.value;
    const canMediaPatch =
      mode.value === "series" &&
      ((toShare.length && !toUnshare.length && target.size === allOnDisk.length) ||
        (!toShare.length && toUnshare.length && !target.size));
    const seasonRows = seasons.value.find((s) => s.number === seasonPick.value);
    const canSeasonPatch =
      mode.value === "season" &&
      seasonRows &&
      ((toShare.length && !toUnshare.length && target.size === seasonRows.episodes.length) ||
        (!toShare.length && toUnshare.length && !target.size));

    if (canMediaPatch && !target.size) {
      await patchMediaScope(true);
    } else if (canMediaPatch && target.size) {
      await patchMediaScope(false);
    } else if (canSeasonPatch && seasonPick.value != null && !target.size) {
      await patchSeasonScope(seasonPick.value, true);
    } else if (canSeasonPatch && seasonPick.value != null && target.size) {
      await patchSeasonScope(seasonPick.value, false);
    } else {
      let okCount = 0;
      let failCount = 0;
      for (const id of toUnshare) {
        try {
          await patchItem(id, true);
          okCount += 1;
        } catch {
          failCount += 1;
        }
      }
      for (const id of toShare) {
        try {
          await patchItem(id, false);
          okCount += 1;
        } catch {
          failCount += 1;
        }
      }
      if (failCount > 0) {
        await load();
        const bilan =
          okCount > 0
            ? `${okCount} réussi${okCount > 1 ? "s" : ""}, ${failCount} en échec.`
            : `${failCount} en échec.`;
        emit("done", {
          primary: bilan,
          secondary: "Pour les séries, seuls les épisodes présents sur disque ont été pris en compte.",
        });
        emit("close");
        return;
      }
    }
    const primary = formatHiveSeriesScopeRecap(toShare.length, toUnshare.length);
    const suffix = primary ? `${primary}.` : "Partage mis à jour.";
    emit("done", {
      primary: suffix,
      secondary: "Pour les séries, seuls les épisodes présents sur disque ont été pris en compte.",
    });
    emit("close");
  } catch (err) {
    error.value = userFacingApiError(err, "Partage impossible.");
  } finally {
    busy.value = false;
  }
}

function toggleEpisode(id: number, checked: boolean) {
  const next = new Set(episodePick.value);
  if (checked) {
    next.add(id);
  } else {
    next.delete(id);
  }
  episodePick.value = next;
}

function seasonShareState(seasonNumber: number): "all" | "some" | "none" {
  const row = seasons.value.find((s) => s.number === seasonNumber);
  if (!row?.episodes.length) {
    return "none";
  }
  let shared = 0;
  for (const ep of row.episodes) {
    if (episodePick.value.has(ep.id) || itemIsShared(shareStates.value[ep.id])) {
      shared += 1;
    }
  }
  if (!shared) {
    return "none";
  }
  return shared === row.episodes.length ? "all" : "some";
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="dialog-backdrop" role="presentation" @click.self="close">
      <form
        class="panel dialog hive-scope-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="hive-scope-title"
        @submit.prevent="submit"
      >
        <h2 id="hive-scope-title">Partage Hive — {{ mediaTitle }}</h2>
        <p v-if="loading" class="hint">Chargement…</p>
        <p v-else-if="error" class="error" role="alert">{{ error }}</p>
        <template v-else-if="scope">
          <p v-if="scope.message && !scope.can_act" class="hint">{{ scope.message }}</p>
          <p v-else-if="!onDiskCount" class="hint">Aucun fichier sur le disque.</p>
          <template v-else>
            <fieldset class="hive-scope-modes">
              <legend>Portée</legend>
              <label class="check">
                <input v-model="mode" type="radio" value="series" />
                <span>Toute la série ({{ onDiskCount }} fichier{{ onDiskCount > 1 ? "s" : "" }})</span>
              </label>
              <label v-if="mode === 'series'" class="check hive-scope-series-toggle">
                <input v-model="seriesChecked" type="checkbox" />
                <span>Partager tous les fichiers sur disque</span>
              </label>
              <label class="check">
                <input v-model="mode" type="radio" value="season" />
                <span>Une saison</span>
              </label>
              <div v-if="mode === 'season'" class="hive-scope-season-pick">
                <label class="hive-scope-select">
                  <span class="sr-only">Saison</span>
                  <select v-model.number="seasonPick">
                    <option v-for="season in seasons" :key="season.number" :value="season.number">
                      {{ season.label }} ({{ season.episodes.length }})
                    </option>
                  </select>
                </label>
                <p class="hint">
                  {{
                    seasonPick != null && seasonShareState(seasonPick) === "all"
                      ? "Tous les épisodes de la saison seront partagés."
                      : "Seule la saison choisie sera modifiée."
                  }}
                </p>
              </div>
              <label class="check">
                <input v-model="mode" type="radio" value="episodes" />
                <span>Épisodes choisis</span>
              </label>
            </fieldset>
            <div v-if="mode === 'episodes'" class="hive-scope-episodes">
              <template v-for="season in seasons" :key="season.number">
                <h3 class="hive-scope-season-title">{{ season.label }}</h3>
                <div class="hive-scope-episode-grid">
                  <label v-for="ep in season.episodes" :key="ep.id" class="check">
                    <input
                      type="checkbox"
                      :checked="episodePick.has(ep.id)"
                      @change="toggleEpisode(ep.id, ($event.target as HTMLInputElement).checked)"
                    />
                    <span>{{ ep.label }}</span>
                  </label>
                </div>
              </template>
            </div>
            <p v-if="recapHint" class="hint">{{ recapHint }}</p>
          </template>
          <p class="actions">
            <button type="button" :disabled="busy" @click="close">Annuler</button>
            <button
              type="submit"
              class="primary"
              :disabled="busy || loading || !scope.can_act || !onDiskCount || (!diff.toShare.length && !diff.toUnshare.length && hadSharing)"
            >
              {{ busy ? "En cours…" : submitLabel }}
            </button>
          </p>
        </template>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.hive-scope-sheet {
  width: min(520px, 100%);
  max-height: min(90vh, 720px);
  overflow: auto;
}
.hive-scope-modes {
  border: 0;
  margin: 0 0 0.75rem;
  padding: 0;
}
.hive-scope-modes legend {
  font-weight: 600;
  margin-bottom: 0.5rem;
}
.hive-scope-modes .check {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  margin: 0.35rem 0;
}
.hive-scope-series-toggle {
  margin-left: 1.25rem;
}
.hive-scope-season-pick {
  margin: 0.35rem 0 0.5rem 1.25rem;
}
.hive-scope-select select {
  width: 100%;
  max-width: 18rem;
}
.hive-scope-episodes {
  margin-bottom: 0.75rem;
}
.hive-scope-season-title {
  margin: 0.75rem 0 0.35rem;
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--muted, #9ca3af);
}
.hive-scope-episode-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(6.5rem, 1fr));
  gap: 0.35rem 0.75rem;
}
</style>