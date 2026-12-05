<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";

import HomeGridSection from "../components/HomeGridSection.vue";
import HomePosterGrid from "../components/HomePosterGrid.vue";
import HomePersonalBlocks from "../components/HomePersonalBlocks.vue";
import HomeToSortBlock, { type ToSortPayload } from "../components/HomeToSortBlock.vue";
import MediaQuickView from "../components/MediaQuickView.vue";
import PosterCard from "../components/PosterCard.vue";
import StatusIcon from "../components/StatusIcon.vue";
import { api, userFacingApiError } from "../api";
import { useConnectivity } from "../pwa/connectivity";
import { useHiveEnabled } from "../composables/useHive";
import type { HiveMediaSummary } from "../hive/hiveBadges";
import { fetchHiveMediaSummaries } from "../media/hiveMediaSummaries";
import type { HomePersonalDashboardSlice } from "../homeDashboardTypes";
import type { HomeSectionKey } from "../homeFilters";
import { mediaKind, tmdbPage } from "../labels";
import type { QuickTarget } from "../quick";
import { fetchSettings } from "../settings";
import { tmdbRatingLabel } from "../tmdbRatingLabel";
import { tmdbCatalogHomeHint } from "./settings/tmdbCatalogMeta";

interface TmdbCard {
  tmdb_id: number;
  media_type: string;
  title: string;
  year?: number | null;
  overview?: string | null;
  poster_url?: string | null;
  vote_average?: number | null;
  subtitle?: string | null;
  followed?: boolean;
  in_library?: boolean;
  media_id?: number | null;
  tmdb_url?: string | null;
  hive_work_key?: string | null;
}

interface TmdbHome {
  cinema_films: TmdbCard[];
  streaming_films: TmdbCard[];
  physical_films: TmdbCard[];
  new_series: TmdbCard[];
  on_air_series: TmdbCard[];
  hive_dispos: TmdbCard[];
}

type SectionKey = "cinema" | "streaming" | "physical" | "newSeries" | "onAir" | "hive";

const board = ref<TmdbHome | null>(null);
const personalBoard = ref<HomePersonalDashboardSlice | null>(null);
const error = ref("");
const loading = ref(false);
const quick = ref<QuickTarget | null>(null);
const quickFollow = ref(false);
const expanded = ref<Partial<Record<SectionKey, boolean>>>({});
const personalExpanded = ref<Partial<Record<HomeSectionKey, boolean>>>({});
const progressSort = ref<"name" | "watched">("name");
const wide = ref(true);
const catalogHint = ref("Rangées alimentées par TMDB.");
const hiveFollowBusy = ref<Record<string, boolean>>({});
const toSortBoard = ref<ToSortPayload | null>(null);
const toSortError = ref("");
const toSortLoading = ref(false);
const { hiveEnabled } = useHiveEnabled();
const { serverActionsDisabled } = useConnectivity();
const hiveSummaries = ref<Record<number, HiveMediaSummary>>({});
const hiveShareResult = ref<{ primary: string; secondary: string } | null>(null);
let mediaQuery: MediaQueryList | null = null;

const personalMediaIds = computed(() => {
  const board = personalBoard.value;
  if (!board) {
    return [];
  }
  const ids = new Set<number>();
  for (const row of board.progress ?? []) {
    ids.add(row.media_id);
  }
  for (const row of board.upcoming_week ?? []) {
    ids.add(row.media_id);
  }
  for (const row of board.recent_downloads ?? []) {
    ids.add(row.media_id);
  }
  for (const row of board.to_watch_groups ?? []) {
    ids.add(row.media_id);
  }
  return [...ids];
});

async function refreshHiveSummaries() {
  if (!hiveEnabled.value || !personalMediaIds.value.length) {
    hiveSummaries.value = {};
    return;
  }
  try {
    hiveSummaries.value = await fetchHiveMediaSummaries(api, personalMediaIds.value);
  } catch {
    /* les pastilles restent absentes */
  }
}

function onHiveShareResult(payload: { primary: string; secondary: string }) {
  hiveShareResult.value = payload;
}

watch([personalMediaIds, hiveEnabled], () => {
  void refreshHiveSummaries();
});

function syncWide() {
  wide.value = mediaQuery ? mediaQuery.matches : window.innerWidth >= 720;
}

function togglePersonalSection(key: HomeSectionKey) {
  personalExpanded.value[key] = !personalExpanded.value[key];
}

function isExpanded(key: SectionKey): boolean {
  return Boolean(expanded.value[key]);
}

function toggleSection(key: SectionKey) {
  expanded.value[key] = !isExpanded(key);
}

