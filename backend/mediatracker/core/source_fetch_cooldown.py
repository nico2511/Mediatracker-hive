"""Per-source fetch cooldown after challenge / rate-limit responses."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

from mediatracker.providers.base import SourceFetchError

_LOCK = threading.Lock()
_COOLDOWN_UNTIL: dict[str, datetime] = {}
_DEFAULT_COOLDOWN = timedelta(minutes=15)


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


def mark_source_cooldown(source: str, now: datetime, *, delta: timedelta | None = None) -> None:
    until = _aware(now) + (delta or _DEFAULT_COOLDOWN)
    with _LOCK:
        prior = _COOLDOWN_UNTIL.get(source)
        if prior is None or until > prior:
            _COOLDOWN_UNTIL[source] = until


def source_in_cooldown(source: str, now: datetime) -> bool:
    with _LOCK:
        until = _COOLDOWN_UNTIL.get(source)
    if until is None:
        return False
    return _aware(now) < _aware(until)


def apply_fetch_error_cooldown(source: str, exc: SourceFetchError, now: datetime) -> None:
    if exc.code == "RATE_LIMIT" or exc.challenge or (exc.retryable and exc.code in {"THROTTLED", "TOO_MANY_REQUESTS"}):
        mark_source_cooldown(source, now)


def reset_source_cooldowns() -> None:
    with _LOCK:
        _COOLDOWN_UNTIL.clear()