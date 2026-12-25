<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { RouterLink } from "vue-router";

import { useServiceStatus } from "../../composables/useServiceStatus";
import CometInstanceList from "../../components/CometInstanceList.vue";
import HosterOrderList from "../../components/HosterOrderList.vue";
import StremioAddonList, { type StremioAddonRow } from "../../components/StremioAddonList.vue";
import SourceRank from "../../components/SourceRank.vue";
import { api, userFacingApiError } from "../../api";
import { fetchSettings, patchSettings } from "../../settings";
import { applySettingNumber, settingBoundMax, settingBoundMin } from "../../settingsMeta";
import type { SettingRow } from "../../api";
import {
  mergeCommaOrderPreservingHidden,
  settingAsCommaList,
  settingAsLineList,
  settingAsString,
  settingCommaTokens,
} from "../../settingsCoerce";
import { sourceDisplayLabel } from "../../sourceLabels";
import { formatParisClock } from "../../time";

type SourceStatus = {
  source: string;
  label: string;
  enabled: boolean;
  available: boolean;
  rank: number;
  state: string | null;
  message: string;
  since: string | null;
  last_probe_at: string | null;
  last_probe_link_count: number | null;
  last_probe_duration_ms: number | null;
  last_probe_issue: string | null;
  last_probe_reason: string | null;
  last_success_at: string | null;
};

const SOURCE_IDS = [
  "wawacity",
  "free_telecharger",
  "hive",
  "comet",
  "torrentio",
  "stremio_addons",
] as const;

const sourceOrder = ref("");
const statuses = ref<SourceStatus[]>([]);
const availableSourceIds = ref<string[]>([]);
const blockedMessage = ref("");
const hiveOnlyActive = ref(false);
const expanded = reactive<Record<string, boolean>>({});

const settingsRows = ref<SettingRow[]>([]);

const requestDelay = ref<number | undefined>(undefined);
const cacheSeconds = ref<number | undefined>(undefined);
const errorBackoffMin = ref<number | undefined>(undefined);
const remoteSearchCooldownHours = ref<number | undefined>(undefined);
const scanEpisodeSourcesFallback = ref(true);
const hosterOrder = ref<string[]>([]);
const hosterPreferenceStored = ref("");

const wawacityUrl = ref("");
const wawacityAgent = ref("");
const catalogWawacityEnabled = ref(true);
const freeTelechargerUrl = ref("");
const freeTelechargerAgent = ref("");
const torrentioUrl = ref("");
const cometInstanceUrls = ref<string[]>([]);
const stremioAddonRows = ref<StremioAddonRow[]>([]);

const wawacityDomain = ref<{ current: string | null; candidate: string | null; previous: string | null } | null>(
  null,
);

const sourceProviders = ref<{ id: number; type: string }[]>([]);

const probeQuery = ref("");
const probeTmdb = ref("");
const probeBusy = ref(false);
const probeError = ref("");
const probeResults = ref<
  { source: string; label: string; issue: string; link_count: number; reason: string | null; duration_ms: number }[]
>([]);
const probeFinishedAt = ref<string | null>(null);
const probeProfileName = ref<string | null>(null);

const hiveRucheCount = ref<number | null>(null);

const message = ref("");
const error = ref("");
const saving = ref(false);

const defaultTorrentioUrl = ref("");

const {
  adConnected,
  downloadReady,
  hiveEnabled,
  isSourceAvailable,
  serviceStatusLoaded,
  refresh: refreshServiceStatus,
} = useServiceStatus();

const statusBySource = computed(() => new Map((statuses.value ?? []).map((row) => [row.source, row])));

const maskSourcesForAd = computed(() => serviceStatusLoaded.value && !adConnected.value);

const displaySourceIds = computed(() => {
  const ids = availableSourceIds.value;
  if (!maskSourcesForAd.value) {
    return ids;
  }
  return ids.filter((id) => isSourceAvailable(id));
});

const showAdGateLine = computed(() => {
  if (!maskSourcesForAd.value) {
    return false;
  }
  return availableSourceIds.value.some((id) => !isSourceAvailable(id));
});

