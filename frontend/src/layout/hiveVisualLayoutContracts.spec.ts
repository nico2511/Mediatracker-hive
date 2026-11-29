import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

const cssPath = resolve(__dirname, "../styles.css");
const css = readFileSync(cssPath, "utf8");

function injectGlobalCss() {
  const styleEl = document.createElement("style");
  styleEl.textContent = css;
  document.head.appendChild(styleEl);
  return styleEl;
}

describe("Contrat CSS — interrupteur En direct (carte métro)", () => {
  it("garde la pilule metro-live-toggle sur une seule ligne sans hériter du wrap switch-line", () => {
    expect(css).toMatch(
      /\.metro-live-toggle\s*\{[^}]*display:\s*inline-flex[^}]*flex-wrap:\s*nowrap/s,
    );
    expect(css).toMatch(
      /label\.metro-live-toggle\.switch-line\s*>\s*span:first-child:not\(\.hint\)\s*\{[^}]*flex:\s*0\s*0\s*auto[^}]*white-space:\s*nowrap/s,
    );
  });

  describe("happy-dom — rendu compact", () => {
    let styleEl: HTMLStyleElement;

    beforeEach(() => {
      styleEl = injectGlobalCss();
      document.body.innerHTML = `
        <label class="metro-live-toggle switch-line compact">
          <span class="metro-live-label">
            <span class="metro-live-dot" aria-hidden="true"></span>
            En direct
          </span>
          <span class="switch">
            <input type="checkbox" role="switch" />
            <span class="switch-ui" aria-hidden="true"></span>
          </span>
        </label>
      `;
    });

    afterEach(() => {
      styleEl.remove();
      document.body.innerHTML = "";
    });

    it("n’applique pas flex-wrap sur la pilule et fixe le libellé en nowrap", () => {
      const pill = document.querySelector(".metro-live-toggle") as HTMLElement;
      const label = document.querySelector(".metro-live-label") as HTMLElement;
      expect(getComputedStyle(pill).display).toBe("inline-flex");
      expect(getComputedStyle(pill).flexWrap).toBe("nowrap");
      expect(getComputedStyle(label).flex).toBe("0 0 auto");
      expect(getComputedStyle(label).whiteSpace).toBe("nowrap");
    });
  });
});

describe("Contrat CSS — bandeau ep-profile-repl (liste d’épisodes)", () => {
  it("étend le bandeau sur toute la grille de la ligne d’épisode", () => {
    expect(css).toMatch(/\.fiche-eps\s+\.fiche-ep\s*>\s*\.ep-profile-repl\s*\{[^}]*grid-column:\s*1\s*\/\s*-1/s);
  });

  describe("happy-dom — grille fiche-ep", () => {
    let styleEl: HTMLStyleElement;

    beforeEach(() => {
      styleEl = injectGlobalCss();
      document.body.innerHTML = `
        <ul class="episode-list eps fiche-eps">
          <li class="episode-row ep fiche-ep">
            <section class="profile-repl-banner panel ep-profile-repl" data-testid="profile-replacement-banner">
              <h3 class="profile-repl-title">Version du profil principal disponible</h3>
            </section>
            <span class="episode-code ep-code">S01E01</span>
            <div class="ep-main"><span class="episode-title">Épisode démo</span></div>
            <div class="ctrl ep-ctrl fiche-ctrl"></div>
          </li>
        </ul>
      `;
    });

    afterEach(() => {
      styleEl.remove();
      document.body.innerHTML = "";
    });

    it("place le bandeau en grid-column 1 / -1", () => {
      const banner = document.querySelector(".ep-profile-repl") as HTMLElement;
      expect(getComputedStyle(banner).gridColumn).toBe("1 / -1");
    });
  });

  describe("happy-dom — viewport mobile (≤720px)", () => {
    let styleEl: HTMLStyleElement;

    beforeEach(() => {
      styleEl = injectGlobalCss();
      Object.defineProperty(window, "matchMedia", {
        writable: true,
        configurable: true,
        value: (query: string) => ({
          matches: query.includes("max-width: 720px"),
          media: query,
          onchange: null,
          addListener: () => undefined,
          removeListener: () => undefined,
          addEventListener: () => undefined,
          removeEventListener: () => undefined,
          dispatchEvent: () => false,
        }),
      });
      document.body.innerHTML = `
        <ul class="fiche-eps">
          <li class="fiche-ep episode-row ep">
            <section class="profile-repl-banner panel ep-profile-repl">Bandeau</section>
            <span class="ep-code">S01E01</span>
            <div class="ep-main"></div>
          </li>
        </ul>
      `;
    });

    afterEach(() => {
      styleEl.remove();
      document.body.innerHTML = "";
    });

    it("conserve grid-column pleine largeur quand la grille épisode passe en une colonne", () => {
      const row = document.querySelector(".fiche-ep") as HTMLElement;
      const banner = document.querySelector(".ep-profile-repl") as HTMLElement;
      expect(getComputedStyle(row).gridTemplateColumns).not.toBe("");
      expect(getComputedStyle(banner).gridColumn).toBe("1 / -1");
    });
  });
});