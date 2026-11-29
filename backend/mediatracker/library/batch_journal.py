"""Persistent library batch metadata stored inside ``LibraryRename.moves`` (no schema migration)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.db.models import LibraryRename

BATCH_KEY = "_batch"

KIND_LABELS: dict[str, str] = {
    "regroup": "Regroupement",
    "move": "Déplacement",
    "merge": "Fusion de dossiers",
    "jellyfin": "Renommage Jellyfin",
    "bind": "Dossier relié à TMDB",
    "audit": "Audit",
    "files": "Déplacement",
}


def kind_label(kind: str) -> str:
    return KIND_LABELS.get(kind, "Déplacement")


def is_move_entry(item: object) -> bool:
    return (
        isinstance(item, dict)
        and "src" in item
        and "dest" in item
        and BATCH_KEY not in item
        and "original_name" in item
    )


def move_entries(moves: list | None) -> list[dict[str, str]]:
    return [item for item in moves or [] if is_move_entry(item)]


def batch_meta_from_moves(moves: list | None) -> dict[str, Any] | None:
    for item in moves or []:
        if isinstance(item, dict) and BATCH_KEY in item:
            meta = item.get(BATCH_KEY)
            if isinstance(meta, dict):
                return meta
    return None


def split_moves(moves: list | None) -> tuple[dict[str, Any] | None, list[dict[str, str]]]:
    return batch_meta_from_moves(moves), move_entries(moves)


def move_count(moves: list | None) -> int:
    return len(move_entries(moves))


def with_batch_meta(
    moves: list[dict[str, str]] | None,
    *,
    kind: str,
    title: str,
    detail: str,
    trash_count: int = 0,
) -> list:
    """Store undoable moves first, batch metadata last (keeps moves[0] as a real move)."""
    base = move_entries(moves)
    meta = {"kind": kind, "title": title, "detail": detail, "trash_count": max(0, trash_count)}
    return [*base, {BATCH_KEY: meta}]


def set_batch_meta(
    row: LibraryRename,
    *,
    kind: str,
    title: str,
    detail: str,
    trash_count: int = 0,
) -> None:
    entries = move_entries(row.moves)
    row.moves = with_batch_meta(entries, kind=kind, title=title, detail=detail, trash_count=trash_count)


def create_batch(
    db: Session,
    moves: list[dict[str, str]],
    *,
    kind: str,
    title: str,
    detail: str,
    trash_count: int = 0,
    moment: datetime | None = None,
) -> LibraryRename:
    moment = moment or datetime.now(timezone.utc)
    row = LibraryRename(
        created_at=moment,
        moves=with_batch_meta(moves, kind=kind, title=title, detail=detail, trash_count=trash_count),
    )
    db.add(row)
    db.flush()
    return row


def regroup_batch_title(groups) -> str:
    if not groups:
        return "Regroupement"
    if len(groups) == 1:
        group = groups[0]
        year = f" ({group.year})" if getattr(group, "year", None) else ""
        return f"{group.title}{year}"
    return f"{len(groups)} fiches"


def file_trash_detail(renamed: int, trash: int) -> str:
    parts: list[str] = []
    if renamed:
        parts.append(f"{renamed} fichier{'s' if renamed != 1 else ''} renommé{'s' if renamed != 1 else ''}")
    if trash:
        trash_hint = "restaure dans Réglages › Corbeille"
        if trash == 1:
            parts.append(f"1 à la corbeille ({trash_hint})")
        else:
            parts.append(f"{trash} à la corbeille ({trash_hint})")
    if not parts:
        return "Aucun fichier déplacé"
    return " · ".join(parts)


def bind_detail(folder_name: str, attached: int) -> str:
    files = f"{attached} fichier{'s' if attached != 1 else ''}"
    linked = f"rattaché{'s' if attached != 1 else ''}"
    return f"Renommé en « {folder_name} » · {files} {linked}"


def infer_batch(row: LibraryRename) -> tuple[str, str, str, int]:
    meta = batch_meta_from_moves(row.moves)
    if meta:
        return (
            str(meta.get("kind") or "move"),
            str(meta.get("title") or "Lot"),
            str(meta.get("detail") or ""),
            int(meta.get("trash_count") or 0),
        )
    entries = move_entries(row.moves)
    count = len(entries)
    detail = f"{count} fichier{'s' if count != 1 else ''} déplacé{'s' if count != 1 else ''}"
    return "move", "Déplacement", detail, 0


def list_batches(db: Session, *, limit: int = 50) -> list[dict[str, Any]]:
    capped = max(1, min(limit, 100))
    rows = list(db.scalars(select(LibraryRename).order_by(LibraryRename.id.desc()).limit(capped)).all())
    built: list[dict[str, Any]] = []
    for row in rows:
        kind, title, detail, trash_count = infer_batch(row)
        undoable = move_count(row.moves)
        built.append(
            {
                "id": row.id,
                "kind": kind,
                "kind_label": kind_label(kind),
                "title": title,
                "detail": detail,
                "trash_count": trash_count,
                "created_at": row.created_at,
                "undone_at": row.undone_at,
                "move_count": undoable,
                "can_undo": undoable > 0 and row.undone_at is None,
            }
        )
    return built