const orderedSources = computed(() => {
  const visible = new Set(displaySourceIds.value);
  const enabled = settingCommaTokens(sourceOrder.value).filter((id) => visible.has(id));
  const disabledTail = SOURCE_IDS.filter((id) => !enabled.includes(id) && visible.has(id));
  return [...enabled, ...disabledTail];
});

const visibleSourceCards = computed(() =>
  orderedSources.value.filter((id) => {
    if (!maskSourcesForAd.value) {
      return true;
    }
    if (id === "hive" && hiveEnabled.value) {
      return true;
    }
    return isSourceAvailable(id);
  }),
);

function visibleIdsForOrderMerge(): string[] {
  return maskSourcesForAd.value ? displaySourceIds.value : availableSourceIds.value;
}

function resolvedDownloadSourceOrder(): string {
  const visible = visibleIdsForOrderMerge();
  const visibleTokens = settingCommaTokens(sourceOrder.value).filter((id) => visible.includes(id));
  return mergeCommaOrderPreservingHidden(sourceOrder.value, visible, visibleTokens);
}

function resolvedHosterPreference(): string {
  if (!maskSourcesForAd.value) {
    return hosterOrder.value.join(",");
  }
  const current = hosterOrder.value.join(",");
  if (current) {
    return current;
  }
  return hosterPreferenceStored.value;
}

function labelForSource(id: string): string {
  const row = statusBySource.value.get(id);
  return sourceDisplayLabel(id, row?.label);
}

function cardRank(id: string): string {
  if (!isEnabled(id)) {
    return "—";
  }
  const rank = statusBySource.value.get(id)?.rank;
  return rank != null && rank > 0 ? String(rank) : "—";
}

function parseEnabled(): string[] {
  return settingCommaTokens(sourceOrder.value);
}

function isEnabled(id: string): boolean {
  return parseEnabled().includes(id);
}

function setEnabled(id: string, on: boolean) {
  if (!displaySourceIds.value.includes(id)) {
    return;
  }
  let visibleEnabled = settingCommaTokens(sourceOrder.value).filter((token) =>
    displaySourceIds.value.includes(token),
  );
  if (on) {
    if (visibleEnabled.includes(id)) {
      return;
    }
    visibleEnabled = [...visibleEnabled, id];
  } else {
    visibleEnabled = visibleEnabled.filter((token) => token !== id);
    if (!visibleEnabled.length) {
      return;
    }
  }
  const priorVisibleEnabled = settingCommaTokens(sourceOrder.value).filter((token) =>
    displaySourceIds.value.includes(token),
  );
  let merged = mergeCommaOrderPreservingHidden(
    sourceOrder.value,
    visibleIdsForOrderMerge(),
    visibleEnabled,
  );
  if (on) {
    const newlyEnabled = visibleEnabled.filter((token) => !priorVisibleEnabled.includes(token));
    if (newlyEnabled.length) {
      const tokens = settingCommaTokens(merged);
      for (const token of newlyEnabled) {
        if (!tokens.includes(token)) {
          tokens.push(token);
        }
      }
      merged = tokens.join(",");
    }
  }
  sourceOrder.value = merged;
}

async function onToggleEnabled(id: string, on: boolean) {
  const previous = sourceOrder.value;
  setEnabled(id, on);
  if (sourceOrder.value === previous) {
    return;
  }
  message.value = "";
  error.value = "";
  saving.value = true;
  try {
    await patchSettings({
      values: {
        download_source_order: resolvedDownloadSourceOrder(),
      },
    });
    message.value = "Enregistré.";
    await refresh();
  } catch (err) {
    sourceOrder.value = previous;
    error.value = userFacingApiError(err, "Enregistrement impossible.");
  } finally {
    saving.value = false;
  }
}

function statusDotClass(source: string): string {
  const row = statusBySource.value.get(source);
  if (!row?.state) {
    return "source-dot unknown";
  }
  return row.state === "ok" ? "source-dot ok" : "source-dot down";
}

