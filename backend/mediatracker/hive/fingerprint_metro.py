"""Collecte task_run pour le processus empreintes (hors worker HTTP)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from mediatracker.config import Settings
from mediatracker.db.session import commit_retry
from mediatracker.hive.fingerprint_daemon import fingerprint_daemon_tick
from mediatracker.metro.record import flush_pass_buffer, load_pass_collection_flag, set_pass_factory


def run_fingerprint_daemon_tick_persisted(
    factory: sessionmaker[Session],
    settings: Settings,
    *,
    now: datetime | None = None,
) -> None:
    load_pass_collection_flag(factory)
    set_pass_factory(factory)
    db = factory()
    try:
        fingerprint_daemon_tick(db, settings, now=now)
        commit_retry(db)
    finally:
        db.close()
    flush_pass_buffer(factory)