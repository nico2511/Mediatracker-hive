import type { HiveShareUiState } from "./hiveBadges";

export type HiveScopeMode = "series" | "season" | "episodes";

export interface ScopeEpisodeRow {
  id: number;
  season: number;
  episode: number;
  label: string;
}

export interface ScopeSeasonRow {
  number: number;
  label: string;
  episodes: ScopeEpisodeRow[];
}

export interface ScopeEpisodeInput {
  id: number;
  season: number | null;
  episode: number | null;
  downloaded: boolean;
  file_status?: string;
}

export function episodeOnDisk(row: ScopeEpisodeInput): boolean {
  return row.file_status === "present" || row.downloaded;
}

export function itemIsShared(state: HiveShareUiState | undefined): boolean {
  return Boolean(state?.shared && !state?.exclude_all);
}

export function buildScopeSeasons(episodes: ScopeEpisodeInput[]): ScopeSeasonRow[] {
  const buckets = new Map<number, ScopeEpisodeRow[]>();
  for (const row of episodes) {
    if (!episodeOnDisk(row)) {
      continue;
    }
    const season = row.season ?? 0;
    const episode = row.episode ?? 0;
    const list = buckets.get(season) ?? [];
    list.push({
      id: row.id,
      season,
      episode,
      label: `S${String(season).padStart(2, "0")}E${String(episode).padStart(2, "0")}`,
    });
    buckets.set(season, list);
  }
  return [...buckets.entries()]
    .sort(([a], [b]) => a - b)
    .map(([number, eps]) => ({
      number,
      label: number === 0 ? "Spéciaux" : `Saison ${number}`,
      episodes: eps.sort((a, b) => a.episode - b.episode),
    }));
}

export function initialSharedItemIds(
  onDiskIds: number[],
  states: Record<number, HiveShareUiState>,
): Set<number> {
  const shared = new Set<number>();
  for (const id of onDiskIds) {
    if (itemIsShared(states[id])) {
      shared.add(id);
    }
  }
  return shared;
}

export function inferInitialScopeMode(
  seasons: ScopeSeasonRow[],
  sharedIds: Set<number>,
): { mode: HiveScopeMode; season: number | null } {
  if (!sharedIds.size) {
    return { mode: "series", season: seasons[0]?.number ?? null };
  }
  const allIds = seasons.flatMap((s) => s.episodes.map((e) => e.id));
  if (allIds.length && allIds.every((id) => sharedIds.has(id))) {
    return { mode: "series", season: null };
  }
  for (const season of seasons) {
    const ids = season.episodes.map((e) => e.id);
    if (ids.length && ids.every((id) => sharedIds.has(id))) {
      return { mode: "season", season: season.number };
    }
  }
  return { mode: "episodes", season: null };
}

export function selectedIdsForMode(
  mode: HiveScopeMode,
  seasons: ScopeSeasonRow[],
  seasonNumber: number | null,
  pickedEpisodes: Set<number>,
): Set<number> {
  if (mode === "series") {
    return new Set(seasons.flatMap((s) => s.episodes.map((e) => e.id)));
  }
  if (mode === "season") {
    const season = seasons.find((s) => s.number === seasonNumber);
    return new Set(season?.episodes.map((e) => e.id) ?? []);
  }
  return new Set(pickedEpisodes);
}

export function diffSharedSets(
  initial: Set<number>,
  target: Set<number>,
): { toShare: number[]; toUnshare: number[] } {
  const toShare: number[] = [];
  const toUnshare: number[] = [];
  for (const id of target) {
    if (!initial.has(id)) {
      toShare.push(id);
    }
  }
  for (const id of initial) {
    if (!target.has(id)) {
      toUnshare.push(id);
    }
  }
  return { toShare, toUnshare };
}

/** Limite le diff au périmètre du mode (saison : n’affecte pas les autres saisons). */
export function diffSharedSetsForMode(
  mode: HiveScopeMode,
  seasons: ScopeSeasonRow[],
  seasonNumber: number | null,
  initial: Set<number>,
  target: Set<number>,
): { toShare: number[]; toUnshare: number[] } {
  if (mode === "season") {
    const seasonIds = selectedIdsForMode("season", seasons, seasonNumber, new Set());
    const scopedInitial = new Set([...initial].filter((id) => seasonIds.has(id)));
    return diffSharedSets(scopedInitial, target);
  }
  return diffSharedSets(initial, target);
}