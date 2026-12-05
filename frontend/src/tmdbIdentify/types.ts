export type TmdbIdentifyMotif =
  | "year_plus_minus_one"
  | "year_different"
  | "multiple_years"
  | "no_results"
  | "no_token"
  | "ignored"
  | "pending";

export interface TmdbIdentifyCandidate {
  tmdb_id: number;
  title: string;
  year: number | null;
  media_type: string;
  poster_url?: string | null;
  overview?: string | null;
  season_count?: number | null;
  episode_count?: number | null;
  runtime?: number | null;
  year_delta?: number | null;
  year_label?: string | null;
  proposed?: boolean;
  title_match?: boolean;
}

export interface TmdbIdentifyBrief {
  motif: TmdbIdentifyMotif;
  why: string;
  proposed: TmdbIdentifyCandidate[];
  others: TmdbIdentifyCandidate[];
}

export const MOTIF_CHIP_LABELS: Record<TmdbIdentifyMotif | "all", string> = {
  all: "Tous les motifs",
  year_plus_minus_one: "À ±1 an",
  year_different: "Année différente",
  multiple_years: "Plusieurs années",
  no_results: "Aucun résultat",
  no_token: "Jeton absent",
  ignored: "Ignorées",
  pending: "À identifier",
};

export const MOTIF_BADGE_LABELS: Record<TmdbIdentifyMotif, string> = {
  year_plus_minus_one: "Année à ±1 an",
  year_different: "Année différente",
  multiple_years: "Plusieurs années possibles",
  no_results: "Aucun résultat TMDB",
  no_token: "Jeton TMDB absent",
  ignored: "Ignorée",
  pending: "À identifier TMDB",
};