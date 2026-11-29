import type { LibraryBatch } from "./libraryTypes";

const TRASH_FOOTER =
  "Annuler restaure les chemins d'origine. Les fichiers mis à la corbeille se restaurent dans Réglages › Corbeille.";

export { TRASH_FOOTER };

function parseUtc(iso: string): Date {
  const raw = iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`;
  return new Date(raw);
}

export function formatBatchWhen(iso: string, now = new Date()): string {
  const moment = parseUtc(iso);
  const diffMs = now.getTime() - moment.getTime();
  if (diffMs >= 0 && diffMs < 60_000) {
    return "à l'instant";
  }
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);
  if (moment >= startOfToday) {
    return moment.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  }
  if (moment >= startOfYesterday) {
    return `Hier ${moment.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  }
  return moment.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatBatchHeadline(batch: LibraryBatch, now = new Date()): string {
  const when = formatBatchWhen(batch.created_at, now);
  return `${when} · ${batch.kind_label} · ${batch.title}`;
}

export function formatBatchDetail(batch: LibraryBatch, now = new Date()): string {
  if (batch.undone_at) {
    const undone = formatBatchWhen(batch.undone_at, now);
    if (undone === "à l'instant") {
      return "Annulé à l'instant · chemins d'origine restaurés";
    }
    return `Annulé à ${undone} · chemins d'origine restaurés`;
  }
  return batch.detail;
}