function statusLine(source: string): string {
  if (!isEnabled(source)) {
    return "Désactivée";
  }
  const row = statusBySource.value.get(source);
  if (!row) {
    return "";
  }
  if (source === "hive" && hiveRucheCount.value != null) {
    const n = hiveRucheCount.value;
    return n === 1 ? "1 ruche" : `${n} ruches`;
  }
  if (row.state === "down") {
    const since = row.since ? formatParisClock(row.since) : "";
    return since ? `En panne depuis ${since}` : "En panne";
  }
  if (row.state === "ok" && row.since) {
    return `En ligne depuis ${formatParisClock(row.since)}`;
  }
  return row.message || "";
}

function lastProbeOutcomeText(row: SourceStatus): string {
  const issue = (row.last_probe_issue || "").trim();
  const reason = (row.last_probe_reason || "").trim();
  if (issue === "found") {
    const n = row.last_probe_link_count ?? 0;
    if (n > 0) {
      return `trouvé ${n} lien${n > 1 ? "s" : ""}`;
    }
    return "trouvé";
  }
  if (issue === "empty") {
    return "aucun résultat";
  }
  if (issue === "error") {
    return reason ? `erreur : ${reason}` : "erreur";
  }
  if (issue === "skipped") {
    return reason ? `ignorée : ${reason}` : "ignorée";
  }
  if (issue === "refused") {
    return reason ? `refusée : ${reason}` : "refusée";
  }
  if (reason) {
    return reason;
  }
  return "";
}

function lastProbeLine(source: string): string {
  const row = statusBySource.value.get(source);
  if (!row?.last_probe_at) {
    return "";
  }
  const clock = formatParisClock(row.last_probe_at);
  const parts = [`Dernier test ${clock}`];
  const outcome = lastProbeOutcomeText(row);
  if (outcome) {
    parts.push(outcome);
  }
  if (row.last_probe_duration_ms != null) {
    parts.push(`${row.last_probe_duration_ms} ms`);
  }
  return parts.join(" · ");
}

function lastSuccessLine(source: string): string {
  const row = statusBySource.value.get(source);
  if (!row?.last_success_at) {
    return "";
  }
  return `Dernier succès : ${formatParisClock(row.last_success_at)}`;
}

async function loadStatuses() {
  const body = await api<{
    sources?: SourceStatus[] | null;
    available_sources?: string[];
    download_ready?: boolean;
    blocked_message?: string | null;
  }>("/api/v1/settings/sources/status");
  statuses.value = Array.isArray(body?.sources) ? body.sources : [];
  availableSourceIds.value = Array.isArray(body?.available_sources) ? body.available_sources : [];
  blockedMessage.value = (body?.blocked_message || "").trim();
}

async function loadHiveRuches() {
  try {
    const rows = await api<{ ruche_id_hex: string }[] | null | undefined>("/api/v1/hive/ruches");
    hiveRucheCount.value = Array.isArray(rows) ? rows.length : null;
  } catch {
    hiveRucheCount.value = null;
  }
}

async function loadWawacityDomain() {
  try {
    wawacityDomain.value = await api("/api/v1/wawacity/domain");
  } catch {
    wawacityDomain.value = null;
  }
}

async function loadProviders() {
  const providers = await api<{ items?: { id: number; type: string; config: Record<string, unknown> }[] | null }>(
    "/api/v1/providers?kind=source",
  );
  const items = Array.isArray(providers?.items) ? providers.items : [];
  sourceProviders.value = items.map((item) => ({ id: item.id, type: item.type }));
  for (const item of items) {
    const url = item.config?.base_url;
    if (typeof url !== "string") {
      continue;
    }
    if (item.type === "wawacity") {
      wawacityUrl.value = url;
    }
    if (item.type === "free_telecharger") {
      freeTelechargerUrl.value = url;
    }
    if (item.type === "torrentio") {
      torrentioUrl.value = url;
    }
  }
}

