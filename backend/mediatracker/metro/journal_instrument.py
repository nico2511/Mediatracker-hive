"""Passages task_run alignés sur les événements journal (même transaction)."""

from __future__ import annotations

from typing import Any

from mediatracker.db.models import Event
from mediatracker.metro.instrument_extensions import instrument_sui1_follow
from mediatracker.metro.instrument_phase3 import instrument_dl2_aria2_send, instrument_hive_station
from mediatracker.metro.record import safe_instrument

_JOURNAL_STATION_HOOKS: frozenset[str] = frozenset(
    {
        "hive.fingerprint.started",
        "media.followed",
        "download.queued",
    }
)


def maybe_instrument_journal_event(event: Event) -> None:
    if event.type not in _JOURNAL_STATION_HOOKS:
        return
    if event.type == "hive.fingerprint.started":
        safe_instrument(instrument_hive_station, "RUC1", did_work=True, trigger="event")
        return
    if event.type == "media.followed":
        media_id = event.media_id
        if media_id is not None:
            safe_instrument(instrument_sui1_follow, media_id=int(media_id))
        return
    if event.type == "download.queued":
        payload: dict[str, Any] = event.payload if isinstance(event.payload, dict) else {}
        download_id = payload.get("download_id")
        if download_id is None:
            return
        safe_instrument(
            instrument_dl2_aria2_send,
            download_id=int(download_id),
            media_id=int(event.media_id) if event.media_id is not None else None,
        )