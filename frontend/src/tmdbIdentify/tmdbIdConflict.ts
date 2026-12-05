export function readTmdbIdConflictLabel(problem: Record<string, unknown> | undefined): string | null {
  if (!problem || problem.tmdb_id_conflict !== true) {
    return null;
  }
  const label = problem.existing_media_label;
  if (typeof label === "string" && label.trim()) {
    return label.trim();
  }
  const title = problem.existing_media_title;
  if (typeof title === "string" && title.trim()) {
    const year = problem.existing_media_year;
    return typeof year === "number" ? `${title.trim()} (${year})` : title.trim();
  }
  return null;
}