async function loadSettings() {
  const body = await fetchSettings();
  settingsRows.value = body.settings;
  if (body.source_defaults) {
    defaultTorrentioUrl.value = body.source_defaults.torrentio_base_url;
  }
  const delay = applySettingNumber(body.settings, "source_request_delay_seconds");
  if (delay !== undefined) {
    requestDelay.value = delay;
  }
  const cache = applySettingNumber(body.settings, "source_cache_seconds");
  if (cache !== undefined) {
    cacheSeconds.value = cache;
  }
  const backoff = applySettingNumber(body.settings, "source_error_backoff_min");
  if (backoff !== undefined) {
    errorBackoffMin.value = backoff;
  }
  const cooldown = applySettingNumber(body.settings, "remote_search_cooldown_hours");
  if (cooldown !== undefined) {
    remoteSearchCooldownHours.value = cooldown;
  }
  for (const row of body.settings) {
    if (row.key === "scan_episode_sources_fallback") {
      scanEpisodeSourcesFallback.value = row.value === true || row.value === "true";
    }
  }
  for (const row of body.settings) {
    if (row.key === "hive_only") {
      hiveOnlyActive.value = row.value === true || row.value === "true";
    }
    if (row.key === "download_source_order") {
      const next = settingAsCommaList(row.value);
      if (next) {
        sourceOrder.value = next;
      }
    }
    if (row.key === "hoster_preference") {
      const comma = settingAsCommaList(row.value);
      hosterPreferenceStored.value = comma;
      const tokens = settingCommaTokens(comma);
      if (tokens.length) {
        hosterOrder.value = tokens;
      }
    }
    if (row.key === "wawacity_base_url") {
      const next = settingAsString(row.value).trim();
      if (next) {
        wawacityUrl.value = next;
      }
    }
    if (row.key === "wawacity_user_agent") {
      wawacityAgent.value = settingAsString(row.value);
    }
    if (row.key === "catalog_wawacity_enabled") {
      catalogWawacityEnabled.value = row.value === true || row.value === "true";
    }
    if (row.key === "free_telecharger_user_agent") {
      freeTelechargerAgent.value = settingAsString(row.value);
    }
    if (row.key === "torrentio_base_url") {
      const next = settingAsString(row.value).trim();
      if (next) {
        torrentioUrl.value = next;
      }
    }
    if (row.key === "comet_base_urls") {
      const lines = settingAsLineList(row.value);
      if (lines.length) {
        cometInstanceUrls.value = lines;
      }
    }
    if (row.key === "comet_base_url" && !cometInstanceUrls.value.length) {
      const legacy = settingAsString(row.value).trim();
      if (legacy) {
        cometInstanceUrls.value = [legacy];
      }
    }
    if (row.key === "stremio_addons") {
      const raw = row.value;
      if (Array.isArray(raw)) {
        stremioAddonRows.value = raw
          .filter((item): item is Record<string, unknown> => item && typeof item === "object")
          .map((item) => ({
            url: String(item.url ?? "").trim(),
            enabled: item.enabled !== false && item.enabled !== "false" && item.enabled !== "0",
          }))
          .filter((item) => item.url);
      } else if (typeof raw === "string" && raw.trim()) {
        try {
          const parsed = JSON.parse(raw) as unknown;
          if (Array.isArray(parsed)) {
            stremioAddonRows.value = parsed
              .filter((item): item is Record<string, unknown> => item && typeof item === "object")
              .map((item) => ({
                url: String(item.url ?? "").trim(),
                enabled: item.enabled !== false,
              }))
              .filter((item) => item.url);
          }
        } catch {
          /* invalid JSON left empty */
        }
      }
    }
  }
}

async function refresh() {
  await Promise.all([loadStatuses(), loadHiveRuches(), loadWawacityDomain(), refreshServiceStatus()]);
}

onMounted(async () => {
  try {
    await loadSettings();
    await loadProviders();
    await refresh();
    await refreshServiceStatus();
  } catch (err) {
    error.value = userFacingApiError(err, "Chargement des sources impossible.");
  }
});

