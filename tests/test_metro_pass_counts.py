"""Comptage des passages carte Activité (durée optionnelle)."""

from tests.conftest import login

from mediatracker.metro.collection import set_collection_duration
from mediatracker.metro.record import (
    flush_pass_buffer,
    load_pass_collection_flag,
    record_task_run,
    reset_metro_instrumentation_state,
)


def test_passes_24h_counts_runs_without_duration(client, app):
    login(client)
    with app.state.session_factory() as db:
        set_collection_duration(db, "1h")
        db.commit()
    reset_metro_instrumentation_state()
    factory = app.state.session_factory
    load_pass_collection_flag(factory)
    record_task_run(station="RNG1", trigger="event", outcome="ok", duration_ms=None)
    record_task_run(station="DL1", trigger="event", outcome="ok", duration_ms=0)
    record_task_run(station="JF2", trigger="schedule", outcome="ok", duration_ms=120)
    flush_pass_buffer(factory)
    body = client.get("/api/v1/metro/activity?hours=24").json()
    assert body["station_stats"]["RNG1"]["passes_24h"] == 1
    assert body["station_stats"]["DL1"]["passes_24h"] == 1
    assert body["station_stats"]["JF2"]["passes_24h"] == 1
    assert body["station_stats"]["RNG1"]["median_ms"] is None
    assert body["station_stats"]["JF2"]["median_ms"] == 120