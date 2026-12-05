<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";

import ActionMenuRichEntry from "./ActionMenuRichEntry.vue";
import { api, userFacingApiError } from "../api";
import type { HiveShareUiState } from "../hive/hiveBadges";
import { hiveRucheLabel, type HiveRucheListRow } from "../hive/hiveRucheLabel";

const props = withDefaults(
  defineProps<{
    mediaItemId: number;
    mediaId?: number | null;
    hiveEnabled: boolean;
    versionsTo?: string | null;
    /** Portée du fichier pour les libellés d’aide (film, épisode ou neutre). */
    fileScope?: "file" | "film" | "episode";
  }>(),
  { fileScope: "file" },
);

const shareHelp = computed(() => {
  if (props.fileScope === "episode") {
    return "Propose le fichier de cet épisode sur Hive.";
  }
  if (props.fileScope === "film") {
    return "Propose le fichier de ce film sur Hive.";
  }
  return "Propose ce fichier sur Hive.";
});

const keepHelpOn = computed(() => {
  if (props.fileScope === "episode") {
    return "L\u2019épisode reste hors du nettoyage automatique.";
  }
  if (props.fileScope === "film") {
    return "Le film reste hors du nettoyage automatique.";
  }
  return "Reste hors du nettoyage automatique.";
});

const keepHelpOff = computed(() => {
  if (props.fileScope === "episode") {
    return "L\u2019épisode redevient éligible au nettoyage.";
  }
  if (props.fileScope === "film") {
    return "Le film redevient éligible au nettoyage.";
  }
  return "Redevient éligible au nettoyage automatique.";
});

const emit = defineEmits<{ changed: [] }>();

const router = useRouter();
const state = ref<HiveShareUiState | null>(null);
const ruches = ref<HiveRucheListRow[]>([]);
const pickerOpen = ref(false);
const excluded = ref<Set<string>>(new Set());
const error = ref("");

const canShare = computed(() => Boolean(state.value?.has_file && !state.value?.pull_only));

async function load() {
  if (!props.hiveEnabled) {
    state.value = null;
    return;
  }
  try {
    state.value = await api<HiveShareUiState>(`/api/v1/hive/items/${props.mediaItemId}/sharing`);
    ruches.value = await api<HiveRucheListRow[]>("/api/v1/hive/ruches");
    excluded.value = new Set(state.value?.excluded_ruche_ids ?? []);
  } catch {
    state.value = null;
  }
}

onMounted(load);
watch(
  () => props.mediaItemId,
  () => void load(),
);

