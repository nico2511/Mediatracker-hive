"""Journal ↔ stations : collecte active et vidage tampon."""

from datetime import datetime, timezone

from sqlalchemy import select
from tests.conftest import login

from mediatracker.db.models import Media, TaskRun
from mediatracker.events import record_event
from mediatracker.metro.collection import set_collection_duration
from mediatracker.metro.record import (
    flush_pass_buffer,
    load_pass_collection_flag,
    reset_metro_instrumentation_state,
    set_pass_factory,
)


def test_media_followed_without_pass_bootstrap_writes_only_journal(client, app):
    """Sans drapeau collecte, l'événement journal ne crée pas de passage SUI1."""
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        set_collection_duration(db, "1h")
        media = Media(
            type="film",
            title="Exemple",
            followed=True,
            created_at=datetime.now(timezone.utc),
        )
        db.add(media)
        db.commit()
        db.refresh(media)
        mid = int(media.id)
    reset_metro_instrumentation_state()
    with factory() as db:
        record_event(
            db,
            "media.followed",
            media_id=mid,
            payload={"title": "Exemple"},
        )
        db.commit()
    with factory() as db:
        rows = db.scalars(select(TaskRun).where(TaskRun.station == "SUI1")).all()
        assert rows == []


def test_media_followed_with_bootstrap_writes_sui1(client, app):
    login(client)
    factory = app.state.session_factory
    with factory() as db:
        set_collection_duration(db, "1h")
        media = Media(
            type="film",
            title="Exemple",
            followed=True,
            created_at=datetime.now(timezone.utc),
        )
        db.add(media)
        db.commit()
        db.refresh(media)
        mid = int(media.id)
    reset_metro_instrumentation_state()
    load_pass_collection_flag(factory)
    set_pass_factory(factory)
    with factory() as db:
        record_event(
            db,
            "media.followed",
            media_id=mid,
            payload={"title": "Exemple"},
        )
        db.commit()
    flush_pass_buffer(factory)
    with factory() as db:
        rows = db.scalars(select(TaskRun).where(TaskRun.station == "SUI1")).all()
        assert len(rows) == 1
        assert rows[0].media_id == mid


def test_hive_fingerprint_started_journal_writes_ruc1(client, app, settings):
    login(client)
    from mediatracker.db.models import MediaItem
    from mediatracker.hive.fingerprint_journal import record_fingerprint_started

    factory = app.state.session_factory
    with factory() as db:
        set_collection_duration(db, "1h")
        media = Media(type="film", title="Exemple", created_at=datetime.now(timezone.utc))
        db.add(media)
        db.flush()
        item = MediaItem(media_id=media.id, season=None, episode=None)
        db.add(item)
        db.commit()
        db.refresh(item)
        item_id = int(item.id)
    reset_metro_instrumentation_state()
    load_pass_collection_flag(factory)
    set_pass_factory(factory)
    moment = datetime.now(timezone.utc)
    with factory() as db:
        item = db.get(MediaItem, item_id)
        record_fingerprint_started(db, item, size=1024, mtime_ns=1, when=moment)
        db.commit()
    flush_pass_buffer(factory)
    with factory() as db:
        rows = db.scalars(select(TaskRun).where(TaskRun.station == "RUC1")).all()
        assert len(rows) == 1


def test_api_follow_flushes_sui1_via_get_db(client, app):
    from tests.conftest import csrf

    login(client)
    factory = app.state.session_factory
    with factory() as db:
        set_collection_duration(db, "1h")
        media = Media(
            type="film",
            title="Exemple",
            followed=False,
            created_at=datetime.now(timezone.utc),
        )
        db.add(media)
        db.commit()
        db.refresh(media)
        media_id = int(media.id)
    reset_metro_instrumentation_state()
    resp = client.post(f"/api/v1/media/{media_id}/follow", json={}, headers=csrf(client))
    assert resp.status_code == 200, resp.text
    with factory() as db:
        rows = db.scalars(select(TaskRun).where(TaskRun.station == "SUI1")).all()
        assert len(rows) == 1
        assert rows[0].media_id == media_id