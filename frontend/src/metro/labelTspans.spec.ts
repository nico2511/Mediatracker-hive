import { describe, expect, it } from "vitest";

import { labelTspansForStation } from "./labelTspans";

describe("labelTspansForStation", () => {
  it("empile vers le haut au-dessus de la station en conservant l'ordre de lecture", () => {
    const tspans = labelTspansForStation({
      label: "Orchestration profil×source",
      label_lines: ["Orchestration", "profil×source"],
      label_dy: -18,
    });
    expect(tspans.map((row) => row.text)).toEqual(["profil×source", "Orchestration"]);
    expect(tspans[0]!.dy).toBe(0);
    expect(tspans[1]!.dy).toBe(-12);
  });

  it("empile vers le bas sous la station", () => {
    const tspans = labelTspansForStation({
      label: "Vérification fichier Hive",
      label_lines: ["Vérification", "fichier Hive"],
      label_dy: 22,
    });
    expect(tspans.map((row) => row.text)).toEqual(["Vérification", "fichier Hive"]);
    expect(tspans[1]!.dy).toBe(12);
  });
});