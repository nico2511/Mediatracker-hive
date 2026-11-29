"""Correctifs audit routage multi-sources (C1, C2, I1–I3, PR #485)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from tests.conftest import connect_alldebrid_for_tests, login
from tests.test_pipeline import FakeDebrid, FakeDownloader

from mediatracker.core.magnet_claim import MagnetClaimPending
from mediatracker.core.magnet_wait import ALLDEBRID_WAIT_CODE, mark_magnet_waiting
from mediatracker.core.metrics.worker_counters import TASK_CLASSIFY, reset_worker_metrics, track_task
from mediatracker.core.pipeline import queue as download_queue
from mediatracker.core.pipeline import unlock as unlock_mod
from mediatracker.core.pipeline.download_pass_errors import reset_pass_error_fields
from mediatracker.db.models import Download, Link, Media, MediaItem, Provider
from mediatracker.metro.record import (
    flush_pass_buffer,
    load_pass_collection_flag,
    record_task_run,
    reset_metro_instrumentation_state,
)

NOW = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _clear_ingest_memo():
    from mediatracker.core.pipeline.jobs import clear_ingest_other_versions_memo
    from mediatracker.core.source_fetch_cooldown import reset_source_cooldowns

    reset_source_cooldowns()
    clear_ingest_other_versions_memo()
    yield
    clear_ingest_other_versions_memo()
    reset_source_cooldowns()


def test_reset_pass_error_fields_preserves_alldebrid_wait():
    row = SimpleNamespace(error_code=ALLDEBRID_WAIT_CODE, error="wait", debrid_magnet_id="42")
    reset_pass_error_fields(row)
    assert row.error_code == ALLDEBRID_WAIT_CODE


def test_track_task_filters_sub_500ms_background(client, app, monkeypatch):
    del client
    from mediatracker.db.models import Setting

    stamps = iter([100.0, 100.4, 200.0, 200.6, 300.0, 300.9])

    def _mono():
        try:
            return next(stamps)
        except StopIteration:
            return 500.0

    monkeypatch.setattr("mediatracker.core.metrics.worker_counters.time.monotonic", _mono)
    db = app.state.session_factory()
    try:
        reset_worker_metrics(db)
        with track_task(TASK_CLASSIFY):
            pass
        with track_task(TASK_CLASSIFY):
            pass
        from mediatracker.core.metrics.worker_counters import persist_worker_metrics

        persist_worker_metrics(db, commit=True)
        import json

        stored = db.get(Setting, "worker.runtime_metrics")
        assert stored is not None
        payload = json.loads(stored.value) if isinstance(stored.value, str) else stored.value
        assert payload.get("tasks", {}).get(TASK_CLASSIFY, {}).get("count") == 1
    finally:
        db.close()


def test_metro_blocked_open_emits_blocage_closed_does_not(client, app):
    login(client)
    with app.state.session_factory() as db:
        from mediatracker.metro.collection import set_collection_duration

        set_collection_duration(db, "1h")
        db.commit()
    reset_metro_instrumentation_state()
    factory = app.state.session_factory
    load_pass_collection_flag(factory)
    now = datetime.now(timezone.utc)
    record_task_run(
        station="DL1",
        trigger="schedule",
        outcome="blocked",
        blocked_by="ADB1:AUTH_BLOCKED",
        edge_id="C06",
        open_run=True,
        started_at=now - timedelta(minutes=3),
    )
    record_task_run(
        station="DL8",
        trigger="schedule",
        outcome="blocked",
        blocked_by="DL8:disk_low",
        edge_id="C06",
        started_at=now - timedelta(minutes=10),
        finished_at=now,
    )
    flush_pass_buffer(factory)
    body = client.get("/api/v1/metro/activity?hours=24").json()
    diagnostics = body["graph"]["diagnostics"]
    blocage = [row for row in diagnostics if row.get("tag") == "Blocage"]
    assert any("DL1" in (row.get("station_id") or "") for row in blocage)
    assert not any("DL8" in (row.get("station_id") or "") for row in blocage)


def test_begin_exits_before_profile_repli_on_magnet_wait(client, app, monkeypatch):
    connect_alldebrid_for_tests(app)
    db = app.state.session_factory()
    try:
        media = Media(type="series", title="Ouvrage Démo", year=2024, followed=True)
        db.add(media)
        db.flush()
        item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
        db.add(item)
        db.flush()
        row = Download(media_item_id=item.id, state="pending")
        db.add(row)
        db.commit()
        advanced: list[bool] = []

        monkeypatch.setattr(download_queue, "magnet_cache_first", lambda *_a, **_k: None)
        monkeypatch.setattr(download_queue, "load_known_files", lambda *_a, **_k: ([], False))
        monkeypatch.setattr(download_queue, "_claim_library_video", lambda *_a, **_k: None)
        monkeypatch.setattr(download_queue, "_already_local", lambda *_a, **_k: False)
        monkeypatch.setattr(download_queue, "_usable_download_sources", lambda *_a, **_k: ["comet", "torrentio"])
        monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_manual_links", lambda *_a, **_k: None)
        monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_manual_source_page", lambda *_a, **_k: None)

        def advance(*_a, **_k):
            advanced.append(True)
            return True

        monkeypatch.setattr(download_queue, "advance_download_profile_repli", advance)

        def from_named(db, name, dl_row, *args, **kwargs):
            del args, kwargs
            if name == "comet":
                mark_magnet_waiting(dl_row, "91", NOW, db, app.state.settings)
            return None

        monkeypatch.setattr("mediatracker.core.pipeline.unlock._from_named_source", from_named)

        outcome = download_queue._begin(
            db,
            row,
            NOW,
            [],
            None,
            FakeDebrid(),
            None,
            FakeDownloader(),
            app.state.settings,
            lambda _p: 10**12,
            [],
        )
        assert outcome == "waiting"
        assert advanced == []
        assert row.error_code == ALLDEBRID_WAIT_CODE
    finally:
        db.close()


def test_poll_magnet_claim_rejects_mismatched_existing_wait(client, app, db_session, settings):
    del client
    media = Media(type="series", title="Ouvrage Démo", year=2024, followed=True)
    db_session.add(media)
    db_session.flush()
    item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
    db_session.add(item)
    db_session.flush()
    provider = Provider(kind="source", type="comet", name="Comet", enabled=True, priority=1, config={}, builtin=True)
    db_session.add(provider)
    db_session.flush()
    wait_magnet = "magnet:?xt=urn:btih:" + "a" * 40
    other_magnet = "magnet:?xt=urn:btih:" + "b" * 40
    link = Link(
        media_item_id=item.id,
        provider_id=provider.id,
        kind="magnet",
        url=wait_magnet,
        external_id="comet:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    )
    db_session.add(link)
    db_session.flush()
    row = Download(media_item_id=item.id, state="pending", link_id=link.id)
    mark_magnet_waiting(row, "M-wait", NOW, db_session, settings)
    row.link_id = link.id
    db_session.add(row)
    db_session.commit()

    class _Debrid(FakeDebrid):
        def __init__(self):
            super().__init__()
            self.uploads: list[str] = []

        def upload_magnet(self, magnet: str):
            self.uploads.append(magnet)
            return SimpleNamespace(id="M-new", ready=False)

    debrid = _Debrid()
    out = unlock_mod._poll_magnet_claim(
        db_session,
        row,
        item,
        media,
        NOW,
        debrid,
        settings,
        magnet=other_magnet,
        file_index=None,
        filename=None,
        record_failed=lambda *_a, **_k: None,
        link=None,
    )
    assert out == "waiting"
    assert debrid.uploads == []
    assert row.link_id == link.id


def test_poll_magnet_claim_reuses_existing_for_matching_hash(client, app, db_session, settings, monkeypatch):
    del client
    media = Media(type="series", title="Ouvrage Démo", year=2024, followed=True)
    db_session.add(media)
    db_session.flush()
    item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
    db_session.add(item)
    db_session.flush()
    provider = Provider(kind="source", type="comet", name="Comet", enabled=True, priority=1, config={}, builtin=True)
    db_session.add(provider)
    db_session.flush()
    magnet = "magnet:?xt=urn:btih:" + "c" * 40
    link = Link(
        media_item_id=item.id,
        provider_id=provider.id,
        kind="magnet",
        url=magnet,
        external_id="comet:cccccccccccccccccccccccccccccccccccccccc",
    )
    db_session.add(link)
    db_session.flush()
    row = Download(media_item_id=item.id, state="pending", link_id=link.id)
    mark_magnet_waiting(row, "M-same", NOW, db_session, settings)
    db_session.add(row)
    db_session.commit()

    monkeypatch.setattr(
        "mediatracker.core.magnet_claim.claim_cached_magnet",
        lambda *_a, **_k: MagnetClaimPending("M-same"),
    )

    class _Debrid(FakeDebrid):
        def upload_magnet(self, magnet: str):
            raise AssertionError("upload inattendu")

    out = unlock_mod._poll_magnet_claim(
        db_session,
        row,
        item,
        media,
        NOW,
        _Debrid(),
        settings,
        magnet=magnet,
        file_index=None,
        filename=None,
        record_failed=lambda *_a, **_k: None,
        link=link,
    )
    assert out == "waiting"


@pytest.fixture
def db_session(app):
    db = app.state.session_factory()
    try:
        yield db
    finally:
        db.close()