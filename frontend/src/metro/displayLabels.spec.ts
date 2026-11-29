import { describe, expect, it } from "vitest";

import { formatLastPassAt } from "./displayLabels";

describe("formatLastPassAt", () => {
  it("affiche Aucun passage sans horodatage", () => {
    expect(formatLastPassAt(null)).toBe("Aucun passage");
    expect(formatLastPassAt(undefined)).toBe("Aucun passage");
  });

  it("formate un ISO", () => {
    const label = formatLastPassAt("2026-11-28T14:30:00+00:00");
    expect(label).not.toBe("Aucun passage");
    expect(label.length).toBeGreaterThan(5);
  });
});