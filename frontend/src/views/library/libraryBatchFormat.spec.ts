import { describe, expect, it } from "vitest";

import { formatBatchWhen } from "./libraryBatchFormat";

describe("libraryBatchFormat", () => {
  it("signale un lot à l'instant", () => {
    const now = new Date();
    const iso = new Date(now.getTime() - 30_000).toISOString();
    expect(formatBatchWhen(iso, now)).toBe("à l'instant");
  });

  it("affiche l'heure locale le jour même", () => {
    const now = new Date("2026-06-10T23:00:00+02:00");
    const earlier = "2026-06-10T06:12:00+00:00";
    expect(formatBatchWhen(earlier, now)).toMatch(/\d{2}:\d{2}/);
  });
});