import type { MetroActivityBody, MetroGraphBody, StationInterior } from "./types";

export function stationInterior(
  graph: MetroGraphBody | null | undefined,
  stationId: string | null | undefined,
): StationInterior | null {
  if (!graph || !stationId) {
    return null;
  }
  const mapped = graph.station_interiors?.[stationId];
  if (mapped) {
    return {
      ...mapped,
      has_interior: mapped.has_interior ?? true,
    };
  }
  if (
    stationId === "RNG5" &&
    ((graph.rng5_mechanisms?.length ?? 0) > 0 || (graph.rng5_exits?.length ?? 0) > 0)
  ) {
    return {
      has_interior: true,
      mechanisms: graph.rng5_mechanisms ?? [],
      exits: graph.rng5_exits ?? [],
    };
  }
  return null;
}

export function exitRowStatsForStation(
  body: MetroActivityBody | null | undefined,
  stationId: string | null | undefined,
  edgeId: string,
): { passes_24h: number; median_ms: number | null } {
  if (!body || !stationId) {
    return { passes_24h: 0, median_ms: null };
  }
  const perStation =
    body.station_exit_stats?.[stationId] ?? body.exit_stats?.[stationId];
  const stats = perStation?.[edgeId];
  if (stats) {
    return stats;
  }
  if (stationId === "RNG5" && body.rng5_exit_stats?.[edgeId]) {
    return body.rng5_exit_stats[edgeId]!;
  }
  return { passes_24h: 0, median_ms: null };
}