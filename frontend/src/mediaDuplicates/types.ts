export const DUPLICATE_REASON_LABELS: Record<string, string> = {
  same_tmdb: "Même TMDB",
  same_external_id: "Même IMDb/TVDB",
  pending_tmdb_title: "Sans TMDB vs suivie",
  same_jellyfin: "Même Jellyfin",
  same_title_year: "Titre et année",
};

export type DuplicateSideSummary = {
  id: number;
  title: string;
  type: string;
  year: number | null;
  poster_url: string | null;
  file_count: number;
  watched_count: number;
  hive_shared: boolean;
  jellyfin_linked: boolean;
};

export type DuplicatePairRow = {
  media_id_a: number;
  media_id_b: number;
  reasons: string[];
  why: string;
  left: DuplicateSideSummary;
  right: DuplicateSideSummary;
};

export type DuplicatesListOut = {
  groups: { media_ids: number[]; reasons: string[]; size: number; pairs: DuplicatePairRow[] }[];
  pairs: DuplicatePairRow[];
  reason_counts: Record<string, number>;
};

export type DuplicateCompareSide = DuplicateSideSummary & {
  follow_origin: string;
  followed: boolean;
  tmdb_id: number | null;
  imdb_id: string | null;
  tvdb_id: number | null;
  jellyfin_series_id: string | null;
  jellyfin_item_ids: string[];
};

export type DuplicateCompareOut = {
  left: DuplicateCompareSide;
  right: DuplicateCompareSide;
};

export type DuplicatePreviewOut = {
  keeper_id: number;
  loser_id: number;
  files_rattached: number;
  items_moved: number;
  watched_copied: number;
  slot_collisions: number;
  seasons_moved: number;
  jellyfin_series_transferred: boolean;
  hive_note: string;
  jellyfin_single_fiche_warning: string;
  sentences: string[];
  dry_run: boolean;
};