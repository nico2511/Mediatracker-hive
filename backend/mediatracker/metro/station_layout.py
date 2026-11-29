"""Disposition niveau 2 : espacement minimal, libellés collés à la station."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from mediatracker.metro.graph import LINE_COLORS, STATIONS

MIN_STATION_GAP = 130
X0 = 90.0
LABEL_CHAR_WIDTH = 6.2
LABEL_LINE_HEIGHT = 12.5
LABEL_PAD = 4.0
NODE_RADIUS = 9.0
LABEL_GAP = 6.0  # ≤ 6 px entre nœud et libellé

_LINE_Y: dict[str, float] = {
    "Socle": 56.0,
    "TMDB": 168.0,
    "Suivi": 280.0,
    "Sources": 398.0,
    "Telechargements": 516.0,
    "Rangement": 634.0,
    "Corbeille": 778.0,
    "Bibliotheque": 848.0,
    "Jellyfin": 978.0,
    "Notifications": 1048.0,
}

_LINE_X_START: dict[str, float] = {
    "Socle": 78.0,
    "TMDB": 340.0,
    "Suivi": 1120.0,
    "Sources": 78.0,
    "Telechargements": 152.0,
    "Rangement": 78.0,
    "Corbeille": 620.0,
    "Bibliotheque": 86.0,
    "Jellyfin": 680.0,
    "Notifications": 960.0,
}


def _station_sort_key(station_id: str) -> tuple[int, str]:
    digits = "".join(c for c in station_id if c.isdigit())
    return (int(digits) if digits else 0, station_id)


def _sorted_line_ys() -> list[float]:
    return sorted(_LINE_Y.values())


def _line_label_side(line_name: str) -> str:
    y = _LINE_Y[line_name]
    ys = _sorted_line_ys()
    index = ys.index(y)
    gap_above = y - ys[index - 1] if index > 0 else 9999.0
    gap_below = ys[index + 1] - y if index < len(ys) - 1 else 9999.0
    if gap_below < gap_above:
        return "above"
    if gap_above < gap_below:
        return "below"
    return "above"


def _split_label(text: str, max_line: int = 22) -> list[str]:
    if len(text) <= max_line:
        return [text]
    if " / " in text and len(text) <= max_line * 2:
        return text.split(" / ", 1)
    if " " in text:
        mid = len(text) // 2
        pivot = text.rfind(" ", 0, mid + 8)
        if pivot > 8:
            return [text[:pivot].strip(), text[pivot + 1 :].strip()]
    return [text[: max_line - 1] + "…"]


def _dy_for_side(side: str) -> float:
    if side == "above":
        return -(NODE_RADIUS + LABEL_GAP + 3.0)
    return NODE_RADIUS + LABEL_GAP + LABEL_LINE_HEIGHT - 2.0


def _assign_horizontal_label(
    station_id: str,
    index: int,
    line_name: str,
    line_side: str,
) -> dict[str, float | str | list[str] | bool]:
    text = STATIONS[station_id][1]
    lines = _split_label(text)
    side = line_side if index % 2 == 0 else ("below" if line_side == "above" else "above")
    use_45 = len(text) > 28 and index % 3 == 1
    rotate = -48.0 if use_45 and side == "above" else 48.0 if use_45 else 0.0
    layout: dict[str, float | str | list[str] | bool] = {
        "label_dy": _dy_for_side(side),
        "label_dx": 0.0,
        "label_size": 11.0,
        "label_anchor": "middle",
        "label_side": side,
        "label_tick": True,
        "label_rotate": rotate,
    }
    if len(lines) > 1:
        layout["label_lines"] = lines
    return layout


@dataclass(frozen=True)
class LayoutBuild:
    positions: dict[str, tuple[float, float]]
    label_layout: dict[str, dict[str, float | str | list[str] | bool]]
    view_box: dict[str, float]
    ruche_ring: dict[str, float]
    alldebrid_x: float


def _build_layout() -> LayoutBuild:
    by_line: dict[str, list[str]] = defaultdict(list)
    for station_id in STATIONS:
        by_line[STATIONS[station_id][0]].append(station_id)

    positions: dict[str, tuple[float, float]] = {}
    label_layout: dict[str, dict[str, float | str | list[str] | bool]] = {}
    max_x = X0

    for line_name, station_ids in by_line.items():
        if line_name in ("Ruche", "AllDebrid"):
            continue
        ordered = sorted(station_ids, key=_station_sort_key)
        y = _LINE_Y[line_name]
        x_start = _LINE_X_START.get(line_name, X0)
        line_side = _line_label_side(line_name)
        for index, station_id in enumerate(ordered):
            x = x_start + index * MIN_STATION_GAP
            positions[station_id] = (round(x, 1), y)
            label_layout[station_id] = _assign_horizontal_label(
                station_id, index, line_name, line_side
            )
            max_x = max(max_x, x)

    source_count = len(by_line["Sources"])
    sources_end = _LINE_X_START["Sources"] + max(0, source_count - 1) * MIN_STATION_GAP
    suivi_count = len(by_line["Suivi"])
    suivi_end = _LINE_X_START["Suivi"] + max(0, suivi_count - 1) * MIN_STATION_GAP
    alldebrid_x = max(sources_end, suivi_end) + MIN_STATION_GAP * 1.15
    ad_slots = [
        (alldebrid_x, 312.0),
        (alldebrid_x - 18, 356.0),
        (alldebrid_x + 18, 382.0),
        (alldebrid_x, 426.0),
    ]
    for index, station_id in enumerate(sorted(by_line["AllDebrid"], key=_station_sort_key)):
        positions[station_id] = ad_slots[index]
        side = "left" if index % 2 == 0 else "right"
        dx = -52.0 if side == "left" else 52.0
        label_layout[station_id] = {
            "label_dy": 0.0,
            "label_dx": dx,
            "label_size": 11.0,
            "label_anchor": "middle",
            "label_tick": True,
            "label_rotate": -55.0 if side == "left" else 55.0,
            "label_lines": _split_label(STATIONS[station_id][1], 16),
            "label_side": side,
        }

    ring_cx = alldebrid_x + MIN_STATION_GAP * 2.8
    ring_cy = 518.0
    ring_r = max(138.0, len(by_line["Ruche"]) * 7.4)
    ruche_ids = sorted(by_line["Ruche"], key=_station_sort_key)
    for index, station_id in enumerate(ruche_ids):
        angle = (2 * math.pi * index / len(ruche_ids)) - (math.pi / 2)
        nx = math.cos(angle)
        ny = math.sin(angle)
        positions[station_id] = (
            round(ring_cx + ring_r * nx, 1),
            round(ring_cy + ring_r * ny, 1),
        )
        label_r = ring_r + NODE_RADIUS + LABEL_GAP + 38.0 + (index % 2) * 22.0
        label_layout[station_id] = {
            "label_x": round(ring_cx + label_r * nx, 1),
            "label_y": round(ring_cy + label_r * ny, 1),
            "label_size": 10.0,
            "label_anchor": "middle",
            "label_absolute": True,
            "label_tick": True,
            "label_rotate": 0.0,
            "label_lines": _split_label(STATIONS[station_id][1], 12),
        }

    view_width = max(1420.0, ring_cx + ring_r + MIN_STATION_GAP * 2.0)
    view_height = 1090.0

    return LayoutBuild(
        positions=positions,
        label_layout=label_layout,
        view_box={"width": round(view_width, 1), "height": view_height},
        ruche_ring={"cx": ring_cx, "cy": ring_cy, "r": ring_r},
        alldebrid_x=alldebrid_x,
    )


_BUILD = _build_layout()
STATION_LAYOUT: dict[str, tuple[float, float]] = _BUILD.positions
STATION_LABEL_LAYOUT: dict[str, dict[str, float | str | list[str] | bool]] = _BUILD.label_layout
VIEW_BOX: dict[str, float] = _BUILD.view_box
RUCHE_RING: dict[str, float] = _BUILD.ruche_ring


def _layout_text_lines(station_id: str, layout: dict[str, object]) -> list[str]:
    if layout.get("label_lines"):
        return list(layout["label_lines"])  # type: ignore[arg-type]
    return [STATIONS[station_id][1]]


def _label_anchor_point(
    station_id: str,
    pos: tuple[float, float],
    layout: dict[str, object],
) -> tuple[float, float]:
    if layout.get("label_absolute"):
        return float(layout["label_x"]), float(layout["label_y"])  # type: ignore[arg-type]
    x, y = pos
    return x + float(layout.get("label_dx", 0)), y + float(layout.get("label_dy", 0))


def _label_box(
    station_id: str,
    pos: tuple[float, float],
    layout: dict[str, object],
) -> tuple[float, float, float, float]:
    lines = _layout_text_lines(station_id, layout)
    width = max(len(line) for line in lines) * LABEL_CHAR_WIDTH
    if float(layout.get("label_rotate") or 0) != 0:
        width *= 1.35
    anchor = str(layout.get("label_anchor", "middle"))
    lx, ly = _label_anchor_point(station_id, pos, layout)
    if anchor == "middle":
        left = lx - width / 2
    elif anchor == "start":
        left = lx
    else:
        left = lx - width
    height = LABEL_LINE_HEIGHT * len(lines)
    top = ly - height
    return (left - LABEL_PAD, top - LABEL_PAD, left + width + LABEL_PAD, ly + LABEL_PAD)


def _boxes_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def build_line_backbones() -> list[dict[str, object]]:
    segments: list[dict[str, object]] = []
    by_line: dict[str, list[str]] = defaultdict(list)
    for station_id in STATIONS:
        by_line[STATIONS[station_id][0]].append(station_id)

    for line_name, station_ids in by_line.items():
        color = LINE_COLORS.get(line_name, "#8D8D8D")
        if line_name == "Ruche":
            cx, cy, r = RUCHE_RING["cx"], RUCHE_RING["cy"], RUCHE_RING["r"]
            segments.append(
                {
                    "color": color,
                    "points": f"{cx - r},{cy} {cx + r},{cy} {cx},{cy + r} {cx - r},{cy}",
                    "dashed": False,
                }
            )
            continue
        if line_name == "AllDebrid":
            xs = [STATION_LAYOUT[s][0] for s in station_ids]
            ys = [STATION_LAYOUT[s][1] for s in station_ids]
            x = sum(xs) / len(xs)
            y0, y1 = min(ys) - 22, max(ys) + 22
            segments.append({"color": color, "points": f"{x},{y0} {x},{y1}", "dashed": False})
            continue
        xs = [STATION_LAYOUT[s][0] for s in station_ids]
        y = STATION_LAYOUT[station_ids[0]][1]
        x0, x1 = min(xs) - 28, max(xs) + 28
        segments.append(
            {
                "color": color,
                "points": f"{x0},{y} {x1},{y}",
                "dashed": line_name == "Notifications",
            }
        )
    return segments


def find_label_overlaps() -> list[tuple[str, str]]:
    rows = iter_label_boxes()
    overlaps: list[tuple[str, str]] = []
    for left_index, (left_id, left_box) in enumerate(rows):
        for right_id, right_box in rows[left_index + 1 :]:
            if _boxes_overlap(left_box, right_box):
                overlaps.append((left_id, right_id))
    return overlaps


def find_labels_closer_to_foreign_line() -> list[tuple[str, str, float, float]]:
    faults: list[tuple[str, str, float, float]] = []
    line_ys = dict(_LINE_Y)
    for station_id in STATIONS:
        if station_id not in STATION_LAYOUT:
            continue
        line_name = STATIONS[station_id][0]
        if line_name in ("Ruche",):
            continue
        layout = STATION_LABEL_LAYOUT[station_id]
        box = _label_box(station_id, STATION_LAYOUT[station_id], layout)
        center_y = (box[1] + box[3]) / 2.0
        own_y = line_ys.get(line_name, STATION_LAYOUT[station_id][1])
        dist_own = abs(center_y - own_y)
        for other_name, other_y in line_ys.items():
            if other_name == line_name:
                continue
            dist_other = abs(center_y - other_y)
            if dist_other < dist_own - 0.5:
                faults.append((station_id, other_name, dist_own, dist_other))
    return faults


def iter_label_boxes() -> list[tuple[str, tuple[float, float, float, float]]]:
    rows: list[tuple[str, tuple[float, float, float, float]]] = []
    for station_id in STATIONS:
        if station_id not in STATION_LAYOUT:
            continue
        rows.append(
            (
                station_id,
                _label_box(station_id, STATION_LAYOUT[station_id], STATION_LABEL_LAYOUT[station_id]),
            )
        )
    return rows