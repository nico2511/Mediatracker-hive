import { cleanDisplayTitle } from "../../titles";
import type { ReviewSeries } from "./types";

export type ContentFilterKey = "all" | "verified" | "missing" | "unidentified";

export function contentRowTitle(group: ReviewSeries): string {
  const title = cleanDisplayTitle(group.title) || group.title;
  return group.year != null ? `${title} (${group.year})` : title;
}

export function contentPrimaryPath(group: ReviewSeries): string {
  return group.folders[0]?.path ?? "";
}

export function contentFilterPillLabel(key: ContentFilterKey, count: number): string {
  if (key === "all") {
    return `Tous ${count}`;
  }
  if (key === "verified") {
    return `Vérifiés ${count}`;
  }
  if (key === "missing") {
    return count === 1 ? `Fichier manquant ${count}` : `Fichiers manquants ${count}`;
  }
  return count === 1 ? `Non identifié ${count}` : `Non identifiés ${count}`;
}

export function contentRangeLabel(start: number, end: number, total: number): string {
  if (!total) {
    return "0 entrée · lecture seule";
  }
  const slice = start === end ? `${start}` : `${start}–${end}`;
  const noun = total === 1 ? "entrée" : "entrées";
  return `${slice} sur ${total} ${noun} · lecture seule`;
}

export function contentGroupMatchesSearch(group: ReviewSeries, needle: string): boolean {
  const query = needle.trim().toLocaleLowerCase("fr");
  if (!query) {
    return true;
  }
  const title = (cleanDisplayTitle(group.title) || group.title).toLocaleLowerCase("fr");
  if (title.includes(query)) {
    return true;
  }
  return group.folders.some((folder) => folder.path.toLocaleLowerCase("fr").includes(query));
}

export function contentSortHint(sort: "alpha" | "added"): string {
  return sort === "added" ? "Tri : date d'ajout" : "Tri : alphabétique";
}

export function contentPaginationWindow(current: number, total: number): (number | "gap")[] {
  if (total <= 5) {
    return Array.from({ length: total }, (_, index) => index + 1);
  }
  if (current <= 2) {
    return [1, 2, 3, "gap", total];
  }
  if (current >= total - 1) {
    return [1, "gap", total - 2, total - 1, total];
  }
  return [1, "gap", current - 1, current, current + 1, "gap", total];
}