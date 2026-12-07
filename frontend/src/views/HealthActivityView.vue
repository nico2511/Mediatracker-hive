<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import { api, userFacingApiError } from "../api";
import { METRO_ACTIVITY_LIVE_POLL_MS } from "../constants/uiPollIntervals";
import {
  blockBannerText,
  formatPassCount,
  formatPassSummary,
  formatLastPassAt,
  humanizeSubjectRef,
} from "../metro/displayLabels";
import { planPanPointerTargetBlocked } from "./metro/metroPlanPanGuard";
import {
  METRO_MAP_ZOOM_KEY,
  METRO_MAP_ZOOM_DEFAULT,
  readStoredMapZoom,
  stationScrollPosition,
} from "../metro/planScroll";
import { exitRowStatsForStation, stationInterior } from "../metro/stationInterior";
import type { MetroActivityBody, MetroLevel } from "../metro/types";
import MetroEdgePanel, { type EdgeDetail } from "./metro/MetroEdgePanel.vue";
import MetroMapSvg from "./metro/MetroMapSvg.vue";
import MetroStationPanel from "./metro/MetroStationPanel.vue";

const HOURS = 24;

const liveEnabled = ref(false);
let livePollTimer: ReturnType<typeof setTimeout> | null = null;
let livePollInFlight = false;
let livePollGeneration = 0;
let livePausedForHidden = false;
let livePollingActive = false;

const route = useRoute();
const router = useRouter();

const loading = ref(true);
const error = ref("");
const body = ref<MetroActivityBody | null>(null);
const level = ref<MetroLevel>(2);
const selectedStationId = ref<string | null>("DL1");
const selectedEdgeId = ref<string | null>(null);
const mobile = ref(false);
const expandedLine = ref<string | null>(null);
const selectedLineName = ref<string | null>(null);
const planScrollRef = ref<HTMLElement | null>(null);
const mapZoom = ref(METRO_MAP_ZOOM_DEFAULT);
const panDrag = ref({
  active: false,
  startX: 0,
  startY: 0,
  scrollLeft: 0,
  scrollTop: 0,
});

const graph = computed(() => body.value?.graph ?? null);
const kpis = computed(() => body.value?.kpis);
const collection = computed(() => body.value?.collection);
const hasData = computed(() => body.value?.has_data ?? false);
const showEmpty = computed(
  () => !loading.value && !error.value && (!collection.value?.active || !hasData.value),
);

const litEdges = computed(() => body.value?.lit_edges ?? []);
const level1Edges = computed(() => body.value?.level1_edges ?? []);

const lineDisplayName: Record<string, string> = {
  Sources: "Sources",
  Suivi: "Suivi",
  AllDebrid: "AllDebrid",
  Telechargements: "Téléchargements",
  Rangement: "Rangement",
  Bibliotheque: "Bibliothèque",
  Jellyfin: "Jellyfin",
  TMDB: "TMDB",
  Ruche: "Ruche",
  Corbeille: "Corbeille",
  Notifications: "Notifications",
  Socle: "Socle",
};

function lineSummary(lineName: string): string {
  const stations = graph.value?.stations.filter((row) => row.line === lineName) ?? [];
  if (!body.value) {
    return `${stations.length} stations`;
  }
  const block = body.value.active_blocks.find((row) => {
    const st = graph.value?.stations.find((s) => s.id === row.station_id);
    return st?.line === lineName;
  });
  if (block) {
    return `blocage depuis ${block.minutes} min`;
  }
  const slow = body.value.slow_stations.find((row) => {
    const st = graph.value?.stations.find((s) => s.id === row.station_id);
    return st?.line === lineName;
  });
  if (slow) {
    return "station lente";
  }
  return `${stations.length} stations`;
}

