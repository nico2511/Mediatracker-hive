import { describe, expect, it } from "vitest";

import { readTmdbIdConflictLabel } from "./tmdbIdConflict";

describe("readTmdbIdConflictLabel", () => {
  it("lit le libellé de fiche existante", () => {
    expect(
      readTmdbIdConflictLabel({
        tmdb_id_conflict: true,
        existing_media_label: "Exemple Porteur (2025)",
      }),
    ).toBe("Exemple Porteur (2025)");
  });
});