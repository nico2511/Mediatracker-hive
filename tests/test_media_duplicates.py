"""Signalement des fiches en double (détection, dry-run, corbeille, conserver les deux)."""

from __future__ import annotations

from sqlalchemy import func, select
from tests.conftest import csrf, login

from mediatracker.core.catalog import fold_title
from mediatracker.db.models import CatalogEntry, Media, MediaDuplicateDismissal, MediaDuplicateTrash, MediaItem
from mediatracker.integrations.jellyfin_history_import import HistoryLine, _lookup_media
from mediatracker.media.duplicates.detect import (
    REASON_PENDING_TMDB_TITLE,
    REASON_SAME_JELLYFIN,
    REASON_SAME_TITLE_YEAR,
    REASON_SAME_TMDB,
    scan_duplicate_groups,
)
from mediatracker.media.duplicates.fold import preview_trash_pair
from mediatracker.media.duplicates.service import dismiss_pair, restore_trashed_media, trash_loser

NOW_FIX = __import__("datetime").datetime(2026, 6, 1, 12, 0, tzinfo=__import__("datetime").timezone.utc)


def _media(db, **kwargs) -> Media:
    row = Media(
        type=kwargs.get("type", "film"),
        title=kwargs["title"],
        year=kwargs.get("year"),
        tmdb_id=kwargs.get("tmdb_id"),
        followed=kwargs.get("followed", True),
    )
    if "imdb_id" in kwargs:
        row.imdb_id = kwargs["imdb_id"]
    if "jellyfin_series_id" in kwargs:
        row.jellyfin_series_id = kwargs["jellyfin_series_id"]
    db.add(row)
    db.flush()
    return row


