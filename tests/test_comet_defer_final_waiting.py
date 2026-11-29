"""Régressions : defer_final=True ne doit pas court-circuiter les sources suivantes via \"waiting\"."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from tests.conftest import PLAUSIBLE_VIDEO_BYTES
from tests.test_comet import _candidates

from mediatracker.core.magnet_wait import ALLDEBRID_WAIT_CODE
from mediatracker.core.pipeline import unlock
from mediatracker.core.pipeline.constants import COMET_PER_CYCLE
from mediatracker.providers.base import DebridError, LinkCandidate, SourcePreferences

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def _episode_common(monkeypatch):
    empty_prefs = SourcePreferences(quality="1080p", language="MULTI")
    db = MagicMock()
    db.scalars.return_value.all.return_value = []
    row = SimpleNamespace(
        id=7,
        poll_quality_profile_id=None,
        error_code=None,
        error=None,
        skipped_link_ids=[],
        state="pending",
        next_retry_at=None,
        debrid_magnet_id=None,
        magnet_wait_started_at=None,
        magnet_wait_budget_sec=None,
        link_id=None,
        attempts=0,
    )
    item = SimpleNamespace(id=1, season=1, episode=1)
    media = SimpleNamespace(
        title="Ouvrage Démo",
        original_title=None,
        year=2020,
        type="series",
        id=1,
        tmdb_runtime_min=45,
    )
    settings = SimpleNamespace()
    debrid = SimpleNamespace(upload_magnet=lambda url: url)

    monkeypatch.setattr("mediatracker.core.pipeline.unlock.ensure_imdb", lambda *a, **k: "tt0000001")
    monkeypatch.setattr(
        "mediatracker.providers.sources.comet_urls.resolve_comet_base_urls",
        lambda *a, **k: ["https://comet.example/"],
    )
    monkeypatch.setattr("mediatracker.core.pipeline.unlock._commit", lambda _db: None)
    monkeypatch.setattr(
        "mediatracker.core.profile_attempt_orchestration.resolve_download_poll_profile",
        lambda *a, **k: __import__(
            "mediatracker.core.profile_attempt_orchestration", fromlist=["PollProfileResolution"]
        ).PollProfileResolution(profile=None, explicit=False, missing_explicit=False),
    )
    monkeypatch.setattr(
        "mediatracker.core.profile_attempt_adapters.legacy_comet_context",
        lambda *a, **k: (None, empty_prefs),
    )
    monkeypatch.setattr(unlock, "_rejected_magnets", lambda *a, **k: set())
    monkeypatch.setattr(unlock, "_skipped_magnet_keys", lambda *a, **k: set())
    monkeypatch.setattr(unlock, "_stored_release_names", lambda *a, **k: [])
    monkeypatch.setattr(
        "mediatracker.core.download_bitrate_sanity.filter_link_candidates",
        lambda _m, _i, c: c,
    )
    monkeypatch.setattr(unlock, "record_download_pass_verdict", lambda *a, **k: None)
    monkeypatch.setattr(unlock, "_comet_info_hashes_on_item", lambda *a, **k: set())
    return db, row, item, media, settings, debrid


def _stub_comet_links(monkeypatch, links: list[LinkCandidate]) -> None:
    class _Source:
        quality_profile = None

        def links_for(self, query, preferences):
            del query, preferences
            return list(links)

        def close(self) -> None:
            return None

    monkeypatch.setattr(
        "mediatracker.providers.sources.loading.episode_source",
        lambda *a, **k: _Source(),
    )


def test_comet_per_cycle_returns_none_when_defer_final(monkeypatch):
    """Plus de COMET_PER_CYCLE aimants : defer_final=True laisse Torrentio essayer."""
    idents = [f"{i:040x}" for i in range(COMET_PER_CYCLE + 1)]
    links = [
        LinkCandidate(
            url=f"magnet:?xt=urn:btih:{ident}",
            kind="magnet",
            quality="1080p",
            language="MULTI",
            size=PLAUSIBLE_VIDEO_BYTES,
            filename="Ouvrage.Demo.S01E01.mkv",
            season=1,
            episode=1,
            file_index=0,
            external_id=f"comet:{ident}:0",
        )
        for ident in idents
    ]
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    _stub_comet_links(monkeypatch, links)
    poll_calls: list[int] = []

    def _poll(*_a, **_k):
        poll_calls.append(1)
        return None

    monkeypatch.setattr(unlock, "_poll_magnet_claim", _poll)

    out_defer = unlock._from_episode_source(
        db,
        row,
        item,
        media,
        NOW,
        [],
        None,
        debrid,
        settings,
        [],
        source_type="comet",
        defer_final=True,
    )
    assert out_defer is None
    assert poll_calls == [1] * COMET_PER_CYCLE


def test_comet_per_cycle_still_waits_when_not_defer_final(monkeypatch):
    idents = [f"{i:040x}" for i in range(COMET_PER_CYCLE + 1)]
    links = [
        LinkCandidate(
            url=f"magnet:?xt=urn:btih:{ident}",
            kind="magnet",
            quality="1080p",
            language="MULTI",
            size=PLAUSIBLE_VIDEO_BYTES,
            filename="Ouvrage.Demo.S01E01.mkv",
            season=1,
            episode=1,
            file_index=0,
            external_id=f"comet:{ident}:0",
        )
        for ident in idents
    ]
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    _stub_comet_links(monkeypatch, links)
    monkeypatch.setattr(unlock, "_poll_magnet_claim", lambda *_a, **_k: None)

    out = unlock._from_episode_source(
        db,
        row,
        item,
        media,
        NOW,
        [],
        None,
        debrid,
        settings,
        [],
        source_type="comet",
        defer_final=False,
    )
    assert out == "waiting"
    assert row.next_retry_at is not None


def test_retryable_debrid_error_returns_none_when_defer_final(monkeypatch):
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    ident = "a" * 40
    _stub_comet_links(monkeypatch, [_candidates(ident)[0]])
    scheduled: list[bool] = []

    def _poll(*_a, **_k):
        raise DebridError("MAGNET_TIMEOUT", "délai", retryable=True)

    def _schedule(*_a, **_k):
        scheduled.append(True)
        return "waiting"

    monkeypatch.setattr(unlock, "_poll_magnet_claim", _poll)
    monkeypatch.setattr(unlock, "_schedule_retry", _schedule)

    assert (
        unlock._from_episode_source(
            db,
            row,
            item,
            media,
            NOW,
            [],
            None,
            debrid,
            settings,
            [],
            source_type="comet",
            defer_final=True,
        )
        is None
    )
    assert scheduled == []


def test_retryable_debrid_error_schedules_when_not_defer_final(monkeypatch):
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    ident = "b" * 40
    _stub_comet_links(monkeypatch, [_candidates(ident)[0]])
    scheduled: list[bool] = []

    def _poll(*_a, **_k):
        raise DebridError("MAGNET_TIMEOUT", "délai", retryable=True)

    def _schedule(*_a, **_k):
        scheduled.append(True)
        return "waiting"

    monkeypatch.setattr(unlock, "_poll_magnet_claim", _poll)
    monkeypatch.setattr(unlock, "_schedule_retry", _schedule)

    assert (
        unlock._from_episode_source(
            db,
            row,
            item,
            media,
            NOW,
            [],
            None,
            debrid,
            settings,
            [],
            source_type="comet",
            defer_final=False,
        )
        == "waiting"
    )
    assert scheduled == [True]


def test_magnet_wait_retryable_alldebrid_returns_none_when_defer_final(monkeypatch):
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    row.debrid_magnet_id = "55"
    row.error_code = ALLDEBRID_WAIT_CODE
    row.magnet_wait_started_at = NOW
    ident = "c" * 40
    _stub_comet_links(monkeypatch, [_candidates(ident)[0]])
    scheduled_poll: list[bool] = []

    def _poll(*_a, **_k):
        raise DebridError(ALLDEBRID_WAIT_CODE, "rate", retryable=True)

    monkeypatch.setattr(unlock, "_poll_magnet_claim", _poll)
    monkeypatch.setattr(
        "mediatracker.core.magnet_wait.schedule_magnet_poll_retry",
        lambda *a, **k: scheduled_poll.append(True),
    )

    assert (
        unlock._from_episode_source(
            db,
            row,
            item,
            media,
            NOW,
            [],
            None,
            debrid,
            settings,
            [],
            source_type="comet",
            defer_final=True,
        )
        is None
    )
    assert scheduled_poll == []


def test_magnet_pending_claim_returns_none_and_journals_when_defer_final(monkeypatch):
    db, row, item, media, settings, debrid = _episode_common(monkeypatch)
    ident = "d" * 40
    _stub_comet_links(monkeypatch, [_candidates(ident)[0]])
    journal: list[str] = []

    def _poll(*_a, **_k):
        row.debrid_magnet_id = "88"
        return "waiting"

    def _journal(_db, _row, _media, _item, source, *, issue, reason=None, **kw):
        journal.append(f"{issue}:{reason or ''}")

    monkeypatch.setattr(unlock, "_poll_magnet_claim", _poll)
    monkeypatch.setattr(unlock, "_comet_magnet_link_for_candidate", lambda *a, **k: None)
    monkeypatch.setattr(unlock, "_journal_source_attempt", _journal)

    assert (
        unlock._from_episode_source(
            db,
            row,
            item,
            media,
            NOW,
            [],
            None,
            debrid,
            settings,
            [],
            source_type="comet",
            defer_final=True,
        )
        is None
    )
    assert journal and journal[0].startswith("waiting:")

