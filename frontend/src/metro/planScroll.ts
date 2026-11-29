import type { MetroGraphBody } from "./types";

export function stationScrollPosition(
  graph: MetroGraphBody,
  stationId: string,
  zoom: number,
  viewportWidth: number,
  viewportHeight: number,
  toolbarOffset = 36,
): { left: number; top: number } {
  const station = graph.stations.find((row) => row.id === stationId);
  if (!station) {
    return { left: 0, top: 0 };
  }
  const left = station.x * zoom - viewportWidth / 2;
  const top = station.y * zoom - viewportHeight / 2 + toolbarOffset;
  const maxLeft = Math.max(0, graph.view_box.width * zoom - viewportWidth);
  const maxTop = Math.max(0, graph.view_box.height * zoom - viewportHeight);
  return {
    left: Math.min(maxLeft, Math.max(0, left)),
    top: Math.min(maxTop, Math.max(0, top)),
  };
}

export const METRO_MAP_ZOOM_KEY = "metro-activity-map-zoom-v2";
export const METRO_MAP_ZOOM_DEFAULT = 1;

export function readStoredMapZoom(): number {
  if (typeof sessionStorage === "undefined") {
    return METRO_MAP_ZOOM_DEFAULT;
  }
  const raw = sessionStorage.getItem(METRO_MAP_ZOOM_KEY);
  if (raw == null) {
    return METRO_MAP_ZOOM_DEFAULT;
  }
  const parsed = Number(raw);
  if (!Number.isFinite(parsed)) {
    return METRO_MAP_ZOOM_DEFAULT;
  }
  return Math.min(1.5, Math.max(0.3, parsed));
}