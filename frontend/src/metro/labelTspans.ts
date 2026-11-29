import type { MetroGraphStation } from "./types";

export type LabelTspan = { text: string; dy: number };

export function stationLabelLines(station: Pick<MetroGraphStation, "label" | "label_lines">): string[] {
  if (station.label_lines?.length) {
    return station.label_lines;
  }
  return [station.label];
}

/** Ordre de lecture naturel : au-dessus de la station, empiler vers le haut à partir de la dernière ligne. */
export function labelTspansForStation(
  station: Pick<MetroGraphStation, "label" | "label_lines" | "label_dy">,
): LabelTspan[] {
  const lines = stationLabelLines(station);
  const above = (station.label_dy ?? 0) < 0;
  const lineHeight = 12;

  if (lines.length === 1) {
    return [{ text: lines[0]!, dy: 0 }];
  }

  if (above) {
    const tspans: LabelTspan[] = [];
    for (let index = lines.length - 1; index >= 0; index -= 1) {
      tspans.push({ text: lines[index]!, dy: tspans.length === 0 ? 0 : -lineHeight });
    }
    return tspans;
  }

  return lines.map((text, index) => ({
    text,
    dy: index === 0 ? 0 : lineHeight,
  }));
}