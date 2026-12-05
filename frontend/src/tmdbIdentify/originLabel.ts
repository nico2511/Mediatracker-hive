const ORIGIN_LABELS: Record<string, string> = {
  user: "Ajout manuel",
  jellyfin_import: "Import Jellyfin",
  identification: "Identifié bibliothèque",
};

export function mediaOriginLabel(origin?: string | null): string {
  const key = (origin || "user").trim();
  return ORIGIN_LABELS[key] ?? key;
}