const breadcrumb = computed(() => {
  if (level.value === 1) {
    return ["Réseau", "Lignes"];
  }
  if (level.value === 3) {
    const station = graph.value?.stations.find((row) => row.id === selectedStationId.value);
    const line = station?.line ? lineDisplayName[station.line] ?? station.line : "Stations";
    return ["Réseau", line, station?.label ?? "—"];
  }
  if (selectedEdgeId.value) {
    const edge = graph.value?.edges.find((row) => row.id === selectedEdgeId.value);
    const origin = graph.value?.stations.find((row) => row.id === edge?.origin);
    const dest = graph.value?.stations.find((row) => row.id === edge?.dest);
    const label = origin && dest ? `${origin.label} → ${dest.label}` : "Correspondance";
    return ["Réseau", "Stations", label];
  }
  const station = graph.value?.stations.find((row) => row.id === selectedStationId.value);
  return ["Réseau", "Stations", station?.label ?? "—"];
});

const selectedStation = computed(() =>
  graph.value?.stations.find((row) => row.id === selectedStationId.value) ?? null,
);

const selectedEdge = computed(() =>
  graph.value?.edges.find((row) => row.id === selectedEdgeId.value) ?? null,
);

const selectedInterior = computed(() =>
  stationInterior(graph.value, selectedStationId.value),
);

const canEnterInterior = computed(
  () => Boolean(selectedStationId.value && selectedInterior.value?.has_interior),
);

const level3DisabledTitle =
  "Choisissez une station pour voir ses mécanismes (toute station du réseau).";

function stationHasInterior(stationId: string): boolean {
  return Boolean(stationInterior(graph.value, stationId)?.has_interior);
}

const blockBanner = computed(() => {
  const blocks = body.value?.active_blocks ?? [];
  if (!blocks.length) {
    return "";
  }
  return blockBannerText(blocks.length, blocks[0]!, graph.value);
});

function exitRowStats(edgeId: string) {
  return exitRowStatsForStation(body.value, selectedStationId.value, edgeId);
}

function formatDuration(ms: number | null | undefined): string {
  if (ms == null) {
    return "—";
  }
  if (ms >= 1000) {
    return `${(ms / 1000).toFixed(1)} s`;
  }
  return `${ms} ms`;
}

function formatCollectionUntil(): string {
  const until = collection.value?.until;
  if (!until || !collection.value?.active) {
    return "";
  }
  const end = new Date(until);
  const delta = end.getTime() - Date.now();
  if (delta <= 0) {
    return "arrêt imminent";
  }
  const hours = Math.floor(delta / 3_600_000);
  const minutes = Math.floor((delta % 3_600_000) / 60_000);
  if (hours > 0) {
    return `arrêt automatique dans ${hours} h ${minutes}`;
  }
  return `arrêt automatique dans ${minutes} min`;
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    body.value = await api<MetroActivityBody>(`/api/v1/metro/activity?hours=${HOURS}`);
    await nextTick();
    if (!mobile.value && level.value <= 2) {
      centerMapOnStation(selectedStationId.value ?? "DL1");
    }
  } catch (err) {
    error.value = userFacingApiError(err, "Activité réseau indisponible.");
    body.value = null;
  } finally {
    loading.value = false;
  }
}

function clearLivePollTimer() {
  if (livePollTimer !== null) {
    clearTimeout(livePollTimer);
    livePollTimer = null;
  }
}

function stopLivePoll() {
  livePollGeneration += 1;
  clearLivePollTimer();
  livePollInFlight = false;
  livePollingActive = false;
}

async function refreshLive() {
  const gen = livePollGeneration;
  try {
    const next = await api<MetroActivityBody>(`/api/v1/metro/activity?hours=${HOURS}`);
    if (!livePollingActive || gen !== livePollGeneration) {
      return;
    }
    body.value = next;
  } catch {
    // Rafraîchissement silencieux : conserver les données affichées.
  }
}

