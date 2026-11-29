import { describe, expect, it } from "vitest";

import { METRO_MAP_ZOOM_DEFAULT, readStoredMapZoom, stationScrollPosition } from "./planScroll";
import type { MetroGraphBody } from "./types";

const graph = {
  view_box: { width: 2000, height: 1000 },
  stations: [{ id: "DL1", x: 500, y: 400 } as MetroGraphBody["stations"][number]],
} as MetroGraphBody;

describe("planScroll", () => {
  it("centre la station dans le viewport", () => {
    const { left, top } = stationScrollPosition(graph, "DL1", 1, 800, 600);
    expect(left).toBe(100);
    expect(top).toBe(136);
  });

  it("zoom par défaut à l'échelle 1 sans session", () => {
    expect(METRO_MAP_ZOOM_DEFAULT).toBe(1);
    expect(readStoredMapZoom()).toBe(1);
  });
});