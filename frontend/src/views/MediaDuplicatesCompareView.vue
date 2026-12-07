<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { api, userFacingApiError } from "../api";
import MediaDuplicatesPreviewDialog from "../components/MediaDuplicatesPreviewDialog.vue";
import { mediaKind } from "../labels";
import { mediaOriginLabel } from "../tmdbIdentify/originLabel";
import type { DuplicateCompareOut, DuplicatePreviewOut } from "../mediaDuplicates/types";
import { tmdbPosterSrc } from "../tmdbImages";

const route = useRoute();
const router = useRouter();
const loading = ref(false);
const error = ref("");
const compare = ref<DuplicateCompareOut | null>(null);
const previewOpen = ref(false);
const preview = ref<DuplicatePreviewOut | null>(null);
const busy = ref(false);
const keeperSide = ref<"left" | "right">("left");
const note = ref("");

const leftId = computed(() => Number(route.query.gauche));
const rightId = computed(() => Number(route.query.droite));

const keeperLabel = computed(() => {
  const row = keeperSide.value === "left" ? compare.value?.left : compare.value?.right;
  return row ? `${row.title} (#${row.id})` : "";
});

const loserLabel = computed(() => {
  const row = keeperSide.value === "left" ? compare.value?.right : compare.value?.left;
  return row ? `${row.title} (#${row.id})` : "";
});

async function loadCompare() {
  if (!leftId.value || !rightId.value) {
    error.value = "Paire invalide.";
    return;
  }
  loading.value = true;
  error.value = "";
  try {
    compare.value = await api<DuplicateCompareOut>(
      `/api/v1/media/duplicates/compare?left_id=${leftId.value}&right_id=${rightId.value}`,
    );
  } catch (err) {
    error.value = userFacingApiError(err, "Comparaison impossible.");
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadCompare();
});

watch(() => [route.query.gauche, route.query.droite], () => void loadCompare());

async function dismissPair() {
  if (!compare.value) {
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    await api("/api/v1/media/duplicates/dismiss", {
      method: "POST",
      body: JSON.stringify({
        media_id_a: compare.value.left.id,
        media_id_b: compare.value.right.id,
      }),
    });
    note.value = "Paire conservée : elle ne réapparaîtra plus dans les doublons.";
    setTimeout(() => void router.push({ path: "/medias", query: { origine: "duplicates" } }), 600);
  } catch (err) {
    error.value = userFacingApiError(err, "Action impossible.");
  } finally {
    busy.value = false;
  }
}

async function openPreview(side: "left" | "right") {
  if (!compare.value) {
    return;
  }
  keeperSide.value = side;
  const keeperId = side === "left" ? compare.value.left.id : compare.value.right.id;
  const loserId = side === "left" ? compare.value.right.id : compare.value.left.id;
  busy.value = true;
  try {
    preview.value = await api<DuplicatePreviewOut>("/api/v1/media/duplicates/preview", {
      method: "POST",
      body: JSON.stringify({ keeper_id: keeperId, loser_id: loserId }),
    });
    previewOpen.value = true;
  } catch (err) {
    error.value = userFacingApiError(err, "Aperçu impossible.");
  } finally {
    busy.value = false;
  }
}

async function confirmTrash() {
  if (!compare.value || !preview.value) {
    return;
  }
  const keeperId = keeperSide.value === "left" ? compare.value.left.id : compare.value.right.id;
  const loserId = keeperSide.value === "left" ? compare.value.right.id : compare.value.left.id;
  busy.value = true;
  try {
    await api("/api/v1/media/duplicates/trash", {
      method: "POST",
      body: JSON.stringify({ keeper_id: keeperId, loser_id: loserId, confirm: "TRASH" }),
    });
    previewOpen.value = false;
    note.value = "Fiche mise en corbeille doublons ; fichiers reportés sur la fiche gardée.";
    setTimeout(() => void router.push({ path: "/medias", query: { origine: "duplicates" } }), 800);
  } catch (err) {
    error.value = userFacingApiError(err, "Corbeille impossible.");
  } finally {
    busy.value = false;
  }
}

