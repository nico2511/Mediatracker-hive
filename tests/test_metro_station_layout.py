"""Disposition niveau 2 : espacement minimal et libellés sans chevauchement."""

from mediatracker.metro.graph import STATIONS
from mediatracker.metro.station_layout import (
    MIN_STATION_GAP,
    STATION_LAYOUT,
    VIEW_BOX,
    find_label_overlaps,
    find_labels_closer_to_foreign_line,
)


def test_station_layout_has_all_stations():
    assert len(STATION_LAYOUT) == len(STATIONS)


def test_view_box_wide_enough_for_spacing():
    by_line: dict[str, list[str]] = {}
    for station_id, (line_name, _) in STATIONS.items():
        by_line.setdefault(line_name, []).append(station_id)
    max_on_line = max(len(ids) for ids in by_line.values() if len(ids) > 0)
    assert VIEW_BOX["width"] >= MIN_STATION_GAP * max_on_line


def test_label_boxes_do_not_overlap():
    overlaps = find_label_overlaps()
    assert overlaps == [], f"Libellés qui se chevauchent : {overlaps[:5]}"


def test_label_boxes_closer_to_own_line():
    faults = find_labels_closer_to_foreign_line()
    assert faults == [], f"Libellés plus proches d'une autre ligne : {faults[:5]}"