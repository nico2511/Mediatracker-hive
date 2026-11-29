/** Types for the library page (extracted from LibraryView). */
export interface Candidate {
  tmdb_id: number;
  title: string;
  year: number | null;
  media_type: string;
  original_title?: string | null;
  poster_url?: string | null;
  overview?: string | null;
  season_count?: number | null;
  episode_count?: number | null;
  runtime?: number | null;
}
export interface ReviewSeason {
  season: number;
  episodes: number;
  label: string;
}
export interface ReviewFolder {
  path: string;
  name: string;
  title: string;
  year: number | null;
  media_type: string;
  tmdb_id: number | null;
  file_count: number;
  canonical: boolean;
  seasons: ReviewSeason[];
}
export interface ReviewMove {
  src: string;
  dest: string;
  name: string;
  blocked: string | null;
}
export interface ReviewFile {
  path: string;
  name: string;
  kind: string;
  reason: string;
  season: number | null;
  episode: number | null;
  target_path: string;
  target_name: string;
  blocked: string | null;
  original_name?: string | null;
  action?: string;
  size?: number;
  other_size?: number | null;
  warning?: string | null;
}
export interface ReviewSeries {
  key: string;
  title: string;
  year: number | null;
  tmdb_id: number | null;
  poster_url: string | null;
  media_type: string;
  media_id: number | null;
  followed: boolean;
  problem: string | null;
  duplicate: boolean;
  merge_hint: string | null;
  folders: ReviewFolder[];
  merges: ReviewMove[];
  files: ReviewFile[];
  empty_after?: string[];
}
export interface SuspectFile {
  path: string;
  name: string;
  size: number;
  media_id: number | null;
  message: string;
}
export interface ReviewReport {
  series: ReviewSeries[];
  empty: EmptyFolder[];
  mismatch: number;
  duplicate_folders: number;
  unmatched: number;
  empty_count: number;
  suspect_files?: SuspectFile[];
}
export interface RegroupMove {
  src: string;
  dest: string;
  name: string;
  original_name: string;
  blocked: string | null;
  action?: string;
  size?: number;
  other_size?: number | null;
  warning?: string | null;
}
export interface RegroupGroup {
  media_id: number | null;
  title: string;
  year: number | null;
  tmdb_id: number | null;
  media_type: string;
  canonical: string;
  match: string;
  folders: string[];
  moves: RegroupMove[];
  empty_after: string[];
  loose?: boolean;
}
export interface RegroupReport {
  groups: RegroupGroup[];
  unmatched: string[];
  ambiguous: string[];
  empty: string[];
  loose?: RegroupGroup[];
  rename_id: number | null;
  applied?: boolean;
}
export interface IncompleteFile {
  path: string;
  name: string;
  size: number;
  reason: string;
  written_bytes: number;
  reserved_bytes: number;
  job_id: number | null;
  job_state: string;
  orphan: boolean;
}
export interface IncompleteReport {
  files: IncompleteFile[];
  moved: number;
  failed?: number;
  errors?: string[];
  trash?: string;
  auto_enabled?: boolean;
  last_run_at?: string | null;
  auto_message?: string;
  folder_written_bytes: number;
  folder_reserved_bytes: number;
  total_written_bytes: number;
  trash_ids?: number[];
  kept_recent_count?: number;
  keep_until?: string | null;
}
export interface AlignChange {
  media_id: number;
  title: string;
  from_tmdb?: number | null;
  to_tmdb?: number | null;
}
export interface AlignMerge {
  title: string;
  drop_ids?: number[];
  keep_id?: number;
}
export interface AlignOrphan {
  title: string;
}
export interface AlignRename {
  src: string;
  dest: string;
  blocked: string | null;
}
export interface AlignPush {
  media_id: number | null;
  tmdb_id: number;
  state: string;
  attempts: number;
  last_error: string | null;
  max_attempts?: number;
}
export interface AlignReport {
  scanning: boolean;
  progress: number | null;
  message: string;
  auto_rename: boolean;
  synced_at?: string | null;
  refreshed: number;
  attaches: AlignChange[];
  reidentifies: AlignChange[];
  merges: AlignMerge[];
  orphans: AlignOrphan[];
  cleaned_after_watch: AlignOrphan[];
  holds: AlignChange[];
  renames: AlignRename[];
  pushes: AlignPush[];
  rename_id?: number | null;
}
export interface Suggestion {
  tmdb_id: number;
  title: string;
  year: number | null;
  media_type?: string;
  original_title?: string | null;
  poster_url?: string | null;
  overview?: string | null;
  season_count?: number | null;
  episode_count?: number | null;
  runtime?: number | null;
}
export interface ManualPanel {
  path: string;
  query: string;
  type: string;
  tmdbId: string;
  preview: Candidate | null;
  results: Candidate[];
  searching: boolean;
}
export interface EmptyFolder {
  path: string;
  file_count: number;
  size: number;
  summary: string;
}
export interface CalmMediaMeta {
  on_hold: boolean;
  followed?: boolean;
  watched?: boolean;
  on_disk?: boolean;
  availability?: string;
  disk_label?: string | null;
  follow_origin?: string;
  created_at?: string;
  file_absent?: boolean;
  tmdb_id?: number | null;
}

export type LibraryTab = "a-traiter" | "nettoyage" | "etat";

export const LIBRARY_TABS: { id: LibraryTab; label: string }[] = [
  { id: "a-traiter", label: "À traiter" },
  { id: "nettoyage", label: "Nettoyage" },
  { id: "etat", label: "État" },
];

export const SECTION_STORAGE_KEY = "mediatracker.library.sections.v3";

export interface LibraryConfirmMove {
  src: string;
  dest: string;
  trash?: boolean;
  size?: number;
  otherSize?: number | null;
  /** Une seule ligne (changement de fiche, sans avant → après fichier). */
  lineOnly?: boolean;
}

export interface LibraryConfirmState {
  open: boolean;
  busy: boolean;
  title: string;
  summary: string;
  primaryLabel: string;
  footerNote: string;
  moves: LibraryConfirmMove[];
  dialogTitleId: string;
  run: () => Promise<void>;
}