async function patchSharing(body: { exclude_all: boolean; excluded_ruche_ids: string[] }) {
  await api(`/api/v1/hive/items/${props.mediaItemId}/sharing`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  await load();
  emit("changed");
}

async function shareAll() {
  try {
    await patchSharing({ exclude_all: false, excluded_ruche_ids: [] });
  } catch (err) {
    error.value = userFacingApiError(err, "Partage impossible.");
  }
}

async function unshareAll() {
  try {
    await patchSharing({ exclude_all: true, excluded_ruche_ids: [] });
  } catch (err) {
    error.value = userFacingApiError(err, "Impossible d’arrêter le partage.");
  }
}

function openRuchePicker() {
  pickerOpen.value = true;
}

async function applyRuches() {
  pickerOpen.value = false;
  try {
    await patchSharing({ exclude_all: false, excluded_ruche_ids: [...excluded.value] });
  } catch (err) {
    error.value = userFacingApiError(err, "Choix de ruches impossible.");
  }
}

function setRucheShare(rucheId: string, shareInRuche: boolean) {
  const next = new Set(excluded.value);
  if (shareInRuche) {
    next.delete(rucheId);
  } else {
    next.add(rucheId);
  }
  excluded.value = next;
}

async function toggleKeep() {
  if (!state.value) {
    return;
  }
  const next = !state.value.keep;
  try {
    await api(`/api/v1/items/${props.mediaItemId}`, { method: "PATCH", body: JSON.stringify({ keep: next }) });
    await load();
    emit("changed");
  } catch (err) {
    error.value = userFacingApiError(err, "Garder impossible.");
  }
}

function openVersions() {
  if (props.versionsTo) {
    void router.push(props.versionsTo);
    return;
  }
  if (props.mediaId) {
    void router.push({ path: `/medias/${props.mediaId}`, query: { reglages: "ouverts" } });
  }
}
</script>

<template>
  <template v-if="hiveEnabled && state">
    <ActionMenuRichEntry
      v-if="canShare && (state.exclude_all || !state.shared)"
      icon="link"
      icon-label="Partager"
      title="Partager"
      :description="shareHelp"
      @click="shareAll"
    />
    <ActionMenuRichEntry
      v-if="canShare && state.shared && !state.exclude_all"
      icon="hide"
      icon-label="Ne plus partager"
      title="Ne plus partager"
      description="Retire l'annonce de partage sur cette instance."
      danger
      @click="unshareAll"
    />
    <ActionMenuRichEntry
      v-if="canShare"
      icon="gear"
      icon-label="Choisir les ruches"
      title="Choisir les ruches…"
      description="Limite le partage à certaines ruches."
      @click.stop="openRuchePicker"
    />
    <ActionMenuRichEntry
      icon="followed"
      :icon-label="state.keep ? 'Ne plus garder' : 'Garder'"
      :title="state.keep ? 'Ne plus garder' : 'Garder'"
      :description="state.keep ? keepHelpOff : keepHelpOn"
      @click="toggleKeep"
    />
    <ActionMenuRichEntry
      icon="file"
      icon-label="Versions"
      title="Versions"
      description="Ouvre les réglages des profils et fichiers."
      @click="openVersions"
    />
    <p v-if="error" class="hint" role="alert">{{ error }}</p>
  </template>

  <Teleport to="body">
    <div
      v-if="pickerOpen"
      class="hive-picker-backdrop"
      role="presentation"
      @click.self="pickerOpen = false"
    >
      <div
        class="hive-picker panel dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="hive-picker-title"
        @click.stop
      >
        <h3 id="hive-picker-title">Choisir les ruches</h3>
        <p class="hint">Décochez une ruche pour ne plus y partager cette fiche.</p>
        <div class="hive-picker-scroll">
          <ul class="hive-picker-list">
            <li v-for="r in ruches" :key="r.ruche_id_hex">
              <label class="hive-picker-row switch-line">
                <span>{{ hiveRucheLabel(r) }}</span>
                <span class="switch switch-small">
                  <input
                    type="checkbox"
                    :checked="!excluded.has(r.ruche_id_hex)"
                    @change="setRucheShare(r.ruche_id_hex, ($event.target as HTMLInputElement).checked)"
                  />
                  <span class="switch-ui" aria-hidden="true"></span>
                </span>
              </label>
            </li>
          </ul>
        </div>
        <div class="hive-picker-actions row">
          <button type="button" class="btn primary" @click="applyRuches">Appliquer</button>
          <button type="button" class="btn" @click="pickerOpen = false">Annuler</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.hive-picker-backdrop {
  position: fixed;
  inset: 0;
  z-index: 2500;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: rgb(0 0 0 / 55%);
}

.hive-picker {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  max-height: min(85vh, 32rem);
  width: min(440px, 100%);
  background: var(--card);
  border: 1px solid rgb(231 230 227 / 8%);
  box-shadow: 0 14px 36px rgb(0 0 0 / 50%);
}

.hive-picker-scroll {
  flex: 1 1 auto;
  min-height: 0;
  max-height: min(50vh, 20rem);
  overflow-y: auto;
  margin: 0 -0.25rem;
  padding: 0 0.25rem;
}

.hive-picker-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.hive-picker-row {
  align-items: center;
  gap: 0.5rem;
  padding: 0.35rem 0;
}

.hive-picker-actions {
  flex-shrink: 0;
  justify-content: flex-end;
  gap: 0.5rem;
  padding-top: 0.25rem;
  border-top: 1px solid rgb(231 230 227 / 10%);
}
</style>
