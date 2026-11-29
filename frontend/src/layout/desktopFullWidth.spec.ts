import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { afterEach, beforeEach, describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "../styles.css"), "utf8");

/** Zone utile du contenu à 1440px (sidebar 13.5rem + padding horizontal 1.5rem). */
export function estimatedContentWidthPx(viewport = 1440, rem = 16) {
  const sidebar = 13.5 * rem;
  const pad = 1.5 * rem * 2;
  return Math.round(viewport - sidebar - pad);
}

/** Min 560px + 372px + 0.9rem gap — même formule que la grille métro d’origine. */
export function estimatedMetroMapTrackMinPx(rem = 16, gapRem = 0.9) {
  return Math.round(560 + 372 + gapRem * rem);
}

/** Extrait le bloc @media (min-width: 1024px) pour injection sans le parseur média (happy-dom n’évalue pas les @media). */
export function extractMinWidth1024Block(stylesheet: string) {
  const needle = "@media (min-width: 1024px)";
  const at = stylesheet.indexOf(needle);
  if (at < 0) {
    throw new Error("bloc min-width 1024px introuvable");
  }
  const open = stylesheet.indexOf("{", at);
  let depth = 1;
  let i = open + 1;
  while (i < stylesheet.length && depth > 0) {
    if (stylesheet[i] === "{") depth += 1;
    if (stylesheet[i] === "}") depth -= 1;
    i += 1;
  }
  return stylesheet.slice(open + 1, i - 1);
}

function pxMaxWidth(el: Element) {
  const raw = getComputedStyle(el).maxWidth;
  const minMatch = raw.match(/min\(\s*(\d+(?:\.\d+)?)px/i);
  if (minMatch) {
    return Number.parseFloat(minMatch[1]);
  }
  const n = Number.parseFloat(raw);
  return Number.isFinite(n) ? n : raw;
}

describe("desktopFullWidth layout CSS", () => {
  it("débloque settings-page et sante-page à partir de 1024px", () => {
    expect(css).toMatch(/@media \(min-width: 1024px\)[\s\S]*\.settings-page\s*\{[^}]*max-width:\s*none/);
    expect(css).toMatch(/@media \(min-width: 1024px\)[\s\S]*\.sante-page\s*\{[^}]*max-width:\s*none/);
  });

  it("grille les panneaux Réglages (Hive, sources, jetons)", () => {
    expect(css).toContain(".settings-hive.zone.stack");
    expect(css).toMatch(/\.settings-sources\.settings-section\.stack[\s\S]*grid-template-columns:\s*repeat\(2,/);
    expect(css).toMatch(/\.settings-jetons-cards[\s\S]*grid-template-columns:\s*repeat\(2,/);
  });

  it("conserve la grille Bibliothèque dès 720px", () => {
    expect(css).toMatch(/@media \(min-width: 720px\)[\s\S]*\.settings-bibliotheque-grid[\s\S]*grid-template-columns:\s*repeat\(2,/);
  });

  it("conserve le plancher 560px de la carte métro à 1440", () => {
    expect(css).toMatch(
      /@media \(min-width: 1024px\)[\s\S]*\.net-grid\s*\{[^}]*grid-template-columns:\s*minmax\(560px,\s*2\.1fr\)\s*372px/,
    );
    const content = estimatedContentWidthPx(1440);
    expect(content).toBeGreaterThanOrEqual(estimatedMetroMapTrackMinPx());
  });

  it("documente la largeur estimée à 1440px", () => {
    const content = estimatedContentWidthPx(1440);
    const beforeSettings = Math.min(52 * 16, content);
    expect(beforeSettings).toBe(832);
    expect(content).toBeGreaterThan(1100);
    expect(content - beforeSettings).toBeGreaterThan(300);
  });
});

describe("desktopFullWidth règles appliquées (happy-dom)", () => {
  /** Les @media ne sont pas réévalués ici : on injecte le contenu du bloc 1024px à plat. */
  let styleEl: HTMLStyleElement;

  beforeEach(() => {
    styleEl = document.createElement("style");
    styleEl.textContent = extractMinWidth1024Block(css);
    document.head.appendChild(styleEl);
  });

  afterEach(() => {
    styleEl.remove();
    document.body.innerHTML = "";
  });

  it("borne un input Réglages et un input dans hive-shell", () => {
    document.body.innerHTML = `
      <div class="settings-page">
        <input type="text" class="plain-scan-field" />
      </div>
      <div class="hive-shell zone">
        <input type="text" class="hive-join-link-field" />
      </div>
    `;
    const settingsInput = document.querySelector(".settings-page input") as HTMLInputElement;
    const hiveInput = document.querySelector(".hive-shell input") as HTMLInputElement;
    expect(pxMaxWidth(settingsInput)).toBe(576);
    expect(pxMaxWidth(hiveInput)).toBe(576);
  });

  it("HiveJoinView : 36rem par défaut, levé seulement en @media 1024px (SFC)", () => {
    const src = readFileSync(resolve(__dirname, "../views/hive/HiveJoinView.vue"), "utf8");
    expect(src).toMatch(/\.hive-join\s*\{[^}]*max-width:\s*36rem/);
    expect(src).toMatch(/@media \(min-width: 1024px\)\s*\{[^}]*\.hive-join[^}]*max-width:\s*none/);
  });
});
