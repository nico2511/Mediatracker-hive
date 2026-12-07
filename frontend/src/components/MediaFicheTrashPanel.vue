<script setup lang="ts">
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";

import { api, userFacingApiError } from "../api";
import { mediaKind } from "../labels";
import MediaFicheTrashRestorePreview, {
  type FicheRestorePreview,
} from "./MediaFicheTrashRestorePreview.vue";
import { formatParis } from "../time";
import { tmdbPosterSrc } from "../tmdbImages";

export type WillReturnRow = { label: string; value: string };

export type MediaFicheTrashItem = {
  loser_id: number;
  keeper_id: number;
  trashed_at: string;
  origin_label: string;
  restore_blocked: boolean;
  restore_blocked_reason: string | null;
  loser: { id: number; title: string; year: number | null; type: string; poster_url: string | null };
  keeper: { id: number; title: string; trashed_at: string | null } | null;
  will_return: WillReturnRow[];
};

const emit = defineEmits<{ countChange: [number] }>();

const loading = ref(false);
const error = ref("");
const message = ref("");
const items = ref<MediaFicheTrashItem[]>([]);
const previewBusy = ref(false);
const preview = ref<FicheRestorePreview | null>(null);
const activeItem = ref<MediaFicheTrashItem | null>(null);
const expandedLoserId = ref<number | null>(null);

function posterStyle(url: string | null | undefined): Record<string, string> | undefined {
  const src = tmdbPosterSrc(url ?? null);
  return src ? { backgroundImage: `url(${src})` } : undefined;
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const body = await api<{ items: MediaFicheTrashItem[]; count: number }>("/api/v1/media/duplicates/trash");
    items.value = body.items;
    emit("countChange", body.count ?? body.items.length);
    if (expandedLoserId.value !== null && !body.items.some((row) => row.loser_id === expandedLoserId.value)) {
      expandedLoserId.value = null;
      preview.value = null;
      activeItem.value = null;
    }
  } catch (err) {
    error.value = userFacingApiError(err, "Chargement des fiches en corbeille impossible.");
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void load();
});

function closePreview() {
  expandedLoserId.value = null;
  preview.value = null;
  activeItem.value = null;
}

async function openRestore(item: MediaFicheTrashItem) {
  if (expandedLoserId.value === item.loser_id) {
    closePreview();
    return;
  }
  activeItem.value = item;
  expandedLoserId.value = item.loser_id;
  previewBusy.value = true;
  error.value = "";
  preview.value = null;
  try {
    preview.value = await api<FicheRestorePreview>(
      `/api/v1/media/duplicates/trash/${item.loser_id}/restore-preview`,
    );
  } catch (err) {
    error.value = userFacingApiError(err, "Aperçu de rétablissement impossible.");
    closePreview();
  } finally {
    previewBusy.value = false;
  }
}

async function confirmRestore() {
  const item = activeItem.value;
  if (!item || preview.value?.restore_blocked) {
    return;
  }
  previewBusy.value = true;
  try {
    await api(`/api/v1/media/duplicates/${item.loser_id}/restore`, { method: "POST" });
    closePreview();
    message.value = `Fiche « ${item.loser.title} » rétablie.`;
    await load();
  } catch (err) {
    error.value = userFacingApiError(err, "Rétablissement impossible.");
  } finally {
    previewBusy.value = false;
  }
}

defineExpose({ reload: load });
</script>

