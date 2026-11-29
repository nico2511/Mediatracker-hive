"""clear_stored_update remet à zéro l'état HA après changement d'image."""

from __future__ import annotations

from datetime import datetime, timezone

from mediatracker.core.updates import clear_stored_update, stored_update
from mediatracker.db.models import Setting
from mediatracker.db.session import session_scope


def _put(db, key: str, value: str) -> None:
    now = datetime.now(timezone.utc)
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value, is_secret=False, updated_at=now))
    else:
        row.value = value
        row.updated_at = now


def test_clear_stored_update_wipes_remote_and_checked_at(client, app):
    with session_scope(app.state.session_factory) as db:
        _put(db, "system.update_available", "true")
        _put(db, "system.update_remote", "deadbeef" * 8)
        _put(db, "system.update_detail", "ancien détail")
        _put(db, "system.update_checked_at", "2020-01-01T00:00:00+00:00")
        db.commit()
        clear_stored_update(db)
        db.commit()
        status = stored_update(db)
    assert status.available is False
    assert status.remote_sha in (None, "")
    assert status.detail == ""
    assert status.checked_at is None