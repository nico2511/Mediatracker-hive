#!/usr/bin/env python3
"""Jeu de données fictif pour captures PR B5 (à identifier TMDB)."""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))

from tests.fastapi_otel_testclient_compat import patch_fastapi_otel_log_compat  # noqa: E402

patch_fastapi_otel_log_compat()

from fastapi.testclient import TestClient  # noqa: E402
from tests.conftest import TEST_ADMIN_PASSWORD  # noqa: E402

from mediatracker.api.app import create_app  # noqa: E402
from mediatracker.config import Settings  # noqa: E402
from mediatracker.db.models import Media, MediaItem, Setting  # noqa: E402

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
OUT = Path(os.environ.get("TMDB_IDENTIFY_B5_DEMO_DIR", f"/tmp/tmdb-identify-b5-{os.getpid()}"))
MARKER = ".tmdb_identify_b5_demo"
SETUP_KEY = "system.setup_completed"


def _secret() -> str:
    key = os.environ.get("TMDB_IDENTIFY_B5_DEMO_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not key:
        raise RuntimeError("TMDB_IDENTIFY_B5_DEMO_SECRET_KEY ou SECRET_KEY requis.")
    return key


def _admin_password() -> str:
    return os.environ.get("TMDB_IDENTIFY_B5_DEMO_ADMIN_PASSWORD") or TEST_ADMIN_PASSWORD


def _reset_dir() -> None:
    if OUT.exists() and not (OUT / MARKER).is_file():
        raise RuntimeError(f"Répertoire non marqué : {OUT}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / MARKER).write_text("tmdb-identify-b5\n", encoding="utf-8")
    db = OUT / "app.db"
    if db.is_file():
        db.unlink()


def _poster(suffix: str) -> str:
    return f"https://image.tmdb.org/t/p/w342/exemple-demo-affiche-{suffix}.jpg"


def _cand(tmdb_id: int, title: str, year: int | None, media_type: str, *, poster: str) -> dict:
    return {
        "tmdb_id": tmdb_id,
        "title": title,
        "year": year,
        "media_type": media_type,
        "poster_url": poster,
        "overview": "Synopsis démo.",
        "season_count": 2 if media_type == "series" else None,
        "episode_count": 12 if media_type == "series" else None,
        "runtime": 98 if media_type == "film" else None,
    }


def main() -> None:
    _reset_dir()
    settings = Settings(
        secret_key=_secret(),
        admin_username="admin",
        admin_password=_admin_password(),
        database_url=f"sqlite:///{OUT / 'app.db'}",
        data_dir=OUT / "data",
        config_dir=OUT / "config",
        disk_min_free_gb=0,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        client.get("/api/v1/health")
        db = app.state.session_factory()
        row = db.get(Setting, SETUP_KEY)
        if row is None:
            db.add(Setting(key=SETUP_KEY, value="1", is_secret=False, updated_at=NOW))
        else:
            row.value = "1"
        holder = Media(
            type="series",
            title="Exemple Porteur",
            year=2025,
            tmdb_id=101,
            followed=False,
            follow_origin="jellyfin_import",
            created_at=NOW,
        )
        db.add(holder)
        db.flush()
        rows = [
            (
                "series",
                "Exemple Veilleurs",
                2024,
                "pending",
                [
                    _cand(103, "Exemple Veilleurs", 2025, "series", poster=_poster("wide-demo-a")),
                    _cand(101, "Exemple Veilleurs", 2025, "series", poster=_poster("veilleurs-b")),
                ],
                4,
                12,
            ),
            (
                "film",
                "Exemple Cendres",
                None,
                "pending",
                [
                    _cand(201, "Exemple Cendres", 2021, "film", poster=_poster("cendres-a")),
                    _cand(202, "Exemple Cendres", 2016, "film", poster=_poster("cendres-b")),
                ],
                0,
                0,
            ),
            (
                "film",
                "Exemple Digue",
                2022,
                "pending",
                [_cand(301, "Exemple Digue", 2025, "film", poster=_poster("digue-a"))],
                0,
                0,
            ),
            ("series", "Exemple Atelier", 2025, "no_results", [], 2, 4),
            ("film", "Exemple Brume", 2025, "no_token", None, 0, 0),
            (
                "series",
                "Exemple Orage",
                2023,
                "ignored",
                [_cand(401, "Exemple Orage", 2023, "series", poster=_poster("orage-a"))],
                1,
                6,
            ),
            ("film", "Exemple Vide", 2023, None, [], 0, 0),
            (
                "film",
                "Exemple Sillon",
                2020,
                "pending",
                [_cand(501, "Exemple Sillons", 2020, "film", poster=_poster("sillon-a"))],
                0,
                0,
            ),
        ]
        ids: list[int] = []
        for media_type, title, year, status, candidates, watched, total in rows:
            media = Media(
                type=media_type,
                title=title,
                year=year,
                followed=False,
                follow_origin="jellyfin_import",
                tmdb_identify_status=status,
                tmdb_identify_candidates=candidates or None,
                created_at=NOW,
            )
            db.add(media)
            db.flush()
            ids.append(media.id)
            if media_type == "series" and total:
                for n in range(1, total + 1):
                    db.add(
                        MediaItem(
                            media_id=media.id,
                            season=1,
                            episode=n,
                            watched=n <= watched,
                            state="virtual",
                        )
                    )
        db.commit()
        db.close()

        (OUT / "seed-meta.json").write_text(
            json.dumps(
                {
                    "media_ids": ids,
                    "holder_media_id": holder.id,
                    "demo_dir": str(OUT),
                    "origin_filter": "tmdb_pending",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        count = len(ids)
    print(json.dumps({"ok": True, "dir": str(OUT), "count": count}))


if __name__ == "__main__":
    main()