function sliceSection<T>(key: SectionKey, items: T[]): T[] {
  if (isExpanded(key)) {
    return items;
  }
  const cap = wide.value ? 7 : 6;
  return items.slice(0, cap);
}

function showQuick(target: QuickTarget, follow = false) {
  quickFollow.value = follow;
  quick.value = target;
}

function fromTmdb(card: TmdbCard, follow = false) {
  showQuick(
    {
      title: card.title,
      year: card.year ?? null,
      overview: card.overview ?? null,
      posterUrl: card.poster_url ?? null,
      mediaType: card.media_type,
      followed: Boolean(card.followed),
      tmdbId: card.tmdb_id,
      tmdbUrl: card.tmdb_url || tmdbPage(card.tmdb_id, card.media_type),
      mediaId: card.media_id ?? null,
    },
    follow,
  );
}

function hiveFollowKey(card: TmdbCard): string {
  return card.hive_work_key?.trim() || `tmdb-${card.tmdb_id}`;
}

async function followHive(card: TmdbCard) {
  const key = hiveFollowKey(card);
  if (hiveFollowBusy.value[key] || !card.hive_work_key?.trim()) {
    return;
  }
  hiveFollowBusy.value[key] = true;
  error.value = "";
  try {
    await api(`/api/v1/hive/catalogue/${card.hive_work_key.trim()}/follow`, { method: "POST" });
    await load();
  } catch (err) {
    error.value = userFacingApiError(err, "Impossible de suivre cette œuvre.");
  } finally {
    hiveFollowBusy.value[key] = false;
  }
}

function metaHint(card: TmdbCard): string {
  const parts: string[] = [];
  if (card.year) {
    parts.push(String(card.year));
  }
  parts.push(mediaKind(card.media_type));
  const rating = tmdbRatingLabel(card.vote_average ?? null);
  if (rating) {
    parts.push(`TMDB ${rating}/10`);
  }
  return parts.join(" · ");
}

async function loadToSort() {
  toSortLoading.value = true;
  toSortError.value = "";
  try {
    toSortBoard.value = await api<ToSortPayload>("/api/v1/dashboard/to-sort");
  } catch {
    toSortError.value = "Le bloc À trier est indisponible.";
  } finally {
    toSortLoading.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [tmdbHome, dashboard] = await Promise.all([
      api<TmdbHome>("/api/v1/tmdb-trial/home"),
      api<HomePersonalDashboardSlice & Record<string, unknown>>("/api/v1/dashboard"),
    ]);
    board.value = tmdbHome;
    personalBoard.value = {
      to_watch_groups: dashboard.to_watch_groups ?? [],
      upcoming_week: dashboard.upcoming_week ?? [],
      recent_downloads: dashboard.recent_downloads ?? [],
      progress: dashboard.progress ?? [],
      downloads_active: dashboard.downloads_active ?? [],
      downloads_failed: dashboard.downloads_failed ?? [],
    };
  } catch (err) {
    error.value = userFacingApiError(err, "Chargement impossible.");
    board.value = null;
    personalBoard.value = null;
  } finally {
    loading.value = false;
  }
}

async function loadCatalogHint() {
  try {
    const page = await fetchSettings();
    const map = new Map(page.settings?.map((row) => [row.key, row.value]));
    const region = String(map.get("tmdb_region") || "FR");
    const language = String(map.get("tmdb_display_language") || "fr-FR");
    catalogHint.value = tmdbCatalogHomeHint(region, language);
  } catch {
    catalogHint.value = "Rangées alimentées par TMDB.";
  }
}

onMounted(() => {
  mediaQuery = window.matchMedia("(min-width: 720px)");
  syncWide();
  mediaQuery.addEventListener("change", syncWide);
  void loadCatalogHint();
  void load();
  void loadToSort();
});

onUnmounted(() => {
  mediaQuery?.removeEventListener("change", syncWide);
});
</script>

