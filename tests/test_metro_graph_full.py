"""Graphe métro complet : cardinalité stations / arêtes."""

from mediatracker.metro.graph import STATIONS
from mediatracker.metro.station_layout import STATION_LAYOUT
from mediatracker.metro.ui_graph import build_station_interiors, graph_payload


def test_full_graph_counts():
    payload = graph_payload()
    assert payload["station_count_total"] == 85
    assert payload["station_count_visible"] == 85
    assert len(payload["stations"]) == 85
    assert len(payload["edges"]) == 72
    assert payload["edge_count_visible"] == 72


def test_station_layout_covers_all_stations():
    assert len(STATION_LAYOUT) == len(STATIONS)
    assert STATION_LAYOUT["ADB2"] != STATION_LAYOUT["ADB3"]


def test_station_interiors_cover_all_stations():
    interiors = build_station_interiors()
    assert len(interiors) == len(STATIONS)
    assert interiors["RNG5"]["mechanisms"]
    rng5_poles = [m for m in interiors["RNG5"]["mechanisms"] if m.get("pole")]
    assert len(rng5_poles) == 1
    assert rng5_poles[0]["id"] == "RNG5"
    assert any(m.get("code") for m in interiors["RNG5"]["mechanisms"])
    assert len(interiors["RNG5"]["exits"]) == 7
    assert any(e["edge_id"] == "C16" for e in interiors["RNG5"]["exits"])