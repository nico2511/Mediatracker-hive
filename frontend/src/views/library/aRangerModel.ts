import { cleanDisplayTitle } from "../../titles";
import type { RegroupGroup, ReviewFile, ReviewSeries } from "./types";

export type ARangerCause = "hors-norme" | "doublon" | "mauvaise-serie";

export type ARangerFilter = "all" | ARangerCause;

export interface ARangerRow {
  key: string;
  title: string;
  year: number | null;
  cause: ARangerCause;
  subtext: string;
  source: "review" | "regroup";
  reviewGroup?: ReviewSeries;
  regroupGroup?: RegroupGroup;
  /** Ligne remplacée par le bilan après action (annulation locale). */
  resultLine?: string | null;
  resultRenameId?: number | null;
}

export function causeLabel(cause: ARangerCause): string {
  if (cause === "mauvaise-serie") {
    return "Mauvaise série";
  }
  if (cause === "doublon") {
    return "Doublon";
  }
  return "Hors norme";
}

export function causeFromReview(group: ReviewSeries): ARangerCause {
  if (group.problem === "mismatch") {
    return "mauvaise-serie";
  }
  if (group.problem === "duplicate" || group.duplicate) {
    return "doublon";
  }
  return "hors-norme";
}

export function reviewSubtext(group: ReviewSeries): string {
  const fileCount = group.files.length;
  if (group.problem === "mismatch") {
    const moves = group.files.filter((file) => !file.blocked).length || fileCount;
    return `${moves || 1} fichier d'une autre série · ${group.folders.reduce((n, f) => n + f.file_count, 0)} fichiers`;
  }
  if (group.problem === "duplicate" || group.duplicate) {
    const parts: string[] = [];
    if (group.folders.length > 0) {
      parts.push(
        group.folders.length === 1 ? "1 dossier en double" : `${group.folders.length} dossiers en double`,
      );
    }
    const mergeCount = group.merges.length || fileCount;
    if (mergeCount > 0) {
      parts.push(mergeCount === 1 ? "1 fichier à fusionner" : `${mergeCount} fichiers à fusionner`);
    }
    return parts.join(" · ") || "Doublon à traiter";
  }
  if (group.files.some((file) => file.action === "trash")) {
    const trash = group.files.filter((file) => file.action === "trash").length;
    return trash === 1 ? "1 copie · fichiers en double ou hors nom" : `${trash} copies · fichiers en double ou hors nom`;
  }
  const toMove = group.files.filter((file) => !file.blocked && file.action !== "trash").length;
  return toMove
    ? toMove === 1
      ? "1 fichier à renommer ou déplacer"
      : `${toMove} fichiers à renommer ou déplacer`
    : "Dossier à renommer en Titre (Année) [tmdbid]";
}

export function regroupSubtext(group: RegroupGroup): string {
  const moves = group.moves.filter((move) => !move.blocked && move.action !== "trash").length;
  const trash = group.moves.filter((move) => move.action === "trash" && !move.blocked).length;
  if (trash && moves) {
    return `${moves} à renommer · ${trash} vers la corbeille`;
  }
  if (moves) {
    return moves === 1 ? "1 fichier à renommer" : `${moves} fichiers à renommer`;
  }
  if (trash) {
    return trash === 1 ? "1 copie vers la corbeille" : `${trash} copies vers la corbeille`;
  }
  return group.canonical || group.folders.join(" · ");
}

export function buildARangerRows(
  problemGroups: ReviewSeries[],
  regroupGroups: RegroupGroup[],
  looseGroups: RegroupGroup[],
): ARangerRow[] {
  const rows: ARangerRow[] = [];
  for (const group of problemGroups) {
    if (group.problem === "unmatched") {
      continue;
    }
    rows.push({
      key: `review-${group.key}`,
      title: cleanDisplayTitle(group.title) || group.title,
      year: group.year,
      cause: causeFromReview(group),
      subtext: reviewSubtext(group),
      source: "review",
      reviewGroup: group,
    });
  }
  for (const group of regroupGroups) {
    rows.push({
      key: `regroup-${group.media_id ?? group.canonical}`,
      title: cleanDisplayTitle(group.title) || group.title,
      year: group.year,
      cause: "hors-norme",
      subtext: regroupSubtext(group),
      source: "regroup",
      regroupGroup: group,
    });
  }
  for (const [index, group] of looseGroups.entries()) {
    rows.push({
      key: `loose-${index}-${group.title}`,
      title: cleanDisplayTitle(group.title) || group.title,
      year: group.year,
      cause: "hors-norme",
      subtext: regroupSubtext(group),
      source: "regroup",
      regroupGroup: group,
    });
  }
  return rows;
}