function scheduleLivePoll(delay = METRO_ACTIVITY_LIVE_POLL_MS) {
  clearLivePollTimer();
  if (!livePollingActive || !liveEnabled.value || livePausedForHidden) {
    return;
  }
  const gen = livePollGeneration;
  livePollTimer = setTimeout(() => {
    if (gen !== livePollGeneration) {
      return;
    }
    void runLivePollCycle();
  }, delay);
}

async function runLivePollCycle() {
  if (!livePollingActive || !liveEnabled.value || livePausedForHidden) {
    return;
  }
  if (document.visibilityState !== "visible") {
    scheduleLivePoll();
    return;
  }
  if (livePollInFlight) {
    scheduleLivePoll();
    return;
  }
  livePollInFlight = true;
  const gen = livePollGeneration;
  try {
    await refreshLive();
  } finally {
    livePollInFlight = false;
    if (
      gen !== livePollGeneration ||
      !livePollingActive ||
      !liveEnabled.value ||
      livePausedForHidden
    ) {
      return;
    }
    scheduleLivePoll(METRO_ACTIVITY_LIVE_POLL_MS);
  }
}

function startLivePoll(immediate = false) {
  stopLivePoll();
  if (!liveEnabled.value || livePausedForHidden) {
    return;
  }
  livePollingActive = true;
  scheduleLivePoll(immediate ? 0 : METRO_ACTIVITY_LIVE_POLL_MS);
}

function onLiveVisibilityChange() {
  if (document.hidden) {
    livePausedForHidden = true;
    clearLivePollTimer();
    return;
  }
  livePausedForHidden = false;
  if (livePollingActive && liveEnabled.value) {
    void runLivePollCycle();
  }
}

function onSelectStation(id: string) {
  selectedEdgeId.value = null;
  selectedStationId.value = id;
  const row = graph.value?.stations.find((station) => station.id === id);
  if (row) {
    selectedLineName.value = row.line;
  }
  if (mobile.value) {
    void router.push({ name: "health-metro-station", params: { stationId: id } });
    return;
  }
  void nextTick(() => centerMapOnStation(id));
}

function onSelectEdge(id: string) {
  selectedEdgeId.value = id;
  selectedStationId.value = null;
  if (mobile.value) {
    void router.push({ name: "health-metro-correspondence", params: { edgeId: id } });
  }
}

function onSelectLine(lineName: string) {
  selectedLineName.value = lineName;
  level.value = 2;
  selectedEdgeId.value = null;
  const line = graph.value?.lines.find((row) => row.name === lineName);
  const focus = line?.focus_station_id;
  if (focus) {
    selectedStationId.value = focus;
    return;
  }
  const first = graph.value?.stations.find((row) => row.line === lineName);
  selectedStationId.value = first?.id ?? null;
}

function enterStation() {
  const id = selectedStationId.value;
  if (!id || !stationHasInterior(id)) {
    return;
  }
  if (mobile.value) {
    void router.push({ name: "health-metro-interior", params: { stationId: id } });
    return;
  }
  level.value = 3;
}

function onLevel3Click() {
  if (!canEnterInterior.value) {
    return;
  }
  if (mobile.value && selectedStationId.value) {
    void router.push({
      name: "health-metro-interior",
      params: { stationId: selectedStationId.value },
    });
    return;
  }
  level.value = 3;
}

function syncMobile() {
  mobile.value = typeof window !== "undefined" && window.matchMedia("(max-width: 720px)").matches;
}

function fitMapZoom() {
  const host = planScrollRef.value;
  const width = graph.value?.view_box.width;
  if (!host || !width) {
    return;
  }
  mapZoom.value = Math.min(1, Math.max(0.32, (host.clientWidth - 20) / width));
}

function zoomMap(delta: number) {
  mapZoom.value = Math.min(1.5, Math.max(0.32, mapZoom.value + delta));
}

function centerMapOnStation(stationId: string | null) {
  const host = planScrollRef.value;
  const g = graph.value;
  if (!host || !g || !stationId || level.value > 2 || mobile.value) {
    return;
  }
  const { left, top } = stationScrollPosition(
    g,
    stationId,
    mapZoom.value,
    host.clientWidth,
    host.clientHeight,
  );
  host.scrollTo({ left, top, behavior: "smooth" });
}

