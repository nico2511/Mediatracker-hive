"""Shared detection for release sample files (name and parent folders)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

_STEM_EXACT = re.compile(r"(?i)^sample$")
_STEM_SUFFIX = re.compile(r"(?i)(?:[._ -])sample$")
_STEM_PREFIX = re.compile(r"(?i)^sample(?:[._ -])")
_SAMPLE_PARENTS = frozenset({"sample", "samples"})
_TEMP_SUFFIXES = (".aria2", ".part")


def _normalize_name(name: str) -> tuple[str, tuple[str, ...]]:
    """Split path-like ``name`` and strip temporary download suffixes."""
    text = name.replace("\\", "/")
    parts = PurePosixPath(text).parts
    if len(parts) > 1:
        extra_parents = parts[:-1]
        base = parts[-1]
    else:
        extra_parents = ()
        base = text
    while True:
        lowered = base.casefold()
        stripped = False
        for suffix in _TEMP_SUFFIXES:
            if lowered.endswith(suffix):
                base = base[: -len(suffix)]
                stripped = True
                break
        if not stripped:
            break
    stem = Path(base).stem
    return stem, extra_parents


def is_sample_file(name: str, parents: Iterable[str] = ()) -> bool:
    """True when the basename or any parent folder marks a release sample."""
    stem, extra_parents = _normalize_name(name)
    if _STEM_EXACT.match(stem):
        return True
    if _STEM_SUFFIX.search(stem):
        return True
    if _STEM_PREFIX.match(stem):
        return True
    for parent in (*extra_parents, *parents):
        if parent.casefold() in _SAMPLE_PARENTS:
            return True
    return False