async function saveCore() {
  message.value = "";
  error.value = "";
  saving.value = true;
  try {
    await patchSettings({
      values: {
        download_source_order: resolvedDownloadSourceOrder(),
        source_request_delay_seconds: requestDelay.value,
        source_cache_seconds: cacheSeconds.value,
        source_error_backoff_min: errorBackoffMin.value,
        remote_search_cooldown_hours: remoteSearchCooldownHours.value,
        scan_episode_sources_fallback: scanEpisodeSourcesFallback.value,
        hoster_preference: resolvedHosterPreference(),
        wawacity_base_url: wawacityUrl.value,
        wawacity_user_agent: wawacityAgent.value,
        catalog_wawacity_enabled: catalogWawacityEnabled.value,
        free_telecharger_user_agent: freeTelechargerAgent.value,
        torrentio_base_url: torrentioUrl.value,
        comet_base_urls: cometInstanceUrls.value.join("\n"),
        comet_base_url: cometInstanceUrls.value[0] ?? "",
        stremio_addons: JSON.stringify(stremioAddonRows.value),
      },
    });
    await saveProviderUrls();
    message.value = "Enregistré.";
    await refresh();
  } catch (err) {
    error.value = userFacingApiError(err, "Enregistrement impossible.");
  } finally {
    saving.value = false;
  }
}

async function saveProviderUrls() {
  for (const provider of sourceProviders.value) {
    if (provider.type === "wawacity") {
      await api(`/api/v1/providers/${provider.id}`, {
        method: "PATCH",
        body: JSON.stringify({ config: { base_url: wawacityUrl.value } }),
      });
    }
    if (provider.type === "free_telecharger") {
      await api(`/api/v1/providers/${provider.id}`, {
        method: "PATCH",
        body: JSON.stringify({ config: { base_url: freeTelechargerUrl.value } }),
      });
    }
    if (provider.type === "torrentio") {
      await api(`/api/v1/providers/${provider.id}`, {
        method: "PATCH",
        body: JSON.stringify({ config: { base_url: torrentioUrl.value } }),
      });
    }
    if (provider.type === "comet") {
      await api(`/api/v1/providers/${provider.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          config: {
            base_url: cometInstanceUrls.value[0] ?? "",
            base_urls: [...cometInstanceUrls.value],
          },
        }),
      });
    }
    if (provider.type === "stremio_addons") {
      await api(`/api/v1/providers/${provider.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          config: {
            base_url: stremioAddonRows.value[0]?.url ?? "",
            addons: stremioAddonRows.value.map((row) => ({
              url: row.url,
              enabled: row.enabled,
            })),
          },
        }),
      });
    }
  }
}

async function revertWawacityDomain() {
  try {
    wawacityDomain.value = await api("/api/v1/wawacity/domain/revert", { method: "POST" });
    await loadSettings();
    await loadProviders();
    message.value = "Domaine Wawacity rétabli.";
  } catch (err) {
    error.value = userFacingApiError(err, "Retour au domaine précédent impossible.");
  }
}

type ProbeResultRow = {
  source: string;
  label: string;
  issue: string;
  link_count: number;
  reason: string | null;
  duration_ms: number;
};

async function probeOneSource(query: string, sourceId: string): Promise<ProbeResultRow[]> {
  const body = await api<{ results: ProbeResultRow[]; profile_name?: string | null }>("/api/v1/settings/sources/probe", {
    method: "POST",
    body: JSON.stringify({
      query,
      tmdb_id: probeTmdb.value.trim() ? Number(probeTmdb.value.trim()) : null,
      sources: [sourceId],
    }),
  });
  if (body.profile_name) {
    probeProfileName.value = body.profile_name;
  }
  if (sourceId === "stremio_addons") {
    return body.results ?? [];
  }
  const row = body.results[0];
  return row ? [row] : [];
}