function posterStyle(url: string | null | undefined): Record<string, string> | undefined {
  const src = tmdbPosterSrc(url ?? null);
  return src ? { backgroundImage: `url(${src})` } : undefined;
}

function sideCard(side: DuplicateCompareOut["left"]) {
  return [
    `Origine : ${mediaOriginLabel(side.follow_origin)}`,
    side.followed ? "Suivi" : "Non suivi",
    side.tmdb_id != null ? `TMDB ${side.tmdb_id}` : "Sans TMDB",
    side.imdb_id ? `IMDb ${side.imdb_id}` : null,
    side.tvdb_id != null ? `TVDB ${side.tvdb_id}` : null,
    side.jellyfin_series_id ? `Jellyfin série ${side.jellyfin_series_id}` : null,
    `${side.file_count} fichier(s)`,
    `${side.watched_count} vu(s)`,
    side.hive_shared ? "Partage Hive actif" : "Pas de partage Hive",
    side.jellyfin_item_ids.length ? `Items Jellyfin : ${side.jellyfin_item_ids.join(", ")}` : null,
  ].filter(Boolean) as string[];
}
</script>

<template>
  <div class="media-duplicates-compare page" data-testid="media-duplicates-compare">
    <p class="actions">
      <router-link class="btn secondary" :to="{ path: '/medias', query: { origine: 'duplicates' } }">← Doublons</router-link>
    </p>
    <h1>Comparer les fiches</h1>
    <p v-if="note" class="hint">{{ note }}</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="hint">Chargement…</p>

    <div v-if="compare" class="media-duplicates-compare-grid">
      <article v-for="(side, key) in { left: compare.left, right: compare.right }" :key="key" class="panel media-duplicates-compare-card">
        <div
          class="media-duplicates-compare-poster"
          :style="posterStyle(side.poster_url)"
          :class="{ 'media-duplicates-compare-poster--empty': !side.poster_url }"
        />
        <h2>{{ side.title }}</h2>
        <p class="hint">{{ side.year ?? "?" }} · {{ mediaKind(side.type) }} · #{{ side.id }}</p>
        <ul>
          <li v-for="(line, idx) in sideCard(side)" :key="idx">{{ line }}</li>
        </ul>
        <button type="button" class="btn danger" :disabled="busy" @click="openPreview(key as 'left' | 'right')">
          Garder celle-ci, corbeille l'autre
        </button>
      </article>
    </div>

    <div v-if="compare" class="media-duplicates-compare-actions">
      <button type="button" class="btn secondary" :disabled="busy" @click="dismissPair">Garder les deux</button>
    </div>

    <MediaDuplicatesPreviewDialog
      :open="previewOpen"
      :busy="busy"
      :preview="preview"
      :keeper-label="keeperLabel"
      :loser-label="loserLabel"
      @close="previewOpen = false"
      @confirm="confirmTrash"
    />
  </div>
</template>

<style scoped>
.media-duplicates-compare-grid {
  display: grid;
  gap: var(--space-4);
  margin: var(--space-4) 0;
}
@media (min-width: 900px) {
  .media-duplicates-compare-grid {
    grid-template-columns: 1fr 1fr;
  }
}
.media-duplicates-compare-card {
  padding: var(--space-4);
  margin-top: 0;
}
.media-duplicates-compare-poster {
  width: 120px;
  aspect-ratio: 2 / 3;
  border-radius: var(--radius-sm);
  background: var(--line) center / cover no-repeat;
  margin-bottom: var(--space-3);
}
.media-duplicates-compare-poster--empty {
  background-color: color-mix(in srgb, var(--line) 40%, var(--card));
}
.media-duplicates-compare-card ul {
  margin: var(--space-3) 0;
  padding-left: 1.25rem;
}
.media-duplicates-compare-actions {
  margin-top: var(--space-4);
}
</style>