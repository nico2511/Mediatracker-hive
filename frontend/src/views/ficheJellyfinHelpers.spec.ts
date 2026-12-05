import { describe, expect, it } from "vitest";

import {
  candidateProposalLine,
  jellyfinFoldSummary,
  jellyfinHeroProblemPill,
  jellyfinShowsSynchronisedPill,
  jellyfinUiState,
  type JellyfinFicheDiag,
} from "./ficheJellyfinHelpers";

const matchedBase: JellyfinFicheDiag = {
  configured: true,
  series_id: "s1",
  series_name: "Série Démo",
  synced_at: "2026-11-01T12:00:00+00:00",
  detail: "",
  episodes: [],
  unmatched: [],
  link_state: "matched",
  sync_ok: true,
  watched_count: 1,
  present_count: 0,
  unmatched_count: 0,
};

describe("ficheJellyfinHelpers", () => {
  it("ne considère pas synchronisé une fiche non rapprochée malgré synced_at", () => {
    const diag: JellyfinFicheDiag = {
      configured: true,
      series_id: null,
      series_name: null,
      synced_at: "2026-11-01T12:00:00+00:00",
      detail: "",
      episodes: [],
      link_state: "unmatched",
      sync_ok: false,
    };
    expect(jellyfinShowsSynchronisedPill(jellyfinUiState(diag, false))).toBe(false);
    expect(jellyfinFoldSummary(diag, false)).toBe("Jellyfin : non rapprochée");
  });

  it("affiche la pastille synchronisé seulement si la série est rapprochée", () => {
    expect(jellyfinShowsSynchronisedPill(jellyfinUiState(matchedBase, false))).toBe(true);
    expect(jellyfinHeroProblemPill({ ...matchedBase, unmatched_count: 2, unmatched: [{ item_id: 1, season: 1, episode: 2, matched: false, played: false, reason: "x" }] }, false)).toBe(
      "Jellyfin · 2 non rapprochés",
    );
  });

  it("formate la proposition candidate", () => {
    expect(
      candidateProposalLine({
        id: "s",
        name: "Série Démo",
        year: 2023,
        episode_count: 12,
        year_within_one: true,
      }),
    ).toBe("Série Démo (2023) · année à ±1 an · 12 épisodes");
  });
});