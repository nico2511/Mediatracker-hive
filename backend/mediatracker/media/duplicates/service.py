"""API métier doublons : liste, conserver les deux, corbeille, rétablissement."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.config import Settings
from mediatracker.db.models import Media, MediaDuplicateDismissal, MediaDuplicateTrash, MediaItem, MediaSeason
from mediatracker.hive.share_policy import item_wants_hive_share
from mediatracker.media.duplicates.detect import scan_duplicate_groups
from mediatracker.media.duplicates.fold import apply_trash_pair
from mediatracker.media.duplicates.validate import DuplicatePairError, validate_working_pair


class RestoreBlockedError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


def _will_return_rows(
    *,
    followed_before: bool,
    items_moved: list,
    files_reassigned: int,
    watched_copied: list,
    seasons_moved: list,
    hive_loser: bool,
) -> list[dict[str, str]]:
    rows = [{"label": "Suivi d'origine", "value": "Oui" if followed_before else "Non"}]
    if items_moved:
        rows.append({"label": "Éléments réassignés", "value": str(len(items_moved))})
    if files_reassigned:
        rows.append({"label": "Fichiers concernés", "value": str(files_reassigned)})
    if watched_copied:
        rows.append({"label": "« Vu » à annuler sur la gardée", "value": str(len(watched_copied))})
    if seasons_moved:
        rows.append({"label": "Saisons", "value": str(len(seasons_moved))})
    if hive_loser:
        rows.append(
            {
                "label": "Partage Hive",
                "value": "À nouveau proposé (sans republication automatique)",
            }
        )
    else:
        rows.append({"label": "Partage Hive", "value": "Inchangé"})
    return rows


def _pair_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _side_summary(db: Session, media: Media) -> dict:
    file_count = sum(1 for item in media.items if item.file_path)
    watched_count = sum(1 for item in media.items if item.watched)
    hive_shared = any(item_wants_hive_share(db, item.id) for item in media.items)
    jellyfin_linked = bool(media.jellyfin_series_id) or any(item.jellyfin_item_id for item in media.items)
    return {
        "id": media.id,
        "title": media.title,
        "type": media.type,
        "year": media.year,
        "poster_url": media.poster_url,
        "follow_origin": media.follow_origin,
        "followed": media.followed,
        "tmdb_id": media.tmdb_id,
        "imdb_id": media.imdb_id,
        "tvdb_id": media.tvdb_id,
        "jellyfin_series_id": media.jellyfin_series_id,
        "file_count": file_count,
        "watched_count": watched_count,
        "hive_shared": hive_shared,
        "jellyfin_linked": jellyfin_linked,
        "jellyfin_item_ids": sorted({item.jellyfin_item_id for item in media.items if item.jellyfin_item_id}),
    }


def dismiss_pair(db: Session, *, media_id_a: int, media_id_b: int, now: datetime) -> None:
    validate_working_pair(db, media_id_a, media_id_b)
    low, high = _pair_key(media_id_a, media_id_b)
    existing = db.scalar(
        select(MediaDuplicateDismissal).where(
            MediaDuplicateDismissal.media_id_low == low,
            MediaDuplicateDismissal.media_id_high == high,
        )
    )
    if existing is not None:
        raise DuplicatePairError("dismissed", "Cette paire est déjà conservée.", status=409)
    db.add(MediaDuplicateDismissal(media_id_low=low, media_id_high=high, dismissed_at=now))
    db.flush()


def trash_loser(
    db: Session,
    settings: Settings,
    *,
    keeper_id: int,
    loser_id: int,
    now: datetime,
) -> None:
    del settings
    preview, journal = apply_trash_pair(db, keeper_id=keeper_id, loser_id=loser_id, now=now)
    row = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser_id))
    if row is None:
        db.add(
            MediaDuplicateTrash(
                keeper_id=keeper_id,
                loser_id=loser_id,
                trashed_at=now,
                purge_after=now,
                restore_snapshot={**journal, "preview": preview.__dict__},
            )
        )
    db.flush()


def restore_trashed_media(db: Session, *, loser_id: int, now: datetime) -> None:
    del now
    trash = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser_id))
    if trash is None:
        raise ValueError("not_in_trash")
    loser = db.get(Media, loser_id)
    if loser is None or loser.trashed_at is None:
        raise ValueError("not_in_trash")
    keeper = db.get(Media, trash.keeper_id)
    if keeper is not None and keeper.trashed_at is not None:
        raise RestoreBlockedError("Restaurez d'abord la fiche conservée, elle est aussi en corbeille.")
    snap = trash.restore_snapshot

    for entry in snap.get("items_moved", []):
        item = db.get(MediaItem, entry["id"])
        if item is not None:
            item.media_id = entry["from_media_id"]
            if "state_before" in entry:
                item.state = entry["state_before"]
    for entry in snap.get("watched_copied", []):
        item = db.get(MediaItem, entry["keeper_item_id"])
        if item is not None:
            item.watched = entry["keeper_watched_before"]
            if entry["keeper_watched_at_before"]:
                from datetime import datetime as dt

                item.watched_at = dt.fromisoformat(entry["keeper_watched_at_before"])
            elif not entry["keeper_watched_before"]:
                item.watched_at = None
    for entry in snap.get("seasons_moved", []):
        season = db.get(MediaSeason, entry["id"])
        if season is not None:
            season.media_id = entry["from_media_id"]

    if keeper is not None:
        keeper.jellyfin_series_id = snap.get("keeper_jellyfin_series_id_before")
    loser.jellyfin_series_id = snap.get("loser_jellyfin_series_id_before")
    loser.trashed_at = None
    loser.followed = bool(snap.get("loser_followed_before", False))
    db.delete(trash)
    db.flush()


def list_trash_payload(db: Session) -> dict:
    rows = list(db.scalars(select(MediaDuplicateTrash).order_by(MediaDuplicateTrash.trashed_at.desc())).all())
    items = []
    for row in rows:
        loser = db.get(Media, row.loser_id)
        keeper = db.get(Media, row.keeper_id)
        if loser is None:
            continue
        snap = row.restore_snapshot or {}
        items_moved = snap.get("items_moved", [])
        files_reassigned = 0
        for entry in items_moved:
            item = db.get(MediaItem, entry["id"])
            if item is not None and item.file_path:
                files_reassigned += 1
        followed_before = bool(snap.get("loser_followed_before", False))
        hive_loser = any(item_wants_hive_share(db, item.id) for item in loser.items)
        keeper_trashed = keeper is not None and keeper.trashed_at is not None
        will_return = _will_return_rows(
            followed_before=followed_before,
            items_moved=items_moved,
            files_reassigned=files_reassigned,
            watched_copied=snap.get("watched_copied", []),
            seasons_moved=snap.get("seasons_moved", []),
            hive_loser=hive_loser,
        )
        items.append(
            {
                "loser_id": row.loser_id,
                "keeper_id": row.keeper_id,
                "trashed_at": row.trashed_at.isoformat(),
                "origin": "duplicate_detection",
                "origin_label": "Doublon",
                "restore_blocked": keeper_trashed,
                "restore_blocked_reason": (
                    "Restaurez d'abord la fiche conservée, elle est aussi en corbeille." if keeper_trashed else None
                ),
                "loser": {
                    "id": loser.id,
                    "title": loser.title,
                    "year": loser.year,
                    "type": loser.type,
                    "poster_url": loser.poster_url,
                },
                "keeper": (
                    {
                        "id": keeper.id,
                        "title": keeper.title,
                        "trashed_at": keeper.trashed_at.isoformat() if keeper.trashed_at else None,
                    }
                    if keeper is not None
                    else None
                ),
                "will_return": will_return,
            }
        )
    return {"items": items, "count": len(items)}


def comparison_payload(db: Session, *, left_id: int, right_id: int) -> dict:
    validate_working_pair(db, left_id, right_id)
    left = db.get(Media, left_id)
    right = db.get(Media, right_id)
    if left is None or right is None:
        raise ValueError("not_found")
    return {"left": _side_summary(db, left), "right": _side_summary(db, right)}


def list_groups_payload(db: Session) -> dict:
    groups, reason_counts, edges = scan_duplicate_groups(db)
    media_cache: dict[int, Media] = {}
    payload_groups = []
    flat_pairs: list[dict] = []
    for group in groups:
        pairs = []
        for i, left in enumerate(group.media_ids):
            for right in group.media_ids[i + 1 :]:
                reasons = edges.get(_pair_key(left, right))
                if not reasons:
                    continue
                reason_list = sorted(reasons)
                for mid in (left, right):
                    if mid not in media_cache:
                        row = db.get(Media, mid)
                        if row is not None:
                            media_cache[mid] = row
                if left not in media_cache or right not in media_cache:
                    continue
                side_a = _side_summary(db, media_cache[left])
                side_b = _side_summary(db, media_cache[right])
                entry = {
                    "media_id_a": left,
                    "media_id_b": right,
                    "reasons": reason_list,
                    "why": reason_list[0],
                    "left": side_a,
                    "right": side_b,
                }
                pairs.append(entry)
                flat_pairs.append(entry)
        payload_groups.append(
            {
                "media_ids": group.media_ids,
                "reasons": sorted(group.reasons),
                "size": len(group.media_ids),
                "pairs": pairs,
            }
        )
    return {"groups": payload_groups, "pairs": flat_pairs, "reason_counts": reason_counts}
