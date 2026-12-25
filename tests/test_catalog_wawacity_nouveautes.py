"""Réglage catalogue Wawacity, worker et anti-spam d'actualisation manuelle."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

from tests.conftest import csrf, login

from mediatracker.core.catalog import (
    RefreshReport,
    catalog_wawacity_enabled,
    manual_refresh_cooldown_state,
    maybe_refresh_catalog,
    record_manual_catalog_refresh,
)
from mediatracker.db.models import Setting
from mediatracker.providers.base import ReleaseListing
from mediatracker.providers.sources.loading import sources_for_catalog

NOW = datetime(2026, 10, 11, 12, 0, tzinfo=timezone.utc)


def _db(app):
    return app.state.session_factory()


def _bearer(client, scopes: list[str], name: str) -> dict[str, str]:
    created = client.post(
        "/api/v1/tokens",
        json={"name": name, "scopes": scopes},
        headers=csrf(client),
    )
    assert created.status_code == 201, created.text
    return {"Authorization": f"Bearer {created.json()['token']}"}


def test_settings_api_exposes_catalog_wawacity_enabled(client, app):
    login(client)
    response = client.get("/api/v1/settings", headers=csrf(client))
    assert response.status_code == 200
    keys = {row["key"] for row in response.json()["settings"]}
    assert "catalog_wawacity_enabled" in keys
    row = next(item for item in response.json()["settings"] if item["key"] == "catalog_wawacity_enabled")
    assert row["value"] is True


def test_catalog_wawacity_disabled_skips_worker_and_manual_sources(client, app, monkeypatch):
    login(client)
    patch = client.patch(
        "/api/v1/settings",
        json={"values": {"catalog_wawacity_enabled": False}},
        headers=csrf(client),
    )
    assert patch.status_code == 200, patch.text

    called = {"refresh": 0}

    def _boom(*_args, **_kwargs):
        called["refresh"] += 1
        return None

    monkeypatch.setattr("mediatracker.core.catalog.refresh_catalog", _boom)

    db = _db(app)
    settings = app.state.settings
    try:
        assert not catalog_wawacity_enabled(db, settings)
        assert maybe_refresh_catalog(db, settings, now=NOW) is None
        assert called["refresh"] == 0
        assert sources_for_catalog(db, settings) == []
    finally:
        db.close()


def test_manual_refresh_cooldown_on_post(client, app, monkeypatch):
    login(client)

    feed = MagicMock()
    feed.capabilities = frozenset({"latest"})
    feed.latest_releases = lambda _media_type: []
    feed.close = lambda: None
    monkeypatch.setattr(
        "mediatracker.api.v1.catalog.sources_for_catalog",
        lambda *_args: [(1, "wawacity", feed)],
    )

    def _report(*_args, **_kwargs):
        return RefreshReport(0, 0, 0, 0, False, None, NOW, NOW)

    monkeypatch.setattr("mediatracker.api.v1.catalog.refresh_catalog", _report)

    first = client.post("/api/v1/catalog/refresh", headers=csrf(client))
    assert first.status_code == 200, first.text

    second = client.post("/api/v1/catalog/refresh", headers=csrf(client))
    assert second.status_code == 429, second.text
    body = second.json()
    assert "dans" in body["detail"]
    assert body.get("cooldown_remaining_seconds", 0) > 0 or "cooldown_remaining_seconds" in body


def test_catalog_status_reports_manual_cooldown(client, app):
    login(client)
    moment = datetime.now(timezone.utc)
    db = _db(app)
    try:
        record_manual_catalog_refresh(db, moment)
        db.commit()
        next_at, remaining = manual_refresh_cooldown_state(db, app.state.settings, moment)
        assert next_at is not None
        assert remaining > 0
    finally:
        db.close()

    status = client.get("/api/v1/catalog/status", headers=csrf(client))
    assert status.status_code == 200
    payload = status.json()
    assert payload["cooldown_remaining_seconds"] > 0
    assert payload["next_manual_refresh_at"] is not None
    assert payload["wawacity_enabled"] is True


def test_refresh_rejected_when_wawacity_disabled(client, app):
    login(client)
    patch = client.patch(
        "/api/v1/settings",
        json={"values": {"catalog_wawacity_enabled": False}},
        headers=csrf(client),
    )
    assert patch.status_code == 200
    response = client.post("/api/v1/catalog/refresh", headers=csrf(client))
    assert response.status_code == 422, response.text
    assert "désactivées" in response.json()["detail"]


def test_ha_refresh_rejected_when_wawacity_disabled(client, app):
    login(client)
    patch = client.patch(
        "/api/v1/settings",
        json={"values": {"catalog_wawacity_enabled": False}},
        headers=csrf(client),
    )
    assert patch.status_code == 200
    write_headers = _bearer(client, ["write"], "ha-wawa-off")
    response = client.post("/api/v1/ha/actions/refresh-catalog", headers=write_headers)
    assert response.status_code == 422, response.text
    assert "désactivées" in response.json()["detail"]


def test_manual_refresh_uses_short_cooldown_when_configured(client, app, monkeypatch):
    login(client)
    db = _db(app)
    try:
        row = db.get(Setting, "catalog_manual_refresh_cooldown_seconds")
        if row is None:
            db.add(
                Setting(
                    key="catalog_manual_refresh_cooldown_seconds",
                    value="1",
                    is_secret=False,
                    updated_at=NOW,
                )
            )
        else:
            row.value = "1"
        db.commit()
    finally:
        db.close()

    feed = MagicMock()
    feed.capabilities = frozenset({"latest"})
    feed.latest_releases = lambda _media_type: [
        ReleaseListing(
            title="Atelier Fiction",
            year=2020,
            media_type="film",
            quality="HD",
            language="VFF",
            url="https://wawa.test/film/atelier-fiction",
            ref="https://wawa.test/film/atelier-fiction",
        )
    ]
    feed.close = lambda: None
    monkeypatch.setattr(
        "mediatracker.api.v1.catalog.sources_for_catalog",
        lambda *_args: [(1, "wawacity", feed)],
    )

    def _report(*_args, **_kwargs):
        return RefreshReport(0, 0, 0, 0, False, None, NOW, NOW)

    monkeypatch.setattr("mediatracker.api.v1.catalog.refresh_catalog", _report)

    first = client.post("/api/v1/catalog/refresh", headers=csrf(client))
    assert first.status_code == 200, first.text
    second = client.post("/api/v1/catalog/refresh", headers=csrf(client))
    assert second.status_code == 429