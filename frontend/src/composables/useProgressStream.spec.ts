import { describe, expect, it } from "vitest";

import { coerceMediaId } from "./useProgressStream";

describe("coerceMediaId", () => {
  it("ne mappe pas une chaîne vide sur l'id 0", () => {
    expect(coerceMediaId("")).toBeNull();
    expect(coerceMediaId("   ")).toBeNull();
    expect(coerceMediaId(null)).toBeNull();
  });

  it("accepte un nombre fini", () => {
    expect(coerceMediaId(42)).toBe(42);
    expect(coerceMediaId("12")).toBe(12);
  });
});