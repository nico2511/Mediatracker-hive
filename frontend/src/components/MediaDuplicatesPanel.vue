<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { api, userFacingApiError } from "../api";
import { mediaKind } from "../labels";
import {
  DUPLICATE_REASON_LABELS,
  type DuplicatePairRow,
  type DuplicatesListOut,
} from "../mediaDuplicates/types";
import { tmdbPosterSrc } from "../tmdbImages";

const router = useRouter();
const loading = ref(false);
const error = ref("");
const payload = ref<DuplicatesListOut | null>(null);
const reasonFilter = ref<string | "all">("all");

async function load() {
  loading.value = true;
  error.value = "";
  try {
    payload.value = await api<DuplicatesListOut>("/api/v1/media/duplicates");
  } catch (err) {
    error.value = userFacingApiError(err, "Chargement des doublons impossible.");
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void load();
});

const reasonChips = computed(() => {
  const keys = Object.keys(DUPLICATE_REASON_LABELS);
  return ["all", ...keys];
});

function chipLabel(key: string): string {
  const pairs = payload.value?.pairs ?? [];
  if (key === "all") {
    return `Tous les motifs ${pairs.length}`;
  }
  const count = payload.value?.reason_counts[key] ?? 0;
  return `${DUPLICATE_REASON_LABELS[key] ?? key} ${count}`;
}

const visiblePairs = computed((): DuplicatePairRow[] => {
  const pairs = payload.value?.pairs ?? [];
  if (reasonFilter.value === "all") {
    return pairs;
  }
  return pairs.filter((pair) => pair.reasons.includes(reasonFilter.value));
});

function whyLabel(pair: DuplicatePairRow): string {
  const key = pair.why || pair.reasons[0];
  return DUPLICATE_REASON_LABELS[key] ?? key;
}

function statCell(value: number, label: string): string {
  return `${value} ${label}`;
}

function posterStyle(url: string | null | undefined): Record<string, string> | undefined {
  const src = tmdbPosterSrc(url ?? null);
  return src ? { backgroundImage: `url(${src})` } : undefined;
}

function openCompare(pair: DuplicatePairRow) {
  void router.push({
    path: "/medias/doublons/comparer",
    query: { gauche: String(pair.media_id_a), droite: String(pair.media_id_b) },
  });
}

defineExpose({ reload: load });
</script>

<template>
  <div class="media-duplicates-panel" data-testid="media-duplicates-panel">
    <p class="hint panel media-duplicates-banner">
      Fiches signalées comme doublons possibles.
      <strong>Aucune fusion ni corbeille automatique.</strong>
    </p>

    <div class="media-duplicates-chips" role="tablist" aria-label="Motifs de doublon">
      <button
        v-for="key in reasonChips"
        :key="key"
        type="button"
        role="tab"
        :class="{ active: reasonFilter === key }"
        @click="reasonFilter = key"
      >
        {{ chipLabel(key) }}
      </button>
    </div>

    <p v-if="error" class="error">{{ error }}</p>
    <p v-else-if="loading" class="hint">Chargement…</p>
    <p v-else-if="!visiblePairs.length" class="hint">Aucun doublon signalé pour ce motif.</p>

    <div v-else class="media-duplicates-pair-list">
      <article
        v-for="pair in visiblePairs"
        :key="`${pair.media_id_a}-${pair.media_id_b}`"
        class="media-duplicates-pair-card panel"
      >
        <p class="media-duplicates-why">
          <span class="label">Pourquoi</span> {{ whyLabel(pair) }}
        </p>
        <div class="media-duplicates-pair-posters">
          <div v-for="side in [pair.left, pair.right]" :key="side.id" class="media-duplicates-poster-block">
            <div
              class="media-duplicates-poster"
              :style="posterStyle(side.poster_url)"
              :class="{ 'media-duplicates-poster--empty': !side.poster_url }"
            />
            <h3>{{ side.title }}</h3>
            <p class="hint">{{ side.year ?? "?" }} · {{ mediaKind(side.type) }}</p>
          </div>
        </div>
        <table class="media-duplicates-stats" aria-label="Comparaison rapide">
          <thead>
            <tr>
              <th />
              <th>Fichiers</th>
              <th>Vu</th>
              <th>Jellyfin</th>
              <th>Hive</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="side in [pair.left, pair.right]" :key="side.id">
              <th scope="row">{{ side.title }}</th>
              <td>{{ statCell(side.file_count, "fich.") }}</td>
              <td>{{ statCell(side.watched_count, "vu(s)") }}</td>
              <td>{{ side.jellyfin_linked ? "Oui" : "Non" }}</td>
              <td>{{ side.hive_shared ? "Oui" : "Non" }}</td>
            </tr>
          </tbody>
        </table>
        <button type="button" class="btn secondary" @click="openCompare(pair)">Comparer</button>
      </article>
    </div>
  </div>
</template>

<style scoped>
.media-duplicates-banner {
  padding: var(--space-3);
  margin-bottom: var(--space-4);
}
.media-duplicates-chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-bottom: var(--space-4);
}
.media-duplicates-chips button {
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 4px 12px;
  background: var(--card);
  font-size: 0.85rem;
}
.media-duplicates-chips button.active {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 12%, var(--card));
}
.media-duplicates-pair-list {
  display: grid;
  gap: var(--space-4);
}
.media-duplicates-pair-card {
  padding: var(--space-4);
  display: grid;
  gap: var(--space-3);
}
.media-duplicates-why .label {
  font-weight: 600;
  margin-right: var(--space-2);
}
.media-duplicates-pair-posters {
  display: grid;
  gap: var(--space-3);
}
@media (min-width: 900px) {
  .media-duplicates-pair-posters {
    grid-template-columns: 1fr 1fr;
  }
}
.media-duplicates-poster-block h3 {
  margin: var(--space-2) 0 0;
  font-size: 1rem;
}
.media-duplicates-poster {
  width: 92px;
  aspect-ratio: 2 / 3;
  border-radius: var(--radius-sm);
  background: var(--line) center / cover no-repeat;
}
.media-duplicates-poster--empty {
  background-color: color-mix(in srgb, var(--line) 40%, var(--card));
}
.media-duplicates-stats {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}
.media-duplicates-stats th,
.media-duplicates-stats td {
  border-bottom: 1px solid var(--line);
  padding: 6px 8px;
  text-align: left;
}
</style>