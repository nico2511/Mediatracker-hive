/** Éléments interactifs du plan : le pan ne doit pas capturer le pointeur. */
export function planPanPointerTargetBlocked(target: HTMLElement | null): boolean {
  if (!target) {
    return true;
  }
  return Boolean(
    target.closest(".plan-zoom-toolbar, button, .metro-station, .metro-edge-hit, .metro-line, a"),
  );
}