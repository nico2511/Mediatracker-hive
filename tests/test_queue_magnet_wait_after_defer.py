"""queue._begin : aimant laissé en attente par une source defer_final puis bascule."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from tests.conftest import connect_alldebrid_for_tests
from tests.test_pipeline import FakeDebrid, FakeDownloader

from mediatracker.core.magnet_wait import ALLDEBRID_WAIT_CODE, mark_magnet_waiting
from mediatracker.core.pipeline import queue as download_queue
from mediatracker.db.models import Download, Media, MediaItem

NOW = datetime(2026, 11, 29, 14, 0, tzinfo=timezone.utc)


@pytest.fixture
def db_session(app):
    db = app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def _stub_begin_shell(monkeypatch, *, order: tuple[str, ...]) -> None:
    monkeypatch.setattr(download_queue, "magnet_cache_first", lambda *_a, **_k: None)
    monkeypatch.setattr(download_queue, "load_known_files", lambda *_a, **_k: ([], False))
    monkeypatch.setattr(download_queue, "_claim_library_video", lambda *_a, **_k: None)
    monkeypatch.setattr(download_queue, "_already_local", lambda *_a, **_k: False)
    monkeypatch.setattr(download_queue, "peek_next_download_profile_repli", lambda *_a, **_k: None)
    monkeypatch.setattr(download_queue, "_usable_download_sources", lambda *_a, **_k: list(order))
    monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_manual_links", lambda *_a, **_k: None)
    monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_manual_source_page", lambda *_a, **_k: None)


def _pending_row(db) -> tuple[Media, MediaItem, Download]:
    media = Media(type="series", title="Ouvrage Démo", year=2024, followed=True)
    db.add(media)
    db.flush()
    item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
    db.add(item)
    db.flush()
    row = Download(media_item_id=item.id, state="pending")
    db.add(row)
    db.commit()
    return media, item, row


class _MagnetTrackingDebrid(FakeDebrid):
    def __init__(self) -> None:
        super().__init__()
        self.deleted: list[str] = []

    def delete_magnet(self, magnet_id: str) -> None:
        self.deleted.append(magnet_id)


def test_begin_abandons_orphan_magnet_when_next_source_finds_link(
    client, app, db_session, settings, monkeypatch
):
    connect_alldebrid_for_tests(app)
    _stub_begin_shell(monkeypatch, order=("comet", "torrentio"))
    media, item, row = _pending_row(db_session)
    hoster_link = SimpleNamespace(
        id=12,
        kind="ddl_hoster",
        hoster="rapidgator",
        url="https://depot-fictif.example/fichier",
    )

    def from_named(db, name, dl_row, *args, **kwargs):
        del args, kwargs
        if name == "comet":
            mark_magnet_waiting(dl_row, "91", NOW, db, settings)
            return None
        if name == "torrentio":
            return (
                hoster_link,
                "https://cdn-fictif.example/flux.mkv",
                "Ouvrage.Demo.S01E01.mkv",
                900_000_000,
                None,
            )
        return None

    monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_named_source", from_named)
    monkeypatch.setattr(
        type(FakeDownloader()),
        "add",
        lambda self, *a, **k: "aria2-handle-demo",
    )
    debrid = _MagnetTrackingDebrid()
    outcome = download_queue._begin(
        db_session,
        row,
        NOW,
        [],
        None,
        debrid,
        None,
        FakeDownloader(),
        settings,
        lambda _p: 10**12,
        [],
    )
    assert outcome == "started"
    assert debrid.deleted == ["91"]
    assert row.debrid_magnet_id in (None, "")
    assert row.error_code != ALLDEBRID_WAIT_CODE


def test_begin_preserves_magnet_wait_when_no_source_finds_link(client, app, db_session, settings, monkeypatch):
    connect_alldebrid_for_tests(app)
    _stub_begin_shell(monkeypatch, order=("comet", "torrentio"))
    _, _, row = _pending_row(db_session)
    fail_calls: list[tuple] = []
    empty_scheduled: list[bool] = []

    def from_named(db, name, dl_row, *args, **kwargs):
        del args, kwargs
        if name == "comet":
            mark_magnet_waiting(dl_row, "91", NOW, db, settings)
        return None

    def capture_fail(*args, **kwargs):
        fail_calls.append((args, kwargs))

    def capture_empty_round(*args, **kwargs):
        empty_scheduled.append(True)

    monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_named_source", from_named)
    monkeypatch.setattr(download_queue, "_fail", capture_fail)
    monkeypatch.setattr(
        "mediatracker.core.pipeline.source_rounds.schedule_after_empty_source_round",
        capture_empty_round,
    )

    outcome = download_queue._begin(
        db_session,
        row,
        NOW,
        [],
        None,
        FakeDebrid(),
        None,
        FakeDownloader(),
        settings,
        lambda _p: 10**12,
        [],
    )
    assert outcome == "waiting"
    assert fail_calls == []
    assert empty_scheduled == []
    assert row.debrid_magnet_id == "91"
    assert row.error_code == ALLDEBRID_WAIT_CODE
    assert row.state == "pending"


def test_begin_abandons_prev_orphan_when_next_source_finds_instant_magnet(
    client, app, db_session, settings, monkeypatch,
):
    """Comet laisse M1 en attente ; Torrentio trouve un autre aimant prêt → abandon M1."""
    connect_alldebrid_for_tests(app)
    _stub_begin_shell(monkeypatch, order=("comet", "torrentio"))
    _, _, row = _pending_row(db_session)
    magnet_link = SimpleNamespace(
        id=None,
        kind="magnet",
        url="magnet:?xt=urn:btih:" + "b" * 40,
    )

    def from_named(db, name, dl_row, *args, **kwargs):
        del args, kwargs
        if name == "comet":
            mark_magnet_waiting(dl_row, "M1", NOW, db, settings)
            return None
        if name == "torrentio":
            dl_row.debrid_magnet_id = "M2"
            dl_row.error_code = None
            dl_row.error = None
            return (
                magnet_link,
                "https://cdn-fictif.example/flux.mkv",
                "Ouvrage.Demo.S01E01.mkv",
                900_000_000,
                None,
            )
        return None

    debrid = _MagnetTrackingDebrid()
    monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_named_source", from_named)
    monkeypatch.setattr(
        type(FakeDownloader()),
        "add",
        lambda self, *a, **k: "aria2-handle-demo",
    )

    outcome = download_queue._begin(
        db_session,
        row,
        NOW,
        [],
        None,
        debrid,
        None,
        FakeDownloader(),
        settings,
        lambda _p: 10**12,
        [],
    )
    assert outcome == "started"
    assert "M1" in debrid.deleted
    assert row.debrid_magnet_id in (None, "", "M2")