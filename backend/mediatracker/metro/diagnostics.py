"""Constats carte Activité : données collectées (sans notices code statiques)."""

from __future__ import annotations

from typing import Any

from mediatracker.metro.graph import EDGES, STATIONS

LINE_FOCUS_STATION: dict[str, str] = {
    "Sources": "SRC1",
    "Suivi": "SUI3",
    "AllDebrid": "ADB1",
    "Telechargements": "DL1",
    "Rangement": "RNG5",
    "Bibliotheque": "BIB2",
    "Jellyfin": "JF2",
    "TMDB": "TMDB1",
    "Ruche": "RUC2",
    "Corbeille": "CRB2",
    "Notifications": "NOT1",
    "Socle": "SOC1",
}

JOURNAL_STATION_CHECKS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("hive.fingerprint.started", ("RUC1",), "empreinte Hive"),
    ("media.followed", ("SUI1",), "suivi"),
    ("download.started", ("DL1",), "démarrage de téléchargement"),
    ("download.queued", ("DL2",), "envoi aria2"),
    ("library.imported", ("RNG1", "RNG5"), "import disque"),
)


def _station_label(station_id: str) -> str:
    meta = STATIONS.get(station_id)
    return meta[1] if meta else station_id


def build_activity_diagnostics(
    *,
    active_blocks: list[dict[str, Any]],
    slow_stations: list[dict[str, Any]],
    station_stats: dict[str, dict[str, Any]],
    station_pass_counts: dict[str, int],
    event_counts: dict[str, int],
) -> list[dict[str, Any]]:
    dynamic: list[dict[str, Any]] = []
    seen_block: set[str] = set()
    for block in active_blocks:
        station_id = block.get("station_id") or ""
        key = f"{station_id}:{block.get('blocked_by')}"
        if key in seen_block:
            continue
        seen_block.add(key)
        label = _station_label(station_id)
        minutes = block.get("minutes")
        duration = f"depuis {minutes} min" if minutes is not None else "en cours"
        dynamic.append(
            {
                "id": f"block-{key}",
                "tag": "Blocage",
                "tag_class": "danger",
                "title": f"{label} — blocage {duration}",
                "detail": block.get("blocked_by") or "Passage bloqué",
                "code": block.get("edge_id") or "",
                "station_id": station_id,
                "edge_id": block.get("edge_id"),
            }
        )
    for slow in slow_stations:
        station_id = slow.get("station_id") or ""
        label = _station_label(station_id)
        median_ms = slow.get("median_ms")
        baseline_ms = slow.get("baseline_ms")
        detail_parts = []
        if median_ms is not None:
            detail_parts.append(f"médiane 24 h : {median_ms / 1000:.1f} s")
        if baseline_ms is not None:
            detail_parts.append(f"réf. 7 j : {baseline_ms / 1000:.1f} s")
        dynamic.append(
            {
                "id": f"slow-{station_id}",
                "tag": "Lenteur",
                "tag_class": "warn",
                "title": f"{label} — station lente",
                "detail": " · ".join(detail_parts) if detail_parts else "Dépasse le seuil configuré.",
                "code": "",
                "station_id": station_id,
            }
        )
    for station_id, stats in station_stats.items():
        if not stats.get("frozen"):
            continue
        label = _station_label(station_id)
        dynamic.append(
            {
                "id": f"frozen-{station_id}",
                "tag": "Figée",
                "tag_class": "warn",
                "title": f"{label} — station figée",
                "detail": "Aucun heartbeat récent sur un blocage ouvert.",
                "code": "",
                "station_id": station_id,
            }
        )

    for event_type, stations, topic in JOURNAL_STATION_CHECKS:
        journal_n = int(event_counts.get(event_type, 0))
        if journal_n <= 0:
            continue
        if any(station_pass_counts.get(station, 0) > 0 for station in stations):
            continue
        station_labels = ", ".join(_station_label(station) for station in stations)
        dynamic.append(
            {
                "id": f"journal-{event_type}",
                "tag": "Journal",
                "tag_class": "warn",
                "title": f"{topic.capitalize()} journalisé sans station",
                "detail": (
                    f"{journal_n} événement(s) « {event_type} » sur la période ; "
                    f"aucun passage sur {station_labels} ({', '.join(stations)})."
                ),
                "code": event_type,
                "station_id": stations[0],
            }
        )

    seen_upstream: set[tuple[str, str]] = set()
    for edge in EDGES:
        if edge.kind != "declenche":
            continue
        up = station_pass_counts.get(edge.origin, 0)
        down = station_pass_counts.get(edge.dest, 0)
        if up <= 0 or down > 0:
            continue
        key = (edge.origin, edge.dest)
        if key in seen_upstream:
            continue
        seen_upstream.add(key)
        origin_label = _station_label(edge.origin)
        dest_label = _station_label(edge.dest)
        dynamic.append(
            {
                "id": f"upstream-{edge.origin}-{edge.dest}",
                "tag": "Flux",
                "tag_class": "warn",
                "title": f"{origin_label} → {dest_label} : amont sans aval",
                "detail": (
                    f"{up} passage(s) sur {edge.origin}, 0 sur {edge.dest} sur 24 h ({edge.edge_id}). "
                    "À vérifier (l’aval peut être conditionnel)."
                ),
                "code": edge.edge_id,
                "station_id": edge.origin,
                "edge_id": edge.edge_id,
            }
        )

    return dynamic