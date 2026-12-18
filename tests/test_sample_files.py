"""Rejet des fichiers sample : détection, magnets, sources, débridage, rangement."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from tests.test_video_integrity import _minimal_mkv

from mediatracker.core.download_bitrate_sanity import filing_bitrate_reject_reason
from mediatracker.core.magnet_claim import pick_magnet_file
from mediatracker.core.pipeline.queue import _import_one
from mediatracker.core.sample_detect import is_sample_file
from mediatracker.core.storage import incomplete_dir, storage_layout
from mediatracker.db.models import Download, Link, Media, MediaItem, Provider
from mediatracker.providers.base import DirectLink, EpisodeQuery, SourcePreferences
from mediatracker.providers.debrid.alldebrid import MagnetFile, _magnet_files
from mediatracker.providers.sources.comet import _candidate, _profile_candidate
from mediatracker.providers.sources.uwuplus import _is_ddl_row


@pytest.mark.parametrize(
    "name,parents",
    [
        ("exemple.film.2026.2160p.web.h265-grp.sample.mkv", ()),
        ("exemple-film-sample.mkv", ()),
        ("exemple_film_sample.mkv", ()),
        ("sample.mkv", ()),
        ("sample-exemple.film.mkv", ()),
        ("sample.exemple.film.mkv", ()),
        ("release.mkv", ("Sample",)),
        ("release.mkv", ("Samples",)),
        ("release.mkv", ("Season 01", "SAMPLES")),
    ],
)
def test_is_sample_file_positive(name, parents):
    assert is_sample_file(name, parents) is True


@pytest.mark.parametrize(
    "name,parents",
    [
        ("exemple.sampler.2026.mkv", ()),
        ("Exemple Sample Film (2026).mkv", ()),
        ("exemple.film.2026.1080p.web.mkv", ()),
        ("release.mkv", ("Sampler",)),
    ],
)
def test_is_sample_file_negative(name, parents):
    assert is_sample_file(name, parents) is False


def test_is_sample_file_detects_path_in_name():
    assert is_sample_file("Sample/teaser.mkv") is True
    assert is_sample_file("Sample\\teaser.mkv") is True


def test_is_sample_file_strips_part_and_aria2_suffix():
    assert is_sample_file("exemple.film.2026.sample.mkv.part") is True
    assert is_sample_file("exemple.film.2026.1080p.web.mkv.aria2") is False


def test_pick_magnet_file_sample_only_returns_none():
    files = [MagnetFile(0, "sample.mkv", 10, "https://alldebrid.com/f/s")]
    assert pick_magnet_file(files, None, None) is None


def test_pick_magnet_file_file_index_on_sample_returns_none():
    files = [
        MagnetFile(0, "exemple.film.2026.sample.mkv", 10, "https://alldebrid.com/f/s"),
        MagnetFile(1, "exemple.film.2026.1080p.web.mkv", 20, "https://alldebrid.com/f/ok"),
    ]
    assert pick_magnet_file(files, 0, None) is None


def test_pick_magnet_file_sample_in_sample_folder_ignored_picks_real_file():
    files = [
        MagnetFile(0, "teaser.mkv", 10, "https://alldebrid.com/f/s", parents=("Sample",)),
        MagnetFile(1, "exemple.film.2026.1080p.web.mkv", 20, "https://alldebrid.com/f/ok"),
    ]
    picked = pick_magnet_file(files, None, None)
    assert picked is not None
    assert picked.index == 1


def test_pick_magnet_file_file_index_on_nfo_falls_back_to_lone_video():
    files = [
        MagnetFile(0, "readme.nfo", 1, None),
        MagnetFile(1, "exemple.film.2026.1080p.web.mkv", 20, "https://alldebrid.com/f/ok"),
    ]
    picked = pick_magnet_file(files, 0, None)
    assert picked is not None
    assert picked.index == 1


def test_pick_magnet_file_file_index_on_blocked_uptobox_falls_back():
    files = [
        MagnetFile(0, "exemple.film.2026.1080p.web.mkv", 20, "https://uptobox.com/abc"),
        MagnetFile(1, "exemple.film.2026.1080p.web.MULTi.mkv", 30, "https://alldebrid.com/f/ok"),
    ]
    picked = pick_magnet_file(files, 0, None)
    assert picked is not None
    assert picked.index == 1


def test_pick_magnet_file_filename_on_blocked_copy_falls_back_to_other_video():
    files = [
        MagnetFile(0, "exemple.film.2026.1080p.web.mkv", 20, "https://uptobox.com/abc"),
        MagnetFile(1, "exemple.film.2026.1080p.web.MULTi.mkv", 30, "https://alldebrid.com/f/ok"),
    ]
    picked = pick_magnet_file(files, None, "exemple.film.2026.1080p.web.mkv")
    assert picked is not None
    assert picked.index == 1


def test_pick_magnet_file_explicit_sample_filename_returns_none():
    files = [
        MagnetFile(0, "exemple.film.2026.sample.mkv", 10, "https://alldebrid.com/f/s"),
        MagnetFile(1, "exemple.film.2026.1080p.web.mkv", 20, "https://alldebrid.com/f/ok"),
    ]
    assert pick_magnet_file(files, None, "exemple.film.2026.sample.mkv") is None


def test_magnet_files_nested_sample_folder_sets_parents():
    raw = [
        {
            "n": "root",
            "e": [
                {
                    "n": "Sample",
                    "e": [{"n": "teaser.mkv", "s": 10, "l": "https://alldebrid.com/f/s"}],
                },
                {"n": "exemple.film.2026.1080p.web.mkv", "s": 20, "l": "https://alldebrid.com/f/ok"},
            ],
        }
    ]
    files = _magnet_files(raw)
    teaser = next(f for f in files if f.name == "teaser.mkv")
    assert "Sample" in teaser.parents
    assert pick_magnet_file(files, None, None) is not None
    assert pick_magnet_file(files, None, None).name == "exemple.film.2026.1080p.web.mkv"


def test_magnet_files_keeps_linkless_index_before_video():
    raw = [
        {"n": "readme.nfo", "s": 1},
        {"n": "exemple.film.2026.1080p.web.mkv", "s": 20, "l": "https://alldebrid.com/f/ok"},
    ]
    files = _magnet_files(raw)
    assert len(files) == 2
    assert files[0].name == "readme.nfo"
    assert files[0].link is None
    picked = pick_magnet_file(files, 1, None)
    assert picked is not None
    assert picked.name == "exemple.film.2026.1080p.web.mkv"


def test_comet_candidate_drops_sample_without_quality_profile():
    query = EpisodeQuery(
        title="Exemple Film",
        year=2026,
        media_type="film",
        imdb_id="tt0000202",
    )
    row = {
        "infoHash": "b" * 40,
        "behaviorHints": {"filename": "Exemple.Film.2026.2160p.web.h265-grp.sample.mkv"},
    }
    prefs = SourcePreferences(quality="HD", language="MULTI", allow_fallback=True)
    assert _candidate(row, query, prefs) is None


def test_comet_profile_candidate_drops_sample_release():
    query = EpisodeQuery(
        title="Exemple Film",
        year=2026,
        media_type="film",
        imdb_id="tt0000201",
    )
    row = {
        "infoHash": "a" * 40,
        "behaviorHints": {"filename": "Exemple.Film.2026.2160p.web.h265-grp.sample.mkv"},
    }
    assert _profile_candidate(row, query) is None


def test_uwuplus_ddl_row_rejects_sample_filename():
    row = {
        "url": "https://addon-fictif.example/resolve-stream/video.mkv?url=x",
        "externalUrl": "https://debrideur-exemple.test/f/SAMPLEDDL",
        "name": "⚡[AD]",
        "description": "📦 Hébergeur : Rapidgator",
        "behaviorHints": {
            "filename": "Exemple.Film.2026.2160p.web.h265-grp.sample.mkv",
            "notWebReady": True,
        },
    }
    assert _is_ddl_row(row) is False


def test_finalize_magnet_claim_rejects_unlocked_sample_name():
    from mediatracker.core.magnet_claim import ClaimedMagnet
    from mediatracker.core.pipeline.unlock import _finalize_magnet_claim

    claimed = ClaimedMagnet(
        DirectLink(
            url="https://cdn.example/x.mkv",
            filename="exemple.film.2026.2160p.web.h265-grp.sample.mkv",
            size=8_000_000,
        ),
        "42",
        "https://alldebrid.com/f/x",
    )
    link = MagicMock()
    link.filename = "exemple.film.2026.1080p.web.mkv"
    link.size = 8_000_000
    row = MagicMock()
    item = MagicMock()
    media = MagicMock()
    db = MagicMock()
    now = datetime.now(timezone.utc)
    result = _finalize_magnet_claim(db, row, item, media, now, link, claimed)
    assert result == "Fichier sample ignoré."


def test_is_video_ignores_mount_folder_named_samples_without_scan_root(tmp_path):
    from mediatracker.library.parse import is_video

    library = tmp_path / "samples" / "Films"
    library.mkdir(parents=True)
    path = library / "Ouvrage.Fictif.2026.1080p.mkv"
    path.write_bytes(b"x")
    assert is_video(path, scan_root=library) is True
    assert is_video(path) is True


def test_is_video_rejects_sample_folder_inside_library_scan_root(tmp_path):
    from mediatracker.library.parse import is_video

    library = tmp_path / "Films"
    sample_dir = library / "Ouvrage Fictif" / "Sample"
    sample_dir.mkdir(parents=True)
    path = sample_dir / "teaser.mkv"
    path.write_bytes(b"x")
    assert is_video(path, scan_root=library) is False


def test_import_one_rejects_sample_name_keeps_incomplete(client, app, monkeypatch):
    factory = app.state.session_factory
    settings = app.state.settings
    now = datetime.now(timezone.utc)
    payload = _minimal_mkv()
    with factory() as db:
        media = Media(
            type="film",
            title="Ouvrage Fictif",
            year=2026,
            followed=True,
            tmdb_runtime_min=110,
            created_at=now,
        )
        db.add(media)
        db.flush()
        item = MediaItem(media_id=media.id, state="missing")
        db.add(item)
        db.flush()
        row = Download(
            media_item_id=item.id,
            state="post_processing",
            filename="exemple.film.2026.sample.mkv",
            created_at=now,
        )
        db.add(row)
        db.commit()
        download_id = row.id
        item_id = item.id
        media_id = media.id

    incomplete = incomplete_dir(storage_layout(factory(), settings))
    incomplete.mkdir(parents=True, exist_ok=True)
    source = incomplete / "exemple.film.2026.sample.mkv"
    source.write_bytes(payload)

    monkeypatch.setattr("mediatracker.hive.download_pipeline.is_hive_fetch_download", lambda *a, **k: False)

    with factory() as db:
        row = db.get(Download, download_id)
        item = db.get(MediaItem, item_id)
        media = db.get(Media, media_id)
        row.error = str(source)
        _import_one(db, row, now, settings)
        db.commit()

    assert source.is_file()
    with factory() as db:
        row = db.get(Download, download_id)
        assert row.state == "failed"
        assert row.error_code == "SAMPLE_FILE"
        assert "sample" in (row.error or "").casefold()


def test_import_one_rejects_tiny_file_vs_tmdb_runtime_keeps_incomplete(client, app, monkeypatch):
    factory = app.state.session_factory
    settings = app.state.settings
    now = datetime.now(timezone.utc)
    payload = _minimal_mkv()
    with factory() as db:
        media = Media(
            type="film",
            title="Ouvrage Fictif",
            year=2026,
            followed=True,
            tmdb_runtime_min=110,
            created_at=now,
        )
        db.add(media)
        db.flush()
        item = MediaItem(media_id=media.id, state="missing")
        db.add(item)
        db.flush()
        row = Download(
            media_item_id=item.id,
            state="post_processing",
            filename="exemple.film.2026.1080p.web.mkv",
            created_at=now,
        )
        db.add(row)
        db.commit()
        download_id = row.id
        item_id = item.id
        media_id = media.id

    layout = storage_layout(factory(), settings)
    incomplete = incomplete_dir(layout)
    incomplete.mkdir(parents=True, exist_ok=True)
    source = incomplete / "exemple.film.2026.1080p.web.mkv"
    source.write_bytes(payload)

    monkeypatch.setattr("mediatracker.hive.download_pipeline.is_hive_fetch_download", lambda *a, **k: False)

    with factory() as db:
        row = db.get(Download, download_id)
        item = db.get(MediaItem, item_id)
        media = db.get(Media, media_id)
        row.error = str(source)
        _import_one(db, row, now, settings)
        db.commit()

    assert source.is_file()
    with factory() as db:
        row = db.get(Download, download_id)
        assert row.state == "failed"
        assert row.error_code == "FILE_TOO_SMALL"
        assert "débit" in (row.error or "").casefold() or "taille" in (row.error or "").casefold()


def test_filing_bitrate_rejects_renamed_4k_sample_size():
    duration = 110.0 * 60.0
    size_150 = 150 * 1024 * 1024
    assert filing_bitrate_reject_reason(size=size_150, quality="2160p", duration_sec=duration) is not None
    size_350 = 350 * 1024 * 1024
    assert filing_bitrate_reject_reason(size=size_350, quality="2160p", duration_sec=duration) is None


@pytest.mark.parametrize(
    "size,quality,minutes",
    [
        (int(1.5 * 1024**3), "1080p", 110),
        (700 * 1024**2, "720p", 110),
        (400 * 1024**2, "480p", 110),
        (20 * 1024**2, "1080p", 7),
        (250 * 1024**2, "1080p", 25),
    ],
)
def test_filing_bitrate_keeps_plausible_sizes(size, quality, minutes):
    duration = float(minutes) * 60.0
    assert filing_bitrate_reject_reason(size=size, quality=quality, duration_sec=duration) is None


def test_filing_bitrate_skips_when_duration_unknown():
    assert filing_bitrate_reject_reason(size=3 * 1024**2, quality="1080p", duration_sec=0.0) is None


def test_import_one_series_rejects_sample_release_on_link_keeps_incomplete(client, app, monkeypatch):
    factory = app.state.session_factory
    settings = app.state.settings
    now = datetime.now(timezone.utc)
    payload = _minimal_mkv()
    with factory() as db:
        media = Media(
            type="series",
            title="Clinique Fictive",
            year=2026,
            followed=True,
            tmdb_runtime_min=45,
            created_at=now,
        )
        db.add(media)
        db.flush()
        item = MediaItem(media_id=media.id, season=1, episode=1, state="missing")
        db.add(item)
        db.flush()
        provider = Provider(name="bench-src", kind="source", type="comet", enabled=True)
        db.add(provider)
        db.flush()
        link = Link(
            media_item_id=item.id,
            provider_id=provider.id,
            kind="magnet",
            url="magnet:?xt=urn:btih:" + "c" * 40,
            filename="Clinique.Fictive.S01E01.1080p.WEB.sample.mkv",
            external_id="bench-sample-ep",
        )
        db.add(link)
        db.flush()
        row = Download(
            media_item_id=item.id,
            link_id=link.id,
            state="post_processing",
            filename="Clinique Fictive (2026) - S01E01.mkv",
            created_at=now,
        )
        db.add(row)
        db.commit()
        download_id = row.id
        item_id = item.id
        media_id = media.id

    layout = storage_layout(factory(), settings)
    incomplete = incomplete_dir(layout)
    incomplete.mkdir(parents=True, exist_ok=True)
    source = incomplete / "Clinique Fictive (2026) - S01E01.mkv"
    source.write_bytes(payload)

    monkeypatch.setattr("mediatracker.hive.download_pipeline.is_hive_fetch_download", lambda *a, **k: False)

    with factory() as db:
        row = db.get(Download, download_id)
        item = db.get(MediaItem, item_id)
        media = db.get(Media, media_id)
        row.error = str(source)
        _import_one(db, row, now, settings)
        db.commit()

    assert source.is_file()
    with factory() as db:
        row = db.get(Download, download_id)
        assert row.state == "failed"
        assert row.error_code == "SAMPLE_FILE"