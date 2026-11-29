/** Accueil : plafonds des sections poster (mobile fixe ; ordinateur = largeur mesurée). */

export const HOME_MOBILE_POSTER_CAP = 6;
export const HOME_EPISODE_SECTION_CAP = 4;

/** Valeurs CSS par défaut de `.poster-grid.pc-grid--home`. */
export const HOME_POSTER_MIN_REM = 9.5;
export const HOME_POSTER_GAP_REM = 0.75;

export function parseCssPixels(value: string, rootFontSizePx: number): number {
  const trimmed = value.trim();
  if (!trimmed) {
    return 0;
  }
  if (trimmed.endsWith("rem")) {
    return parseFloat(trimmed) * rootFontSizePx;
  }
  if (trimmed.endsWith("px")) {
    return parseFloat(trimmed);
  }
  const n = parseFloat(trimmed);
  return Number.isFinite(n) ? n : 0;
}

export function rootFontSizePx(doc: Document = document): number {
  const size = parseFloat(getComputedStyle(doc.documentElement).fontSize);
  return Number.isFinite(size) && size > 0 ? size : 16;
}

export function homeDesktopPostersPerRow(
  containerWidthPx: number,
  rootFontSizePx: number,
  gapPx?: number,
  minPosterPx?: number,
): number {
  const gap = gapPx ?? HOME_POSTER_GAP_REM * rootFontSizePx;
  const minPx = minPosterPx ?? HOME_POSTER_MIN_REM * rootFontSizePx;
  if (containerWidthPx <= 0) {
    return 1;
  }
  return Math.max(1, Math.floor((containerWidthPx + gap) / (minPx + gap)));
}

export function readHomeGridTrackMetrics(gridEl: HTMLElement): {
  rootRemPx: number;
  gapPx: number;
  minPosterPx: number;
} {
  const doc = gridEl.ownerDocument;
  const rootRemPx = rootFontSizePx(doc);
  const style = getComputedStyle(gridEl);
  const gapToken = (style.columnGap && style.columnGap !== "normal" ? style.columnGap : style.gap).split(
    /\s+/,
  )[0];
  const gapPx = gapToken ? parseCssPixels(gapToken, rootRemPx) : HOME_POSTER_GAP_REM * rootRemPx;
  const varPoster = style.getPropertyValue("--poster-card-w").trim();
  const minPosterPx = varPoster
    ? parseCssPixels(varPoster, rootRemPx)
    : HOME_POSTER_MIN_REM * rootRemPx;
  return { rootRemPx, gapPx, minPosterPx };
}

/** Largeur de contenu du conteneur grille (clientWidth), pas le panneau parent. */
export function homeDesktopPostersPerRowFromGrid(gridEl: HTMLElement): number {
  const { rootRemPx, gapPx, minPosterPx } = readHomeGridTrackMetrics(gridEl);
  return homeDesktopPostersPerRow(gridEl.clientWidth, rootRemPx, gapPx, minPosterPx);
}

export function collapsedPosterLimit(
  wide: boolean,
  collapsedDesktop: number,
  collapsedMobile = HOME_MOBILE_POSTER_CAP,
): number {
  return wide ? collapsedDesktop : collapsedMobile;
}

export function visibleHomeItemCount(
  itemsLength: number,
  expanded: boolean,
  wide: boolean,
  collapsedDesktop: number,
  collapsedMobile = HOME_MOBILE_POSTER_CAP,
): number {
  if (expanded) {
    return itemsLength;
  }
  const cap = collapsedPosterLimit(wide, collapsedDesktop, collapsedMobile);
  return Math.min(itemsLength, cap);
}

export function hiddenHomeItemCount(
  itemsLength: number,
  expanded: boolean,
  wide: boolean,
  collapsedDesktop: number,
  collapsedMobile = HOME_MOBILE_POSTER_CAP,
): number {
  if (expanded) {
    return 0;
  }
  const visible = visibleHomeItemCount(itemsLength, expanded, wide, collapsedDesktop, collapsedMobile);
  return Math.max(0, itemsLength - visible);
}