function onPlanPointerDown(event: PointerEvent) {
  const target = event.target as HTMLElement | null;
  if (planPanPointerTargetBlocked(target)) {
    return;
  }
  const host = planScrollRef.value;
  if (!host) {
    return;
  }
  panDrag.value = {
    active: true,
    startX: event.clientX,
    startY: event.clientY,
    scrollLeft: host.scrollLeft,
    scrollTop: host.scrollTop,
  };
  host.setPointerCapture(event.pointerId);
  host.classList.add("is-panning");
}

function onPlanPointerMove(event: PointerEvent) {
  if (!panDrag.value.active) {
    return;
  }
  const host = planScrollRef.value;
  if (!host) {
    return;
  }
  host.scrollLeft = panDrag.value.scrollLeft - (event.clientX - panDrag.value.startX);
  host.scrollTop = panDrag.value.scrollTop - (event.clientY - panDrag.value.startY);
}

function onPlanPointerUp(event: PointerEvent) {
  if (!panDrag.value.active) {
    return;
  }
  panDrag.value.active = false;
  const host = planScrollRef.value;
  host?.releasePointerCapture(event.pointerId);
  host?.classList.remove("is-panning");
}

watch(liveEnabled, (on) => {
  if (on) {
    startLivePoll(true);
  } else {
    stopLivePoll();
  }
});

onMounted(() => {
  syncMobile();
  mapZoom.value = readStoredMapZoom();
  window.addEventListener("resize", syncMobile);
  document.addEventListener("visibilitychange", onLiveVisibilityChange);
  void load();
});

onUnmounted(() => {
  stopLivePoll();
  window.removeEventListener("resize", syncMobile);
  document.removeEventListener("visibilitychange", onLiveVisibilityChange);
});

watch(mapZoom, (value) => {
  if (typeof sessionStorage !== "undefined") {
    sessionStorage.setItem(METRO_MAP_ZOOM_KEY, String(value));
  }
});

watch(
  () => route.query.niveau,
  (value) => {
    const parsed = Number(value);
    if (parsed === 1 || parsed === 2 || parsed === 3) {
      level.value = parsed;
    }
  },
  { immediate: true },
);

watch(
  () => route.query.edge,
  (value) => {
    if (typeof value === "string" && value) {
      level.value = 2;
      selectedEdgeId.value = value.toUpperCase();
      selectedStationId.value = null;
    }
  },
  { immediate: true },
);

watch(
  () => route.query.station,
  (value) => {
    if (typeof value === "string" && value) {
      selectedStationId.value = value.toUpperCase();
      selectedEdgeId.value = null;
      const parsed = Number(route.query.niveau);
      level.value = parsed === 3 ? 3 : 2;
    }
  },
  { immediate: true },
);
</script>

