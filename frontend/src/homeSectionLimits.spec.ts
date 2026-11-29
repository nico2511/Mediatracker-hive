import { describe, expect, it } from "vitest";

import {
  hiddenHomeItemCount,
  HOME_MOBILE_POSTER_CAP,
  HOME_POSTER_GAP_REM,
  HOME_POSTER_MIN_REM,
  homeDesktopPostersPerRow,
  homeDesktopPostersPerRowFromGrid,
  parseCssPixels,
  visibleHomeItemCount,
} from "./homeSectionLimits";

describe("homeDesktopPostersPerRow", () => {
  it("compte les colonnes selon la largeur (min 9,5 rem + gap 0,75 rem)", () => {
    const rem = 16;
    const minPx = HOME_POSTER_MIN_REM * rem;
    const gapPx = HOME_POSTER_GAP_REM * rem;
    const twoCols = minPx * 2 + gapPx;
    expect(homeDesktopPostersPerRow(0, rem)).toBe(1);
    expect(homeDesktopPostersPerRow(minPx, rem)).toBe(1);
    expect(homeDesktopPostersPerRow(twoCols - 1, rem)).toBe(1);
    expect(homeDesktopPostersPerRow(twoCols, rem)).toBe(2);
    expect(homeDesktopPostersPerRow(1400, rem)).toBeGreaterThan(7);
  });

  it("largeur de contenu : inclure le padding panneau surestime le plafond", () => {
    const rem = 20;
    const minPx = HOME_POSTER_MIN_REM * rem;
    const gapPx = HOME_POSTER_GAP_REM * rem;
    const cols = 4;
    const nextColsMin = (cols + 1) * minPx + cols * gapPx;
    const contentWidth = nextColsMin - 1;
    const panelPaddingPx = 2 * rem;
    expect(homeDesktopPostersPerRow(contentWidth, rem, gapPx, minPx)).toBe(cols);
    expect(homeDesktopPostersPerRow(contentWidth + panelPaddingPx, rem, gapPx, minPx)).toBe(cols + 1);
  });
});

describe("homeDesktopPostersPerRowFromGrid", () => {
  it("lit rem et gap depuis les styles calculés", () => {
    document.documentElement.style.fontSize = "20px";
    const grid = document.createElement("div");
    Object.assign(grid.style, {
      width: "400px",
      boxSizing: "border-box",
      gap: "15px",
    });
    grid.style.setProperty("--poster-card-w", "9.5rem");
    Object.defineProperty(grid, "clientWidth", { configurable: true, value: 400 });
    document.body.appendChild(grid);
    const explicit = homeDesktopPostersPerRow(400, 20, 15, 9.5 * 20);
    expect(homeDesktopPostersPerRowFromGrid(grid)).toBe(explicit);
    grid.remove();
  });

  it("parseCssPixels convertit rem et px", () => {
    expect(parseCssPixels("0.75rem", 20)).toBe(15);
    expect(parseCssPixels("12px", 20)).toBe(12);
  });
});

describe("visibleHomeItemCount", () => {
  it("déplié : tout le catalogue", () => {
    expect(visibleHomeItemCount(40, true, true, 5)).toBe(40);
  });

  it("ordinateur replié : plafond = colonnes mesurées", () => {
    expect(visibleHomeItemCount(12, false, true, 10)).toBe(10);
    expect(visibleHomeItemCount(8, false, true, 10)).toBe(8);
    expect(hiddenHomeItemCount(12, false, true, 10)).toBe(2);
  });

  it("téléphone replié : plafond 6 inchangé", () => {
    expect(HOME_MOBILE_POSTER_CAP).toBe(6);
    expect(visibleHomeItemCount(12, false, false, 99)).toBe(6);
    expect(visibleHomeItemCount(3, false, false, 99)).toBe(3);
    expect(hiddenHomeItemCount(12, false, false, 99)).toBe(6);
    expect(hiddenHomeItemCount(12, true, false, 99)).toBe(0);
  });
});