<template>
  <section class="stack home-page">
    <div class="row home-title-row">
      <h1>Accueil</h1>
      <router-link v-if="!wide" to="/decouvrir" class="discover-entry">Découvrir</router-link>
    </div>
    <p class="hint">{{ catalogHint }}</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="loading" class="hint">Chargement…</p>

  <div v-if="hiveShareResult" class="media-library-share-result panel" role="status">
    <div class="media-library-share-result-body">
      <p class="media-library-share-result-primary">{{ hiveShareResult.primary }}</p>
      <p v-if="hiveShareResult.secondary" class="hint">{{ hiveShareResult.secondary }}</p>
    </div>
    <button type="button" class="media-library-share-result-close" aria-label="Fermer" @click="hiveShareResult = null">
      ×
    </button>
  </div>

    <HomeToSortBlock
      :board="toSortBoard"
      :error="toSortError"
      :loading="toSortLoading"
      @changed="loadToSort"
    />

    <HomePersonalBlocks
      v-if="personalBoard"
      :board="personalBoard"
      :order="['progress', 'upcomingWeek', 'recentDownloads', 'toWatch']"
      :wide="wide"
      :expanded="personalExpanded"
      hide-when-empty
      show-download-progress
      to-watch-empty-link="none"
      :progress-sort="progressSort"
      :hive-enabled="hiveEnabled"
      :hive-summaries="hiveSummaries"
      :server-actions-disabled="serverActionsDisabled"
      @update:progress-sort="progressSort = $event"
      @toggle="togglePersonalSection"
      @open-quick="showQuick($event)"
      @hive-share-result="onHiveShareResult"
      @hive-changed="refreshHiveSummaries"
    />

    <template v-if="board">
      <HomeGridSection
        :section-id="'tmdb-cinema'"
        title="Films au cinéma"
        :count="board.cinema_films.length"
        hint="Sorties salles (types TMDB 2 et 3, région FR)"
        :items-length="board.cinema_films.length"
        :expanded="isExpanded('cinema')"
        :wide="wide"
        @toggle="toggleSection('cinema')"
      >
        <template #default>
          <p v-if="!board.cinema_films.length" class="hint">Aucun film pour le moment.</p>
          <HomePosterGrid v-else>
            <PosterCard
              v-for="card in sliceSection('cinema', board.cinema_films)"
              :key="`ci-${card.tmdb_id}`"
              :poster-url="card.poster_url"
              :title="card.title"
              kind-label="Film"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : null"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
                <span v-if="card.followed || card.in_library" class="hint icon-line">
                  <StatusIcon v-if="card.followed" name="followed" label="Suivi" />
                  <StatusIcon v-if="card.in_library" name="disk" label="En bibliothèque" />
                </span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button type="button" class="icon-button" title="Suivre" @click="fromTmdb(card, true)">
                    <StatusIcon name="followed" label="Suivre" />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>

      <HomeGridSection
        :section-id="'tmdb-streaming'"
        title="Films en streaming / VOD"
        :count="board.streaming_films.length"
        hint="Type 4, plateformes FR"
        :items-length="board.streaming_films.length"
        :expanded="isExpanded('streaming')"
        :wide="wide"
        @toggle="toggleSection('streaming')"
      >
        <template #default>
          <p v-if="!board.streaming_films.length" class="hint">Aucun film pour le moment.</p>
          <HomePosterGrid v-else>
            <PosterCard
              v-for="card in sliceSection('streaming', board.streaming_films)"
              :key="`st-${card.tmdb_id}`"
              :poster-url="card.poster_url"
              :title="card.title"
              kind-label="Film"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : null"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
                <span v-if="card.followed || card.in_library" class="hint icon-line">
                  <StatusIcon v-if="card.followed" name="followed" label="Suivi" />
                  <StatusIcon v-if="card.in_library" name="disk" label="En bibliothèque" />
                </span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button type="button" class="icon-button" title="Suivre" @click="fromTmdb(card, true)">
                    <StatusIcon name="followed" label="Suivre" />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>

      <HomeGridSection
        :section-id="'tmdb-physical'"
        title="Films DVD / Blu-ray"
        :count="board.physical_films.length"
        hint="Type 5, région FR"
        :items-length="board.physical_films.length"
        :expanded="isExpanded('physical')"
        :wide="wide"
        @toggle="toggleSection('physical')"
      >
        <template #default>
          <p v-if="!board.physical_films.length" class="hint">Aucun film pour le moment.</p>
          <HomePosterGrid v-else>
            <PosterCard
              v-for="card in sliceSection('physical', board.physical_films)"
              :key="`ph-${card.tmdb_id}`"
              :poster-url="card.poster_url"
              :title="card.title"
              kind-label="Film"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : null"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
                <span v-if="card.followed || card.in_library" class="hint icon-line">
                  <StatusIcon v-if="card.followed" name="followed" label="Suivi" />
                  <StatusIcon v-if="card.in_library" name="disk" label="En bibliothèque" />
                </span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button type="button" class="icon-button" title="Suivre" @click="fromTmdb(card, true)">
                    <StatusIcon name="followed" label="Suivre" />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>

      <HomeGridSection
        :section-id="'tmdb-new-series'"
        title="Nouvelles séries"
        :count="board.new_series.length"
        hint="Première diffusion récente (watch_region FR)"
        :items-length="board.new_series.length"
        :expanded="isExpanded('newSeries')"
        :wide="wide"
        @toggle="toggleSection('newSeries')"
      >
        <template #default>
          <p v-if="!board.new_series.length" class="hint">Aucune série pour le moment.</p>
          <HomePosterGrid v-else>
            <PosterCard
              v-for="card in sliceSection('newSeries', board.new_series)"
              :key="`ns-${card.tmdb_id}`"
              :poster-url="card.poster_url"
              :title="card.title"
              kind-label="Série"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : null"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
                <span v-if="card.followed || card.in_library" class="hint icon-line">
                  <StatusIcon v-if="card.followed" name="followed" label="Suivi" />
                  <StatusIcon v-if="card.in_library" name="disk" label="En bibliothèque" />
                </span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button type="button" class="icon-button" title="Suivre" @click="fromTmdb(card, true)">
                    <StatusIcon name="followed" label="Suivre" />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>

      <HomeGridSection
        :section-id="'tmdb-on-air'"
        title="Séries en cours / à l'antenne"
        :count="board.on_air_series.length"
        hint="Épisodes diffusés en France (air_date -14 j / +7 j)"
        :items-length="board.on_air_series.length"
        :expanded="isExpanded('onAir')"
        :wide="wide"
        @toggle="toggleSection('onAir')"
      >
        <template #default>
          <p v-if="!board.on_air_series.length" class="hint">Aucune série pour le moment.</p>
          <HomePosterGrid v-else>
            <PosterCard
              v-for="card in sliceSection('onAir', board.on_air_series)"
              :key="`oa-${card.tmdb_id}`"
              :poster-url="card.poster_url"
              :title="card.title"
              kind-label="Série"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : null"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
                <span v-if="card.followed || card.in_library" class="hint icon-line">
                  <StatusIcon v-if="card.followed" name="followed" label="Suivi" />
                  <StatusIcon v-if="card.in_library" name="disk" label="En bibliothèque" />
                </span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button type="button" class="icon-button" title="Suivre" @click="fromTmdb(card, true)">
                    <StatusIcon name="followed" label="Suivre" />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>

      <HomeGridSection
        v-if="board.hive_dispos.length"
        :section-id="'tmdb-hive-dispos'"
        title="Dernières dispos Hive"
        :count="board.hive_dispos.length"
        hint="Identique à l'accueil classique"
        :items-length="board.hive_dispos.length"
        :expanded="isExpanded('hive')"
        :wide="wide"
        @toggle="toggleSection('hive')"
      >
        <template #default>
          <HomePosterGrid>
            <PosterCard
              v-for="card in sliceSection('hive', board.hive_dispos)"
              :key="`hd-${card.hive_work_key}`"
              :poster-url="card.poster_url"
              :title="card.title"
              :kind-label="mediaKind(card.media_type)"
              :fiche-to="card.media_id ? `/medias/${card.media_id}` : { path: `/hive/catalogue/${card.hive_work_key}` }"
              :fallback="card.title"
              @open="fromTmdb(card)"
            >
              <template #meta>
                <strong>{{ card.title }}</strong>
                <span class="hint">{{ metaHint(card) }}</span>
              </template>
              <template v-if="!card.followed" #actions>
                <p class="card-actions">
                  <button
                    type="button"
                    class="icon-button"
                    data-testid="hive-follow"
                    :title="hiveFollowBusy[hiveFollowKey(card)] ? 'En cours…' : 'Suivre'"
                    :disabled="hiveFollowBusy[hiveFollowKey(card)]"
                    @click="followHive(card)"
                  >
                    <StatusIcon
                      name="followed"
                      :label="hiveFollowBusy[hiveFollowKey(card)] ? 'En cours…' : 'Suivre'"
                    />
                  </button>
                </p>
              </template>
            </PosterCard>
          </HomePosterGrid>
        </template>
      </HomeGridSection>
    </template>

    <MediaQuickView
      :target="quick"
      :follow="quickFollow"
      :hive-enabled="hiveEnabled"
      :hive-summary="quick?.mediaId ? hiveSummaries[quick.mediaId] : undefined"
      :server-actions-disabled="serverActionsDisabled"
      @close="quick = null"
      @changed="load"
      @hive-share-result="onHiveShareResult"
      @hive-changed="refreshHiveSummaries"
    />
  </section>
</template>

<style scoped>
.home-title-row {
  align-items: center;
  gap: 0.75rem;
}

.discover-entry {
  margin-left: auto;
  padding: 0.4rem 0.85rem;
  border-radius: 999px;
  background: var(--accent, #3b82f6);
  color: #fff;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}

.media-library-share-result {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  margin: 0.5rem 0 1rem;
}

.media-library-share-result-primary {
  margin: 0;
  font-weight: 600;
}

.media-library-share-result-close {
  border: 0;
  background: transparent;
  font-size: 1.25rem;
  line-height: 1;
  cursor: pointer;
}
</style>
