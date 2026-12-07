#!/usr/bin/env python3
"""Jeu de données fictif pour captures PR doublons (titres inventés)."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))

from tests.fastapi_otel_testclient_compat import patch_fastapi_otel_log_compat  # noqa: E402

patch_fastapi_otel_log_compat()

from fastapi.testclient import TestClient  # noqa: E402
from tests.conftest import csrf, login  # noqa: E402

from mediatracker.api.app import create_app  # noqa: E402
from mediatracker.config import Settings  # noqa: E402
from mediatracker.db.models import Media, MediaItem, Setting  # noqa: E402

NOW = datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc)
OUT = Path(os.environ.get("MEDIA_DUPLICATES_B5_DEMO_DIR", f"/tmp/media-duplicates-b5-{os.getpid()}"))
MARKER = ".media_duplicates_b5_demo"
SETUP_KEY = "system.setup_completed"


def _secret() -> str:
    key = os.environ.get("MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not key:
        raise RuntimeError("MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY ou SECRET_KEY requis.")
    return key


def _admin_password() -> str:
    password = os.environ.get("MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD")
    if not password:
        raise RuntimeError("MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD requis pour le seed de démo.")
    return password


def main() -> None:
    if OUT.exists() and not (OUT / MARKER).is_file():
        raise RuntimeError(f"Répertoire non marqué : {OUT}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / MARKER).write_text("media-duplicates-b5\n", encoding="utf-8")
    db_path = OUT / "app.db"
    if db_path.is_file():
        db_path.unlink()

    settings = Settings(
        secret_key=_secret(),
        admin_username="admin",
        admin_password=_admin_password(),
        database_url=f"sqlite:///{db_path}",
        data_dir=OUT / "data",
        config_dir=OUT / "config",
        disk_min_free_gb=0,
    )
    app = create_app(settings)
    compare_left = 0
    compare_right = 0
    with TestClient(app) as client:
        client.get("/api/v1/health")
        db = app.state.session_factory()
        try:
            row = db.get(Setting, SETUP_KEY)
            if row is None:
                db.add(Setting(key=SETUP_KEY, value="1", is_secret=False, updated_at=NOW))
            else:
                row.value = "1"
            a = Media(
                type="film",
                title="Atelier Lumen",
                year=2020,
                tmdb_id=880001,
                followed=True,
                follow_origin="user",
                created_at=NOW,
            )
            b = Media(
                type="film",
                title="Atelier Lumen (bis)",
                year=2020,
                tmdb_id=880001,
                followed=True,
                follow_origin="jellyfin_import",
                created_at=NOW,
            )
            c = Media(
                type="series",
                title="Halcyon Quai",
                year=2019,
                tmdb_id=None,
                followed=False,
                follow_origin="identification",
                created_at=NOW,
            )
            d = Media(
                type="series",
                title="Halcyon Quai",
                year=2019,
                tmdb_id=880002,
                followed=True,
                follow_origin="user",
                created_at=NOW,
            )
            db.add_all([a, b, c, d])
            db.flush()
            compare_left = a.id
            compare_right = b.id
            db.add(
                MediaItem(
                    media_id=b.id,
                    title="Fichier fictif bis",
                    season=None,
                    episode=None,
                    file_path=str(OUT / "data" / "fictif-bis.mkv"),
                    watched=True,
                )
            )
            db.commit()
            keeper_id = a.id
            loser_id = b.id
        finally:
            db.close()
        if os.environ.get("MEDIA_DUPLICATES_B5_SEED_TRASH") == "1":
            login(client)
            trash = client.post(
                "/api/v1/media/duplicates/trash",
                json={"keeper_id": keeper_id, "loser_id": loser_id, "confirm": "TRASH"},
                headers=csrf(client),
            )
            if trash.status_code != 200:
                raise RuntimeError(f"seed trash failed: {trash.status_code} {trash.text}")

    import json

    meta = {
        "compare_left": compare_left,
        "compare_right": compare_right,
        "demo_dir": str(OUT),
    }
    (OUT / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (OUT / "seed-meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(f"seed ok {OUT}")


if __name__ == "__main__":
    main()