"""Branchements métro complémentaires (PR2) — sans modifier instrument.py PR1."""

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
WORKER_SLOW_STEP_MS = 500


def worker_step_result_indicates_work(result: object) -> bool:
    """Interprète la valeur renvoyée par une étape worker (int, bool, rapport, None)."""
    if isinstance(result, bool):
        return result
    if isinstance(result, int):
        return result != 0
    if result is None:
        return False
    return True

# Étapes worker nommées → station (hors libellés déjà instrumentés dans jellyfin_sync / account_hourly).
WORKER_LABEL_TO_STATION: dict[str, str] = {
    "Réconciliation aria2": "DL7",
    "Pipeline": "DL5",
    "Scan bibliothèque": "BIB2",
    "Synchro Jellyfin": "JF2",
    "Alignement Jellyfin": "JF4",
    "Hive catalogue": "RUC2",
    "Hive gossip": "RUC3",
    "Push Jellyfin": "JF5",
    "Hive signaux cherche (rattrapage)": "RUC5",
    "Catalogue": "TMDB1",
    "Sorties numériques": "TMDB2",
    "Liens morts": "SRC10",
    "Saisons": "TMDB3",
    "Maintenance": "CRB2",
    "Purge événements": "NOT6",
    "Purge changements sources": "SRC9",
    "Observations sources": "SRC9",
    "Notifications": "NOT2",
    "Sauvegarde": "SOC4",
    "Purge cache TMDB": "TMDB4",
    "SQLite": "SOC5",
    "Historique métriques": "SOC6",
    "Métriques worker": "SOC6",
    "Métriques worker (tampon)": "SOC6",
    "Purge passages réseau": "NOT6",
}

WORKER_STEP_STATIONS: frozenset[str] = frozenset(WORKER_LABEL_TO_STATION.values())

# Stations couvertes par les hooks de ce module (hors PR1 et WORKER_STEP).
EXTENSION_INSTRUMENTED_STATIONS: frozenset[str] = frozenset(
    {
        "ADB1",
        "ADB4",
        "DL8",
        "DL9",
        "DL10",
        "SUI1",
        "SUI2",
        "SUI7",
        "NOT4",
        "BIB3",
        "SRC2",
        "SOC2",
    }
)


def instrument_worker_labeled_step(
    label: str,
    duration_ms: int,
    *,
    failed: bool = False,
    did_work: bool = True,
) -> None:
    station = WORKER_LABEL_TO_STATION.get(label)
    if station is None or not is_pass_collection_active():
        return
    slow_idle = not failed and not did_work and duration_ms >= WORKER_SLOW_STEP_MS
    if failed:
        record_task_run(
            station=station,
            trigger="schedule",
            outcome="error",
            duration_ms=max(duration_ms, _MIN_MS),
        )
        return
    if not did_work and not slow_idle:
        record_pass_idle_change(
            station=station,
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=False,
        )
        return
    if did_work and duration_ms < _MIN_MS:
        record_pass_idle_change(
            station=station,
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=False,
        )
        return
    record_task_run(
        station=station,
        trigger="schedule",
        outcome="ok" if did_work else "nothing",
        duration_ms=max(duration_ms, _MIN_MS),
    )


def instrument_pipeline_pass_tail(
    *,
    paused: bool,
    held: bool,
    disk_low: bool,
    active_polls: int,
    purge_ran: bool,
) -> None:
    if not is_pass_collection_active():
        return
    if paused:
        record_task_run(station="ADB1", trigger="schedule", outcome="blocked")
    else:
        record_pass_idle_change(
            station="ADB1",
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=True,
        )
    if disk_low:
        record_blocked_continuous(
            station="DL8",
            blocked_by="DL8:disk_low",
            cause="Espace disque insuffisant",
            edge_id=edge_between("DL8", "DL1", "bloque"),
        )
    else:
        clear_blocked("DL8", "DL8:disk_low")
    if held:
        record_blocked_continuous(
            station="DL9",
            blocked_by="DL9:held",
            cause="Téléchargements en pause",
            edge_id=edge_between("DL9", "DL1", "bloque"),
        )
    else:
        clear_blocked("DL9", "DL9:held")
    if active_polls > 0:
        record_task_run(
            station="DL5",
            trigger="schedule",
            outcome="ok",
            duration_ms=max(active_polls, _MIN_MS),
        )
    else:
        record_pass_idle_change(
            station="DL5",
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=False,
        )
    if purge_ran:
        record_task_run(station="ADB4", trigger="schedule", outcome="ok")


def instrument_dl10_incomplete_cleanup(*, removed: int) -> None:
    if not is_pass_collection_active():
        return
    if removed > 0:
        record_task_run(station="DL10", trigger="schedule", outcome="ok", duration_ms=max(removed, _MIN_MS))
    else:
        record_pass_idle_change(
            station="DL10",
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=False,
        )


def instrument_sui1_follow(*, media_id: int) -> None:
    if not is_pass_collection_active():
        return
    record_task_run(
        station="SUI1",
        trigger="event",
        outcome="ok",
        subject_ref=f"media:{media_id}",
        media_id=media_id,
        edge_id=edge_between("SUI1", "SRC1", "alimente"),
    )


def instrument_sui2_unfollow(*, media_id: int) -> None:
    if not is_pass_collection_active():
        return
    record_task_run(
        station="SUI2",
        trigger="event",
        outcome="ok",
        subject_ref=f"media:{media_id}",
        media_id=media_id,
        edge_id=edge_between("SUI2", "SUI7", "alimente"),
    )


def instrument_bib3_volume_guard(*, blocked: bool) -> None:
    if not is_pass_collection_active():
        return
    if blocked:
        record_blocked_continuous(
            station="BIB3",
            blocked_by="BIB3:mass_absence",
            cause="Garde volume bibliothèque",
            edge_id=edge_between("BIB3", "SRC1", "bloque"),
        )
    else:
        clear_blocked("BIB3", "BIB3:mass_absence")


def instrument_src2_forced_poll(*, forced: bool) -> None:
    if not is_pass_collection_active():
        return
    if forced:
        record_task_run(station="SRC2", trigger="event", outcome="ok")
    else:
        record_pass_idle_change(
            station="SRC2",
            state_key="idle",
            outcome="nothing",
            trigger="schedule",
            dedupe_same_state=False,
        )


def instrument_passive_read(station: str) -> None:
    """Stations calculées à la lecture (sans tâche dédiée) : trace « rien à faire » dédupliquée."""
    if not is_pass_collection_active():
        return
    record_pass_idle_change(
        station=station,
        state_key="read",
        outcome="nothing",
        trigger="event",
        dedupe_same_state=True,
    )


def instrument_worker_sleep(*, duration_ms: int) -> None:
    if not is_pass_collection_active():
        return
    if duration_ms <= 0:
        return
    record_task_run(
        station="SOC2",
        trigger="schedule",
        outcome="ok",
        duration_ms=max(duration_ms, _MIN_MS),
    )