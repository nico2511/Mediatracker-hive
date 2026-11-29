"""Régressions frozen / blocked_open : run clos vs ouvert (SOC7)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from tests.conftest import login

from mediatracker.db.models import TaskRun
from mediatracker.metro.collection import set_collection_duration
from mediatracker.metro.record import (
    clear_blocked,
    flush_pass_buffer,
    load_pass_collection_flag,
    record_blocked_continuous,
    reset_metro_instrumentation_state,
)
from mediatracker.metro.summary import FROZEN_SECONDS, activity_summary


@pytest.fixture(autouse=True)
def _reset_metro_state():
    reset_metro_instrumentation_state()
    yield
    reset_metro_instrumentation_state()


def _enable_collection(factory):
    with factory() as db:
        set_collection_duration(db, "24h")
        db.commit()
    load_pass_collection_flag(factory)


def test_blocked_run_open_keeps_finished_at_null(client, app):
    login(client)
    factory = app.state.session_factory
    _enable_collection(factory)
    record_blocked_continuous(station="SOC7", blocked_by="SOC7:locked", cause="base occupée")
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "SOC7"))
        assert row is not None
        assert row.outcome == "blocked"
        assert row.finished_at is None


def test_closed_blocked_not_frozen_nor_active_block(client, app):
    login(client)
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    started = now - timedelta(seconds=FROZEN_SECONDS + 30)
    finished = started + timedelta(milliseconds=4)
    with factory() as db:
        db.add(
            TaskRun(
                line="Socle",
                station="SOC7",
                trigger="schedule",
                outcome="blocked",
                blocked_by="SOC7:locked",
                started_at=started,
                finished_at=finished,
                heartbeat_at=finished,
                duration_ms=4,
            )
        )
        db.commit()
    with factory() as db:
        summary = activity_summary(db)
    assert summary["station_stats"]["SOC7"]["frozen"] is False
    assert summary["kpis"]["active_blocks"] == 0


def test_open_blocked_frozen_after_threshold(client, app):
    login(client)
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    started = now - timedelta(seconds=FROZEN_SECONDS + 5)
    with factory() as db:
        db.add(
            TaskRun(
                line="Socle",
                station="SOC7",
                trigger="schedule",
                outcome="blocked",
                blocked_by="SOC7:locked",
                started_at=started,
                finished_at=None,
                heartbeat_at=started,
            )
        )
        db.commit()
    with factory() as db:
        summary = activity_summary(db)
    assert summary["station_stats"]["SOC7"]["frozen"] is True
    assert summary["kpis"]["active_blocks"] == 1


def test_clear_blocked_sets_finished_at(client, app, monkeypatch):
    login(client)
    factory = app.state.session_factory
    _enable_collection(factory)
    end = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("mediatracker.metro.record._utcnow", lambda: end)
    record_blocked_continuous(station="SOC7", blocked_by="SOC7:locked")
    flush_pass_buffer(factory)
    clear_blocked("SOC7", "SOC7:locked")
    flush_pass_buffer(factory)
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "SOC7"))
        assert row is not None
        assert row.finished_at is not None
        db_finished = row.finished_at
        if db_finished.tzinfo is None:
            db_finished = db_finished.replace(tzinfo=timezone.utc)
        assert db_finished == end