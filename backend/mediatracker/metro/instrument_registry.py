"""Partition instrumenté / non mesuré (PR1 + extensions worker)."""

from __future__ import annotations

from mediatracker.metro.graph import INSTRUMENTED_PR1, STATIONS
from mediatracker.metro.instrument_extensions import (
    EXTENSION_INSTRUMENTED_STATIONS,
    WORKER_STEP_STATIONS,
)
from mediatracker.metro.instrument_phase3 import (
    PHASE3_INSTRUMENTED_STATIONS,
    UNMEASURABLE_STATIONS,
)

INSTRUMENTED_STATIONS: frozenset[str] = (
    INSTRUMENTED_PR1
    | WORKER_STEP_STATIONS
    | EXTENSION_INSTRUMENTED_STATIONS
    | PHASE3_INSTRUMENTED_STATIONS
)
NOT_INSTRUMENTED_STATIONS: frozenset[str] = frozenset(
    set(STATIONS) - INSTRUMENTED_STATIONS - frozenset(UNMEASURABLE_STATIONS)
)