"""Accueil : grille ordinateur pleine largeur, plafond mobile 6."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "frontend" / "src" / "views" / "HomeView.vue"
GRID_SECTION = ROOT / "frontend" / "src" / "components" / "HomeGridSection.vue"
CSS = ROOT / "frontend" / "src" / "styles.css"


def _tsx(script: str):
    import subprocess

    return subprocess.run(
        ["npx", "--yes", "tsx", "-e", script],
        cwd=ROOT / "frontend",
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_home_posters_per_row_and_mobile_cap():
    script = r"""
import {
  hiddenHomeItemCount,
  visibleHomeItemCount,
  HOME_MOBILE_POSTER_CAP,
  homeDesktopPostersPerRow,
} from "./src/homeSectionLimits.ts";

if (HOME_MOBILE_POSTER_CAP !== 6) throw new Error("mobile cap");
const row800 = homeDesktopPostersPerRow(800, 16);
if (row800 < 4) throw new Error(`row800=${row800}`);
const v = visibleHomeItemCount(12, false, true, row800);
const h = hiddenHomeItemCount(12, false, true, row800);
if (v !== Math.min(12, row800) || h !== 12 - v) throw new Error(`desktop ${v} ${h}`);
const mobile = visibleHomeItemCount(12, false, false, 99);
if (mobile !== 6) throw new Error(`mobile=${mobile}`);
"""
    proc = _tsx(script)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_home_grid_section_measures_desktop_width():
    source = GRID_SECTION.read_text(encoding="utf-8")
    assert "ResizeObserver" in source
    assert "homeDesktopPostersPerRowFromGrid" in source
    poster_grid = ROOT / "frontend" / "src" / "components" / "HomePosterGrid.vue"
    assert "HOME_SECTION_GRID_MEASURE_KEY" in poster_grid.read_text(encoding="utf-8")


def test_home_view_has_no_width_measurement_js():
    source = HOME.read_text(encoding="utf-8")
    assert "posterGrid" not in source
    assert "ResizeObserver" not in source
    assert "row-columns" not in source
    assert "bindPosterMeasureGrid" not in source
    assert "getComputedStyle" not in source
    assert 'matchMedia("(min-width: 720px)")' in source
    assert "HomePosterGrid" in source
    assert "pc-grid--row" not in source


def test_home_desktop_grid_and_mobile_two_rows():
    css = CSS.read_text(encoding="utf-8")
    assert "pc-grid--home" in css
    home_desktop = css.split(".poster-grid.pc-grid--home", 1)[1].split(".poster-grid.pc-grid--dense", 1)[0]
    assert "repeat(auto-fit, minmax(var(--poster-card-w), 1fr))" in home_desktop
    assert "flex-wrap: nowrap" not in home_desktop
    assert "overflow-x: auto" not in home_desktop
    assert css.count("repeat(3, minmax(0, 1fr))") >= 2


def test_multiple_sections_can_each_show_small_counts():
    """Chaque section slice indépendamment : 3 + 2 éléments → 3 et 2 visibles."""
    script = r"""
import { visibleHomeItemCount } from "./src/homeSectionLimits.ts";
const cap = 12;
const a = visibleHomeItemCount(3, false, true, cap);
const b = visibleHomeItemCount(2, false, true, cap);
if (a !== 3 || b !== 2) throw new Error(`${a} ${b}`);
"""
    proc = _tsx(script)
    assert proc.returncode == 0, proc.stdout + proc.stderr