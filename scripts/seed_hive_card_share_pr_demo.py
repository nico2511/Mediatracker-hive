#!/usr/bin/env python3
"""Jeu de données fictif pour captures PR partage Hive (cartes / accueil / aperçu)."""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))

from tests.fastapi_otel_testclient_compat import patch_fastapi_otel_log_compat  # noqa: E402

patch_fastapi_otel_log_compat()

from fastapi.testclient import TestClient  # noqa: E402
from tests.conftest import TEST_ADMIN_PASSWORD, csrf, login  # noqa: E402
from tests.test_hive_t6 import _ruche  # noqa: E402

from mediatracker.api.app import create_app  # noqa: E402
from mediatracker.config import Settings  # noqa: E402
from mediatracker.db.models import HiveFileFingerprint, LibraryFile, Media, MediaItem, Setting  # noqa: E402
from mediatracker.hive.hive_catalogue import refresh_hive_catalogue_store  # noqa: E402

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
SETUP_KEY = "system.setup_completed"
OUT = Path(os.environ.get("HIVE_CARD_SHARE_PR_DEMO_DIR", f"/tmp/hive-card-share-pr-{os.getpid()}"))
MARKER = ".hive_card_share_pr_demo"


def _demo_secret_key() -> str:
    key = os.environ.get("HIVE_CARD_SHARE_DEMO_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not key:
        raise RuntimeError("HIVE_CARD_SHARE_DEMO_SECRET_KEY ou SECRET_KEY requis pour la seed démo.")
    return key


def _demo_admin_password() -> str:
    return os.environ.get("HIVE_CARD_SHARE_ADMIN_PASSWORD") or TEST_ADMIN_PASSWORD


def _reset_demo_dir() -> None:
    if OUT.exists() and not (OUT / MARKER).is_file():
        raise RuntimeError(f"Répertoire non marqué : {OUT}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / MARKER).write_text("hive-card-share-pr\n", encoding="utf-8")
    db = OUT / "app.db"
    if db.is_file():
        db.unlink()
    for name in ("data", "config"):
        p = OUT / name
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)


def _film(db, *, title: str, tmdb_id: int, file_name: str) -> tuple[Media, MediaItem]:
    media = Media(type="film", title=title, year=2099, tmdb_id=tmdb_id, followed=True)
    db.add(media)
    db.flush()
    film_dir = OUT / "data" / "library" / "movies"
    film_dir.mkdir(parents=True, exist_ok=True)
    path = film_dir / file_name
    path.write_bytes(b"DEMO-CARD-" + title.encode()[:20])
    item = MediaItem(
        media_id=media.id,
        state="downloaded",
        downloaded=True,
        file_path=str(path.resolve()),
    )
    db.add(item)
    db.flush()
    db.add(
        LibraryFile(
            path=str(path.resolve()),
            size=path.stat().st_size,
            parsed_title=title,
            parsed_year=2099,
            tmdb_id=tmdb_id,
            media_type="film",
            media_id=media.id,
            media_item_id=item.id,
            status="matched",
            confidence="high",
            seen_at=NOW,
        )
    )
    return media, item


def _series(
    db,
    *,
    title: str,
    tmdb_id: int,
    episodes: list[tuple[int, int]],
    with_files: bool,
) -> tuple[Media, list[MediaItem]]:
    media = Media(type="series", title=title, year=2099, tmdb_id=tmdb_id, followed=True)
    db.add(media)
    db.flush()
    items: list[MediaItem] = []
    base = OUT / "data" / "library" / "series" / f"{tmdb_id}"
    for season, episode in episodes:
        file_path = None
        if with_files:
            base.mkdir(parents=True, exist_ok=True)
            video = base / f"S{season:02d}E{episode:02d}.mkv"
            video.write_bytes(b"DEMO-EP")
            file_path = str(video.resolve())
        item = MediaItem(
            media_id=media.id,
            season=season,
            episode=episode,
            title=f"Épisode fictif {season}x{episode}",
            state="downloaded" if with_files else "missing",
            downloaded=with_files,
            file_path=file_path,
            watched=with_files,
            air_date=date(2099, 1, 1),
        )
        db.add(item)
        db.flush()
        if with_files and file_path:
            db.add(
                LibraryFile(
                    path=file_path,
                    size=8,
                    media_type="series",
                    status="matched",
                    media_item_id=item.id,
                    media_id=media.id,
                    seen_at=NOW,
                )
            )
        items.append(item)
    return media, items


def _fingerprint(db, item: MediaItem, *, idx: int) -> None:
    path = Path((item.file_path or "").strip())
    if not path.is_file() or item.id is None:
        return
    st = path.stat()
    db.add(
        HiveFileFingerprint(
            media_item_id=int(item.id),
            path=str(path.resolve()),
            size=st.st_size,
            mtime_ns=st.st_mtime_ns,
            sha256_hex=f"{idx:064x}",
            partial_size=st.st_size,
            updated_at=NOW,
        )
    )


def _to_sort_unwatched(db) -> int:
    media = Media(type="series", title="Série signal démo", year=2090, tmdb_id=880501, followed=True)
    db.add(media)
    db.flush()
    for ep in (1, 2):
        path = OUT / "data" / f"tosort-{media.id}-e{ep}.mkv"
        path.write_bytes(b"TOSORT")
        item = MediaItem(
            media_id=media.id,
            season=2,
            episode=ep,
            title=f"À trier {ep}",
            downloaded=True,
            file_path=str(path.resolve()),
            watched=False,
            air_date=date(2099, 3, ep),
        )
        db.add(item)
        db.flush()
        db.add(
            LibraryFile(
                path=str(path.resolve()),
                media_type="series",
                status="matched",
                media_item_id=item.id,
                media_id=media.id,
                seen_at=NOW,
            )
        )
    db.commit()
    return int(media.id)


def main() -> None:
    _reset_demo_dir()
    settings = Settings(
        secret_key=_demo_secret_key(),
        admin_username="admin",
        admin_password=_demo_admin_password(),
        database_url=f"sqlite:///{OUT / 'app.db'}",
        data_dir=OUT / "data",
        config_dir=OUT / "config",
        disk_min_free_gb=0,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        login(client)
        db = app.state.session_factory()
        try:
            row = db.get(Setting, SETUP_KEY)
            if row is None:
                db.add(Setting(key=SETUP_KEY, value="1", is_secret=False, updated_at=NOW))
            else:
                row.value = "1"
            db.commit()
        finally:
            db.close()
        client.patch(
            "/api/v1/settings",
            json={
                "values": {
                    "hive_enabled": True,
                    "hive_activation_name": "demo",
                    "hive_public_address": "https://mtr.exemple.fr",
                }
            },
            headers=csrf(client),
        )
        _ruche(client)
        db = app.state.session_factory()
        try:
            film_u, item_film_u = _film(db, title="Film fictif Alpha", tmdb_id=880101, file_name="alpha.mkv")
            film_s, item_film_s = _film(db, title="Film fictif Beta", tmdb_id=880102, file_name="beta.mkv")
            series_u, items_su = _series(
                db,
                title="Série fictive Gamma",
                tmdb_id=880201,
                episodes=[(1, 1), (1, 2)],
                with_files=True,
            )
            series_s, items_ss = _series(
                db,
                title="Série fictive Delta",
                tmdb_id=880202,
                episodes=[(1, 1), (1, 2)],
                with_files=True,
            )
            series_nf, _ = _series(
                db,
                title="Série fictive Vide",
                tmdb_id=880203,
                episodes=[(1, 1)],
                with_files=False,
            )
            series_eps, items_eps = _series(
                db,
                title="Série fictive Epsilon",
                tmdb_id=880204,
                episodes=[(1, 1), (1, 2), (2, 1), (2, 2), (3, 1)],
                with_files=True,
            )
            item_film_s.watched = False
            for idx, item in enumerate(
                [item_film_u, item_film_s, *items_su, *items_ss, *items_eps],
                start=1,
            ):
                _fingerprint(db, item, idx=idx)
            db.commit()
            refresh_hive_catalogue_store(db, now=NOW, settings=settings)
            db.commit()
            client.patch(
                f"/api/v1/hive/items/{item_film_s.id}/sharing",
                json={"exclude_all": False, "excluded_ruche_ids": []},
                headers=csrf(client),
            )
            client.patch(
                f"/api/v1/hive/items/{items_ss[0].id}/sharing",
                json={"exclude_all": False, "excluded_ruche_ids": []},
                headers=csrf(client),
            )
            client.patch(
                f"/api/v1/hive/items/{items_ss[1].id}/sharing",
                json={"exclude_all": False, "excluded_ruche_ids": []},
                headers=csrf(client),
            )
            for item in items_eps:
                if item.season in (1, 2):
                    client.patch(
                        f"/api/v1/hive/items/{item.id}/sharing",
                        json={"exclude_all": False, "excluded_ruche_ids": []},
                        headers=csrf(client),
                    )
            to_sort_media_id = _to_sort_unwatched(db)
            refresh_hive_catalogue_store(db, now=NOW, settings=settings)
            db.commit()
        finally:
            db.close()

    (OUT / "seed-meta.json").write_text(
        json.dumps(
            {
                "film_unshared_id": int(film_u.id),
                "film_unshared_item_id": int(item_film_u.id),
                "film_shared_id": int(film_s.id),
                "film_shared_item_id": int(item_film_s.id),
                "series_unshared_id": int(series_u.id),
                "series_unshared_item_ids": [int(i.id) for i in items_su],
                "series_shared_id": int(series_s.id),
                "series_shared_item_ids": [int(i.id) for i in items_ss],
                "series_nofile_id": int(series_nf.id),
                "series_season_s1s2_id": int(series_eps.id),
                "to_sort_media_id": to_sort_media_id,
                "generated_at": NOW.isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"seed ok: {OUT}")


if __name__ == "__main__":
    main()