import { describe, expect, it } from "vitest";

import type { HiveShareUiState } from "./hiveBadges";
import {
  buildScopeSeasons,
  diffSharedSets,
  diffSharedSetsForMode,
  episodeOnDisk,
  inferInitialScopeMode,
  itemIsShared,
  selectedIdsForMode,
} from "./hiveSeriesShareScope";

describe("hiveSeriesShareScope", () => {
  it("ne retient que les épisodes sur disque", () => {
    expect(
      episodeOnDisk({ id: 1, season: 1, episode: 1, downloaded: true, file_status: "absent" }),
    ).toBe(true);
    expect(
      episodeOnDisk({ id: 2, season: 1, episode: 2, downloaded: false, file_status: "absent" }),
    ).toBe(false);
  });

  it("déduit le mode saison quand une saison est entièrement partagée", () => {
    const seasons = buildScopeSeasons([
      { id: 1, season: 1, episode: 1, downloaded: true },
      { id: 2, season: 1, episode: 2, downloaded: true },
      { id: 3, season: 2, episode: 1, downloaded: true },
    ]);
    const shared = new Set([1, 2]);
    const inferred = inferInitialScopeMode(seasons, shared);
    expect(inferred.mode).toBe("season");
    expect(inferred.season).toBe(1);
  });

  it("calcule les ajouts et retraits", () => {
    const diff = diffSharedSets(new Set([1]), new Set([1, 2]));
    expect(diff.toShare).toEqual([2]);
    expect(diff.toUnshare).toEqual([]);
  });

  it("en mode saison ne propose pas de retirer les autres saisons", () => {
    const seasons = buildScopeSeasons([
      { id: 1, season: 1, episode: 1, downloaded: true },
      { id: 2, season: 1, episode: 2, downloaded: true },
      { id: 3, season: 2, episode: 1, downloaded: true },
      { id: 4, season: 2, episode: 2, downloaded: true },
      { id: 5, season: 3, episode: 1, downloaded: true },
    ]);
    const initial = new Set([1, 2, 3, 4]);
    const target = selectedIdsForMode("season", seasons, 1, new Set());
    const diff = diffSharedSetsForMode("season", seasons, 1, initial, target);
    expect(diff.toShare).toEqual([]);
    expect(diff.toUnshare).toEqual([]);
  });

  it("en mode saison ne cible que les fichiers de la saison choisie pour un partage", () => {
    const seasons = buildScopeSeasons([
      { id: 1, season: 1, episode: 1, downloaded: true },
      { id: 2, season: 2, episode: 1, downloaded: true },
      { id: 3, season: 3, episode: 1, downloaded: true },
    ]);
    const initial = new Set([1, 2]);
    const target = selectedIdsForMode("season", seasons, 3, new Set());
    const diff = diffSharedSetsForMode("season", seasons, 3, initial, target);
    expect(diff.toShare).toEqual([3]);
    expect(diff.toUnshare).toEqual([]);
  });

  it("ignore exclude_all pour itemIsShared", () => {
    const state = {
      shared: true,
      exclude_all: true,
    } as HiveShareUiState;
    expect(itemIsShared(state)).toBe(false);
  });
});