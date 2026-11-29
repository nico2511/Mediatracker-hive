export function countLabel(count: number, one: string, many: string): string {
  return count === 1 ? one : many.replace("{n}", String(count));
}

export function fichiersRenommes(n: number): string {
  if (n === 0) {
    return "aucun fichier renommé";
  }
  return n === 1 ? "1 fichier renommé" : `${n} fichiers renommés`;
}

export function doublonsCorbeille(n: number): string {
  if (n === 0) {
    return "aucun doublon vers la corbeille";
  }
  return n === 1 ? "1 doublon vers la corbeille" : `${n} doublons vers la corbeille`;
}

export function regroupConfirmSummary(renamed: number, trash: number): string {
  const parts: string[] = [];
  if (renamed > 0) {
    parts.push(renamed === 1 ? "1 fichier sera renommé" : `${renamed} fichiers seront renommés`);
  }
  if (trash > 0) {
    parts.push(trash === 1 ? "1 doublon ira à la corbeille" : `${trash} doublons iront à la corbeille`);
  }
  if (!parts.length) {
    return "Aucun changement proposé.";
  }
  return `${parts.join(" et ")}. Rien n'est effacé.`;
}

export function regroupPrimaryLabel(renamed: number, trash: number): string {
  if (renamed === 0 && trash === 1) {
    return "Mettre à la corbeille";
  }
  if (renamed > 0 && trash === 0) {
    return renamed === 1 ? "Regrouper : 1 renommé" : `Regrouper : ${renamed} renommés`;
  }
  if (renamed === 0 && trash > 1) {
    return `Mettre ${trash} copies à la corbeille`;
  }
  return `Regrouper : ${renamed} renommés, ${trash} à la corbeille`;
}

export const CONFIRM_TRASH_FOOTER =
  "Ce lot sera ajouté à « Derniers déplacements » et pourra être annulé. Le doublon se restaure dans Réglages › Corbeille pendant 7 jours.";