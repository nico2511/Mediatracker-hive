"""File d'attente Jellyfin : regroupement SQLite et équivalence séquentielle."""

from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest
from sqlalchemy import event
from tests.conftest import csrf, login
from tests.jellyfin_stub import StubJellyfinClient

from mediatracker.db.session import session_scope
from mediatracker.integrations.jellyfin import JellyfinError
from mediatracker.integrations.jellyfin_sync import (
    apply_webhook,
    apply_webhook_payloads,
    coalesce_webhook_payloads,
)


class _SqliteCommitCounter:
    def __init__(self, engine) -> None:
        self._engine = engine
        self.count = 0
        event.listen(engine, "commit", self._on_commit)

    def _on_commit(self, _conn) -> None:
        self.count += 1

    def reset(self) -> None:
        self.count = 0


def _watch_payload(*, item_id: str, played: bool, user_id: str = "user-1", tmdb_id: int = 900201) -> dict:
    return {
        "NotificationType": "UserDataSaved",
        "ItemType": "Episode",
        "ItemId": item_id,
        "Provider_tmdb": str(tmdb_id),
        "SeasonNumber": 1,
        "EpisodeNumber": 2,
        "Played": played,
        "UserId": user_id,
    }


def _playback_done(*, item_id: str, user_id: str = "user-1", tmdb_id: int = 900201) -> dict:
    return {
        "NotificationType": "PlaybackStop",
        "ItemType": "Episode",
        "ItemId": item_id,
        "Provider_tmdb": str(tmdb_id),
        "SeasonNumber": 1,
        "EpisodeNumber": 2,
        "PlayedToCompletion": True,
        "UserId": user_id,
    }


def _configure_jellyfin(client) -> None:
    login(client)
    saved = client.patch(
        "/api/v1/settings",
        json={
            "values": {
                "jellyfin_url": "http://jellyfin.local:8096",
                "jellyfin_api_key": "jellyfin-test-key",
                "jellyfin_user_id": "user-1",
                "jellyfin_webhook_secret": "webhook-secret-value",
            }
        },
        headers=csrf(client),
    )
    assert saved.status_code == 200, saved.text