async function runProbe(sources?: string[]) {
  probeError.value = "";
  probeResults.value = [];
  probeProfileName.value = null;
  const query = probeQuery.value.trim();
  if (!query) {
    probeError.value = "Indiquez un titre (film ou épisode S01E01).";
    return;
  }
  const targets = sources?.length ? sources : [...orderedSources.value];
  probeBusy.value = true;
  try {
    for (const sourceId of targets) {
      try {
        const rows = await probeOneSource(query, sourceId);
        if (rows.length) {
          probeResults.value = [...probeResults.value, ...rows];
        }
      } catch (err) {
        const label = labelForSource(sourceId);
        probeResults.value = [
          ...probeResults.value,
          {
            source: sourceId,
            label,
            issue: "error",
            link_count: 0,
            reason: userFacingApiError(err, "Test impossible."),
            duration_ms: 0,
          },
        ];
      }
    }
    probeFinishedAt.value = new Date().toISOString();
    await loadStatuses();
  } finally {
    probeBusy.value = false;
  }
}

function toggleExpanded(id: string) {
  expanded[id] = !expanded[id];
}

function probeRowDetail(row: ProbeResultRow): string {
  let base = "";
  if (row.reason) {
    base = row.reason;
  } else if (row.link_count) {
    base = `${row.link_count} lien${row.link_count > 1 ? "s" : ""}`;
  } else if (row.issue === "empty") {
    base = "aucune source";
  } else {
    base = row.issue;
  }
  const profile = probeProfileName.value;
  if (profile && base && !base.toLowerCase().includes("profil")) {
    return `${base} — profil « ${profile} »`;
  }
  return base;
}

