import { describe, expect, it } from "vitest";

import { automationActiveLabel, formatAutomationSchedule } from "./libraryAutomationFormat";
import type { LibraryAutomation } from "./libraryTypes";

function row(partial: Partial<LibraryAutomation>): LibraryAutomation {
  return {
    id: "disk-scan",
    label: "Scan",
    description: "Desc",
    active: true,
    badge: "Actif",
    last_at: null,
    next_at: null,
    last_label: null,
    next_label: null,
    info_line: null,
    settings_href: "/reglages/application",
    settings_label: "Réglages",
    ...partial,
  };
}

describe("libraryAutomationFormat", () => {
  it("accorde 1 actif", () => {
    expect(automationActiveLabel(1)).toBe("1 actif");
    expect(automationActiveLabel(2)).toBe("2 actifs");
  });

  it("ajoute demain sur le prochain passage lendemain", () => {
    const now = new Date("2026-06-10T12:00:00+02:00");
    const formatted = formatAutomationSchedule(
      row({
        next_at: "2026-06-11T05:49:00+00:00",
        next_label: "prochain",
        last_at: "2026-06-10T05:49:00+00:00",
        last_label: "Dernier",
      }),
      now,
    );
    expect(formatted.nextLine).toContain("demain");
  });
});