def _series_episode(client, *, tmdb_id: int = 900201):
    created = client.post(
        "/api/v1/media",
        json={"type": "series", "title": "Série fictive batch", "year": 2024, "tmdb_id": tmdb_id},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media = created.json()
    item = client.post(
        f"/api/v1/media/{media['id']}/items",
        json={"season": 1, "episode": 2, "title": "Ép. 2"},
        headers=csrf(client),
    )
    assert item.status_code == 201, item.text
    return media


def _episode_watched(client, media_id: int) -> bool:
    body = client.get(f"/api/v1/media/{media_id}/items").json()
    return body["seasons"][0]["episodes"][0]["watched"]


def _reset_episode(factory, media_id: int) -> None:
    from sqlalchemy import select

    from mediatracker.db.models import MediaItem

    db = factory()
    try:
        item = db.scalars(select(MediaItem).where(MediaItem.media_id == media_id)).first()
        assert item is not None
        item.watched = False
        item.watched_at = None
        item.state = "missing"
        item.jellyfin_item_id = None
        db.commit()
    finally:
        db.close()


def _watched_for_media(factory, media_id: int) -> bool:
    from sqlalchemy import select

    from mediatracker.db.models import MediaItem

    db = factory()
    try:
        item = db.scalars(select(MediaItem).where(MediaItem.media_id == media_id)).first()
        return bool(item and item.watched)
    finally:
        db.close()


def _sequential_apply(factory, settings, media_id: int, payloads, now: datetime) -> bool:
    for payload in payloads:
        with session_scope(factory) as db:
            apply_webhook(db, settings, payload, now)
            db.commit()
    return _watched_for_media(factory, media_id)


def _batch_apply(factory, settings, media_id: int, payloads, now: datetime) -> bool:
    with session_scope(factory) as db:
        apply_webhook_payloads(db, settings, payloads, now)
        db.commit()
    return _watched_for_media(factory, media_id)


@pytest.fixture(autouse=True)
def jellyfin_webhook_immediate(app):
    app.state.settings = app.state.settings.model_copy(
        update={"jellyfin_webhook_batch_delay_seconds": 0.0},
    )
    from mediatracker.integrations.jellyfin_webhook_queue import bind_jellyfin_webhook_queue

    queue = bind_jellyfin_webhook_queue(app)
    queue.configure_delay(0.0)
    yield
    queue.cancel_timer()


def test_coalesce_last_event_watched_then_unwatched(client, app):
    _configure_jellyfin(client)
    media = _series_episode(client)
    settings = app.state.settings
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    item_id = "jf-seq-vu-off"
    payloads = [_playback_done(item_id=item_id), _watch_payload(item_id=item_id, played=False)]
    assert _sequential_apply(factory, settings, media["id"], payloads, now) is False
    _reset_episode(factory, media["id"])
    assert _batch_apply(factory, settings, media["id"], payloads, now) is False


def test_coalesce_last_event_unwatched_then_watched(client, app):
    _configure_jellyfin(client)
    media = _series_episode(client)
    settings = app.state.settings
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    item_id = "jf-seq-vu-on"
    payloads = [_watch_payload(item_id=item_id, played=False), _playback_done(item_id=item_id)]
    assert _sequential_apply(factory, settings, media["id"], payloads, now) is True
    _reset_episode(factory, media["id"])
    assert _batch_apply(factory, settings, media["id"], payloads, now) is True


def test_coalesce_multi_user_matches_sequential(client, app):
    _configure_jellyfin(client)
    media = _series_episode(client)
    settings = app.state.settings
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    item_id = "jf-seq-multi"
    payloads = [
        _watch_payload(item_id=item_id, played=False, user_id="user-1"),
        _playback_done(item_id=item_id, user_id="user-2"),
    ]
    assert _sequential_apply(factory, settings, media["id"], payloads, now) is False
    _reset_episode(factory, media["id"])
    assert _batch_apply(factory, settings, media["id"], payloads, now) is False


def test_measured_sqlite_commits_sequential_vs_batch(client, app):
    login(client)
    settings = app.state.settings
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    counter = _SqliteCommitCounter(app.state.engine)
    payloads = []
    items = [f"jf-item-{index}" for index in range(20)]
    for item_id in items:
        for idx in range(10):
            payloads.append(_watch_payload(item_id=item_id, played=idx % 2 == 0))

    counter.reset()
    for payload in payloads:
        with session_scope(factory) as db:
            apply_webhook(db, settings, payload, now)
            db.commit()
    legacy_commits = counter.count

    counter.reset()
    with session_scope(factory) as db:
        apply_webhook_payloads(db, settings, payloads, now)
        db.commit()
    batched_commits = counter.count

    assert legacy_commits == 200
    assert batched_commits == 1
    assert legacy_commits // batched_commits >= 100


def test_measured_http_commits_immediate_vs_deferred_flush(client, app):
    from mediatracker.integrations.jellyfin_webhook_queue import get_jellyfin_webhook_queue

    _configure_jellyfin(client)
    _series_episode(client)
    queue = get_jellyfin_webhook_queue(app)
    token = "webhook-secret-value"
    counter = _SqliteCommitCounter(app.state.engine)
    items = [f"jf-http-{index}" for index in range(20)]

    queue.configure_delay(0.0)
    counter.reset()
    for item_id in items:
        for idx in range(10):
            response = client.post(
                f"/api/v1/integrations/jellyfin/webhook?token={token}",
                json=_watch_payload(item_id=item_id, played=idx % 2 == 0),
            )
            assert response.status_code == 200, response.text
    per_request_commits = counter.count

    queue.configure_delay(60.0)
    queue.configure_limits(max_delay_seconds=60.0, max_payloads=10_000)
    counter.reset()
    for item_id in items:
        for idx in range(10):
            response = client.post(
                f"/api/v1/integrations/jellyfin/webhook?token={token}",
                json=_watch_payload(item_id=item_id, played=idx % 2 == 0),
            )
            assert response.status_code == 200, response.text
            assert response.json()["updated"] == 0
    assert counter.count == 0
    queue.flush(app)
    batched_http_commits = counter.count

    assert per_request_commits >= 200
    assert batched_http_commits <= 2
    assert per_request_commits // batched_http_commits >= 100


def test_burst_http_queue_preserves_final_watched_state(client, app):
    from mediatracker.integrations.jellyfin_webhook_queue import get_jellyfin_webhook_queue

    _configure_jellyfin(client)
    queue = get_jellyfin_webhook_queue(app)
    queue.configure_delay(3_600.0)
    queue.configure_manual_flush_only(True)
    queue.configure_limits(max_delay_seconds=3_600.0, max_payloads=10_000)
    media = _series_episode(client)
    items = [f"jf-burst-{index}" for index in range(20)]
    token = "webhook-secret-value"
    for item_id in items:
        for step in range(9):
            quick = client.post(
                f"/api/v1/integrations/jellyfin/webhook?token={token}",
                json=_watch_payload(item_id=item_id, played=step % 2 == 0),
            )
            assert quick.status_code == 200, quick.text
            assert quick.json()["updated"] == 0
        last = client.post(
            f"/api/v1/integrations/jellyfin/webhook?token={token}",
            json=_playback_done(item_id=item_id),
        )
        assert last.status_code == 200, last.text
        assert last.json()["updated"] == 0
    updated, _scheduled = queue.flush(app)
    queue.cancel_timer()
    assert updated >= 1
    assert _episode_watched(client, media["id"]) is True


def test_max_delay_triggers_flush_during_continuous_burst(client, app):
    from mediatracker.integrations.jellyfin_webhook_queue import bind_jellyfin_webhook_queue

    login(client)
    app.state.settings = app.state.settings.model_copy(
        update={
            "jellyfin_webhook_batch_delay_seconds": 30.0,
            "jellyfin_webhook_batch_max_delay_seconds": 0.12,
            "jellyfin_webhook_batch_max_payloads": 500,
        },
    )
    queue = bind_jellyfin_webhook_queue(app)
    moment = datetime.now(timezone.utc)
    start_flushes = queue.flush_count
    for index in range(40):
        queue.enqueue(app, _watch_payload(item_id=f"jf-cap-{index}", played=True), moment)
        time.sleep(0.01)
    assert queue.flush_count > start_flushes
    queue.cancel_timer()


def test_batch_flush_single_jellyfin_client_per_lot(client, app, jellyfin_stub_calls):
    from mediatracker.integrations.jellyfin_webhook_queue import get_jellyfin_webhook_queue

    _configure_jellyfin(client)
    _series_episode(client)
    queue = get_jellyfin_webhook_queue(app)
    queue.configure_delay(3_600.0)
    queue.configure_manual_flush_only(True)
    moment = datetime.now(timezone.utc)
    jellyfin_stub_calls["client"] = 0
    for index in range(5):
        queue.enqueue(app, _playback_done(item_id=f"jf-one-{index}"), moment)
    queue.flush(app)
    assert jellyfin_stub_calls["client"] == 1


def test_jellyfin_unreachable_requeues_entire_batch(client, app, monkeypatch):
    from mediatracker.integrations.jellyfin_webhook_queue import get_jellyfin_webhook_queue

    class _Down:
        def __init__(self, *_args, **_kwargs) -> None:
            pass

        def close(self) -> None:
            return None

        def users(self) -> list[dict]:
            raise JellyfinError("TIMEOUT", "Jellyfin injoignable.")

    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", _Down)
    _configure_jellyfin(client)
    media = _series_episode(client)
    queue = get_jellyfin_webhook_queue(app)
    queue.configure_delay(3_600.0)
    queue.configure_manual_flush_only(True)
    moment = datetime.now(timezone.utc)
    for index in range(3):
        queue.enqueue(app, _playback_done(item_id=f"jf-down-{index}"), moment)
    updated, _scheduled = queue.flush(app)
    assert updated == 0
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    updated_after_retry, _ = queue.flush(app)
    assert updated_after_retry >= 1
    assert _episode_watched(client, media["id"]) is True


def test_flush_isolates_errors_and_requeues(monkeypatch, client, app):
    from mediatracker.integrations import jellyfin_webhook_queue as queue_mod

    _configure_jellyfin(client)
    _series_episode(client)
    real = queue_mod.apply_webhook_payloads
    failures = {"jf-fail": 1}

    def flaky(db, settings, payloads, now, **kwargs):
        item_id = payloads[0].get("ItemId") if payloads else None
        if item_id in failures and failures[item_id] > 0:
            failures[item_id] -= 1
            raise RuntimeError("échec simulé")
        return real(db, settings, payloads, now, **kwargs)

    monkeypatch.setattr(queue_mod, "apply_webhook_payloads", flaky)
    queue = queue_mod.get_jellyfin_webhook_queue(app)
    queue.configure_delay(10.0)
    now = datetime.now(timezone.utc)
    queue.enqueue(app, _playback_done(item_id="jf-ok-1"), now)
    queue.enqueue(app, _playback_done(item_id="jf-fail"), now)
    queue.enqueue(app, _playback_done(item_id="jf-ok-2"), now)
    queue.flush(app)
    assert failures["jf-fail"] == 0
    queue.flush(app)


def test_coalesce_favorite_survives_playback_stop(client, app):
    _configure_jellyfin(client)
    media = _series_episode(client)
    settings = app.state.settings
    factory = app.state.session_factory
    now = datetime.now(timezone.utc)
    item_id = "jf-fav-then-play"
    payloads = [
        {
            "NotificationType": "UserDataSaved",
            "ItemType": "Episode",
            "ItemId": item_id,
            "Provider_tmdb": "900201",
            "SeasonNumber": 1,
            "EpisodeNumber": 2,
            "Favorite": True,
            "Played": False,
            "UserId": "user-1",
        },
        _playback_done(item_id=item_id),
    ]
    with session_scope(factory) as db:
        apply_webhook_payloads(db, settings, payloads, now)
        db.commit()
    from sqlalchemy import select

    from mediatracker.db.models import MediaItem

    db = factory()
    try:
        item = db.scalars(select(MediaItem).where(MediaItem.media_id == media["id"])).first()
        assert item is not None
        assert item.keep is True
        assert item.keep_source == "jellyfin"
    finally:
        db.close()


def test_events_without_item_id_are_not_merged():
    payloads = [
        {"NotificationType": "ItemAdded", "ItemType": "Movie", "Name": "A"},
        {"NotificationType": "ItemAdded", "ItemType": "Movie", "Name": "B"},
    ]
    coalesced = coalesce_webhook_payloads(payloads)
    assert len(coalesced) == 2


def test_follow_existing_rejects_trashed_fiche(client, app):
    from mediatracker.media.duplicates.service import trash_loser

    login(client)
    db = app.state.session_factory()
    try:
        from tests.test_media_duplicates import NOW_FIX, _media

        keeper = _media(db, title="Gardée follow", year=2024, tmdb_id=900301, type="film")
        loser = _media(db, title="Perdue follow", year=2024, tmdb_id=900301, type="film", followed=False)
        db.commit()
        trash_loser(db, app.state.settings, keeper_id=keeper.id, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        loser_id = loser.id
    finally:
        db.close()
    denied = client.post(
        f"/api/v1/media/{loser_id}/follow",
        json={"new_episode_policy": "propose"},
        headers=csrf(client),
    )
    assert denied.status_code == 409, denied.text
    assert "corbeille" in denied.text.casefold()
