import { describe, expect, it } from "vitest";

import { buildARangerRows, causeFromReview, filterARangerRows, reviewSubtext } from "./aRangerModel";
import type { RegroupGroup, ReviewSeries } from "./types";

describe("aRangerModel", () => {
  it("fusionne problèmes et regroupements avec causes", () => {
    const problem: ReviewSeries = {
      key: "p1",
      title: "Entrée Série P",
      year: 2000,
      tmdb_id: 1,
      poster_url: null,
      media_type: "series",
      media_id: 1,
      followed: true,
      problem: "mismatch",
      duplicate: false,
      merge_hint: null,
      folders: [],
      merges: [],
      files: [{ path: "/a", name: "a.mkv", kind: "ep", reason: "", season: 1, episode: 1, target_path: "", target_name: "", blocked: null }],
    };
    const regroup: RegroupGroup = {
      media_id: 2,
      title: "Entrée Film R",
      year: 2001,
      tmdb_id: 2,
      media_type: "film",
      canonical: "/c",
      match: "tmdb",
      folders: [],
      moves: [],
      empty_after: [],
    };
    const rows = buildARangerRows([problem], [regroup], []);
    expect(rows).toHaveLength(2);
    expect(rows[0].cause).toBe("mauvaise-serie");
    expect(rows[1].cause).toBe("hors-norme");
    expect(filterARangerRows(rows, "mauvaise-serie")).toHaveLength(1);
  });

  it("ignore les dossiers non reconnus de la liste", () => {
    const unmatched: ReviewSeries = {
      key: "u1",
      title: "Dossier X",
      year: null,
      tmdb_id: null,
      poster_url: null,
      media_type: "film",
      media_id: null,
      followed: false,
      problem: "unmatched",
      duplicate: false,
      merge_hint: null,
      folders: [],
      merges: [],
      files: [],
    };
    expect(buildARangerRows([unmatched], [], [])).toHaveLength(0);
    expect(causeFromReview({ ...unmatched, problem: "duplicate", duplicate: true })).toBe("doublon");
  });

  it("ne mentionne pas 0 dossiers en double", () => {
    const duplicate: ReviewSeries = {
      key: "d1",
      title: "Entrée démo",
      year: 2019,
      tmdb_id: 3,
      poster_url: null,
      media_type: "film",
      media_id: 3,
      followed: true,
      problem: "duplicate",
      duplicate: true,
      merge_hint: null,
      folders: [],
      merges: [],
      files: [{ path: "/a", name: "a.mkv", kind: "film", reason: "", season: null, episode: null, target_path: "", target_name: "", blocked: null, action: "trash" }],
    };
    expect(reviewSubtext(duplicate)).toBe("1 fichier à fusionner");
    expect(reviewSubtext(duplicate)).not.toContain("0 dossiers");
  });
});