export function filterARangerRows(rows: ARangerRow[], filter: ARangerFilter): ARangerRow[] {
  if (filter === "all") {
    return rows;
  }
  return rows.filter((row) => row.cause === filter);
}

export function aRangerSummary(rows: ARangerRow[]): string {
  const hors = rows.filter((row) => row.cause === "hors-norme").length;
  const doublons = rows.filter((row) => row.cause === "doublon").length;
  const mismatch = rows.filter((row) => row.cause === "mauvaise-serie").length;
  const parts: string[] = [];
  if (hors) {
    parts.push(`${hors} hors norme`);
  }
  if (doublons) {
    parts.push(`${doublons} doublon${doublons > 1 ? "s" : ""}`);
  }
  if (mismatch) {
    parts.push(`${mismatch} mauvaise série`);
  }
  return parts.join(" · ") || "Rien à ranger pour l'instant";
}

export interface PreviewMove {
  src: string;
  dest: string;
  label: string;
  trash?: boolean;
  size?: number;
  otherSize?: number | null;
}

export function previewMovesForRow(row: ARangerRow): PreviewMove[] {
  if (row.regroupGroup) {
    return row.regroupGroup.moves
      .filter((move) => !move.blocked)
      .map((move) => ({
        src: move.original_name || move.name,
        dest: move.action === "trash" ? "Corbeille" : move.name,
        label: move.original_name || move.src,
        trash: move.action === "trash",
        size: move.size,
        otherSize: move.other_size,
      }));
  }
  const group = row.reviewGroup;
  if (!group) {
    return [];
  }
  const lines: PreviewMove[] = [];
  for (const file of group.files) {
    if (file.blocked) {
      continue;
    }
    if (file.action === "trash") {
      lines.push({
        src: file.name,
        dest: "Corbeille",
        label: file.name,
        trash: true,
        size: file.size,
        otherSize: file.other_size,
      });
    } else if (file.target_name) {
      lines.push({
        src: file.name,
        dest: file.target_name,
        label: file.name,
        size: file.size,
        otherSize: file.other_size,
      });
    }
  }
  for (const move of group.merges) {
    if (!move.blocked) {
      lines.push({ src: move.name, dest: move.dest, label: move.name });
    }
  }
  return lines;
}

export function actionButtonLabel(row: ARangerRow): string {
  if (row.reviewGroup?.problem === "mismatch") {
    const n = row.reviewGroup.files.filter((file) => !file.blocked).length || 1;
    return n === 1 ? "Déplacer 1 fichier" : `Déplacer ${n} fichiers`;
  }
  if (row.reviewGroup?.problem === "duplicate" || row.reviewGroup?.duplicate) {
    return "Regrouper les dossiers";
  }
  if (row.reviewGroup?.files.some((file) => file.action === "trash" && !file.blocked)) {
    return "Mettre à la corbeille";
  }
  return "Regrouper cette fiche";
}

export function previewToConfirmMoves(moves: PreviewMove[]) {
  return moves.map((move) => ({
    src: move.src,
    dest: move.dest,
    trash: move.trash,
    size: move.size,
    otherSize: move.otherSize,
  }));
}

export function countMovesForConfirm(files: ReviewFile[]): { renamed: number; trash: number } {
  let renamed = 0;
  let trash = 0;
  for (const file of files) {
    if (file.blocked) {
      continue;
    }
    if (file.action === "trash") {
      trash += 1;
    } else {
      renamed += 1;
    }
  }
  return { renamed, trash };
}