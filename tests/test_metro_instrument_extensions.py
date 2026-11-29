"""Instrumentation worker / extensions (task_run)."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from tests.conftest import login

from mediatracker.db.models import TaskRun
from mediatracker.metro.instrument_extensions import instrument_worker_labeled_step
from mediatracker.metro.record import flush_pass_buffer, load_pass_collection_flag, reset_metro_instrumentation_state


@pytest.fixture(autouse=True)
def _reset_metro_state():
    reset_metro_instrumentation_state()
    yield
    reset_metro_instrumentation_state()


def test_worker_labeled_step_writes_bib2(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    load_pass_collection_flag(factory)
    instrument_worker_labeled_step("Scan bibliothèque", 120, failed=False, did_work=True)
    assert flush_pass_buffer(factory) == 1
    with factory() as db:
        row = db.scalar(select(TaskRun).where(TaskRun.station == "BIB2"))
        assert row is not None
        assert row.outcome == "ok"