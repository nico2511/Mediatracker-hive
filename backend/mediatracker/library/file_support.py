"""Sidecar discovery and canonical naming entry points (consolidation in progress)."""

from pathlib import Path

from mediatracker.core.naming import canonical_folder_name, library_destination

# Union of extensions copied alongside a video today (audit, regroup, plan, align).
SIDECAR_SUFFIXES = frozenset(
    {".srt", ".ass", ".ssa", ".sub", ".idx", ".nfo", ".jpg", ".jpeg", ".png", ".webp"}
)


def companion_files(video: Path) -> list[Path]:
    """Files beside ``video`` that should follow the same move or rename."""
    found: list[Path] = []
    if not video.parent.is_dir():
        return found
    for path in video.parent.iterdir():
        if not path.is_file() or path == video:
            continue
        if path.suffix.lower() in SIDECAR_SUFFIXES and (
            path.stem == video.stem or path.name.startswith(video.stem + ".")
        ):
            found.append(path)
    return found


__all__ = [
    "SIDECAR_SUFFIXES",
    "canonical_folder_name",
    "companion_files",
    "library_destination",
]