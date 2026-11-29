import type { AlignPush, IncompleteReport, RegroupGroup, RegroupMove, ReviewFile, ReviewSeries } from "./types";
import { fileSizeLine, formatBytes } from "../../diskFormat";
import { cleanDisplayTitle } from "../../titles";

export function isFilmGroup(row: ReviewSeries): boolean {
  return row.media_type === "film";
}

export function mismatchSeriesLabel(count: number): string {
  if (count === 1) {
    return "1 fichier dans la mauvaise série";
  }
  return `${count} fichiers dans la mauvaise série`;
}

export function parentDir(filePath: string): string {
  const index = filePath.lastIndexOf("/");
  return index >= 0 ? filePath.slice(0, index) : filePath;
}

export function fileApplyLabel(file: ReviewFile): string {
  if (!file.target_path) {
    return "Déplacer ce fichier";
  }
  return parentDir(file.path) === parentDir(file.target_path) ? "Renommer ce fichier" : "Déplacer ce fichier";
}

export function seriesFilesButtonLabel(group: ReviewSeries): string {
  const moves = fileMoves(group);
  if (!moves.length) {
    return "Déplacer les fichiers";
  }
  const renames = moves.filter((file) => parentDir(file.path) === parentDir(file.target_path)).length;
  const displaced = moves.length - renames;
  if (displaced === 0) {
    return `Renommer ${moves.length} fichiers`;
  }
  if (renames === 0) {
    return `Déplacer ${moves.length} fichiers`;
  }
  return `Renommer ${renames} fichier(s) · Déplacer ${displaced} fichier(s)`;
}

export function bindActionLabel(title: string, year: number | null | undefined, renameFolder = false): string {
  const label = year ? `${title} (${year})` : title;
  return renameFolder ? `Relier à « ${label} » et renommer le dossier` : `Relier à « ${label} »`;
}

export function fileMoves(group: ReviewSeries): ReviewFile[] {
  return group.files.filter((file) => file.action !== "trash" && file.target_path && !file.blocked);
}

export function trashMoves(group: ReviewSeries): ReviewFile[] {
  return group.files.filter((file) => file.action === "trash" && !file.blocked);
}

export function kindLabel(kind: string): string {
  if (kind === "mismatch") return "Mauvaise série";
  if (kind === "duplicate") return "Doublon";
  return "À revoir";
}

export function pushLabel(row: AlignPush): string {
  const err = row.last_error ? ` — ${row.last_error}` : "";
  const maxAttempts = row.max_attempts ?? 5;
  const attempt = row.state === "pending" && row.attempts ? `, essai ${row.attempts}/${maxAttempts}` : "";
  return `${row.tmdb_id} (${row.state}${attempt}${err})`;
}

export function incompleteSummary(result: IncompleteReport, bytes = 0): string {
  const moved = result.moved ?? 0;
  const failed = result.failed ?? 0;
  const parts: string[] = [];
  if (moved) {
    const size = bytes ? ` (${formatBytes(bytes)})` : "";
    parts.push(`${moved} fichier(s) déplacé(s) vers la corbeille${size}.`);
  }
  if (failed) {
    parts.push(`${failed} échec(s).`);
  }
  if (result.errors?.length) {
    parts.push(result.errors.join(" "));
  }
  return parts.join(" ") || "Rien n'a été déplacé.";
}

export function incompleteFolderLine(report: IncompleteReport): string {
  return fileSizeLine(report.folder_written_bytes, report.folder_reserved_bytes);
}

export function incompleteKeptHint(report: IncompleteReport | null): string {
  const count = report?.kept_recent_count ?? 0;
  if (!count) {
    return "";
  }
  const noun = count === 1 ? "fichier récent encore gardé" : "fichiers récents encore gardés";
  const until = formatIncompleteKeepUntil(report?.keep_until);
  return until ? `${count} ${noun} jusqu'au ${until}.` : `${count} ${noun}.`;
}

export function formatIncompleteKeepUntil(value: string | null | undefined): string {
  if (!value) {
    return "";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return date.toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export function regroupTally(groups: RegroupGroup[]) {
  let moves = 0;
  let trash = 0;
  let blocked = 0;
  for (const group of groups) {
    for (const move of group.moves) {
      if (move.blocked) {
        blocked += 1;
      } else if (move.action === "trash") {
        trash += 1;
      } else {
        moves += 1;
      }
    }
  }
  const emptied = groups.reduce((sum, group) => sum + group.empty_after.length, 0);
  return { fiches: groups.length, moves, trash, blocked, emptied };
}

export function regroupSummary(groups: RegroupGroup[]): string {
  const tally = regroupTally(groups);
  return `${tally.fiches} fiche(s) : ${tally.moves} fichier(s) vers Title (Year) [tmdbid], ${tally.trash} doublon(s) vers la corbeille, ${tally.blocked} bloqué(s), ${tally.emptied} dossier(s) vidé(s) ensuite.`;
}

export function matchLabel(match: string): string {
  if (match === "tmdb") {
    return "Correspondance";
  }
  if (match === "fichier") {
    return "Nom de fichier";
  }
  return "Titre";
}

export function trashPreview(files: ReviewFile[]): string {
  const lines = files.map((file) => {
    const kept = file.other_size != null ? ` · copie gardée ${formatBytes(file.other_size)}` : "";
    const warn = file.warning ? `\nÀ décider : ${file.warning}` : "";
    return `${file.name}\n${formatBytes(file.size || 0)}${kept}${warn}`;
  });
  return `Mettre ${files.length} fichier(s) à la corbeille ?\n${lines.join("\n\n")}\n\nLes vidéos restent. Rien n'est effacé.`;
}

export function openMoves(group: RegroupGroup): RegroupMove[] {
  return group.moves.filter((move) => !move.blocked);
}

