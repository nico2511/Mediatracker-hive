import type { MetroGraphBody } from "./types";

const BLOCKED_REASON: Record<string, string> = {
  AUTH_BLOCKED: "compte bloqué",
  BLOCK_LIVE: "blocage en file",
};

export function humanizeBlockReason(raw: string | null | undefined): string {
  if (!raw) {
    return "Blocage en cours";
  }
  const reason = raw.includes(":") ? raw.slice(raw.indexOf(":") + 1) : raw;
  if (reason === "AUTH_BLOCKED" || raw.includes("AUTH_BLOCKED")) {
    return "Compte AllDebrid bloqué";
  }
  return (
    BLOCKED_REASON[reason] ??
    (reason ? reason.replace(/_/g, " ").toLowerCase() : "Blocage en cours")
  );
}

export function blockBannerText(
  count: number,
  block: {
    station_id: string;
    blocked_by: string | null;
    edge_id?: string | null;
    minutes: number;
  },
  graph?: MetroGraphBody | null,
): string {
  const plural = count > 1 ? `${count} blocages` : "1 blocage";
  const reason = humanizeBlockReason(block.blocked_by);
  const where = stationLabel(block.station_id, graph);
  return `${plural} — ${reason} sur ${where} depuis ${block.minutes} min`;
}

export function formatPassSummary(
  passes: number,
  instrumented: boolean,
): string {
  if (!instrumented && passes === 0) {
    return "non mesuré";
  }
  return `${passes} passage${passes > 1 ? "s" : ""}`;
}

export function humanizeSubjectRef(raw: string | null | undefined): string {
  if (!raw) {
    return "—";
  }
  if (raw.startsWith("download:block")) {
    return "Blocage de téléchargement en file";
  }
  if (raw.startsWith("download:")) {
    return "Téléchargement en file";
  }
  return "Passage enregistré";
}

export function stationLabel(
  stationId: string,
  graph?: MetroGraphBody | null,
): string {
  const row = graph?.stations.find((s) => s.id === stationId);
  return row?.label ?? stationId;
}

export function formatCorrespondenceLabel(
  destLabel: string,
  destLine: string,
  edgeId?: string,
): { primary: string; secondary?: string } {
  return {
    primary: `${destLine} · ${destLabel}`,
    secondary: edgeId ? edgeId : undefined,
  };
}

export function formatPassCount(
  passes: number,
  instrumented: boolean,
): string {
  if (!instrumented && passes === 0) {
    return "non mesuré";
  }
  return String(passes);
}

function parseUtc(iso: string): Date {
  return new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`);
}

export function formatLastPassAt(iso: string | null | undefined): string {
  if (!iso) {
    return "Aucun passage";
  }
  const moment = parseUtc(iso);
  if (Number.isNaN(moment.getTime())) {
    return "Aucun passage";
  }
  return moment.toLocaleString(undefined, {
    dateStyle: "short",
    timeStyle: "short",
  });
}