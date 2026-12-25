"""Jellyfin IsFavorite → Garder (keep_source=jellyfin), sens unique."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from tests.conftest import csrf, login
from tests.jellyfin_stub import StubJellyfinClient

from mediatracker.core.keep import apply_jellyfin_is_favorite, note_manual_keep_change
from mediatracker.db.models import Media, MediaItem
from mediatracker.integrations.jellyfin import JellyfinWatch, favorite_from_webhook_payload
from mediatracker.integrations.jellyfin_sync import (
    _watches_from_poll,
    apply_watches,
    apply_webhook,
    coalesce_webhook_payloads,
    sync_watched_now,
)


def test_apply_jellyfin_is_favorite_respects_manual_and_hive():
    media = Media(type="film", title="Fiche fictive", keep=False, keep_source=None)
    assert apply_jellyfin_is_favorite(media, True) is True
    assert media.keep is True
    assert media.keep_source == "jellyfin"

    note_manual_keep_change(media, True)
    assert apply_jellyfin_is_favorite(media, False) is False
    assert media.keep is True

    media.keep = True
    media.keep_source = "hive"
    assert apply_jellyfin_is_favorite(media, False) is False

    media.keep_source = "jellyfin"
    assert apply_jellyfin_is_favorite(media, False) is True
    assert media.keep is False
    assert media.keep_source is None


def test_apply_jellyfin_unfavorite_ignores_keep_with_null_source():
    item = MediaItem(
        media_id=1,
        season=1,
        episode=1,
        title="Ép. fictif",
        keep=True,
        keep_source=None,
    )
    assert apply_jellyfin_is_favorite(item, False) is False
    assert item.keep is True
    assert item.keep_source is None

    item.keep_source = ""
    assert apply_jellyfin_is_favorite(item, False) is False


def test_coalesce_carries_favorite_through_playback_stop():
    userdata = {
        "NotificationType": "UserDataSaved",
        "ItemType": "Episode",
        "ItemId": "jf-fav-ep",
        "Favorite": True,
        "Played": False,
        "UserId": "user-1",
    }
    playback = {
        "NotificationType": "PlaybackStop",
        "ItemType": "Episode",
        "ItemId": "jf-fav-ep",
        "PlayedToCompletion": True,
        "UserId": "user-1",
    }
    merged = coalesce_webhook_payloads([userdata, playback])
    assert len(merged) == 1
    assert favorite_from_webhook_payload(merged[0]) is True


def test_webhook_queue_preserves_favorite_through_playback_stop(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    from mediatracker.integrations.jellyfin_webhook_queue import get_jellyfin_webhook_queue

    login(client)
    client.patch(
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
    created = client.post(
        "/api/v1/media",
        json={"type": "series", "title": "Série file fictive", "year": 2024, "tmdb_id": 880010},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    ep = client.post(
        f"/api/v1/media/{media_id}/items",
        json={"season": 1, "episode": 3, "title": "Ép. 3"},
        headers=csrf(client),
    )
    assert ep.status_code == 201, ep.text

    db = app.state.session_factory()
    try:
        item = db.scalars(select(MediaItem).where(MediaItem.media_id == media_id)).first()
        assert item is not None
        item.jellyfin_item_id = "jf-queue-fav"
        db.commit()
    finally:
        db.close()

    queue = get_jellyfin_webhook_queue(app)
    queue.configure_delay(3_600.0)
    queue.configure_manual_flush_only(True)
    moment = datetime.now(timezone.utc)
    item_id = "jf-queue-fav"
    queue.enqueue(
        app,
        {
            "NotificationType": "UserDataSaved",
            "ItemType": "Episode",
            "ItemId": item_id,
            "Provider_tmdb": "880010",
            "SeasonNumber": 1,
            "EpisodeNumber": 3,
            "Favorite": True,
            "Played": False,
            "UserId": "user-1",
        },
        moment,
    )
    queue.enqueue(
        app,
        {
            "NotificationType": "PlaybackStop",
            "ItemType": "Episode",
            "ItemId": item_id,
            "Provider_tmdb": "880010",
            "SeasonNumber": 1,
            "EpisodeNumber": 3,
            "PlayedToCompletion": True,
            "UserId": "user-1",
        },
        moment,
    )
    updated, _ = queue.flush(app)
    assert updated >= 1

    db = app.state.session_factory()
    try:
        item = db.scalars(select(MediaItem).where(MediaItem.media_id == media_id)).first()
        assert item is not None
        assert item.keep is True
        assert item.keep_source == "jellyfin"
    finally:
        db.close()


def test_webhook_series_user_data_saved_sets_media_keep(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    login(client)
    created = client.post(
        "/api/v1/media",
        json={"type": "series", "title": "Série webhook fictive", "year": 2022, "tmdb_id": 880020},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        assert media is not None
        media.jellyfin_series_id = "jf-series-wh"
        db.commit()
        apply_webhook(
            db,
            app.state.settings,
            {
                "NotificationType": "UserDataSaved",
                "ItemType": "Series",
                "ItemId": "jf-series-wh",
                "Provider_tmdb": "880020",
                "Favorite": True,
                "UserId": "user-1",
            },
            datetime.now(timezone.utc),
        )
        db.commit()
        db.refresh(media)
        assert media.keep is True
        assert media.keep_source == "jellyfin"
    finally:
        db.close()


def test_poll_series_favorite_from_index(client, app, monkeypatch):
    class _SeriesFavStub(StubJellyfinClient):
        def series_index(self, user_id: str) -> dict[str, dict]:
            del user_id
            return {
                "jf-poll-series": {
                    "Type": "Series",
                    "Id": "jf-poll-series",
                    "Name": "Série poll fictive",
                    "ProductionYear": 2023,
                    "ProviderIds": {"Tmdb": "880030"},
                    "UserData": {"IsFavorite": True},
                }
            }

    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", _SeriesFavStub)
    login(client)
    client.patch(
        "/api/v1/settings",
        json={
            "values": {
                "jellyfin_url": "http://jellyfin.local:8096",
                "jellyfin_api_key": "jellyfin-test-key",
                "jellyfin_user_id": "user-1",
            }
        },
        headers=csrf(client),
    )
    created = client.post(
        "/api/v1/media",
        json={"type": "series", "title": "Série poll fictive", "year": 2023, "tmdb_id": 880030},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        assert media is not None
        media.jellyfin_series_id = "jf-poll-series"
        db.commit()
        sync_watched_now(db, app.state.settings)
        db.refresh(media)
        assert media.keep is True
        assert media.keep_source == "jellyfin"
    finally:
        db.close()


def test_watches_from_poll_builds_series_favorites():
    index = {
        "jf-x": {
            "Type": "Series",
            "Id": "jf-x",
            "ProviderIds": {"Tmdb": "1"},
            "UserData": {"IsFavorite": True},
        }
    }
    watches = _watches_from_poll([], index)
    assert len(watches) == 1
    assert watches[0].item_type == "Series"
    assert watches[0].is_favorite is True


def test_other_jellyfin_user_favorite_ignored(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    login(client)
    created = client.post(
        "/api/v1/media",
        json={"type": "film", "title": "Film autre user", "year": 2020, "tmdb_id": 880040},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        assert media is not None
        watch = JellyfinWatch(
            item_id="jf-other-user",
            item_type="Movie",
            tmdb_id=880040,
            season=None,
            episode=None,
            path=None,
            played=None,
            is_favorite=True,
            user_id="user-autre",
            series_tmdb_id=880040,
        )
        apply_watches(db, [watch], None, datetime.now(timezone.utc), user_filter="user-1")
        db.commit()
        db.refresh(media)
        assert media.keep is False
        assert media.keep_source is None
    finally:
        db.close()


def test_patch_auto_delete_days_preserves_jellyfin_keep_source(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    login(client)
    created = client.post(
        "/api/v1/media",
        json={"type": "film", "title": "Film patch fictif", "year": 2019, "tmdb_id": 880050},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        assert media is not None
        media.keep = True
        media.keep_source = "jellyfin"
        db.commit()
    finally:
        db.close()

    patched = client.patch(
        f"/api/v1/media/{media_id}",
        json={"auto_delete_days": 21},
        headers=csrf(client),
    )
    assert patched.status_code == 200, patched.text
    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        assert media is not None
        assert media.keep_source == "jellyfin"
        assert media.auto_delete_days == 21
    finally:
        db.close()


def test_apply_watches_film_favorite_on_media(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    login(client)
    created = client.post(
        "/api/v1/media",
        json={"type": "film", "title": "Film fictif garder", "year": 2020, "tmdb_id": 880001},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    item = client.post(
        f"/api/v1/media/{media_id}/items",
        json={"title": "Fichier fictif"},
        headers=csrf(client),
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["id"]

    db = app.state.session_factory()
    try:
        media = db.get(Media, media_id)
        row = db.get(MediaItem, item_id)
        assert media is not None and row is not None
        row.jellyfin_item_id = "jf-movie-1"
        db.commit()
        now = datetime.now(timezone.utc)
        watch = JellyfinWatch(
            item_id="jf-movie-1",
            item_type="Movie",
            tmdb_id=880001,
            season=None,
            episode=None,
            path=None,
            played=None,
            is_favorite=True,
            series_tmdb_id=880001,
        )
        changed = apply_watches(db, [watch], None, now)
        db.commit()
        assert changed >= 1
        db.refresh(media)
        assert media.keep is True
        assert media.keep_source == "jellyfin"
    finally:
        db.close()


def test_manual_keep_not_cleared_by_jellyfin_unfavorite(client, app, monkeypatch):
    monkeypatch.setattr("mediatracker.integrations.jellyfin_sync.JellyfinClient", StubJellyfinClient)
    login(client)
    created = client.post(
        "/api/v1/media",
        json={"type": "series", "title": "Série fictive garder", "year": 2021, "tmdb_id": 880002},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    media_id = created.json()["id"]
    ep = client.post(
        f"/api/v1/media/{media_id}/items",
        json={"season": 1, "episode": 1, "title": "Ép. 1"},
        headers=csrf(client),
    )
    assert ep.status_code == 201, ep.text
    item_id = ep.json()["id"]

    patched = client.patch(
        f"/api/v1/items/{item_id}",
        json={"keep": True},
        headers=csrf(client),
    )
    assert patched.status_code == 200, patched.text

    db = app.state.session_factory()
    try:
        row = db.get(MediaItem, item_id)
        assert row is not None
        assert row.keep_source == "manual"
        row.jellyfin_item_id = "jf-ep-1"
        db.commit()
        watch = JellyfinWatch(
            item_id="jf-ep-1",
            item_type="Episode",
            tmdb_id=None,
            season=1,
            episode=1,
            path=None,
            played=None,
            is_favorite=False,
            series_tmdb_id=880002,
            series_id="jf-series-1",
        )
        apply_watches(db, [watch], None, datetime.now(timezone.utc))
        db.commit()
        db.refresh(row)
        assert row.keep is True
        assert row.keep_source == "manual"
    finally:
        db.close()