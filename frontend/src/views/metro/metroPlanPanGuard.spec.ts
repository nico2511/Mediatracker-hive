import { describe, expect, it } from "vitest";

import { planPanPointerTargetBlocked } from "./metroPlanPanGuard";

describe("planPanPointerTargetBlocked", () => {
  it("bloque le pan sur un rond de ligne", () => {
    const root = document.createElement("div");
    const line = document.createElement("g");
    line.className = "metro-line";
    root.appendChild(line);
    expect(planPanPointerTargetBlocked(line)).toBe(true);
  });

  it("autorise le pan sur le fond du plan", () => {
    const root = document.createElement("div");
    root.className = "plan-scroll";
    expect(planPanPointerTargetBlocked(root)).toBe(false);
  });
});