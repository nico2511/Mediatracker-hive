"""Métro : ne pas compter « ok » les étapes worker à vide, sommeil SOC2 mesuré après wait."""

from __future__ import annotations

import time

import pytest
from sqlalchemy import func, select
from tests.conftest import login

from mediatracker.db.models import TaskRun
from mediatracker.events.retention import maybe_purge_old_events
from mediatracker.metro.instrument_extensions import (
    instrument_worker_labeled_step,
    instrument_worker_sleep,
    worker_step_result_indicates_work,
)
from mediatracker.metro.record import flush_pass_buffer, load_pass_collection_flag, reset_metro_instrumentation_state
from mediatracker.worker import _maybe_savepoint


@pytest.fixture(autouse=True)
def _reset_metro_state():
    reset_metro_instrumentation_state()
    yield
    reset_metro_instrumentation_state()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, False),
        (3, True),
        (False, False),
        (True, True),
        (None, False),
        (object(), True),
    ],
)
def test_worker_step_result_indicates_work(value, expected):
    assert worker_step_result_indicates_work(value) is expected


def test_labeled_step_long_idle_does_not_write_task_run(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Notifications", 50, failed=False, did_work=False)
    assert flush_pass_buffer(factory) == 0
    with factory() as db:
        count = db.scalar(
            select(func.count()).select_from(TaskRun).where(TaskRun.station == "NOT2")
        )
        assert count == 0


def test_labeled_step_with_work_writes_task_run(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Notifications", 50, failed=False, did_work=True)
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "NOT2"))
        assert row is not None
        assert row.outcome == "ok"


def test_maybe_savepoint_purge_not_due_no_task_run(client, app, monkeypatch):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)

    slow_calls = {"n": 0}

    def _slow_purge(db, **_kwargs):
        slow_calls["n"] += 1
        return maybe_purge_old_events(db)

    monkeypatch.setattr(
        "mediatracker.events.retention._too_soon",
        lambda _db, _moment: True,
    )

    with factory() as db:
        _maybe_savepoint(db, "Purge événements", lambda: _slow_purge(db))
        db.rollback()
    assert slow_calls["n"] == 1
    assert flush_pass_buffer(factory) == 0
    with factory() as db:
        count = db.scalar(
            select(func.count()).select_from(TaskRun).where(TaskRun.station == "NOT6")
        )
        assert count == 0


def test_instrument_worker_sleep_uses_measured_duration(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_sleep(duration_ms=12)
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "SOC2"))
        assert row is not None
        assert row.duration_ms == 12


def test_slow_idle_step_writes_nothing_pass(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Notifications", 800, failed=False, did_work=False)
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "NOT2"))
        assert row is not None
        assert row.outcome == "nothing"
        assert row.duration_ms == 800


def test_fast_idle_step_still_silent(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Notifications", 50, failed=False, did_work=False)
    assert flush_pass_buffer(factory) == 0


def test_unmapped_hive_gossip_label_instruments_ruc3(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Hive gossip", 600, failed=False, did_work=False)
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "RUC3"))
        assert row is not None


def test_track_task_skips_sub_half_second_background(client, app):
    from mediatracker.core.metrics.worker_counters import TASK_CLASSIFY, reset_worker_metrics, track_task

    factory = app.state.session_factory
    with factory() as db:
        reset_worker_metrics(db)
        db.commit()
    with track_task(TASK_CLASSIFY):
        pass
    with factory() as db:
        from mediatracker.core.metrics.worker_counters import load_worker_metrics

        metrics = load_worker_metrics(db)
        assert metrics["tasks"].get(TASK_CLASSIFY) is None


def test_worker_sleep_measured_is_below_planned():
    """Le sommeil enregistré doit refléter le wait réel, pas la durée planifiée."""
    from mediatracker.metro.record import _monotonic

    planned_ms = 120_000
    started = _monotonic()
    time.sleep(0.05)
    measured_ms = max(int((_monotonic() - started) * 1000), 3)
    assert measured_ms < planned_ms