<template>
  <div class="metro-activity" data-testid="health-activity">
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="blockBanner && !showEmpty" class="metro-block-banner" role="status">{{ blockBanner }}</p>

    <p v-if="showEmpty" class="metro-empty panel">
      Aucun passage enregistré sur les dernières 24 h. Activez la
      <RouterLink to="/reglages/application">collecte des passages</RouterLink>
      dans Réglages › Application pour alimenter la carte (conservée 7 jours).
    </p>

    <template v-else-if="body && graph">
      <div class="kpi-strip" aria-label="Synthèse des 24 heures">
        <div class="kpi">
          <span class="kpi-value">{{ kpis?.trains_in_progress ?? 0 }}</span>
          <span class="kpi-label">rames en cours</span>
        </div>
        <div class="kpi" :class="{ 'is-danger': (kpis?.active_blocks ?? 0) > 0 }">
          <span class="kpi-value">{{ kpis?.active_blocks ?? 0 }}</span>
          <span class="kpi-label">blocage en cours</span>
        </div>
        <div class="kpi" :class="{ 'is-warn': (kpis?.slow_stations ?? 0) > 0 }">
          <span class="kpi-value">{{ kpis?.slow_stations ?? 0 }}</span>
          <span class="kpi-label">stations lentes</span>
        </div>
        <div class="kpi is-warn">
          <span class="kpi-value">{{ kpis?.network_anomalies ?? 0 }}</span>
          <span class="kpi-label">anomalies du réseau</span>
        </div>
        <div class="kpi">
          <span class="kpi-value">{{ kpis?.edge_passes_24h ?? 0 }}</span>
          <span class="kpi-label">correspondances / 24 h</span>
        </div>
        <div class="kpi">
          <span class="kpi-value">{{ kpis?.median_pass_s != null ? `${kpis.median_pass_s} s` : "—" }}</span>
          <span class="kpi-label">médiane d'une passe</span>
        </div>
        <div class="kpi">
          <span class="kpi-value">{{ kpis?.untraceable_links ?? graph.untraceable_count }}</span>
          <span class="kpi-label">liens non traçables</span>
        </div>
      </div>

      <div class="nav-row">
        <div class="row" style="gap: 0.9rem">
          <div class="levels" role="group" aria-label="Niveau de détail">
            <button type="button" class="level-btn" data-testid="metro-level-1" :class="{ on: level === 1 }" @click="level = 1; selectedEdgeId = null">
              <span class="n">1</span>Lignes
            </button>
            <button type="button" class="level-btn" data-testid="metro-level-2" :class="{ on: level === 2 }" @click="level = 2; selectedEdgeId = null">
              <span class="n">2</span>Stations
            </button>
            <button
              type="button"
              class="level-btn"
              data-testid="metro-level-3"
              :class="{ on: level === 3 }"
              :disabled="!canEnterInterior"
              :aria-disabled="!canEnterInterior"
              :title="!canEnterInterior ? level3DisabledTitle : undefined"
              @click="onLevel3Click"
            >
              <span class="n">3</span>Mécanismes
            </button>
          </div>
          <nav class="crumbs" aria-label="Fil d'Ariane">
            <span v-for="(part, index) in breadcrumb" :key="`${part}-${index}`">
              <span v-if="index" class="sep">›</span>
              <button
                v-if="index === breadcrumb.length - 1 && selectedStationId && level === 2"
                type="button"
                class="crumb-btn cur"
                @click="centerMapOnStation(selectedStationId)"
              >
                {{ part }}
              </button>
              <span v-else :class="{ cur: index === breadcrumb.length - 1 }">{{ part }}</span>
            </span>
          </nav>
        </div>
        <div class="nav-row-trailing row" style="gap: 0.65rem">
          <label
            class="metro-live-toggle switch-line compact"
            :class="{ 'is-on': liveEnabled }"
          >
            <span class="metro-live-label">
              <span class="metro-live-dot" aria-hidden="true" />
              En direct
            </span>
            <span class="switch">
              <input
                v-model="liveEnabled"
                type="checkbox"
                role="switch"
                :aria-checked="liveEnabled"
                data-testid="metro-live-toggle"
              />
              <span class="switch-ui" aria-hidden="true" />
            </span>
          </label>
          <span class="collect">
            <span>Collecte</span>
            <b>{{ collection?.active ? "active" : "inactive" }}</b>
            <span v-if="collection?.active">· {{ formatCollectionUntil() }}</span>
          </span>
        </div>
      </div>

      <div class="legend metro-legend" aria-label="Légende des correspondances">
        <span>⋯ alimente (toujours dessiné)</span>
        <span>→ déclenche</span>
        <span>= attend</span>
        <span>— bloque</span>
        <span>— allumée : passage emprunté</span>
        <span>? non traçable</span>
        <span>— anomalie</span>
      </div>

      <div v-if="!mobile" class="net-grid" :class="{ 'wide-panel': Boolean(selectedEdgeId) }">
        <div
          ref="planScrollRef"
          class="plan plan-scroll"
          data-testid="metro-plan-scroll"
          @pointerdown="onPlanPointerDown"
          @pointermove="onPlanPointerMove"
          @pointerup="onPlanPointerUp"
          @pointercancel="onPlanPointerUp"
        >
          <div v-if="level <= 2" class="plan-zoom-toolbar" role="toolbar" aria-label="Zoom du plan">
            <button type="button" class="button-link" @click="zoomMap(-0.08)">−</button>
            <button type="button" class="button-link" @click="fitMapZoom">Ajuster</button>
            <button type="button" class="button-link" @click="zoomMap(0.08)">+</button>
            <span class="map-zoom-readout" data-testid="map-zoom-level" aria-hidden="true">{{
              mapZoom.toFixed(2)
            }}</span>
          </div>
          <div
            v-if="level <= 2"
            class="plan-zoom-stage"
            :style="{
              width: `${(graph.view_box.width ?? 1000) * mapZoom}px`,
              height: `${(graph.view_box.height ?? 800) * mapZoom}px`,
            }"
          >
            <div
              class="plan-zoom-inner"
              :style="{
                width: `${graph.view_box.width}px`,
                transform: `scale(${mapZoom})`,
              }"
            >
              <MetroMapSvg
                :graph="graph"
                :level="level"
                :lit-edges="litEdges"
                :selected-station-id="selectedStationId"
                :selected-edge-id="selectedEdgeId"
                :dim-others="Boolean(selectedEdgeId || selectedStationId)"
                :selected-line-name="selectedLineName ?? selectedStation?.line ?? null"
                :edge-hits="body.edge_hits"
                :level1-edges="level1Edges"
                @select-station="onSelectStation"
                @select-edge="onSelectEdge"
                @select-line="onSelectLine"
              />
            </div>
          </div>
          <section v-else-if="selectedInterior?.has_interior" class="interior">
            <h2>Intérieur de la station {{ selectedStation?.label ?? "—" }}</h2>
            <div class="chain" role="list">
              <article
                v-for="mech in selectedInterior.mechanisms"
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
                <tr
                  v-for="exit in selectedInterior.exits"
                  :key="exit.order"
                  :class="{ anom: exit.anomaly }"
                >
                  <td>{{ exit.order }}</td>
                  <td>
                    {{ exit.display_dest ?? exit.dest }}
                    <span class="hint">{{ exit.edge_id }}</span>
                  </td>
                  <td class="r">
                    {{
                      formatPassCount(
                        exitRowStats(exit.edge_id).passes_24h,
                        Boolean(selectedStation?.instrumented),
                      )
                    }}
                  </td>
                  <td class="r">{{ formatDuration(exitRowStats(exit.edge_id).median_ms) }}</td>
                </tr>
              </tbody>
            </table>
          </section>
          <div class="plan-foot">
            <span>{{ graph.station_count_visible }} stations visibles sur {{ graph.station_count_total }}</span>
            <span>Conservé {{ graph.retention_days }} j · lecture seule</span>
          </div>
        </div>
        <aside v-if="level === 1" class="side panel">
          <p class="kick">Niveau 1 · 12 lignes</p>
          <h2>Goulots et anomalies</h2>
          <div class="issues">
            <article v-for="issue in graph.diagnostics" :key="issue.id" class="issue">
              <span class="tag" :class="issue.tag_class">{{ issue.tag }}</span>
              <div>
                <b>{{ issue.title }}</b>
                <span class="t">{{ issue.detail }}</span>
                <code class="code">{{ issue.code }}</code>
              </div>
            </article>
          </div>
          <p class="hint">Cliquer une ligne descend au niveau 2.</p>
        </aside>
        <MetroEdgePanel
          v-else-if="level === 2 && selectedEdge"
          :edge="selectedEdge"
          :origin="graph.stations.find((s) => s.id === selectedEdge!.origin)"
          :dest="graph.stations.find((s) => s.id === selectedEdge!.dest)"
          :detail="(body.edge_details[selectedEdge!.id] as EdgeDetail | undefined) ?? undefined"
        />
        <MetroStationPanel
          v-else-if="level === 2 && selectedStation"
          :station="selectedStation"
          :stats="{
            passes_24h: body.station_stats[selectedStation.id]?.passes_24h ?? 0,
            median_ms: body.station_stats[selectedStation.id]?.median_ms ?? null,
            last_subject_ref: body.station_stats[selectedStation.id]?.last_subject_ref ?? null,
          }"
          :has-interior="stationHasInterior(selectedStation.id)"
          :outbound="(body.station_details[selectedStation.id]?.outbound as any) ?? []"
          @enter="enterStation"
          @focus-on-map="centerMapOnStation(selectedStation?.id ?? null)"
        />
        <aside
          v-else-if="level === 3 && selectedStationId"
          class="side panel"
          data-testid="metro-interior-panel"
        >
          <p class="kick">{{ selectedStation?.label ?? selectedStationId }} · niveau 3</p>
          <h2>Correspondances en sortie</h2>
          <div class="links">
            <div
              v-for="row in (body.station_details[selectedStationId]?.outbound as any) ?? []"
              :key="row.edge_id"
              class="link-row"
              :class="{ lit: row.lit, bad: row.kind === 'bloque' }"
            >
              <span>{{ row.dest_line }} · {{ row.dest_label }}</span>
              <span class="n">{{
                row.untraceable
                  ? "?"
                  : formatPassCount(row.passes_24h, Boolean(selectedStation?.instrumented))
              }}</span>
            </div>
          </div>
          <h3>Dernier passage enregistré</h3>
          <p class="hint">
            {{ formatLastPassAt(body.station_stats[selectedStationId]?.last_at) }}
            <template v-if="body.station_stats[selectedStationId]?.last_subject_ref">
              · {{ humanizeSubjectRef(body.station_stats[selectedStationId]?.last_subject_ref) }}
              <span class="code">{{
                body.station_stats[selectedStationId]?.last_subject_ref
              }}</span>
            </template>
          </p>
          <button type="button" class="button-link" @click="level = 2">Remonter au niveau 2</button>
        </aside>
      </div>

      <section v-else class="metro-mobile stack">
        <p class="lvl-chip">Niveau {{ level }} · stations</p>
        <div v-for="line in graph.lines" :key="line.name" class="acc-line">
          <button
            type="button"
            class="acc-h acc-toggle"
            @click="expandedLine = expandedLine === line.name ? null : line.name"
          >
            <span class="pastille" :style="{ background: line.color }" />
            <strong>{{ line.number }} {{ lineDisplayName[line.name] ?? line.name }}</strong>
            <span class="meta">{{ lineSummary(line.name) }}</span>
          </button>
          <div v-if="expandedLine === line.name" class="acc-b">
            <template
              v-for="station in graph.stations.filter((s) => s.line === line.name)"
              :key="station.id"
            >
              <div class="st-row">
                <span class="st-name">{{ station.label }}</span>
                <span class="st-meta">
                  {{
                    formatPassSummary(
                      body.station_stats[station.id]?.passes_24h ?? 0,
                      station.instrumented,
                    )
                  }}
                </span>
              </div>
              <button
                v-if="stationHasInterior(station.id)"
                type="button"
                class="button compact"
                :data-testid="`metro-enter-${station.id}`"
                @click="onSelectStation(station.id); enterStation()"
              >
                Entrer
              </button>
            </template>
          </div>
        </div>
        <p class="note-foot">Lecture seule.</p>
      </section>
    </template>
    <p v-else-if="loading" class="hint">Chargement de l'activité réseau…</p>
  </div>
</template>