<template>
  <div class="media-fiche-trash-panel" data-testid="media-fiche-trash-panel">
    <p v-if="message" class="hint settings-saved">{{ message }}</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="hint">Chargement…</p>

    <div v-else-if="!items.length" class="media-fiche-trash-empty" data-testid="media-fiche-trash-empty">
      <div class="media-fiche-trash-empty-icon" aria-hidden="true">
        <svg width="40" height="40" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path
            d="M9 3h6l1 2h4v2H4V5h4l1-2zm1 7h2v9h-2v-9zm4 0h2v9h-2v-9zM7 10h2v9H7v-9z"
            fill="currentColor"
            opacity="0.55"
          />
        </svg>
      </div>
      <h3 class="media-fiche-trash-empty-title">Aucune fiche dans la corbeille</h3>
      <p class="hint media-fiche-trash-empty-lead">
        Les fiches mises de côté depuis la détection de doublons apparaîtront ici. Vous pourrez les restaurer
        à tout moment.
      </p>
    </div>

    <div v-else class="media-fiche-trash-grid">
      <article
        v-for="item in items"
        :key="item.loser_id"
        class="media-fiche-trash-card panel"
        data-testid="media-fiche-trash-card"
      >
        <div class="media-fiche-trash-card-layout">
          <div class="media-fiche-trash-card-main">
            <div
              class="media-fiche-trash-poster"
              :style="posterStyle(item.loser.poster_url)"
              :class="{ 'media-fiche-trash-poster--empty': !item.loser.poster_url }"
            />
            <div class="media-fiche-trash-card-text">
              <h3>{{ item.loser.title }}</h3>
              <p class="hint">
                {{ item.loser.year ?? "?" }} · {{ mediaKind(item.loser.type) }} · {{ item.origin_label }}
              </p>
              <p class="hint">Mis en corbeille le {{ formatParis(item.trashed_at) }}</p>
              <p v-if="item.keeper" class="hint">
                Fiche conservée :
                <RouterLink :to="`/medias/${item.keeper.id}`">{{ item.keeper.title }}</RouterLink>
              </p>
              <p v-if="item.restore_blocked && item.restore_blocked_reason" class="error">
                {{ item.restore_blocked_reason }}
              </p>
              <button
                type="button"
                class="btn secondary media-fiche-trash-restore-btn"
                :disabled="item.restore_blocked || previewBusy"
                @click="openRestore(item)"
              >
                Restaurer
              </button>
            </div>
          </div>
          <div class="media-fiche-trash-will-return">
            <strong>Ce qui reviendra</strong>
            <dl class="media-fiche-trash-will-return-dl">
              <div v-for="(row, idx) in item.will_return" :key="idx" class="media-fiche-trash-will-return-row">
                <dt>{{ row.label }}</dt>
                <dd>{{ row.value }}</dd>
              </div>
            </dl>
          </div>
        </div>
        <MediaFicheTrashRestorePreview
          v-if="expandedLoserId === item.loser_id"
          :busy="previewBusy"
          :preview="preview"
          @cancel="closePreview"
          @confirm="confirmRestore"
        />
      </article>
    </div>
  </div>
</template>

<style scoped>
.media-fiche-trash-grid {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  width: 100%;
}
.media-fiche-trash-card {
  padding: var(--space-4);
  width: 100%;
}
.media-fiche-trash-card-layout {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  width: 100%;
}
@media (min-width: 900px) {
  .media-fiche-trash-card-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: var(--space-5);
    align-items: start;
  }
}
.media-fiche-trash-card-main {
  display: flex;
  gap: var(--space-3);
  align-items: flex-start;
}
.media-fiche-trash-card-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.media-fiche-trash-poster {
  width: 92px;
  flex-shrink: 0;
  aspect-ratio: 2 / 3;
  border-radius: var(--radius-sm);
  background: var(--line) center / cover no-repeat;
}
.media-fiche-trash-poster--empty {
  background-color: color-mix(in srgb, var(--line) 40%, var(--card));
}
.media-fiche-trash-will-return-dl {
  margin: var(--space-2) 0 0;
  display: grid;
  gap: var(--space-2);
}
.media-fiche-trash-will-return-row {
  display: grid;
  grid-template-columns: minmax(8rem, 11rem) 1fr;
  gap: var(--space-2);
  align-items: baseline;
}
.media-fiche-trash-will-return-row dt {
  margin: 0;
  font-size: 0.9rem;
  color: var(--muted);
}
.media-fiche-trash-will-return-row dd {
  margin: 0;
  font-weight: 500;
}
.media-fiche-trash-restore-btn {
  width: 100%;
  margin-top: var(--space-1);
}
@media (min-width: 900px) {
  .media-fiche-trash-restore-btn {
    width: auto;
    align-self: flex-start;
  }
}
.media-fiche-trash-empty {
  text-align: center;
  padding: var(--space-6) var(--space-3);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-2);
}
.media-fiche-trash-empty-icon {
  color: var(--muted);
}
.media-fiche-trash-empty-title {
  margin: 0;
  font-size: 1.05rem;
}
.media-fiche-trash-empty-lead {
  max-width: 28rem;
  margin: 0;
}
</style>