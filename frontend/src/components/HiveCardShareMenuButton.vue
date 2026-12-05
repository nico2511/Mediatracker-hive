<script setup lang="ts">
import { computed, ref, watch } from "vue";

import HiveSeriesShareScopeSheet from "./HiveSeriesShareScopeSheet.vue";
import StatusIcon from "./StatusIcon.vue";
import { api, userFacingApiError } from "../api";
import { formatHiveFilmCardShareResult } from "../hive/formatHiveBulkShareResult";
import type { HiveMediaSummary } from "../hive/hiveBadges";
import type { SharingScope } from "../hive/hiveEmpreintes";

const props = withDefaults(
  defineProps<{
    mediaId: number;
    mediaTitle: string;
    mediaType: string;
    hiveEnabled: boolean;
    hiveSummary?: HiveMediaSummary;
    /** Liste Médias : connu avant le résumé Hive groupé. */
    hasLocalFile?: boolean;
    serverActionsDisabled?: boolean;
    variant?: "card-menu" | "inline";
  }>(),
  { variant: "card-menu" },
);

const emit = defineEmits<{
  changed: [];
  result: [payload: { primary: string; secondary: string }];
}>();

const scope = ref<SharingScope | null>(null);
const filmItemId = ref<number | null>(null);
const busy = ref(false);
const sheetOpen = ref(false);
const scopeLoading = ref(false);
const scopeLoadError = ref(false);
const scopeTried = ref(false);

const isSeries = computed(() => props.mediaType === "series" || props.mediaType === "tv");
const noFile = computed(() => {
  if (scope.value != null) {
    return scope.value.file_count === 0;
  }
  if (props.hasLocalFile === false) {
    return true;
  }
  if (props.hasLocalFile === true) {
    return false;
  }
  if (props.hiveSummary != null) {
    return !props.hiveSummary.has_file;
  }
  return false;
});
const pullOnly = computed(() => {
  if (scope.value != null) {
    return Boolean(scope.value.pull_only);
  }
  return Boolean(props.hiveSummary?.pull_only);
});
const anyShared = computed(() => {
  if (scope.value != null) {
    return Boolean(scope.value.any_shared);
  }
  return Boolean(props.hiveSummary?.shared);
});

const menuLabel = computed(() => {
  if (scopeLoadError.value) {
    return "Partage indisponible";
  }
  if (scopeLoading.value) {
    return "Chargement du partage…";
  }
  if (noFile.value) {
    return "Partager sur Hive";
  }
  if (isSeries.value) {
    return anyShared.value ? "Ne plus partager…" : "Partager sur Hive…";
  }
  return anyShared.value ? "Ne plus partager" : "Partager sur Hive";
});

const menuHint = computed(() => {
  if (scopeLoadError.value) {
    return "Partage indisponible";
  }
  if (noFile.value) {
    return "Aucun fichier sur le disque";
  }
  if (pullOnly.value) {
    return "Mode tirage : cette instance ne publie pas vers Hive.";
  }
  return undefined;
});

const menuDisabled = computed(
  () =>
    Boolean(props.serverActionsDisabled) ||
    busy.value ||
    scopeLoading.value ||
    scopeLoadError.value ||
    noFile.value ||
    pullOnly.value ||
    (scope.value != null && !scope.value.can_act && !noFile.value),
);

async function loadScope() {
  if (!props.hiveEnabled) {
    scope.value = null;
    return;
  }
  scopeLoading.value = true;
  scopeLoadError.value = false;
  try {
    scope.value = await api<SharingScope>(`/api/v1/hive/media/${props.mediaId}/sharing-scope`);
  } catch {
    scope.value = null;
    scopeLoadError.value = true;
  } finally {
    scopeLoading.value = false;
    scopeTried.value = true;
  }
}

async function ensureScopeLoaded() {
  if (!props.hiveEnabled || scopeTried.value || scopeLoading.value) {
    return;
  }
  await loadScope();
}

async function resolveFilmItemId(): Promise<number | null> {
  if (filmItemId.value != null) {
    return filmItemId.value;
  }
  const body = await api<{
    seasons: { number: number | null; episodes: { id: number; season: number | null; episode: number | null }[] }[];
  }>(`/api/v1/media/${props.mediaId}/items`);
  for (const group of body.seasons ?? []) {
    for (const ep of group.episodes ?? []) {
      if (group.number == null && ep.season == null && ep.episode == null) {
        filmItemId.value = ep.id;
        return ep.id;
      }
    }
  }
  const first = body.seasons?.[0]?.episodes?.[0];
  if (first?.id != null) {
    filmItemId.value = first.id;
    return first.id;
  }
  return null;
}

async function toggleFilmShare() {
  const excludeAll = anyShared.value;
  busy.value = true;
  try {
    const itemId = await resolveFilmItemId();
    if (itemId == null) {
      emit("result", { primary: "Aucun fichier sur le disque.", secondary: "" });
      return;
    }
    await api(`/api/v1/hive/items/${itemId}/sharing`, {
      method: "PATCH",
      body: JSON.stringify({ exclude_all: excludeAll, excluded_ruche_ids: [] }),
    });
    await loadScope();
    emit("result", formatHiveFilmCardShareResult(!excludeAll));
    emit("changed");
  } catch (err) {
    emit("result", {
      primary: userFacingApiError(err, excludeAll ? "Impossible d’arrêter le partage." : "Partage impossible."),
      secondary: "",
    });
  } finally {
    busy.value = false;
  }
}

async function onMenuClick() {
  if (menuDisabled.value) {
    return;
  }
  await ensureScopeLoaded();
  if (scopeLoadError.value || menuDisabled.value) {
    return;
  }
  if (isSeries.value) {
    sheetOpen.value = true;
    return;
  }
  await toggleFilmShare();
}

function onSheetDone(payload: { primary: string; secondary: string }) {
  emit("result", payload);
  void loadScope().then(() => emit("changed"));
}

function resetScopeState() {
  scope.value = null;
  scopeTried.value = false;
  filmItemId.value = null;
  scopeLoadError.value = false;
  scopeLoading.value = false;
  sheetOpen.value = false;
}

watch(
  () => props.mediaId,
  (next, prev) => {
    if (prev != null && next !== prev) {
      resetScopeState();
    }
  },
);
</script>

<template>
  <template v-if="hiveEnabled">
    <p v-if="variant === 'card-menu'" class="card-actions hive-card-share-action">
      <button
        type="button"
        class="icon-button"
        :disabled="menuDisabled"
        :title="menuHint"
        :aria-label="menuLabel"
        :aria-busy="scopeLoading || busy"
        @click.stop="onMenuClick"
      >
        <StatusIcon v-if="scopeLoading" name="progress" spin :label="menuLabel" />
        <StatusIcon
          v-else
          :name="anyShared && !noFile && !scopeLoadError ? 'hide' : 'link'"
          :label="menuLabel"
        />
      </button>
    </p>
    <button
      v-else
      type="button"
      class="button"
      :disabled="menuDisabled"
      :title="menuHint"
      :aria-busy="scopeLoading || busy"
      @click.stop="onMenuClick"
    >
      {{ menuLabel }}
    </button>
    <HiveSeriesShareScopeSheet
      v-if="isSeries"
      :open="sheetOpen"
      :media-id="mediaId"
      :media-title="mediaTitle"
      @close="sheetOpen = false"
      @done="onSheetDone"
    />
  </template>
</template>