import { describe, expect, it } from "vitest";

import {
  fileApplyLabel,
  isFilmGroup,
  mismatchSeriesLabel,
  regroupSummary,
} from "./helpers";
import type { ReviewFile, ReviewSeries } from "./types";

describe("library/helpers", () => {
  it("isFilmGroup distingue film et série", () => {
    expect(isFilmGroup({ media_type: "film" } as ReviewSeries)).toBe(true);
    expect(isFilmGroup({ media_type: "series" } as ReviewSeries)).toBe(false);
  });

  it("mismatchSeriesLabel formate le compteur", () => {
    expect(mismatchSeriesLabel(1)).toContain("1 fichier");
    expect(mismatchSeriesLabel(3)).toContain("3 fichiers");
  });

  it("fileApplyLabel préfère renommer dans le même dossier", () => {
    const file: ReviewFile = {
      path: "/lib/s/one.mkv",
      name: "one.mkv",
      kind: "ep",
      reason: "",
      season: 1,
      episode: 1,
      target_path: "/lib/s/two.mkv",
      target_name: "two.mkv",
      blocked: null,
    };
    expect(fileApplyLabel(file)).toBe("Renommer ce fichier");
  });

  it("regroupSummary résume les regroupements", () => {
    expect(regroupSummary([])).toContain("0 fiche");
    const summary = regroupSummary([
      { moves: [{}, {}], media_id: 1, title: "A", year: 2000, tmdb_id: 1, media_type: "film", canonical: "", match: "", folders: [], empty_after: [] },
      { moves: [{}], media_id: 2, title: "B", year: 2001, tmdb_id: 2, media_type: "film", canonical: "", match: "", folders: [], empty_after: [] },
    ]);
    expect(summary).toContain("2 fiche");
    expect(summary).toContain("3 fichier");
  });
});