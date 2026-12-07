"""Validation des paires doublons (preview, corbeille, conserver les deux)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.db.models import Media, MediaDuplicateDismissal, MediaDuplicateTrash


class DuplicatePairError(Exception):
    def __init__(self, code: str, message: str, *, status: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _pair_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def validate_working_pair(db: Session, media_id_a: int, media_id_b: int) -> tuple[Media, Media]:
    if media_id_a == media_id_b:
        raise DuplicatePairError("invalid_pair", "Deux fiches distinctes requises.", status=422)
    left = db.get(Media, media_id_a)
    right = db.get(Media, media_id_b)
    if left is None or right is None:
        raise DuplicatePairError("not_found", "Fiche introuvable.", status=404)
    if left.type != right.type:
        raise DuplicatePairError("type_mismatch", "Les deux fiches doivent être du même type.", status=422)
    if left.trashed_at is not None or right.trashed_at is not None:
        raise DuplicatePairError("trashed", "Une fiche est déjà en corbeille doublons.", status=409)
    low, high = _pair_key(left.id, right.id)
    dismissed = db.scalar(
        select(MediaDuplicateDismissal).where(
            MediaDuplicateDismissal.media_id_low == low,
            MediaDuplicateDismissal.media_id_high == high,
        )
    )
    if dismissed is not None:
        raise DuplicatePairError("dismissed", "Cette paire a été marquée « garder les deux ».", status=409)
    for mid in (left.id, right.id):
        in_trash = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == mid))
        if in_trash is not None:
            raise DuplicatePairError("in_trash", "Une fiche est déjà en corbeille doublons.", status=409)
    return left, right


def validate_trash_pair(db: Session, *, keeper_id: int, loser_id: int) -> tuple[Media, Media]:
    keeper, loser = validate_working_pair(db, keeper_id, loser_id)
    existing = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser.id))
    if existing is not None:
        raise DuplicatePairError("duplicate_trash", "Cette fiche est déjà en corbeille doublons.", status=409)
    return keeper, loser