function formatProbeMs(ms: number): string {
  if (ms >= 1000) {
    return `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
  }
  return `${ms} ms`;
}

const SOURCE_BLURBS: Record<string, string> = {
  wawacity: "Site de liens — hébergeurs via AllDebrid",
  free_telecharger: "Site de liens — hébergeurs via AllDebrid",
  hive: "Pair à pair entre tes instances",
  comet: "Cache AllDebrid — instances publiques sans clé",
  torrentio: "Addon public sans clé — aimant envoyé à AllDebrid",
  stremio_addons:
    "Plusieurs addons Stremio — torrents ou hébergeurs (profil qualité, sans clé vers les addons)",
};
</script>

<template>
  <div class="settings-sources settings-section stack">
    <header class="sources-head">
      <h2 class="settings-section-title">Sources de téléchargement</h2>
      <p class="hint">
        Ordre, tests et réglages par source. Une fiche peut avoir son propre ordre (fiche Médias &gt; Source).
      </p>
    </header>

    <p v-if="!downloadReady && blockedMessage" class="hint source-blocked-banner" role="status">
      {{ blockedMessage }}
      <RouterLink to="/reglages/jetons">API et jetons</RouterLink>
      ou
      <RouterLink to="/reglages/hive">Hive</RouterLink>.
    </p>

    <p v-if="hiveOnlyActive" class="hint" role="status" data-testid="hive-only-sources-banner">
      Ruche seule est activée : seules les sources Hive sont utilisées.
    </p>

    <template v-if="downloadReady">
    <section class="panel stack source-order-panel">
      <h3>Ordre des sources</h3>
      <p class="hint">
        Les sources sont essayées dans cet ordre. Une source désactivée reste visible, en bas de liste.
      </p>
      <SourceRank v-model="sourceOrder" order-only :visible-ids="displaySourceIds" />
      <button type="button" class="btn" :disabled="saving" @click="saveCore">Enregistrer l’ordre</button>
    </section>

    <section class="panel stack source-probe-panel">
      <h3>Tester les sources</h3>
      <label>
        <span>Titre</span>
        <input v-model="probeQuery" placeholder="Titre fictif ou Titre fictif S01E02" />
      </label>
      <label>
        <span>TMDB (optionnel)</span>
        <input v-model="probeTmdb" inputmode="numeric" placeholder="900101" />
      </label>
      <button type="button" class="btn primary" :disabled="probeBusy" @click="runProbe()">
        {{ probeBusy ? "Test en cours…" : "Tester toutes" }}
      </button>
      <ul v-if="probeResults.length" class="source-probe-results">
        <li v-for="row in probeResults" :key="row.source + ':' + row.label">
          <span :class="statusDotClass(row.source.split(':')[0])" aria-hidden="true"></span>
          <span class="source-probe-name">{{ row.label }}</span>
          <span class="source-probe-detail">{{ probeRowDetail(row) }}</span>
          <span class="source-probe-ms">{{ formatProbeMs(row.duration_ms) }}</span>
        </li>
      </ul>
      <p v-if="probeProfileName" class="hint">Profil utilisé : {{ probeProfileName }}</p>
      <p v-if="probeFinishedAt" class="hint">
        Test fait à {{ formatParisClock(probeFinishedAt) }} — aucun téléchargement lancé.
      </p>
      <p v-if="probeError" class="error">{{ probeError }}</p>
    </section>

    <p v-if="serviceStatusLoaded && showAdGateLine" class="hint source-ad-gate" role="status">
      Disponible après connexion d'AllDebrid →
      <RouterLink to="/reglages/jetons">API et jetons</RouterLink>
    </p>

    <section v-if="!serviceStatusLoaded || adConnected" class="panel stack source-rhythm-panel">
      <h3>Rythme des requêtes (toutes les sources)</h3>
      <p class="hint">
        {{ requestDelay ?? "—" }} s entre requêtes —
        {{ cacheSeconds != null ? Math.round(cacheSeconds / 60) : "—" }} min de cache —
        {{ errorBackoffMin ?? "—" }}
        min de recul après erreur.
      </p>
      <label>
        <span>Délai entre requêtes (secondes)</span>
        <input
          v-model.number="requestDelay"
          type="number"
          :min="settingBoundMin(settingsRows, 'source_request_delay_seconds', 2)"
          :max="settingBoundMax(settingsRows, 'source_request_delay_seconds', 60)"
        />
      </label>
      <label>
        <span>Cache des pages (secondes)</span>
        <input
          v-model.number="cacheSeconds"
          type="number"
          :min="settingBoundMin(settingsRows, 'source_cache_seconds', 0)"
          :max="settingBoundMax(settingsRows, 'source_cache_seconds', 3600)"
        />
      </label>
      <label>
        <span>Recul après erreur (minutes)</span>
        <input
          v-model.number="errorBackoffMin"
          type="number"
          :min="settingBoundMin(settingsRows, 'source_error_backoff_min', 30)"
          :max="settingBoundMax(settingsRows, 'source_error_backoff_min', 1440)"
        />
      </label>
      <label>
        <span>Délai entre deux recherches distantes d'une même fiche (heures)</span>
        <input
          v-model.number="remoteSearchCooldownHours"
          type="number"
          :min="settingBoundMin(settingsRows, 'remote_search_cooldown_hours', 1)"
          :max="settingBoundMax(settingsRows, 'remote_search_cooldown_hours', 72)"
        />
      </label>
      <label class="switch-line">
        <span>Repli scan Comet / Torrentio / addons Stremio si aucune page « liens »</span>
        <span class="switch">
          <input v-model="scanEpisodeSourcesFallback" type="checkbox" />
          <span class="switch-ui" aria-hidden="true"></span>
        </span>
      </label>
      <HosterOrderList v-model="hosterOrder" />
      <button type="button" class="btn" :disabled="saving" @click="saveCore">Enregistrer le rythme</button>
    </section>

    <article
      v-for="id in visibleSourceCards"
      :key="id"
      class="panel source-card"
      :class="{ expanded: expanded[id], 'is-off': !isEnabled(id) }"
    >
      <header class="source-card-head">
        <span class="source-card-rank">{{ cardRank(id) }}</span>
        <div class="source-card-titles">
          <strong>{{ labelForSource(id) }}</strong>
          <span class="hint">{{ SOURCE_BLURBS[id] }}</span>
        </div>
        <div class="source-card-status" :class="{ 'is-disabled-status': !isEnabled(id) }">
          <span v-if="isEnabled(id)" :class="statusDotClass(id)" aria-hidden="true"></span>
          <span>{{ statusLine(id) }}</span>
        </div>
        <label class="source-enabled switch-line">
          <span>{{ isEnabled(id) ? "Activée" : "Désactivée" }}</span>
          <span class="switch">
            <input type="checkbox" :checked="isEnabled(id)" @change="onToggleEnabled(id, ($event.target as HTMLInputElement).checked)" />
            <span class="switch-ui" aria-hidden="true"></span>
          </span>
        </label>
      </header>
      <p v-if="lastProbeLine(id)" class="hint source-card-meta">{{ lastProbeLine(id) }}</p>
      <p v-if="lastSuccessLine(id)" class="hint source-card-meta">{{ lastSuccessLine(id) }}</p>
      <p
        v-if="isEnabled(id) && statusBySource.get(id)?.state === 'down' && statusBySource.get(id)?.message"
        class="error"
      >
        {{ statusBySource.get(id)?.message }}
      </p>
      <div class="source-card-actions">
        <button
          v-if="isEnabled(id) && (!serviceStatusLoaded || isSourceAvailable(id))"
          type="button"
          class="btn btn-sm"
          :disabled="probeBusy"
          @click="runProbe([id])"
        >
          Tester
        </button>
        <button type="button" class="btn btn-sm" @click="toggleExpanded(id)">
          {{ expanded[id] ? "Masquer ▾" : "Réglages ▾" }}
        </button>
      </div>

      <div v-if="expanded[id]" class="source-card-body stack">
        <template v-if="id === 'wawacity'">
          <div
            v-if="wawacityDomain?.candidate && statusBySource.get('wawacity')?.available"
            class="source-info banner"
          >
            Domaine changé automatiquement.
            <button v-if="wawacityDomain?.previous" type="button" class="btn btn-sm" @click="revertWawacityDomain">
              Revenir à l’ancien
            </button>
          </div>
          <label>
            <span>Adresse du site</span>
            <input v-model="wawacityUrl" placeholder="https://domaine-actuel.example" />
          </label>
          <label>
            <span>User-Agent</span>
            <input v-model="wawacityAgent" placeholder="Navigateur, vide = valeur par défaut" />
          </label>
          <label class="settings-checkbox">
            <input v-model="catalogWawacityEnabled" type="checkbox" data-testid="catalog-wawacity-enabled" />
            <span>Afficher les nouveautés Wawacity dans Nouveautés (films et séries)</span>
          </label>
          <p class="hint">
            Si décoché, le worker n’actualise plus le catalogue Wawacity et l’onglet disparaît des pages Nouveautés.
          </p>
        </template>

        <template v-else-if="id === 'free_telecharger'">
          <label>
            <span>Adresse du site</span>
            <input v-model="freeTelechargerUrl" placeholder="https://catalogue-neutre.example" />
          </label>
          <label>
            <span>User-Agent</span>
            <input v-model="freeTelechargerAgent" placeholder="Navigateur, vide = valeur par défaut" />
          </label>
        </template>

        <template v-else-if="id === 'hive'">
          <p class="hint">Hive se règle dans sa propre page : ruches et partage.</p>
          <RouterLink class="btn" :to="{ name: 'settings-hive' }">Ouvrir Réglages Hive</RouterLink>
        </template>

        <template v-else-if="id === 'comet'">
          <p class="hint">Clé AllDebrid jamais envoyée aux instances publiques.</p>
          <CometInstanceList v-model="cometInstanceUrls" />
        </template>

        <template v-else-if="id === 'torrentio'">
          <label>
            <span>Adresse de l’addon</span>
            <input v-model="torrentioUrl" :placeholder="defaultTorrentioUrl || 'https://torrentio-addon.example'" />
          </label>
          <p class="hint">Sans clé : MediaTracker envoie lui-même l’aimant à AllDebrid.</p>
        </template>

        <template v-else-if="id === 'stremio_addons'">
          <p class="hint">Aucune URL réelle par défaut. Les clés collées dans l’URL sont retirées avant enregistrement.</p>
          <StremioAddonList v-model="stremioAddonRows" />
        </template>

        <button type="button" class="btn" :disabled="saving" @click="saveCore">Enregistrer</button>
      </div>
    </article>

    <p v-if="message" class="hint">{{ message }}</p>
    <p v-if="error" class="error">{{ error }}</p>
    </template>
  </div>
</template>
