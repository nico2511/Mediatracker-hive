"""B5 — identification TMDB Jellyfin : classement ±1 an, pas d'association sans PATCH."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from tests.conftest import csrf, login

from mediatracker.core.seasons import maybe_retry_pending_identify
from mediatracker.core.tmdb.identify import classify_tmdb_identify, exact_hit
from mediatracker.db.models import Event, Media
from mediatracker.integrations.tmdb import TmdbHit, TmdbTitle
from mediatracker.library.parse import ParsedName

NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)


def _cand(tmdb_id: int, title: str, year: int | None) -> dict:
    return {
        "tmdb_id": tmdb_id,
        "title": title,
        "year": year,
        "media_type": "film",
        "poster_url": None,
        "overview": None,
    }


def test_b5_classify_year_delta_zero_one_two_and_unknown():
    title = "Exemple-alpha"
    brief0 = classify_tmdb_identify(
        status="pending",
        record_title=title,
        record_year=2024,
        candidates=[_cand(1, title, 2024)],
    )
    assert brief0 is not None
    assert brief0["motif"] == "year_plus_minus_one"
    assert len(brief0["proposed"]) == 1
    assert brief0["proposed"][0]["year_delta"] == 0

    brief1 = classify_tmdb_identify(
        status="pending",
        record_title=title,
        record_year=2024,
        candidates=[_cand(2, title, 2025)],
    )
    assert len(brief1["proposed"]) == 1
    assert brief1["proposed"][0]["year_delta"] == 1

    brief_neg = classify_tmdb_identify(
        status="pending",
        record_title=title,
        record_year=2024,
        candidates=[_cand(21, title, 2023)],
    )
    assert len(brief_neg["proposed"]) == 1
    assert brief_neg["proposed"][0]["year_delta"] == -1

    brief2 = classify_tmdb_identify(
        status="pending",
        record_title=title,
        record_year=2024,
        candidates=[_cand(3, title, 2026)],
    )
    assert brief2["motif"] == "year_different"
    assert brief2["proposed"] == []
    assert len(brief2["others"]) == 1
    assert abs(brief2["others"][0]["year_delta"]) == 2

    unknown = classify_tmdb_identify(
        status="pending",
        record_title=title,
        record_year=None,
        candidates=[_cand(4, title, 2021), _cand(5, title, 2016)],
    )
    assert unknown["motif"] == "multiple_years"
    assert unknown["proposed"] == []
    assert len(unknown["others"]) == 2
    assert unknown["others"][0]["year_label"] is None


def test_b5_classify_normalized_title_case_and_accents():
    record = "Été Café"
    candidates = [_cand(1, "ete cafe", 2024)]
    brief = classify_tmdb_identify(
        status="pending",
        record_title=record,
        record_year=2024,
        candidates=candidates,
    )
    assert brief is not None
    assert len(brief["proposed"]) == 1


def test_b5_ignored_still_lists_candidates():
    title = "Exemple-ignore-brief"
    candidates = [_cand(3, title, 2024)]
    brief = classify_tmdb_identify(
        status="ignored",
        record_title=title,
        record_year=2024,
        candidates=candidates,
    )
    assert brief is not None
    assert brief["motif"] == "ignored"
    assert len(brief["proposed"]) == 1


def test_b5_retry_skips_ignored_rows(client, app, monkeypatch):
    del client
    db = app.state.session_factory()
    settings = app.state.settings
    title = "Exemple-ignore-retry"
    ignored = Media(
        type="film",
        title=title,
        year=2020,
        followed=False,
        tmdb_identify_status="ignored",
    )
    db.add(ignored)
    db.commit()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "tok")

    class _Exact:
        def search(self, query, media_type):
            return [TmdbHit(5, "film", title, 2020, None, None)]

        def fetch(self, tmdb_id, media_type):
            return TmdbTitle(tmdb_id, media_type, title, 2020, None, None, None, None, None, ())

    monkeypatch.setattr("mediatracker.core.seasons._open", lambda db, s: _Exact())
    maybe_retry_pending_identify(db, settings, now=NOW)
    db.refresh(ignored)
    assert ignored.tmdb_id is None
    db.close()


def test_b5_no_auto_associate_without_explicit_patch(client, app, monkeypatch):
    """Rattrapage : ±1 an reste en attente ; seul exact_hit déclenche une application."""
    del client
    db = app.state.session_factory()
    settings = app.state.settings
    title = "Exemple-rattrapage"
    pending = Media(
        type="film",
        title=title,
        year=2024,
        followed=False,
        tmdb_identify_status="pending",
    )
    db.add(pending)
    db.commit()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "tok")

    class _OffByOne:
        def search(self, query, media_type):
            return [TmdbHit(77, "film", title, 2025, None, None)]

        def fetch(self, tmdb_id, media_type):
            return TmdbTitle(tmdb_id, media_type, title, 2025, None, None, None, None, None, ())

    monkeypatch.setattr("mediatracker.core.seasons._open", lambda db, s: _OffByOne())
    assert maybe_retry_pending_identify(db, settings, now=NOW) == 0
    db.refresh(pending)
    assert pending.tmdb_id is None

    parsed = ParsedName(title, 2024, None, None, None, None, None, "film")
    assert exact_hit([TmdbHit(77, "film", title, 2025, None, None)], parsed) is None
    db.close()


def test_b5_patch_validates_and_clears_identify(client, app, monkeypatch):
    login(client)
    db = app.state.session_factory()
    media = Media(
        type="film",
        title="Exemple-patch",
        year=2023,
        followed=False,
        tmdb_identify_status="pending",
        tmdb_identify_candidates=[_cand(12, "Exemple-patch", 2024)],
    )
    db.add(media)
    db.commit()
    mid = media.id
    db.close()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "")
    r = client.patch(f"/api/v1/media/{mid}", json={"tmdb_id": 12}, headers=csrf(client))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tmdb_id"] == 12
    assert body["tmdb_identify_status"] is None
    assert body["tmdb_identify_brief"] is None

    db = app.state.session_factory()
    events = list(
        db.scalars(
            select(Event).where(
                Event.type == "media.tmdb_identify_validated",
                Event.media_id == mid,
            )
        )
    )
    assert len(events) == 1
    assert events[0].payload.get("user_validated") is True
    assert events[0].payload.get("year_delta") == 1
    db.close()


def test_b5_patch_without_token_sets_year_delta_from_candidate(client, app, monkeypatch):
    login(client)
    db = app.state.session_factory()
    media = Media(
        type="film",
        title="Exemple-sans-jeton",
        year=2023,
        followed=False,
        tmdb_identify_status="pending",
        tmdb_identify_candidates=[_cand(33, "Exemple-sans-jeton", 2024)],
    )
    db.add(media)
    db.commit()
    mid = media.id
    db.close()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "")
    r = client.patch(f"/api/v1/media/{mid}", json={"tmdb_id": 33}, headers=csrf(client))
    assert r.status_code == 200, r.text
    db = app.state.session_factory()
    events = list(
        db.scalars(
            select(Event).where(
                Event.type == "media.tmdb_identify_validated",
                Event.media_id == mid,
            )
        )
    )
    assert events[0].payload.get("year_delta") == 1
    db.close()


def test_b5_patch_tmdb_conflict_returns_existing_label(client, app):
    login(client)
    db = app.state.session_factory()
    holder = Media(type="film", title="Exemple-detenteur", year=2020, followed=False, tmdb_id=55)
    pending = Media(
        type="film",
        title="Exemple-demandeur",
        year=2021,
        followed=False,
        tmdb_identify_status="pending",
    )
    db.add(holder)
    db.add(pending)
    db.commit()
    pid = pending.id
    db.close()
    r = client.patch(f"/api/v1/media/{pid}", json={"tmdb_id": 55}, headers=csrf(client))
    assert r.status_code == 409
    body = r.json()
    assert body.get("tmdb_id_conflict") is True
    assert "Exemple-detenteur" in body.get("existing_media_label", "")


def test_b5_ignore_and_revert(client, app):
    login(client)
    db = app.state.session_factory()
    media = Media(
        type="film",
        title="Exemple-ignore",
        year=2020,
        followed=False,
        tmdb_identify_status="pending",
        tmdb_identify_candidates=[_cand(9, "Exemple-ignore", 2020)],
    )
    db.add(media)
    db.commit()
    mid = media.id
    db.close()

    ignored = client.patch(
        f"/api/v1/media/{mid}",
        json={"tmdb_identify_status": "ignored"},
        headers=csrf(client),
    )
    assert ignored.status_code == 200
    assert ignored.json()["tmdb_identify_status"] == "ignored"

    revived = client.patch(
        f"/api/v1/media/{mid}",
        json={"tmdb_identify_status": "pending"},
        headers=csrf(client),
    )
    assert revived.status_code == 200
    body = revived.json()
    assert body["tmdb_identify_status"] == "pending"
    assert body["tmdb_identify_brief"] is not None
    assert len(body["tmdb_identify_brief"]["proposed"]) == 1