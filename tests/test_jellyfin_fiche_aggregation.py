"""Jellyfin fiche: OR aggregation for duplicate items and link-state on the diagnostic API."""

from datetime import datetime, timezone

from sqlalchemy import select

from mediatracker.db.models import Media, MediaItem
from mediatracker.integrations.jellyfin import from_api_item
from mediatracker.integrations.jellyfin_sync import (
    apply_watches,
    diagnose_media,
    suggest_jellyfin_series_candidate,
)


def _episode(series_id: str, season: int, episode: int, item_id: str, *, played: bool) -> dict:
    return {
        "Type": "Episode",
        "Id": item_id,
        "SeriesId": series_id,
        "SeriesName": "Série Démo",
        "ParentIndexNumber": season,
        "IndexNumber": episode,
        "ProviderIds": {"Tmdb": "910001"},
        "UserData": {"Played": played},
    }


def _index() -> dict:
    return {
        "series-jf": {
            "Name": "Série Démo",
            "ProductionYear": 2024,
            "ProviderIds": {"Tmdb": "910000"},
        },
        "series-other": {
            "Name": "Série Démo",
            "ProductionYear": 2023,
            "ProviderIds": {},
        },
    }


def test_apply_watches_marks_episode_watched_if_any_duplicate_jellyfin_item_is_played(client, app):
    del client
    db = app.state.session_factory()
    try:
        media = Media(type="series", title="Série Démo", year=2024, tmdb_id=910000)
        db.add(media)
        db.flush()
        db.add(MediaItem(media_id=media.id, season=1, episode=1, state="missing"))
        db.commit()
        index = _index()
        played = from_api_item(_episode("series-jf", 1, 1, "jf-a", played=True), index)
        unplayed = from_api_item(_episode("series-jf", 1, 1, "jf-b", played=False), index)
        assert played is not None and unplayed is not None
        now = datetime(2026, 11, 1, tzinfo=timezone.utc)
        for order in ([unplayed, played], [played, unplayed]):
            item = db.scalars(select(MediaItem).where(MediaItem.media_id == media.id)).one()
            item.watched = False
            item.watched_at = None
            item.state = "missing"
            db.commit()
            apply_watches(db, order, None, now)
            db.commit()
            db.refresh(item)
            assert item.watched is True, "au moins un vu Jellyfin doit marquer l'épisode vu"
    finally:
        db.close()


def test_diagnose_media_marks_episode_played_when_any_jellyfin_duplicate_is_played(client, app):
    del client
    db = app.state.session_factory()
    try:
        media = Media(type="series", title="Série Démo", year=2024, tmdb_id=910000)
        db.add(media)
        db.flush()
        db.add(MediaItem(media_id=media.id, season=1, episode=1, state="missing"))
        db.commit()
        index = _index()
        played = from_api_item(_episode("series-jf", 1, 1, "jf-a", played=True), index)
        unplayed = from_api_item(_episode("series-jf", 1, 1, "jf-b", played=False), index)
        assert played is not None and unplayed is not None
        report = diagnose_media(db, media, [unplayed, played], "2026-11-01T00:00:00+00:00", index)
        row = report["episodes"][0]
        assert row["played"] is True
    finally:
        db.close()


def test_suggest_jellyfin_series_candidate_matches_title_and_year_window(app):
    del app
    media = Media(type="series", title="Série Démo", year=2024, tmdb_id=None)
    index = _index()
    watches = [
        from_api_item(_episode("series-other", 1, 1, "o1", played=False), index),
        from_api_item(_episode("series-other", 1, 2, "o2", played=False), index),
    ]
    watches = [row for row in watches if row is not None]
    candidate = suggest_jellyfin_series_candidate(media, watches, index)
    assert candidate is not None
    assert candidate["id"] == "series-other"
    assert candidate["episode_count"] == 2
    assert candidate["year_within_one"] is True


def test_unmatched_series_diag_is_not_marked_synchronised_even_if_poll_ran(client, app):
    del client
    db = app.state.session_factory()
    try:
        media = Media(type="series", title="Série Démo", year=2024, tmdb_id=1)
        db.add(media)
        db.flush()
        db.add(MediaItem(media_id=media.id, season=1, episode=1, state="missing"))
        db.commit()
        index = {
            "series-other": {
                "Name": "Série Démo",
                "ProductionYear": 2023,
                "ProviderIds": {},
            }
        }
        report = diagnose_media(db, media, [], "2026-11-01T12:00:00+00:00", index)
        assert report["link_state"] == "unmatched"
        assert report["sync_ok"] is False
        assert report["candidate"] is not None
        assert report["candidate"]["name"] == "Série Démo"
    finally:
        db.close()


def test_diag_out_maps_link_fields_for_the_fiche_api():
    from mediatracker.api.v1.media import _diag_out

    out = _diag_out(
        {
            "series_id": "series-jf",
            "series_ids": ["series-jf"],
            "series_name": "Série Démo",
            "synced_at": "2026-11-01T12:00:00+00:00",
            "summary": None,
            "episodes": [],
            "unmatched": [],
            "link_state": "matched",
            "sync_ok": True,
            "watched_count": 2,
            "present_count": 1,
            "unmatched_count": 0,
            "candidate": None,
        }
    )
    assert out.sync_ok is True
    assert out.link_state == "matched"
    assert out.watched_count == 2