def test_detect_same_tmdb_and_title_year(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        a = _media(db, title="Fiche fictive A", year=2020, tmdb_id=990001, type="film")
        b = _media(db, title="Fiche fictive B", year=2020, tmdb_id=990001, type="film")
        c = _media(db, title="Autre libellé", year=2021, tmdb_id=990002, type="film")
        d = _media(db, title="Autre libellé", year=2021, tmdb_id=990003, type="film")
        db.commit()
        groups, counts, _ = scan_duplicate_groups(db)
        tmdb_group = next(g for g in groups if a.id in g.media_ids and b.id in g.media_ids)
        assert REASON_SAME_TMDB in tmdb_group.reasons
        title_group = next(g for g in groups if c.id in g.media_ids and d.id in g.media_ids)
        assert REASON_SAME_TITLE_YEAR in title_group.reasons
        assert counts[REASON_SAME_TMDB] >= 1
    finally:
        db.close()


def test_detect_pending_tmdb_and_jellyfin(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        pending = _media(db, title="Halcyon Quai", year=2019, tmdb_id=None, followed=False, type="series")
        _media(db, title="Halcyon Quai", year=2019, tmdb_id=880002, followed=True, type="series")
        jf_a = _media(db, title="Série JF A", year=2020, tmdb_id=880010, type="series", jellyfin_series_id="jf-demo-a")
        jf_b = _media(db, title="Série JF B", year=2020, tmdb_id=880011, type="series", jellyfin_series_id="jf-demo-a")
        db.commit()
        groups, counts, edges = scan_duplicate_groups(db)
        assert any(REASON_PENDING_TMDB_TITLE in g.reasons for g in groups if pending.id in g.media_ids)
        assert counts[REASON_SAME_JELLYFIN] >= 1
        assert edges.get((min(jf_a.id, jf_b.id), max(jf_a.id, jf_b.id)))
    finally:
        db.close()


def test_group_of_three_pairs(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        rows = [
            _media(db, title="Tri A", year=2018, tmdb_id=880100, type="film"),
            _media(db, title="Tri B", year=2018, tmdb_id=880100, type="film"),
            _media(db, title="Tri C", year=2018, tmdb_id=880100, type="film"),
        ]
        db.commit()
        groups, _, edges = scan_duplicate_groups(db)
        group = next(g for g in groups if len(g.media_ids) == 3)
        assert {r.id for r in rows} == set(group.media_ids)
        assert len(edges) >= 3
    finally:
        db.close()


def test_preview_trash_does_not_persist(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="Fiche gardée", year=2022, tmdb_id=990010, type="film")
        loser = _media(db, title="Fiche doublon", year=2022, tmdb_id=990010, type="film")
        item = MediaItem(
            media_id=loser.id,
            title="Fichier fictif",
            season=None,
            episode=None,
            file_path="/tmp/fictif.mkv",
        )
        db.add(item)
        db.flush()
        before_items = db.scalar(select(func.count()).select_from(MediaItem))
        preview_trash_pair(db, keeper_id=keeper.id, loser_id=loser.id)
        db.commit()
        after_items = db.scalar(select(func.count()).select_from(MediaItem))
        assert before_items == after_items
        assert loser.trashed_at is None
        assert preview_trash_pair(db, keeper_id=keeper.id, loser_id=loser.id)["dry_run"] is True
    finally:
        db.close()


def test_collision_keeps_loser_items(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="Gardée", year=2025, tmdb_id=990050, type="series")
        loser = _media(db, title="Perdante", year=2025, tmdb_id=990050, type="series")
        keeper_item = MediaItem(
            media_id=keeper.id, title="Créneau gardé", season=1, episode=1, file_path="/k/s01e01.mkv", watched=False
        )
        loser_item = MediaItem(
            media_id=loser.id,
            title="Créneau perdant",
            season=1,
            episode=1,
            file_path="/l/s01e01.mkv",
            watched=True,
            jellyfin_item_id="jf-ep-1",
        )
        db.add_all([keeper_item, loser_item])
        db.flush()
        trash_loser(db, app.state.settings, keeper_id=keeper.id, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        keeper_row = db.get(MediaItem, keeper_item.id)
        loser_row = db.get(MediaItem, loser_item.id)
        assert keeper_row is not None and loser_row is not None
        assert keeper_row.media_id == keeper.id
        assert loser_row.media_id == loser.id
        assert loser_row.file_path == "/l/s01e01.mkv"
        assert keeper_row.watched is True
        assert db.scalar(select(func.count()).select_from(MediaItem)) == 2
    finally:
        db.close()


def test_trash_restore_full_and_follow_state(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="Principale", year=2023, tmdb_id=990030, type="film")
        loser = _media(db, title="Écartée", year=2023, tmdb_id=990030, type="film", followed=False)
        loser.jellyfin_series_id = "jf-restore"
        ep = MediaItem(
            media_id=loser.id,
            title="Épisode fictif",
            season=None,
            episode=None,
            file_path="/data/fictif/film.mkv",
            watched=True,
        )
        db.add(ep)
        db.commit()
        trash_loser(db, app.state.settings, keeper_id=keeper.id, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        keeper_item = db.scalar(select(MediaItem).where(MediaItem.media_id == keeper.id))
        assert keeper_item is not None
        assert keeper_item.file_path == "/data/fictif/film.mkv"
        assert keeper.jellyfin_series_id == "jf-restore"
        assert loser.jellyfin_series_id is None
        assert loser.followed is False

        restore_trashed_media(db, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        assert loser.trashed_at is None
        assert loser.followed is False
        assert loser.jellyfin_series_id == "jf-restore"
        assert keeper.jellyfin_series_id is None
        back_on_loser = db.scalar(select(MediaItem).where(MediaItem.media_id == loser.id))
        assert back_on_loser is not None
        assert db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser.id)) is None
    finally:
        db.close()


def test_lookup_media_ignores_trashed(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        row = _media(db, title="Import cible", year=2022, tmdb_id=440001, type="film")
        row.trashed_at = NOW_FIX
        db.commit()
        line = HistoryLine(
            line_no=1,
            row_type="film",
            title="Import cible",
            year=2022,
            series_title=None,
            season=None,
            episode=None,
            tmdb_id=440001,
            imdb_id=None,
            tvdb_id=None,
            jellyfin_item_id=None,
            watched_at=None,
            play_count=0,
            source="test",
        )
        assert _lookup_media(db, line, "film") is None
    finally:
        db.close()


def test_no_redetect_after_jellyfin_transfer(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="Active", year=2024, tmdb_id=990060, type="series")
        loser = _media(db, title="Trash", year=2024, tmdb_id=990061, type="series", jellyfin_series_id="jf-no-redetect")
        db.commit()
        trash_loser(db, app.state.settings, keeper_id=keeper.id, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        groups, _, _ = scan_duplicate_groups(db)
        assert not any(loser.id in g.media_ids for g in groups)
    finally:
        db.close()


def test_dismiss_excludes_pair(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        a = _media(db, title="Paire A", year=2019, tmdb_id=990020, type="film")
        b = _media(db, title="Paire B", year=2019, tmdb_id=990020, type="film")
        db.commit()
        dismiss_pair(db, media_id_a=a.id, media_id_b=b.id, now=NOW_FIX)
        db.commit()
        groups, _, _ = scan_duplicate_groups(db)
        assert not any(a.id in g.media_ids and b.id in g.media_ids for g in groups)
        assert db.scalar(select(func.count()).select_from(MediaDuplicateDismissal)) == 1
    finally:
        db.close()


def test_api_duplicates_list_and_trash_routes(client, app):
    login(client)
    response = client.get("/api/v1/media/duplicates")
    assert response.status_code == 200, response.text
    trash_list = client.get("/api/v1/media/duplicates/trash")
    assert trash_list.status_code == 200
    body = trash_list.json()
    assert "items" in body
    assert "count" in body


def test_restore_preview_and_blocked_keeper(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="Gardée active", year=2024, tmdb_id=990070, type="film")
        loser = _media(db, title="En corbeille", year=2024, tmdb_id=990070, type="film", followed=False)
        db.commit()
        trash_loser(db, app.state.settings, keeper_id=keeper.id, loser_id=loser.id, now=NOW_FIX)
        db.commit()
        preview = client.get(f"/api/v1/media/duplicates/trash/{loser.id}/restore-preview")
        assert preview.status_code == 200
        assert preview.json()["dry_run"] is True
        assert preview.json()["sentences"]

        keeper.trashed_at = NOW_FIX
        db.commit()
        blocked = client.get(f"/api/v1/media/duplicates/trash/{loser.id}/restore-preview")
        assert blocked.status_code == 200
        assert blocked.json()["restore_blocked"] is True
        restore = client.post(f"/api/v1/media/duplicates/{loser.id}/restore", headers=csrf(client))
        assert restore.status_code == 409
    finally:
        db.close()


def test_fiche_index_and_post_media_skip_trashed_loser(client, app):
    login(client)
    tmdb_id = 990080
    db = app.state.session_factory()
    keeper_id = 0
    loser_id = 0
    entry_id = 0
    try:
        keeper = _media(db, title="Fiche gardée TMDB", year=2022, tmdb_id=tmdb_id, type="film", followed=False)
        loser = _media(db, title="Fiche corbeille TMDB", year=2022, tmdb_id=tmdb_id, type="film", followed=False)
        db.commit()
        keeper_id = keeper.id
        loser_id = loser.id
        trash_loser(db, app.state.settings, keeper_id=keeper_id, loser_id=loser_id, now=NOW_FIX)
        db.commit()
        entry = CatalogEntry(
            dedupe_key=f"film:{tmdb_id}:dup-demo",
            title="Entrée fictive catalogue",
            title_folded=fold_title("Entrée fictive catalogue"),
            year=2022,
            media_type="film",
            source="wawacity",
            source_url="https://mediatracker.example.com/catalogue/fictif",
            sources=[],
            tmdb_id=tmdb_id,
            first_seen_at=NOW_FIX,
            last_seen_at=NOW_FIX,
        )
        db.add(entry)
        db.commit()
        entry_id = entry.id
        from mediatracker.api.v1.catalog import _fiche_id, _fiche_index

        by_tmdb, by_title = _fiche_index(db)
        assert by_tmdb[("film", tmdb_id)] == keeper_id
        entry_row = db.get(CatalogEntry, entry_id)
        assert entry_row is not None
        assert _fiche_id(entry_row, by_tmdb, by_title) == keeper_id
    finally:
        db.close()

    res = client.post(
        "/api/v1/media",
        json={"type": "film", "tmdb_id": tmdb_id, "new_episode_policy": "propose"},
        headers=csrf(client),
    )
    assert res.status_code == 201, res.text
    assert res.json()["id"] == keeper_id
    db = app.state.session_factory()
    try:
        loser_row = db.get(Media, loser_id)
        assert loser_row is not None and loser_row.trashed_at is not None
        assert loser_row.followed is False
        keeper_row = db.get(Media, keeper_id)
        assert keeper_row is not None and keeper_row.followed is True
    finally:
        db.close()


def test_api_restore_body(client, app):
    login(client)
    db = app.state.session_factory()
    try:
        keeper = _media(db, title="API gardée", year=2024, tmdb_id=990040, type="film")
        loser = _media(db, title="API perdante", year=2024, tmdb_id=990040, type="film", followed=False)
        db.flush()
        moved = MediaItem(
            media_id=loser.id,
            title="Élément fictif",
            season=None,
            episode=None,
            file_path="/tmp/fictif-restore.mkv",
            state="downloaded",
        )
        db.add(moved)
        db.commit()
        preview = client.post(
            "/api/v1/media/duplicates/preview",
            json={"keeper_id": keeper.id, "loser_id": loser.id},
            headers=csrf(client),
        )
        assert preview.status_code == 200
        assert preview.json().get("sentences")
        trash = client.post(
            "/api/v1/media/duplicates/trash",
            json={"keeper_id": keeper.id, "loser_id": loser.id, "confirm": "TRASH"},
            headers=csrf(client),
        )
        assert trash.status_code == 200, trash.text
        trash_row = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser.id))
        snap_items = trash_row.restore_snapshot.get("items_moved", []) if trash_row else []
        restore = client.post(f"/api/v1/media/duplicates/{loser.id}/restore", headers=csrf(client))
        assert restore.status_code == 200, restore.text
        db.commit()
        loser_row = db.get(Media, loser.id)
        assert loser_row is not None and loser_row.trashed_at is None
        assert loser_row.followed is False
        if snap_items:
            item_row = db.get(MediaItem, snap_items[0]["id"])
            assert item_row is not None and item_row.media_id == loser.id
            assert item_row.state == "downloaded"
    finally:
        db.close()
