import { describe, expect, it } from "vitest";

import { formatHiveBulkShareResult, formatHiveFilmCardShareResult } from "./formatHiveBulkShareResult";

describe("formatHiveBulkShareResult", () => {
  it("formate un partage unitaire comme le lot", () => {
    const film = formatHiveFilmCardShareResult(true);
    expect(film.primary).toContain("1 élément partagé");
    const bulk = formatHiveBulkShareResult({
      exclude_all: false,
      acted_count: 1,
      ignored_no_file_count: 0,
      ignored_pull_only_count: 0,
      failed_count: 0,
      results: [],
    });
    expect(film).toEqual(bulk);
  });
});