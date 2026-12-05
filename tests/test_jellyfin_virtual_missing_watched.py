"""Watched state must survive Jellyfin placeholder episodes after file cleanup."""

from datetime import date, datetime, timezone

from sqlalchemy import select

from mediatracker.db.models import Event, Media, MediaItem
from mediatracker.integrations.jellyfin import JellyfinWatch, from_api_item
from mediatracker.integrations.jellyfin_sync import apply_watches

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
TMDB = 880101


def _watched_episodes(db):
    media = Media(type="series", title="Exemple fiction", year=2026, tmdb_id=TMDB, created_at=NOW)
    db.add(media)
    db.flush()
    items: list[MediaItem] = []
    for ep in (8, 9):
        item = MediaItem(
            media_id=media.id,
            season=1,
            episode=ep,
            air_date=date(2026, 8, ep),
            state="watched",
            watched=True,
            watch_source="auto",
            jellyfin_item_id=f"jf-s01e{ep:02d}",
            file_path=None,
            downloaded=False,
        )
        db.add(item)
        items.append(item)
    db.commit()
    return media, items


def test_virtual_missing_jellyfin_episode_does_not_clear_watched(client, app):
    del client
    db = app.state.session_factory()
    try:
        media, items = _watched_episodes(db)
        series_index = {"jf-series": {"ProviderIds": {"Tmdb": str(TMDB)}, "Name": "Exemple fiction"}}
        watches = []
        for ep in (8, 9):
            raw = {
                "Id": f"jf-s01e{ep:02d}",
                "Type": "Episode",
                "SeriesId": "jf-series",
                "ParentIndexNumber": 1,
                "IndexNumber": ep,
                "IsVirtualItem": True,
                "IsMissing": True,
                "LocationType": "Virtual",
                "UserData": {"Played": False, "PlayCount": 0},
                "ProviderIds": {"Tmdb": str(TMDB)},
            }
            watch = from_api_item(raw, series_index)
            assert watch is None, "placeholder episodes must be ignored at parse time"
        apply_watches(db, watches, None, NOW, user_filter="user-1")
        db.commit()
        for item in items:
            db.refresh(item)
            assert item.watched is True, f"S01E{item.episode:02d} must stay watched"
        kinds = list(db.scalars(select(Event.type).where(Event.media_id == media.id)))
        assert "item.unwatched" not in kinds
    finally:
        db.close()


def test_real_jellyfin_unwatched_writes_journal(client, app):
    del client
    db = app.state.session_factory()
    try:
        _media, items = _watched_episodes(db)
        item = items[0]
        watch = from_api_item(
            {
                "Id": item.jellyfin_item_id,
                "Type": "Episode",
                "SeriesId": "jf-series",
                "ParentIndexNumber": 1,
                "IndexNumber": 8,
                "Path": "/library/mediatracker.example.com/exemple-s01e08.mkv",
                "IsVirtualItem": False,
                "IsMissing": False,
                "LocationType": "FileSystem",
                "UserData": {"Played": False, "PlayCount": 0},
                "ProviderIds": {"Tmdb": str(TMDB)},
            },
            {"jf-series": {"ProviderIds": {"Tmdb": str(TMDB)}, "Name": "Exemple fiction"}},
        )
        assert watch is not None
        watch = JellyfinWatch(**{**watch.__dict__, "user_id": "user-1"})
        apply_watches(db, [watch], None, NOW, user_filter="user-1")
        db.commit()
        db.refresh(item)
        assert item.watched is False
        event = db.scalar(
            select(Event).where(Event.type == "item.unwatched", Event.item_id == item.id).order_by(Event.id.desc())
        )
        assert event is not None
        assert event.payload == {"source": "jellyfin"}
    finally:
        db.close()