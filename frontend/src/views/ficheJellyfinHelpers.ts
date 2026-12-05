export type JellyfinLinkState = "matched" | "unmatched" | "failed";

export interface JellyfinEpisodeRow {
  item_id: number;
  season: number | null;
  episode: number | null;
  matched: boolean;
  played: boolean;
  reason: string;
}

export interface JellyfinSeriesCandidate {
  id: string;
  name: string;
  year: number | null;
  original_title?: string | null;
  episode_count: number;
  year_within_one: boolean;
}

export interface JellyfinFicheDiag {
  configured: boolean;
  series_id: string | null;
  series_ids?: string[];
  series_name: string | null;
  manual_series_id?: string | null;
  synced_at: string | null;
  detail: string;
  summary?: string | null;
  episodes: JellyfinEpisodeRow[];
  unmatched?: JellyfinEpisodeRow[];
  link_state?: JellyfinLinkState;
  sync_ok?: boolean;
  watched_count?: number;
  present_count?: number;
  unmatched_count?: number;
  candidate?: JellyfinSeriesCandidate | null;
  sync_failed_since?: string | null;
}

export type JellyfinUiState = "matched-partial" | "matched-full" | "unmatched" | "failed" | "hidden";

export function jellyfinUiState(diag: JellyfinFicheDiag | null, failed: boolean): JellyfinUiState {
  if (!diag?.configured) {
    return "hidden";
  }
  if (failed) {
    return "failed";
  }
  if (diag.link_state === "unmatched" || diag.sync_ok === false) {
    return "unmatched";
  }
  const unmatched = diag.unmatched_count ?? diag.unmatched?.length ?? 0;
  return unmatched > 0 ? "matched-partial" : "matched-full";
}

export function jellyfinShowsSynchronisedPill(state: JellyfinUiState): boolean {
  return state === "matched-partial" || state === "matched-full";
}

export function jellyfinFoldSummary(diag: JellyfinFicheDiag | null, failed: boolean): string {
  const state = jellyfinUiState(diag, failed);
  if (state === "hidden" || !diag) {
    return "";
  }
  if (state === "failed") {
    return "Jellyfin : synchro en échec";
  }
  if (state === "unmatched") {
    return "Jellyfin : non rapprochée";
  }
  const unmatched = diag.unmatched_count ?? diag.unmatched?.length ?? 0;
  if (unmatched > 0) {
    const label = unmatched === 1 ? "1 non rapproché" : `${unmatched} non rapprochés`;
    return `Jellyfin : ${label}`;
  }
  return "Jellyfin : tout rapproché";
}

export function jellyfinHeroProblemPill(diag: JellyfinFicheDiag | null, failed: boolean): string | null {
  const state = jellyfinUiState(diag, failed);
  if (state === "failed" || state === "unmatched") {
    return null;
  }
  const unmatched = diag?.unmatched_count ?? diag?.unmatched?.length ?? 0;
  if (unmatched <= 0) {
    return null;
  }
  return unmatched === 1 ? "Jellyfin · 1 non rapproché" : `Jellyfin · ${unmatched} non rapprochés`;
}

export function jellyfinEpisodeLabel(season: number | null, episode: number | null): string {
  if (season == null && episode == null) {
    return "—";
  }
  const s = season ?? 0;
  const e = episode ?? 0;
  return `S${String(s).padStart(2, "0")}E${String(e).padStart(2, "0")}`;
}

export function jellyfinFailedClock(syncFailedSince: string | null | undefined, format: (iso: string) => string): string {
  if (!syncFailedSince) {
    return "—";
  }
  const formatted = format(syncFailedSince);
  const match = formatted.match(/(\d{1,2}:\d{2})/);
  return match ? match[1] : formatted;
}

export function candidateProposalLine(candidate: JellyfinSeriesCandidate): string {
  const year = candidate.year != null ? ` (${candidate.year})` : "";
  const yearNote = candidate.year_within_one ? " · année à ±1 an" : "";
  const eps =
    candidate.episode_count === 1 ? "1 épisode" : `${candidate.episode_count} épisodes`;
  return `${candidate.name}${year}${yearNote} · ${eps}`;
}