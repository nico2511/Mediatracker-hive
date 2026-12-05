"""Fiches import Jellyfin sans statut TMDB : filtre, rattrapage, recherche à la demande."""

from __future__ import annotations

from datetime import datetime, timezone

from tests.conftest import csrf, login

from mediatracker.core.seasons import maybe_retry_pending_identify, refresh_media_tmdb_identify
from mediatracker.db.models import Media
from mediatracker.integrations.tmdb import TmdbHit, TmdbTitle

NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)


def test_null_status_media_list_includes_brief(client, app):
    login(client)
    db = app.state.session_factory()
    media = Media(
        type="film",
        title="Exemple-sans-statut",
        year=2022,
        followed=False,
        follow_origin="jellyfin_import",
        tmdb_identify_status=None,
        tmdb_identify_candidates=None,
    )
    db.add(media)
    db.commit()
    mid = media.id
    db.close()
    r = client.get("/api/v1/media")
    assert r.status_code == 200
    row = next(item for item in r.json()["items"] if item["id"] == mid)
    assert row["tmdb_identify_brief"] is not None
    assert row["tmdb_identify_brief"]["motif"] == "pending"


def test_retry_persists_candidates_without_auto_tmdb(client, app, monkeypatch):
    del client
    db = app.state.session_factory()
    settings = app.state.settings
    title = "Exemple-rattrapage-null"
    pending = Media(
        type="film",
        title=title,
        year=2024,
        followed=False,
        tmdb_identify_status=None,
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
    assert pending.tmdb_identify_status == "pending"
    assert pending.tmdb_identify_candidates
    assert pending.tmdb_identify_candidates[0]["tmdb_id"] == 77
    db.close()


def test_post_identify_search_endpoint(client, app, monkeypatch):
    login(client)
    db = app.state.session_factory()
    media = Media(
        type="film",
        title="Exemple-bouton",
        year=2021,
        followed=False,
        tmdb_identify_status=None,
    )
    db.add(media)
    db.commit()
    mid = media.id
    db.close()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "tok")

    class _Search:
        def search(self, query, media_type):
            return [TmdbHit(9, "film", "Exemple-bouton", 2022, None, None)]

        def fetch(self, tmdb_id, media_type):
            raise AssertionError("no exact apply expected")

    monkeypatch.setattr("mediatracker.core.seasons._open", lambda db, s: _Search())
    r = client.post(f"/api/v1/media/{mid}/tmdb-identify-search", headers=csrf(client))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["tmdb_identify_status"] == "pending"
    assert body["tmdb_identify_brief"] is not None
    assert body["tmdb_identify_brief"]["proposed"]


def test_refresh_exact_hit_still_auto_applies(client, app, monkeypatch):
    del client
    db = app.state.session_factory()
    settings = app.state.settings
    title = "Exemple-exact-null"
    row = Media(type="film", title=title, year=2020, followed=False, tmdb_identify_status=None)
    db.add(row)
    db.commit()
    monkeypatch.setattr("mediatracker.core.tmdb.token.read_tmdb_token", lambda db, key: "tok")

    class _Exact:
        def search(self, query, media_type):
            return [TmdbHit(5, "film", title, 2020, None, None)]

        def fetch(self, tmdb_id, media_type):
            return TmdbTitle(
                tmdb_id=tmdb_id,
                media_type=media_type,
                title=title,
                year=2020,
                overview=None,
                poster_url=None,
                series_status=None,
                release_date=None,
                seasons=(),
            )

    monkeypatch.setattr("mediatracker.core.seasons._open", lambda db, s: _Exact())
    label = refresh_media_tmdb_identify(db, settings, row, now=NOW)
    db.refresh(row)
    assert label == "exact_applied"
    assert row.tmdb_id == 5
    db.close()