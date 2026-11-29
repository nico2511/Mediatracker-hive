<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute } from "vue-router";

import { api, userFacingApiError } from "../api";
import { formatPassCount, humanizeSubjectRef } from "../metro/displayLabels";
import { exitRowStatsForStation, stationInterior } from "../metro/stationInterior";
import type { MetroActivityBody, MetroGraphStation } from "../metro/types";
import MetroFrise from "./metro/MetroFrise.vue";

const route = useRoute();
const body = ref<MetroActivityBody | null>(null);
const error = ref("");

const stationId = computed(() => String(route.params.stationId ?? "").toUpperCase());

const graph = computed(() => body.value?.graph ?? null);

const station = computed((): MetroGraphStation | null => {
  return graph.value?.stations.find((row) => row.id === stationId.value) ?? null;
});

const interior = computed(() => stationInterior(graph.value, stationId.value));

const outbound = computed(
  () => (body.value?.station_details[stationId.value]?.outbound as unknown[]) ?? [],
);

const edgeDetail = computed(() => {
  const edges = body.value?.edge_details ?? {};
  const first = outbound.value[0] as { edge_id?: string } | undefined;
  if (first?.edge_id && edges[first.edge_id]) {
    return edges[first.edge_id];
  }
  const firstExit = interior.value?.exits[0];
  if (firstExit?.edge_id && edges[firstExit.edge_id]) {
    return edges[firstExit.edge_id];
  }
  return null;
});

function formatDuration(ms: number | null | undefined): string {
  if (ms == null) {
    return "—";
  }
  if (ms >= 1000) {
    return `${(ms / 1000).toFixed(1)} s`;
  }
  return `${ms} ms`;
}

function exitStats(edgeId: string) {
  return exitRowStatsForStation(body.value, stationId.value, edgeId);
}

onMounted(async () => {
  try {
    body.value = await api<MetroActivityBody>("/api/v1/metro/activity?hours=24");
  } catch (err) {
    error.value = userFacingApiError(err, "Intérieur de station indisponible.");
  }
});
</script>

<template>
  <section class="stack metro-interior-page" data-testid="metro-interior-page">
    <header class="ph-crumbs">
      <RouterLink to="/sante" class="button-link">← Carte du réseau</RouterLink>
      <p class="hint">Réseau › {{ station?.line ?? "Stations" }} › {{ station?.label ?? stationId }}</p>
      <span class="lvl-chip">Niveau 3 · intérieur</span>
    </header>
    <p v-if="error" class="error">{{ error }}</p>
  <article v-else-if="station && interior?.has_interior && body" class="panel stack interior">
      <h1>Intérieur de la station {{ station.label }}</h1>
      <div class="chain" role="list">
        <article
          v-for="mech in interior.mechanisms"
          :key="mech.id"
          class="mech"
          :class="{ pole: mech.pole }"
        >
          <span class="dot" aria-hidden="true" />
          <b>{{ mech.label }}</b>
          <span class="m" :title="mech.id">{{ mech.code }}</span>
        </article>
      </div>
      <table class="tbl exits-table">
        <thead>
          <tr>
            <th>Ordre</th>
            <th>Correspondance</th>
            <th class="r">Passages / 24 h</th>
            <th class="r">Médiane</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="exit in interior.exits" :key="exit.order" :class="{ anom: exit.anomaly }">
            <td>{{ exit.order }}</td>
            <td>
              {{ exit.display_dest ?? exit.dest }}
              <span class="hint">{{ exit.edge_id }}</span>
            </td>
            <td class="r">
              {{ formatPassCount(exitStats(exit.edge_id).passes_24h, Boolean(station?.instrumented)) }}
            </td>
            <td class="r">{{ formatDuration(exitStats(exit.edge_id).median_ms) }}</td>
          </tr>
        </tbody>
      </table>
      <MetroFrise
        v-if="(edgeDetail as any)?.timeline_24h"
        label="24 h"
        :buckets="(edgeDetail as any).timeline_24h"
        :zoom-buckets="(edgeDetail as any).timeline_3h"
      />
      <h3>Correspondances en sortie</h3>
      <ul>
        <li v-for="row in outbound" :key="(row as any).edge_id">
          {{ (row as any).dest_line }} · {{ (row as any).dest_label }}
          ({{ (row as any).passes_24h }})
        </li>
      </ul>
      <p class="note-foot">Lecture seule.</p>
    </article>
    <p v-else-if="body && !interior?.has_interior" class="hint panel">
      Cette station n'a pas d'intérieur instrumenté.
      <RouterLink to="/sante">Retour à la carte</RouterLink>
    </p>
  </section>
</template>