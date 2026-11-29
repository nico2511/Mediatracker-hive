#!/usr/bin/env python3
"""Captures Santé › Activité (carte métro) en 1440 et 390 px avec passages fictifs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from mediatracker.api.app import create_app  # noqa: E402
from mediatracker.config import Settings  # noqa: E402
from mediatracker.db.migrate import run_migrations  # noqa: E402
from mediatracker.db.models import Setting  # noqa: E402
from mediatracker.metro.collection import set_collection_duration  # noqa: E402
from mediatracker.metro.graph import STATIONS  # noqa: E402
from mediatracker.metro.instrument_phase3 import UNMEASURABLE_STATIONS  # noqa: E402
from mediatracker.metro.instrument_registry import (  # noqa: E402
    INSTRUMENTED_STATIONS,
    NOT_INSTRUMENTED_STATIONS,
)
from mediatracker.metro.record import (  # noqa: E402
    flush_pass_buffer,
    load_pass_collection_flag,
    record_task_run,
    reset_metro_instrumentation_state,
)

ARTIFACTS = Path("/opt/cursor/artifacts")
OUT_COUNTS = ARTIFACTS / "metro-graph-counts.json"
OUT_INSTRUMENTATION = ARTIFACTS / "metro-instrumentation-counts.json"
NOW = datetime.now(timezone.utc)
DEFAULT_ADMIN = "Choix-Solide-42!"
DEFAULT_SECRET = "capture-metro-local-secret-key-32c"


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


def _seed_metro(factory) -> None:
    reset_metro_instrumentation_state()
    with factory() as db:
        set_collection_duration(db, "24h")
        db.merge(Setting(key="system.setup_completed", value="1", is_secret=False, updated_at=NOW))
        db.commit()
    load_pass_collection_flag(factory)
    samples = (
        ("RNG5", "C16", "ok", 1200, "download:701"),
        ("ADB1", "C06", "blocked", 900, "download:702"),
        ("DL1", "C06", "ok", 400, "download:703"),
        ("SRC3", "C25", "ok", 600, "download:704"),
        ("TMDB3", "C64", "ok", 500, "download:705"),
        ("JF2", "C55", "ok", 800, "download:706"),
    )
    for index, (station, edge_id, outcome, duration_ms, subject_ref) in enumerate(samples):
        started = NOW - timedelta(hours=23 - index * 3)
        finished = started + timedelta(milliseconds=duration_ms)
        record_task_run(
            station=station,
            trigger="event" if index % 2 == 0 else "schedule",
            outcome=outcome,
            duration_ms=duration_ms,
            edge_id=edge_id,
            subject_ref=subject_ref,
            blocked_by="ADB1:AUTH_BLOCKED" if outcome == "blocked" else None,
            started_at=started,
            finished_at=finished if outcome != "blocked" else None,
        )
    record_task_run(
        station="DL1",
        trigger="schedule",
        outcome="blocked",
        edge_id="C06",
        blocked_by="ADB1:AUTH_BLOCKED",
        subject_ref="download:block-live",
        started_at=NOW - timedelta(minutes=3),
        finished_at=None,
    )
    flush_pass_buffer(factory)


def main() -> None:
    admin_password = _env("MEDIATRACKER_CAPTURE_ADMIN_PASSWORD", DEFAULT_ADMIN)
    secret_key = _env("MEDIATRACKER_CAPTURE_SECRET_KEY", DEFAULT_SECRET)
    os.environ["SECRET_KEY"] = secret_key
    tmp = ROOT / ".capture-metro"
    if tmp.exists():
        import shutil

        shutil.rmtree(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    db_path = tmp / "app.db"
    settings = Settings(
        secret_key=secret_key,
        admin_password=admin_password,
        database_url=f"sqlite:///{db_path}",
        data_dir=tmp / "data",
        config_dir=tmp / "config",
        disk_min_free_gb=0,
    )
    run_migrations(settings.database_url)
    subprocess.run(["npm", "run", "build"], cwd=ROOT / "frontend", check=True)
    app = create_app(settings)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    baseline_instrumented = 45
    OUT_INSTRUMENTATION.write_text(
        json.dumps(
            {
                "total_stations": len(STATIONS),
                "before_pr461_merged": {
                    "instrumented": baseline_instrumented,
                    "not_instrumented": len(STATIONS) - baseline_instrumented,
                },
                "after_phase3": {
                    "instrumented": len(INSTRUMENTED_STATIONS),
                    "not_instrumented": len(NOT_INSTRUMENTED_STATIONS),
                    "unmeasurable": dict(UNMEASURABLE_STATIONS),
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    backend_port = int(os.environ.get("MEDIATRACKER_CAPTURE_PORT", "8101"))

    def _serve() -> None:
        uvicorn.run(app, host="127.0.0.1", port=backend_port, log_level="warning")

    threading.Thread(target=_serve, daemon=True).start()
    time.sleep(3)
    factory = app.state.session_factory
    _seed_metro(factory)
    time.sleep(0.6)
    base = f"http://127.0.0.1:{backend_port}"

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)

        def login(page, width: int):
            page.set_viewport_size({"width": width, "height": 1000})
            page.goto(f"{base}/login", wait_until="networkidle")
            page.get_by_label("Nom d'utilisateur").fill("admin")
            page.get_by_label("Mot de passe").fill(admin_password)
            page.get_by_role("button", name="Se connecter").click()
            page.wait_for_url(lambda url: "/login" not in url, timeout=15000)
            page.goto(f"{base}/sante", wait_until="domcontentloaded")
            page.get_by_test_id("health-tab-activite").click()
            page.wait_for_selector("[data-testid='health-activity']", timeout=15000)
            page.wait_for_timeout(600)

        def open_metro(page, path_query: str):
            page.goto(f"{base}/sante{path_query}", wait_until="domcontentloaded")
            page.get_by_test_id("health-tab-activite").click()
            page.wait_for_selector("[data-testid='health-activity']", timeout=15000)
            page.wait_for_timeout(600)

        def graph_counts(page) -> dict[str, int]:
            return page.evaluate(
                """async () => {
                  const res = await fetch('/api/v1/metro/graph', { credentials: 'include' });
                  const body = await res.json();
                  return {
                    stations: (body.stations || []).length,
                    edges: (body.edges || []).length,
                    station_count_visible: body.station_count_visible,
                    edge_count_visible: body.edge_count_visible,
                  };
                }"""
            )

        page = browser.new_page()
        login(page, 1440)
        counts = graph_counts(page)
        counts["before_pr_subset"] = {"stations": 33, "edges": 36}
        OUT_COUNTS.write_text(json.dumps(counts, indent=2), encoding="utf-8")

        open_metro(page, "?niveau=2&station=DL1")
        page.wait_for_timeout(700)
        page.locator("[data-testid='metro-plan-scroll']").screenshot(
            path=str(ARTIFACTS / "metro-niveau2-1440-default.png")
        )

        def _scroll_to_station(station_id: str) -> None:
            page.evaluate(
                """async (stationId) => {
                  const res = await fetch('/api/v1/metro/graph', { credentials: 'include' });
                  const body = await res.json();
                  const st = (body.stations || []).find((row) => row.id === stationId);
                  const el = document.querySelector('[data-testid="metro-plan-scroll"]');
                  if (!st || !el) return;
                  const zoomEl = document.querySelector('[data-testid="map-zoom-level"]');
                  const zoom = zoomEl ? Number(zoomEl.textContent) || 1 : 1;
                  el.scrollLeft = st.x * zoom - el.clientWidth / 2;
                  el.scrollTop = st.y * zoom - el.clientHeight / 2 + 36;
                }""",
                station_id,
            )

        _scroll_to_station("RNG1")
        page.wait_for_timeout(400)
        page.locator("[data-testid='metro-plan-scroll']").screenshot(
            path=str(ARTIFACTS / "metro-niveau2-1440-dense.png")
        )
        _scroll_to_station("RUC2")
        page.wait_for_timeout(400)
        page.locator("[data-testid='metro-plan-scroll']").screenshot(
            path=str(ARTIFACTS / "metro-niveau2-1440-ruche.png")
        )
        page.get_by_role("button", name="Ajuster").click()
        page.wait_for_timeout(400)
        page.locator("[data-testid='metro-plan-scroll']").screenshot(
            path=str(ARTIFACTS / "metro-niveau2-1440-ajuster.png")
        )
        # Compat PR : vue pleine page ajustée
        page.screenshot(path=str(ARTIFACTS / "metro-niveau2-1440.png"), full_page=True)

        for station_id, filename in (
            ("DL1", "metro-interieur-dl1-1440.png"),
            ("SRC3", "metro-interieur-src3-1440.png"),
            ("TMDB3", "metro-interieur-tmdb3-1440.png"),
        ):
            open_metro(page, f"?niveau=3&station={station_id}")
            page.wait_for_timeout(500)
            page.screenshot(path=str(ARTIFACTS / filename), full_page=True)

        open_metro(page, "?niveau=3&station=RNG5")
        page.wait_for_timeout(500)
        page.screenshot(path=str(ARTIFACTS / "metro-niveau3-1440.png"), full_page=True)

        mobile = browser.new_page()
        login(mobile, 390)
        open_metro(mobile, "?niveau=2")
        mobile.wait_for_timeout(500)
        mobile.screenshot(path=str(ARTIFACTS / "metro-niveau2-390.png"), full_page=True)
        mobile.goto(f"{base}/sante/interieur/SRC3", wait_until="domcontentloaded")
        mobile.wait_for_timeout(800)
        mobile.screenshot(path=str(ARTIFACTS / "metro-interieur-src3-390.png"), full_page=True)
        mobile.goto(f"{base}/sante/station/DL1", wait_until="domcontentloaded")
        mobile.wait_for_timeout(800)
        mobile.screenshot(path=str(ARTIFACTS / "metro-station-390.png"), full_page=True)
        browser.close()


if __name__ == "__main__":
    main()