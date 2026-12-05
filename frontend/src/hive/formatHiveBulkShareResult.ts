export interface HiveBulkSharingOut {
  exclude_all: boolean;
  acted_count: number;
  ignored_no_file_count: number;
  ignored_pull_only_count: number;
  failed_count: number;
  results: { media_id: number; status: string; message?: string | null }[];
}

export function formatHiveBulkShareResult(body: HiveBulkSharingOut): { primary: string; secondary: string } {
  const sharing = !body.exclude_all;
  const parts: string[] = [];
  if (body.acted_count > 0) {
    const label = sharing
      ? `${body.acted_count} élément${body.acted_count > 1 ? "s" : ""} partagé${body.acted_count > 1 ? "s" : ""}`
      : `${body.acted_count} élément${body.acted_count > 1 ? "s" : ""} ne ${body.acted_count > 1 ? "sont" : "est"} plus partagé${body.acted_count > 1 ? "s" : ""}`;
    parts.push(label);
  }
  if (body.ignored_no_file_count > 0) {
    parts.push(
      `${body.ignored_no_file_count} sans fichier ignoré${body.ignored_no_file_count > 1 ? "s" : ""}`,
    );
  }
  const pullOnly = body.ignored_pull_only_count ?? 0;
  if (pullOnly > 0) {
    parts.push(`${pullOnly} ignorée${pullOnly > 1 ? "s" : ""} en mode tirage`);
  }
  if (body.failed_count > 0) {
    parts.push(`${body.failed_count} en échec`);
  }
  const primary = parts.length ? `${parts.join(", ")}.` : "Aucune fiche modifiée.";
  let secondary = "";
  if (sharing && body.acted_count > 0) {
    secondary = "Pour les séries, seuls les épisodes présents sur disque ont été partagés.";
  } else if (pullOnly > 0 && body.acted_count === 0) {
    secondary = "Mode tirage : cette instance ne publie pas vers Hive.";
  }
  return { primary, secondary };
}

/** Résultat affiché après une action directe sur un seul film. */
export function formatHiveFilmCardShareResult(sharing: boolean): { primary: string; secondary: string } {
  return formatHiveBulkShareResult({
    exclude_all: !sharing,
    acted_count: 1,
    ignored_no_file_count: 0,
    ignored_pull_only_count: 0,
    failed_count: 0,
    results: [],
  });
}

export function formatHiveSeriesScopeRecap(added: number, removed: number): string {
  const parts: string[] = [];
  if (added > 0) {
    parts.push(`${added} ajout${added > 1 ? "s" : ""}`);
  }
  if (removed > 0) {
    parts.push(`${removed} retrait${removed > 1 ? "s" : ""}`);
  }
  return parts.length ? parts.join(", ") : "Aucun changement";
}