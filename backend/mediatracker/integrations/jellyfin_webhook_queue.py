"""In-memory coalescing queue for Jellyfin webhook plugin bursts."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from mediatracker.db.session import session_scope
from mediatracker.integrations.jellyfin import JellyfinError, carry_forward_webhook_favorite, parse_webhook
from mediatracker.integrations.jellyfin_sync import (
    _webhook_item_id,
    apply_webhook_payloads,
    coalesce_webhook_payloads,
    payload_schedules_identity,
    prepare_jellyfin_webhook_batch,
    webhook_coalesce_key,
    webhook_secret,
)

if TYPE_CHECKING:
    from fastapi import FastAPI

logger = logging.getLogger(__name__)
_SECRET_CACHE_TTL = timedelta(minutes=1)
_MAX_ELEMENT_RETRIES = 3


@dataclass
class _Queued:
    coalesce_key: str
    payload: dict
    retries: int = 0


@dataclass
class _DeferredQueryToken:
    token: str
    moment: datetime


class JellyfinWebhookQueue:
    def __init__(
        self,
        delay_seconds: float,
        *,
        max_delay_seconds: float,
        max_payloads: int,
    ) -> None:
        self._delay = max(0.0, float(delay_seconds))
        self._max_delay = max(0.0, float(max_delay_seconds))
        self._max_payloads = max(1, int(max_payloads))
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._fifo: list[_Queued] = []
        self._first_enqueued_at: datetime | None = None
        self._no_id_seq = 0
        self._secret_cache: tuple[str, datetime] | None = None
        self._deferred_query: _DeferredQueryToken | None = None
        self._manual_flush_only = False
        self.flush_count = 0

    def configure_delay(self, delay_seconds: float) -> None:
        self._delay = max(0.0, float(delay_seconds))

    def configure_manual_flush_only(self, enabled: bool = True) -> None:
        self._manual_flush_only = enabled

    def configure_limits(self, *, max_delay_seconds: float | None = None, max_payloads: int | None = None) -> None:
        if max_delay_seconds is not None:
            self._max_delay = max(0.0, float(max_delay_seconds))
        if max_payloads is not None:
            self._max_payloads = max(1, int(max_payloads))

    def expected_secret(self, app: FastAPI, db) -> str:
        moment = datetime.now(timezone.utc)
        cached = self._secret_cache
        if cached is not None and moment - cached[1] < _SECRET_CACHE_TTL:
            return cached[0]
        secret = webhook_secret(db, app.state.settings)
        self._secret_cache = (secret, moment)
        return secret

    def invalidate_secret_cache(self) -> None:
        self._secret_cache = None

    def cancel_timer(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def note_query_token_usage(self, token: str, moment: datetime) -> None:
        self._deferred_query = _DeferredQueryToken(token=token, moment=moment)

    def enqueue(self, app: FastAPI, payload: dict, moment: datetime) -> tuple[int, bool]:
        flush_now = False
        with self._lock:
            item_id = _webhook_item_id(payload)
            if item_id:
                coalesce_key = webhook_coalesce_key(payload)
            else:
                self._no_id_seq += 1
                coalesce_key = webhook_coalesce_key(payload, unique_suffix=f"noid:{self._no_id_seq}")
            entry = _Queued(coalesce_key=coalesce_key, payload=payload)
            if not self._fifo:
                self._first_enqueued_at = moment
            self._fifo.append(entry)
            if self._delay <= 0 or len(self._fifo) >= self._max_payloads:
                flush_now = True
            elif self._manual_flush_only:
                flush_now = self._timer_delay_seconds() <= 0
            elif self._arm_timer_locked(app):
                flush_now = True
        if flush_now:
            return self.flush(app)
        return 0, payload_schedules_identity(payload)

    def _arm_timer_locked(self, app: FastAPI) -> bool:
        """Arm debounce timer. Return True when the délai maximal est dépassé."""
        if self._delay <= 0:
            return True
        wait = self._timer_delay_seconds()
        if wait <= 0:
            return True
        if self._timer is not None:
            self._timer.cancel()
        self._timer = threading.Timer(wait, lambda: self._timer_flush(app))
        self._timer.daemon = True
        self._timer.start()
        return False

    def _timer_flush(self, app: FastAPI) -> None:
        try:
            self.flush(app)
        except Exception:
            logger.exception("Timer webhook Jellyfin : vidage échoué.")

    def _timer_delay_seconds(self) -> float:
        moment = datetime.now(timezone.utc)
        if self._first_enqueued_at is None:
            return self._delay
        elapsed = (moment - self._first_enqueued_at).total_seconds()
        remaining_cap = self._max_delay - elapsed
        if remaining_cap <= 0:
            return 0.0
        return min(self._delay, remaining_cap)

    def flush(self, app: FastAPI) -> tuple[int, bool]:
        with self._lock:
            entries = list(self._fifo)
            self._fifo.clear()
            self._first_enqueued_at = None
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            deferred_query = self._deferred_query
            self._deferred_query = None
        if not entries:
            if deferred_query is not None:
                with self._lock:
                    self._deferred_query = deferred_query
            return 0, False
        self.flush_count += 1
        coalesced_entries = self._coalesce_entries(entries)
        moment = datetime.now(timezone.utc)
        factory = app.state.session_factory
        settings = app.state.settings
        updated = 0
        scheduled = any(payload_schedules_identity(row.payload) for row in coalesced_entries)
        requeue: list[_Queued] = []
        try:
            with session_scope(factory) as db:
                if deferred_query is not None:
                    from mediatracker.integrations.jellyfin_webhook_auth import note_webhook_query_token_usage

                    note_webhook_query_token_usage(db, deferred_query.token, deferred_query.moment)
                batch_watches = []
                for payload in coalesce_webhook_payloads([row.payload for row in coalesced_entries]):
                    watch = parse_webhook(payload)
                    if watch is not None:
                        batch_watches.append(watch)
                batch_ctx = None
                try:
                    batch_ctx = prepare_jellyfin_webhook_batch(db, settings, batch_watches, moment)
                except JellyfinError:
                    logger.exception("Webhook Jellyfin : serveur injoignable pour le lot.")
                    for entry in coalesced_entries:
                        if entry.retries < _MAX_ELEMENT_RETRIES:
                            entry.retries += 1
                            requeue.append(entry)
                else:
                    try:
                        for entry in coalesced_entries:
                            try:
                                with db.begin_nested():
                                    changed, entry_scheduled = apply_webhook_payloads(
                                        db,
                                        settings,
                                        [entry.payload],
                                        moment,
                                        batch_ctx=batch_ctx,
                                    )
                                    updated += changed
                                    scheduled = scheduled or entry_scheduled
                            except Exception:
                                logger.exception(
                                    "Webhook Jellyfin : échec sur %s (tentative %s).",
                                    entry.coalesce_key,
                                    entry.retries + 1,
                                )
                                if entry.retries < _MAX_ELEMENT_RETRIES:
                                    entry.retries += 1
                                    requeue.append(entry)
                    finally:
                        if batch_ctx is not None and batch_ctx.owns_client and batch_ctx.client is not None:
                            batch_ctx.client.close()
                from mediatracker.core.worker_wake import REASON_API_JELLYFIN, wake_worker

                wake_worker(db, settings, REASON_API_JELLYFIN, commit=False)
                db.commit()
        except Exception:
            logger.exception("Échec du traitement groupé des webhooks Jellyfin.")
            with self._lock:
                self._fifo = entries + self._fifo
                if self._first_enqueued_at is None:
                    self._first_enqueued_at = moment
                if deferred_query is not None:
                    self._deferred_query = deferred_query
            raise
        if requeue:
            with self._lock:
                for entry in reversed(requeue):
                    self._fifo.insert(0, entry)
                if self._first_enqueued_at is None:
                    self._first_enqueued_at = moment
                self._arm_timer_locked(app)
        return updated, scheduled

    @staticmethod
    def _coalesce_entries(entries: list[_Queued]) -> list[_Queued]:
        last_by_key: dict[str, _Queued] = {}
        last_pos: dict[str, int] = {}
        for index, entry in enumerate(entries):
            if entry.coalesce_key in last_by_key:
                prev = last_by_key[entry.coalesce_key]
                payload = carry_forward_webhook_favorite(entry.payload, prev.payload)
                entry = _Queued(coalesce_key=entry.coalesce_key, payload=payload, retries=entry.retries)
            last_by_key[entry.coalesce_key] = entry
            last_pos[entry.coalesce_key] = index
        ordered = sorted(last_by_key.keys(), key=lambda key: last_pos[key])
        return [last_by_key[key] for key in ordered]

    def drain(self, app: FastAPI) -> None:
        """Flush pending events (process shutdown)."""
        try:
            while True:
                with self._lock:
                    pending = bool(self._fifo)
                if not pending:
                    break
                self.flush(app)
        except Exception:
            logger.exception("Vidage de la file webhook Jellyfin incomplet à l'arrêt.")


def bind_jellyfin_webhook_queue(app: FastAPI) -> JellyfinWebhookQueue:
    settings = app.state.settings
    queue = JellyfinWebhookQueue(
        float(getattr(settings, "jellyfin_webhook_batch_delay_seconds", 3.0)),
        max_delay_seconds=float(getattr(settings, "jellyfin_webhook_batch_max_delay_seconds", 15.0)),
        max_payloads=int(getattr(settings, "jellyfin_webhook_batch_max_payloads", 200)),
    )
    app.state.jellyfin_webhook_queue = queue
    return queue


def get_jellyfin_webhook_queue(app: FastAPI) -> JellyfinWebhookQueue:
    queue = getattr(app.state, "jellyfin_webhook_queue", None)
    if queue is None:
        return bind_jellyfin_webhook_queue(app)
    return queue
