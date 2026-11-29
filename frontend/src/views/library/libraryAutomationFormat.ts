import type { LibraryAutomation } from "./libraryTypes";

function parseUtc(iso: string): Date {
  const raw = iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`;
  return new Date(raw);
}

export function formatLocalTime(moment: Date): string {
  return moment.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

function isTomorrowLocal(target: Date, now: Date): boolean {
  const startTomorrow = new Date(now);
  startTomorrow.setDate(startTomorrow.getDate() + 1);
  startTomorrow.setHours(0, 0, 0, 0);
  const endTomorrow = new Date(startTomorrow);
  endTomorrow.setDate(endTomorrow.getDate() + 1);
  return target >= startTomorrow && target < endTomorrow;
}

export function formatAutomationSchedule(
  row: LibraryAutomation,
  now = new Date(),
): { lastLine: string | null; nextLine: string | null } {
  let lastLine: string | null = null;
  if (row.info_line) {
    lastLine = row.info_line;
  } else if (row.last_at && row.last_label) {
    lastLine = `${row.last_label} : ${formatLocalTime(parseUtc(row.last_at))}`;
  }
  let nextLine: string | null = null;
  if (row.next_at && row.next_label) {
    const next = parseUtc(row.next_at);
    const tomorrow = isTomorrowLocal(next, now);
    const prefix = tomorrow ? "demain " : "";
    nextLine = `${row.next_label} : ${prefix}${formatLocalTime(next)}`;
  }
  return { lastLine, nextLine };
}

export function automationActiveLabel(count: number): string {
  if (count === 0) {
    return "0 actif";
  }
  if (count === 1) {
    return "1 actif";
  }
  return `${count} actifs`;
}