import { describe, expect, it } from "vitest";

import {
  contentFilterPillLabel,
  contentGroupMatchesSearch,
  contentPaginationWindow,
  contentRangeLabel,
  contentRowTitle,
} from "./contentEtatHelpers";
import type { ReviewSeries } from "./types";

const row: ReviewSeries = {
  key: "f1",
  title: "Entrée Film C",
  year: 2018,
  tmdb_id: 1,
  poster_url: null,
  media_type: "film",
  media_id: 1,
  followed: true,
  problem: null,
  duplicate: false,
  merge_hint: null,
  folders: [{ path: "/data/f", name: "f", title: "Entrée Film C", year: 2018, media_type: "film", tmdb_id: 1, file_count: 1, canonical: true, seasons: [] }],
  merges: [],
  files: [],
};

describe("contentEtatHelpers", () => {
  it("formate titre, filtres et plage", () => {
    expect(contentRowTitle(row)).toBe("Entrée Film C (2018)");
    expect(contentFilterPillLabel("missing", 2)).toBe("Fichiers manquants 2");
    expect(contentFilterPillLabel("missing", 1)).toBe("Fichier manquant 1");
    expect(contentRangeLabel(1, 8, 60)).toBe("1–8 sur 60 entrées · lecture seule");
  });

  it("filtre sur le chemin dossier", () => {
    expect(contentGroupMatchesSearch(row, "/data/f")).toBe(true);
    expect(contentGroupMatchesSearch(row, "zzzz")).toBe(false);
  });

  it("fenêtre de pagination avec trou", () => {
    expect(contentPaginationWindow(1, 8)).toEqual([1, 2, 3, "gap", 8]);
    expect(contentPaginationWindow(4, 8)).toEqual([1, "gap", 3, 4, 5, "gap", 8]);
  });
});