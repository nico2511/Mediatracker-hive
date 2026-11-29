"""Constats Activité : pas de scénario fictif dans l'API."""

from datetime import datetime, timezone

from tests.conftest import login

from mediatracker.db.models import Event
from mediatracker.metro.collection import set_collection_duration
from mediatracker.metro.diagnostics import build_activity_diagnostics
from mediatracker.metro.record import reset_metro_instrumentation_state


def test_build_diagnostics_block_from_collecte(client, app):
    login(client)
    rows = build_activity_diagnostics(
        active_blocks=[
            {
                "station_id": "DL1",
                "blocked_by": "ADB1:AUTH_BLOCKED",
                "edge_id": "C06",
                "minutes": 9,
            }
        ],
        slow_stations=[],
        station_stats={},
        station_pass_counts={},
        event_counts={},
    )
    assert rows[0]["tag"] == "Blocage"
    assert "9 min" in rows[0]["title"]
    assert "AllDebrid bloque la file depuis 42 min" not in str(rows)


def test_activity_diagnostics_absent_when_no_collecte(client, app):
    login(client)
    with app.state.session_factory() as db:
        set_collection_duration(db, "off")
        db.commit()
    reset_metro_instrumentation_state()
    resp = client.get("/api/v1/metro/activity?hours=24")
    body = resp.json()
    diagnostics = body["diagnostics"]
    titles = [row.get("title", "") for row in diagnostics]
    assert not any("depuis 42 min" in title for title in titles)
    assert not any(row.get("id") in {"R1", "G1", "G2", "A2"} for row in diagnostics)


def test_diagnostics_exclude_passes_without_duration_noise():
    rows = build_activity_diagnostics(
        active_blocks=[],
        slow_stations=[],
        station_stats={},
        station_pass_counts={"RNG1": 2},
        event_counts={},
    )
    assert not any(str(row.get("id", "")).startswith("duration-missing") for row in rows)
    assert not any(row.get("id") == "R1" for row in rows)


def test_activity_diagnostics_journal_without_station(client, app):
    login(client)
    with app.state.session_factory() as db:
        set_collection_duration(db, "1h")
        db.add(
            Event(
                type="media.followed",
                level="info",
                media_id=None,
                payload={},
                ts=datetime.now(timezone.utc),
            )
        )
        db.commit()
    reset_metro_instrumentation_state()
    resp = client.get("/api/v1/metro/activity?hours=24")
    body = resp.json()
    ids = [row["id"] for row in body["diagnostics"]]
    assert "journal-media.followed" in ids