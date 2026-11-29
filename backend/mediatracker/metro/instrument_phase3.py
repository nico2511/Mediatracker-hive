"""Branchements métro phase 3 (stations restantes) — sans modifier instrument.py PR1."""

from __future__ import annotations

from mediatracker.metro.graph import edge_between
from mediatracker.metro.record import (
    clear_blocked,
    is_pass_collection_active,
    record_blocked_continuous,
    record_pass_idle_change,
    record_task_run,
)

_MIN_MS = 3

# DL3 : pas de cycle de vie observable côté app (processus externe).
UNMEASURABLE_STATIONS: dict[str, str] = {
    "DL3": (
        "Le démon aria2 est externe à MediaTracker ; seuls l'envoi RPC (DL2) "
        "et le websocket (DL4) sont observables sans confondre santé RPC et démarrage démon."
    ),
}

_LINKS_SOURCES = frozenset({"wawacity", "multi", "cinepulse", "ygg"})
_EPISODE_SOURCES = frozenset({"torrentio", "comet", "stremio", "stremio_addons", "episode"})


def phase3_schedule(
    station: str,
    *,
    did_work: bool,
    trigger: str = "schedule",
    duration_ms: int | None = None,
    subject_ref: str | None = None,
    media_id: int | None = None,
    parent_edge_from: str | None = None,
    outcome: str | None = None,
) -> None:
    if not is_pass_collection_active():
        return
    edge_id = edge_between(parent_edge_from, station) if parent_edge_from else None
    if did_work:
        record_task_run(
            station=station,
            trigger=trigger,
            outcome=outcome or "ok",
            duration_ms=duration_ms,
            subject_ref=subject_ref,
            media_id=media_id,
            edge_id=edge_id,
        )
    else:
        record_pass_idle_change(
            station=station,
            state_key="idle",
            outcome=outcome or "nothing",
            trigger=trigger,
            dedupe_same_state=True,
        )


def instrument_dl2_aria2_send(*, download_id: int, media_id: int | None) -> None:
    if not is_pass_collection_active():
        return
    record_task_run(
        station="DL2",
        trigger="event",
        outcome="ok",
        subject_ref=f"download:{download_id}",
        media_id=media_id,
        edge_id=edge_between("DL2", "DL3", "declenche"),
    )


def instrument_dl4_websocket(*, connected: bool, notified: bool = False) -> None:
    if not is_pass_collection_active():
        return
    if notified:
        record_task_run(station="DL4", trigger="event", outcome="ok", edge_id=edge_between("DL4", "SOC2", "declenche"))
        return
    phase3_schedule("DL4", did_work=connected, trigger="schedule", parent_edge_from="DL4")


def instrument_dl6_queue_blocked(*, blocked: bool) -> None:
    if not is_pass_collection_active():
        return
    if blocked:
        record_task_run(station="DL6", trigger="event", outcome="blocked")
    else:
        record_pass_idle_change(
            station="DL6",
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=True,
        )


def instrument_orchestration_sources(*, sources: set[str], fallback_used: bool, had_report: bool) -> None:
    if not is_pass_collection_active():
        return
    phase3_schedule("SRC3", did_work=had_report, trigger="schedule", parent_edge_from="SRC3")
    for source in sources:
        station: str | None = None
        if source == "hive":
            station = "SRC6"
        elif source in _EPISODE_SOURCES:
            station = "SRC5"
        elif source in _LINKS_SOURCES:
            station = "SRC4"
        if station:
            phase3_schedule(station, did_work=True, trigger="schedule")
    if fallback_used:
        phase3_schedule("SRC7", did_work=True, trigger="schedule")


def instrument_rng_step(station: str, *, did_work: bool, download_id: int | None = None) -> None:
    subject = f"download:{download_id}" if download_id is not None else None
    phase3_schedule(station, did_work=did_work, trigger="event", subject_ref=subject)


def instrument_corbeille(station: str, *, did_work: bool, trigger: str = "schedule") -> None:
    phase3_schedule(station, did_work=did_work, trigger=trigger)


def instrument_hive_station(station: str, *, did_work: bool, trigger: str = "schedule") -> None:
    phase3_schedule(station, did_work=did_work, trigger=trigger)


def instrument_soc3_gate(*, active: bool) -> None:
    if not is_pass_collection_active():
        return
    if active:
        record_blocked_continuous(
            station="SOC3",
            blocked_by="SOC3:maintenance",
            cause="Porte maintenance active",
            edge_id=edge_between("SOC3", "SOC1", "bloque"),
        )
    else:
        clear_blocked("SOC3", "SOC3:maintenance")


def instrument_soc7_contention(*, locked: bool, label: str | None = None) -> None:
    if not is_pass_collection_active():
        return
    if locked:
        record_blocked_continuous(
            station="SOC7",
            blocked_by="SOC7:locked",
            cause=label or "Base occupée",
            edge_id=edge_between("SOC7", "SOC1", "bloque"),
        )
    else:
        clear_blocked("SOC7", "SOC7:locked")


def instrument_not1_journal(*, wrote: bool) -> None:
    phase3_schedule("NOT1", did_work=wrote, trigger="event")


def instrument_not3_delivery(*, calls: int) -> None:
    phase3_schedule("NOT3", did_work=calls > 0, trigger="schedule", duration_ms=max(calls, _MIN_MS) if calls else None)


def instrument_not5_ha_action(*, action: str) -> None:
    if not is_pass_collection_active():
        return
    record_task_run(station="NOT5", trigger="event", outcome="ok", cause=action[:120])


def instrument_jf3_webhook(*, items: int) -> None:
    phase3_schedule("JF3", did_work=items > 0, trigger="event", duration_ms=max(items, _MIN_MS) if items else None)


def instrument_jf6_history_import(*, started: bool) -> None:
    phase3_schedule("JF6", did_work=started, trigger="event")


PHASE3_INSTRUMENTED_STATIONS: frozenset[str] = frozenset(
    {
        "SRC3",
        "SRC4",
        "SRC5",
        "SRC6",
        "SRC7",
        "SUI5",
        "DL2",
        "DL4",
        "DL6",
        "RNG2",
        "RNG3",
        "RNG4",
        "RNG6",
        "BIB1",
        "BIB4",
        "BIB5",
        "BIB6",
        "JF3",
        "JF6",
        "RUC1",
        "RUC4",
        "RUC6",
        "RUC7",
        "RUC8",
        "RUC9",
        "RUC10",
        "RUC11",
        "RUC12",
        "RUC13",
        "CRB1",
        "CRB3",
        "CRB4",
        "CRB5",
        "CRB6",
        "NOT1",
        "NOT3",
        "NOT5",
        "SOC3",
        "SOC7",
    }
)