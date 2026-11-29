import { describe, expect, it } from "vitest";

import {
  jellyfinBlockPendingCount,
  jellyfinFicheBullets,
  jellyfinFicheCount,
  jellyfinReadTimeLabel,
} from "./jellyfinBlockHelpers";
import type { AlignReport } from "./types";

const baseAlign: AlignReport = {
  scanning: false,
  progress: null,
  message: "Prêt",
  auto_rename: false,
  synced_at: "2026-11-28T06:05:00+00:00",
  refreshed: 2,
  attaches: [],
  reidentifies: [{ media_id: 1, title: "Série exemple D", from_tmdb: 900004, to_tmdb: 900005 }],
  merges: [{ title: "Série exemple F", drop_ids: [12], keep_id: 10 }],
  orphans: [],
  cleaned_after_watch: [],
  holds: [],
  renames: [],
  pushes: [],
};

describe("jellyfinBlockHelpers", () => {
  it("compte et liste les changements de fiches", () => {
    expect(jellyfinFicheCount(baseAlign)).toBe(2);
    const bullets = jellyfinFicheBullets(baseAlign);
    expect(bullets[0]).toContain("900004");
    expect(bullets[1]).toBe("Série exemple F : 2 fiches fusionnées en 1");
  });

  it("ne compte pas les orphelins dans le badge du bloc", () => {
    expect(jellyfinBlockPendingCount({ ...baseAlign, orphans: [{ title: "O1" }], renames: [] })).toBe(2);
  });

  it("formate l'heure de lecture Jellyfin", () => {
    expect(jellyfinReadTimeLabel(baseAlign.synced_at)).toMatch(/\d{2}:\d{2}/);
    expect(jellyfinReadTimeLabel(null)).toBe("—");
  });
});