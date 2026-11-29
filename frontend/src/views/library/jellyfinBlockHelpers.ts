import type { AlignReport } from "./types";

export function jellyfinFicheCount(align: AlignReport | null): number {
  if (!align) {
    return 0;
  }
  return align.attaches.length + align.reidentifies.length + align.merges.length;
}

export function jellyfinFicheBullets(align: AlignReport | null): string[] {
  if (!align) {
    return [];
  }
  const lines: string[] = [];
  for (const row of align.reidentifies) {
    const from = row.from_tmdb ?? "?";
    const to = row.to_tmdb ?? "?";
    lines.push(`${row.title} : identifiant TMDB ${from} → ${to} (Jellyfin plus récent)`);
  }
  for (const row of align.merges) {
    const mergedCount = (row.drop_ids?.length ?? 0) + 1;
    lines.push(
      mergedCount <= 1
        ? `${row.title} : fusion de fiches en 1`
        : `${row.title} : ${mergedCount} fiches fusionnées en 1`,
    );
  }
  for (const row of align.attaches) {
    lines.push(`${row.title} : rattachement Jellyfin`);
  }
  return lines;
}

export function jellyfinReadTimeLabel(syncedAt: string | null | undefined): string {
  if (!syncedAt) {
    return "—";
  }
  const parsed = new Date(syncedAt);
  if (Number.isNaN(parsed.getTime())) {
    return "—";
  }
  return parsed.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

export function jellyfinBlockPendingCount(align: AlignReport | null): number {
  if (!align) {
    return 0;
  }
  return jellyfinFicheCount(align) + align.renames.filter((move) => !move.blocked).length;
}

export function jellyfinFicheConfirmMoves(align: AlignReport) {
  return jellyfinFicheBullets(align).map((line) => ({
    src: line,
    dest: "",
    lineOnly: true,
  }));
}

export const JELLYFIN_ALIGN_STEP1_FOOTER =
  "Cette action n'est pas annulable. Seules les fiches sont modifiées ; aucun fichier n'est déplacé.";

export const JELLYFIN_RENAME_CONFIRM_FOOTER =
  'Le lot sera ajouté à « Derniers déplacements » et pourra être annulé depuis ce bloc.';