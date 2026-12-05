import { describe, expect, it } from "vitest";

import { resolveTmdbIdentifyMotif } from "./resolveMotif";

describe("resolveTmdbIdentifyMotif", () => {
  it("traitent statut null ou vide comme pending", () => {
    expect(resolveTmdbIdentifyMotif({ tmdb_identify_status: null })).toBe("pending");
    expect(resolveTmdbIdentifyMotif({ tmdb_identify_status: "" })).toBe("pending");
    expect(resolveTmdbIdentifyMotif({ tmdb_identify_status: null, tmdb_identify_brief: null })).toBe("pending");
  });

  it("préfère le motif du brief", () => {
    expect(
      resolveTmdbIdentifyMotif({
        tmdb_identify_status: null,
        tmdb_identify_brief: { motif: "multiple_years", why: "", proposed: [], others: [] },
      }),
    ).toBe("multiple_years");
  });
});