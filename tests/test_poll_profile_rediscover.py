"""Profil de sondage explicite vs repli moteur au REDISCOVER."""

from datetime import datetime, timezone

import pytest

from mediatracker.core.profile_attempt_orchestration import (
    reset_download_poll_to_anchor_after_repli,
)
from mediatracker.core.profile_fallback import encode_media_fallback_profile_ids
from mediatracker.db.models import Download, Event, Media, MediaItem, QualityProfile
from mediatracker.db.session import commit_retry

NOW = datetime(2026, 11, 29, 16, 0, tzinfo=timezone.utc)


@pytest.fixture
def db(client):
    session = client.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def _profiles(db):
    principal = QualityProfile(
        name="Profil A",
        languages=["VFF"],
        min_resolution=None,
        max_resolution="1080p",
        is_default=True,
    )
    repli = QualityProfile(
        name="Profil B",
        languages=["VOSTFR"],
        min_resolution=None,
        max_resolution="1080p",
        is_default=False,
    )
    db.add(principal)
    db.add(repli)
    db.flush()
    return principal, repli


def test_rediscover_keeps_explicit_poll_profile_without_engine_repli(client, app, db, settings):
    del client
    principal, repli = _profiles(db)
    media = Media(
        type="series",
        title="Ouvrage Démo",
        year=2024,
        followed=True,
        quality_profile_id=principal.id,
        fallback_profile_ids=encode_media_fallback_profile_ids([repli.id]),
    )
    db.add(media)
    db.flush()
    item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
    db.add(item)
    db.flush()
    dl = Download(media_item_id=item.id, state="pending", poll_quality_profile_id=repli.id, source_rounds=1)
    db.add(dl)
    commit_retry(db)

    reset_download_poll_to_anchor_after_repli(db, media, settings, dl)
    assert dl.poll_quality_profile_id == repli.id


def test_rediscover_resets_profile_after_engine_repli(client, app, db, settings):
    del client
    principal, repli = _profiles(db)
    media = Media(
        type="series",
        title="Série Démo",
        year=2024,
        followed=True,
        quality_profile_id=principal.id,
        fallback_profile_ids=encode_media_fallback_profile_ids([repli.id]),
    )
    db.add(media)
    db.flush()
    item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
    db.add(item)
    db.flush()
    dl = Download(media_item_id=item.id, state="pending", poll_quality_profile_id=repli.id, source_rounds=1)
    db.add(dl)
    db.flush()
    db.add(
        Event(
            type="download.profile_repli",
            media_id=media.id,
            item_id=item.id,
            payload={"download_id": dl.id, "profile_name": "Profil B", "rank": 2},
            ts=NOW,
        )
    )
    commit_retry(db)

    reset_download_poll_to_anchor_after_repli(db, media, settings, dl)
    assert dl.poll_quality_profile_id == principal.id