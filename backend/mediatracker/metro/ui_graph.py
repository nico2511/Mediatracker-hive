"""Graphe UI : stations visibles, disposition et mécanismes (aligné maquettes 1440/390)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from mediatracker.metro.diagnostics import LINE_FOCUS_STATION
from mediatracker.metro.graph import (
    EDGE_BY_ID,
    EDGES,
    LINE_COLORS,
    STATIONS,
    UNTRACEABLE_EDGES,
    MetroEdge,
)
from mediatracker.metro.instrument_phase3 import UNMEASURABLE_STATIONS
from mediatracker.metro.instrument_registry import INSTRUMENTED_STATIONS
from mediatracker.metro.station_layout import (
    RUCHE_RING,
    STATION_LAYOUT,
    VIEW_BOX,
    build_line_backbones,
)
from mediatracker.metro.station_layout import (
    STATION_LABEL_LAYOUT as LAYOUT_LABELS,
)

LineNumber = int

LINE_ORDER: tuple[tuple[LineNumber, str], ...] = (
    (1, "Sources"),
    (2, "Suivi"),
    (3, "AllDebrid"),
    (4, "Telechargements"),
    (5, "Rangement"),
    (6, "Bibliotheque"),
    (7, "Jellyfin"),
    (8, "TMDB"),
    (9, "Ruche"),
    (10, "Corbeille"),
    (11, "Notifications"),
    (12, "Socle"),
)

LINE_NUMBERS: dict[str, LineNumber] = {name: num for num, name in LINE_ORDER}

VISIBLE_STATION_IDS: frozenset[str] = frozenset(
    {
        "SOC1",
        "SOC7",
        "TMDB1",
        "TMDB3",
        "SUI1",
        "SUI5",
        "SUI3",
        "SUI6",
        "SUI7",
        "SRC1",
        "SRC3",
        "SRC4",
        "ADB2",
        "ADB1",
        "ADB3",
        "DL1",
        "DL2",
        "RNG1",
        "RNG5",
        "RUC2",
        "RUC1",
        "RUC5",
        "RUC9",
        "RUC3",
        "CRB2",
        "CRB3",
        "BIB3",
        "BIB2",
        "JF2",
        "JF1",
        "JF4",
        "NOT1",
        "NOT2",
    }
)

EDGE_STATION_ALIAS: dict[str, str] = {
    "CRB1": "CRB2",
    "SRC8": "SRC1",
    "SRC5": "ADB2",
    "SRC6": "SRC4",
    "RUC8": "RUC3",
    "RUC6": "SUI1",
    "RUC7": "RUC2",
    "RUC12": "RUC9",
    "RUC11": "RUC9",
    "RUC10": "RUC9",
    "CRB6": "CRB3",
    "BIB1": "BIB2",
    "BIB4": "BIB2",
    "BIB5": "BIB2",
    "BIB6": "BIB2",
    "JF3": "JF2",
    "JF6": "JF2",
    "JF5": "JF4",
    "TMDB2": "TMDB1",
    "TMDB4": "TMDB1",
    "NOT3": "NOT2",
    "NOT4": "NOT2",
    "NOT5": "NOT4",
    "NOT6": "NOT2",
    "SOC2": "SOC1",
    "SOC3": "SOC1",
    "SOC4": "SOC1",
    "SOC5": "SOC1",
    "SOC6": "SOC1",
    "CRB4": "CRB2",
    "CRB5": "CRB2",
    "DL3": "DL2",
    "DL4": "DL2",
    "DL5": "DL1",
    "DL6": "DL1",
    "DL7": "DL1",
    "DL8": "DL1",
    "DL9": "DL1",
    "DL10": "DL1",
    "RNG4": "RNG1",
    "RNG6": "RNG5",
    "RNG2": "RNG1",
    "RNG3": "RNG5",
    "SUI4": "SUI3",
    "SUI2": "SUI1",
    "ADB4": "ADB3",
    "SRC10": "SRC1",
    "SRC9": "SRC3",
    "SRC7": "SRC4",
    "SRC2": "SRC1",
    "RUC4": "RUC3",
    "RUC13": "RUC3",
}


def _map_station(station_id: str) -> str | None:
    if station_id in VISIBLE_STATION_IDS:
        return station_id
    alias = EDGE_STATION_ALIAS.get(station_id)
    if alias and alias in VISIBLE_STATION_IDS:
        return alias
    return None


VISIBLE_EDGE_IDS: tuple[str, ...] = (
    "C01",
    "C02",
    "C03",
    "C04",
    "C05",
    "C06",
    "C07",
    "C08",
    "C10",
    "C13",
    "C14",
    "C15",
    "C16",
    "C17",
    "C18",
    "C19",
    "C23",
    "C25",
    "C26",
    "C27",
    "C33",
    "C36",
    "C40",
    "C41",
    "C45",
    "C49",
    "C50",
    "C52",
    "C54",
    "C55",
    "C57",
    "C61",
    "C62",
    "C63",
    "C66",
    "C67",
)

STATION_POSITIONS: dict[str, tuple[float, float]] = {
    "SOC1": (95, 52),
    "SOC7": (265, 52),
    "TMDB1": (95, 140),
    "TMDB3": (265, 140),
    "SUI1": (358, 218),
    "SUI5": (462, 226),
    "SUI3": (578, 218),
    "SUI6": (712, 226),
    "SUI7": (872, 218),
    "SRC1": (44, 348),
    "SRC3": (182, 370),
    "SRC4": (318, 348),
    "ADB2": (358, 360),
    "ADB1": (358, 288),
    "ADB3": (358, 360),
    "DL1": (438, 360),
    "DL2": (518, 360),
    "RNG1": (598, 360),
    "RNG5": (692, 360),
    "RUC2": (800, 390),
    "RUC1": (875, 465),
    "RUC5": (725, 465),
    "RUC9": (747, 518),
    "RUC3": (800, 540),
    "CRB2": (480, 480),
    "CRB3": (610, 480),
    "BIB3": (185, 610),
    "BIB2": (345, 610),
    "JF2": (470, 690),
    "JF1": (575, 690),
    "JF4": (690, 690),
    "NOT1": (120, 760),
    "NOT2": (320, 760),
}

LEVEL1_POSITIONS: dict[str, tuple[float, float]] = {
    "Sources": (130, 340),
    "Suivi": (620, 150),
    "AllDebrid": (330, 235),
    "Telechargements": (420, 390),
    "Rangement": (640, 390),
    "Bibliotheque": (170, 580),
    "Jellyfin": (400, 700),
    "TMDB": (330, 80),
    "Ruche": (835, 455),
    "Corbeille": (600, 580),
    "Notifications": (760, 710),
    "Socle": (120, 80),
}

STATION_LABEL_LAYOUT = LAYOUT_LABELS

RNG5_MECHANISMS: tuple[dict[str, Any], ...] = (
    {
        "id": "RNG1",
        "label": "Import prêt",
        "code": "queue.py:726",
        "refs": "core/pipeline/queue.py:726, 741",
    },
    {
        "id": "RNG2",
        "label": "Vérif. fichier reçu de la ruche",
        "code": "download_pipeline.py:444",
        "refs": "hive/download_pipeline.py:444",
    },
    {
        "id": "RNG3",
        "label": "Contrôle d'intégrité",
        "code": "filing_integrity.py:15",
        "refs": "core/filing_integrity.py:15",
    },
    {
        "id": "RNG4",
        "label": "Garder le meilleur",
        "code": "queue.py:403",
        "refs": "core/pipeline/queue.py:403, 670",
    },
    {
        "id": "RNG5",
        "label": "Finalisation",
        "code": "queue.py:528",
        "refs": "core/pipeline/queue.py:528",
        "pole": True,
    },
)

RNG5_EXITS: tuple[dict[str, Any], ...] = (
    {"order": 1, "edge_id": "C16", "dest": "RUC2", "line_color": "#C9910D"},
    {"order": 2, "edge_id": "C13", "dest": "SUI3", "line_color": "#007852", "anomaly": "R1"},
    {"order": 3, "edge_id": "C15", "dest": "CRB1", "line_color": "#704B1C", "display_dest": "Classement"},
    {"order": 4, "edge_id": "C18", "dest": "SUI6", "line_color": "#007852", "anomaly": "R1"},
    {"order": 5, "edge_id": "C17", "dest": "NOT1", "line_color": "#FA9ABA"},
    {"order": 6, "edge_id": "C14", "dest": "JF1", "line_color": "#62259D"},
    {"order": 7, "edge_id": "C19", "dest": "BIB2", "line_color": "#837902", "untraceable_ref": "C20"},
)

EDGE_PROOFS: dict[str, str] = {
    "C06": "core/pipeline/queue.py:98, 112-123 · _block_queue :860, 927",
}

CORRESPONDENCE_CASCADE: dict[str, tuple[str, ...]] = {
    "C06": ("ADB1", "DL1", "DL2", "RNG1", "JF1"),
}


def line_number(line_name: str) -> LineNumber:
    return LINE_NUMBERS.get(line_name, 12)


def _station_sort_key(station_id: str) -> tuple[int, str]:
    digits = "".join(c for c in station_id if c.isdigit())
    return (int(digits) if digits else 0, station_id)


def build_station_interiors() -> dict[str, Any]:
    """Mécanismes (ligne) et sorties (arêtes sortantes) pour chaque station."""
    line_stations: dict[str, list[str]] = defaultdict(list)
    for station_id, (line_name, _label) in STATIONS.items():
        line_stations[line_name].append(station_id)
    for stations in line_stations.values():
        stations.sort(key=_station_sort_key)

    outbound: dict[str, list[MetroEdge]] = defaultdict(list)
    for edge in EDGES:
        outbound[edge.origin].append(edge)
    for edges in outbound.values():
        edges.sort(key=lambda item: item.edge_id)

    rng_mech_by_id = {row["id"]: row for row in RNG5_MECHANISMS}
    rng_exit_by_edge = {row["edge_id"]: row for row in RNG5_EXITS}

    interiors: dict[str, Any] = {}
    for station_id, (line_name, _label) in STATIONS.items():
        mechanisms: list[dict[str, Any]] = []
        for mech_id in line_stations[line_name]:
            _, mech_label = STATIONS[mech_id]
            mech: dict[str, Any] = {"id": mech_id, "label": mech_label}
            if mech_id == station_id:
                mech["pole"] = True
            extra = rng_mech_by_id.get(mech_id)
            if extra:
                if "code" in extra:
                    mech["code"] = extra["code"]
                if "refs" in extra:
                    mech["refs"] = extra["refs"]
            mechanisms.append(mech)

        exits: list[dict[str, Any]] = []
        for order, edge in enumerate(outbound.get(station_id, ()), start=1):
            dest_meta = STATIONS.get(edge.dest)
            dest_label = dest_meta[1] if dest_meta else edge.dest
            dest_line = dest_meta[0] if dest_meta else "Socle"
            exit_row: dict[str, Any] = {
                "order": order,
                "edge_id": edge.edge_id,
                "dest": edge.dest,
                "dest_label": dest_label,
                "kind": edge.kind,
                "line_color": LINE_COLORS.get(dest_line, "#8D8D8D"),
            }
            if station_id == "RNG5":
                rng_extra = rng_exit_by_edge.get(edge.edge_id)
                if rng_extra:
                    for key in ("anomaly", "display_dest", "untraceable_ref"):
                        if key in rng_extra:
                            exit_row[key] = rng_extra[key]
                    if "display_dest" in rng_extra:
                        exit_row["dest_label"] = rng_extra["display_dest"]
            exits.append(exit_row)

        interiors[station_id] = {
            "mechanisms": mechanisms,
            "exits": exits,
            "has_interior": True,
        }
    return interiors


def visible_edge(edge_id: str) -> MetroEdge | None:
    edge = EDGE_BY_ID.get(edge_id)
    if edge is None or edge_id not in VISIBLE_EDGE_IDS:
        return None
    if edge.origin not in VISIBLE_STATION_IDS and edge.dest not in VISIBLE_STATION_IDS:
        return None
    return edge


def graph_payload() -> dict[str, Any]:
    station_interiors = build_station_interiors()
    stations = []
    for station_id in sorted(STATIONS, key=lambda s: (STATIONS[s][0], s)):
        line_name, label = STATIONS[station_id]
        pos = STATION_LAYOUT.get(station_id)
        if pos is None:
            continue
        label_layout = LAYOUT_LABELS.get(station_id, {})
        row: dict[str, Any] = {
            "id": station_id,
            "line": line_name,
            "line_number": line_number(line_name),
            "label": label,
            "color": LINE_COLORS.get(line_name, "#8D8D8D"),
            "x": pos[0],
            "y": pos[1],
            "label_dy": label_layout.get("label_dy", -18),
            "label_size": label_layout.get("label_size", 12),
            "label_anchor": label_layout.get("label_anchor", "middle"),
            "label_dx": label_layout.get("label_dx", 0),
            "instrumented": station_id in INSTRUMENTED_STATIONS,
            "unmeasurable_reason": UNMEASURABLE_STATIONS.get(station_id),
            "label_tick": bool(label_layout.get("label_tick", False)),
            "label_rotate": float(label_layout.get("label_rotate", 0) or 0),
        }
        if label_layout.get("label_absolute"):
            row["label_x"] = label_layout.get("label_x")
            row["label_y"] = label_layout.get("label_y")
        label_lines = label_layout.get("label_lines")
        if label_lines:
            row["label_lines"] = list(label_lines)
        stations.append(row)
    edges = []
    for edge in EDGES:
        edges.append(
            {
                "id": edge.edge_id,
                "origin": edge.origin,
                "dest": edge.dest,
                "kind": edge.kind,
                "untraceable": edge.edge_id in UNTRACEABLE_EDGES,
                "proof": EDGE_PROOFS.get(edge.edge_id),
            }
        )
    lines = [
        {
            "number": num,
            "name": name,
            "color": LINE_COLORS.get(name, "#8D8D8D"),
            "x": LEVEL1_POSITIONS[name][0],
            "y": LEVEL1_POSITIONS[name][1],
            "focus_station_id": LINE_FOCUS_STATION.get(name),
        }
        for num, name in LINE_ORDER
    ]
    return {
        "view_box": dict(VIEW_BOX),
        "station_count_total": len(STATIONS),
        "station_count_visible": len(STATIONS),
        "edge_count_visible": len(edges),
        "untraceable_count": len(UNTRACEABLE_EDGES),
        "lines": lines,
        "stations": stations,
        "edges": edges,
        "level1_edges": [],
        "diagnostics": [],
        "station_interiors": station_interiors,
        "level2_station_ids": sorted(VISIBLE_STATION_IDS, key=lambda s: (STATIONS[s][0], s)),
        "edge_station_alias": dict(EDGE_STATION_ALIAS),
        "line_backbones": build_line_backbones(),
        "peer_off_plan": {
            "x": VIEW_BOX["width"] - 72,
            "y": RUCHE_RING["cy"] + 140,
            "label": "Pair (hors plan)",
        },
        "ruche_ring": dict(RUCHE_RING),
        "retention_days": 7,
    }