import type { TmdbIdentifyBrief, TmdbIdentifyMotif } from "./types";

/** Motif d'affichage pour une fiche « à identifier » (brief API ou statut brut Jellyfin). */
export function resolveTmdbIdentifyMotif(row: {
  tmdb_identify_status?: string | null;
  tmdb_identify_brief?: TmdbIdentifyBrief | null;
}): TmdbIdentifyMotif {
  const fromBrief = row.tmdb_identify_brief?.motif;
  if (fromBrief) {
    return fromBrief;
  }
  const status = row.tmdb_identify_status;
  if (status == null || status === "") {
    return "pending";
  }
  if (
    status === "pending" ||
    status === "no_results" ||
    status === "no_token" ||
    status === "ignored"
  ) {
    return status;
  }
  return "pending";
}