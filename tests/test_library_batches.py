"""Library batch journal and automations endpoints."""

from datetime import datetime, timezone

import pytest

from mediatracker.core.library_plan import LibraryPlanError, undo_rename
from mediatracker.db.models import LibraryRename
from mediatracker.library.batch_journal import BATCH_KEY, create_batch, list_batches, move_entries


@pytest.fixture
def db(client):
    session = client.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def test_list_batches_meta_and_undo_skip_marker(db):
    moment = datetime(2020, 6, 1, 8, 30, tzinfo=timezone.utc)
    row = create_batch(
        db,
        [{"src": "/a/old.mkv", "dest": "/a/new.mkv", "original_name": "old.mkv"}],
        kind="regroup",
        title="Entrée Série A (2001)",
        detail="1 fichier renommé",
        moment=moment,
    )
    db.commit()

    assert row.moves[0]["original_name"] == "old.mkv"
    items = list_batches(db, limit=10)
    assert items[0]["id"] == row.id
    assert items[0]["kind"] == "regroup"
    assert items[0]["can_undo"] is True
    assert items[0]["move_count"] == 1

    undone = undo_rename(db, row.id, now=moment)
    assert undone.undone_at is not None
    meta = next(item for item in undone.moves or [] if isinstance(item, dict) and BATCH_KEY in item)
    assert meta[BATCH_KEY]["kind"] == "regroup"


def test_trash_only_batch_lists_without_undo(db):
    moment = datetime(2020, 6, 1, 9, 0, tzinfo=timezone.utc)
    row = create_batch(
        db,
        [],
        kind="regroup",
        title="Lot corbeille",
        detail="1 à la corbeille (restaure dans Réglages › Corbeille)",
        trash_count=1,
        moment=moment,
    )
    db.commit()
    listed = list_batches(db)[0]
    assert listed["can_undo"] is False
    assert listed["move_count"] == 0
    assert move_entries(row.moves) == []
    with pytest.raises(LibraryPlanError):
        undo_rename(db, row.id, now=moment)


def test_legacy_row_without_batch_meta(db, client):
    from tests.conftest import login

    moment = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db.add(
        LibraryRename(
            created_at=moment,
            moves=[{"src": "/legacy/a.mkv", "dest": "/legacy/b.mkv", "original_name": "a.mkv"}],
        )
    )
    db.commit()
    login(client)
    response = client.get("/api/v1/library/batches")
    assert response.status_code == 200
    row = response.json()["items"][0]
    assert row["kind"] == "move"
    assert row["move_count"] == 1


def test_library_batches_requires_auth(client):
    assert client.get("/api/v1/library/batches").status_code == 401
    assert client.get("/api/v1/library/automations").status_code == 401


def test_library_batches_route(client, db):
    from tests.conftest import login

    login(client)
    create_batch(
        db,
        [{"src": "/b/a.mkv", "dest": "/b/b.mkv", "original_name": "a.mkv"}],
        kind="move",
        title="Entrée Film B (2010)",
        detail="1 fichier déplacé",
    )
    db.commit()
    response = client.get("/api/v1/library/batches")
    assert response.status_code == 200
    payload = response.json()
    assert payload["items"]
    assert payload["items"][0]["kind_label"] == "Déplacement"


def test_library_automations_route(client):
    from tests.conftest import login

    login(client)
    response = client.get("/api/v1/library/automations")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] >= 6
    assert any(row["id"] == "disk-scan" for row in payload["items"])
    disk = next(row for row in payload["items"] if row["id"] == "disk-scan")
    assert disk["settings_href"] == "/reglages/bibliotheque"
    assert disk["settings_label"] == "Réglages › Bibliothèque"