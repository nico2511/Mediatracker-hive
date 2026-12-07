"""Signalement manuel des fiches en double."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from mediatracker.api.deps import get_db, require_scope
from mediatracker.api.errors import Problem
from mediatracker.media.duplicates import detect, service
from mediatracker.media.duplicates.fold import preview_trash_pair
from mediatracker.media.duplicates.restore_preview import preview_restore_trashed_media
from mediatracker.media.duplicates.validate import DuplicatePairError

router = APIRouter(prefix="/media/duplicates", tags=["media"])


class PairIn(BaseModel):
    keeper_id: int
    loser_id: int


class DismissIn(BaseModel):
    media_id_a: int
    media_id_b: int


class TrashConfirmIn(PairIn):
    confirm: str = Field(min_length=1, max_length=32)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _pair_problem(exc: DuplicatePairError) -> Problem:
    title = "Conflit" if exc.status == 409 else "Requête invalide"
    return Problem(exc.status, title, exc.message)


@router.get("/summary")
def duplicates_summary(db: Session = Depends(get_db), _principal=Depends(require_scope("read"))):
    del _principal
    _, counts, _ = detect.scan_duplicate_groups(db)
    return {"reason_counts": counts}


@router.get("/trash")
def duplicates_trash_list(db: Session = Depends(get_db), _principal=Depends(require_scope("read"))):
    del _principal
    return service.list_trash_payload(db)


@router.get("")
def duplicates_list(db: Session = Depends(get_db), _principal=Depends(require_scope("read"))):
    del _principal
    return service.list_groups_payload(db)


@router.get("/compare")
def duplicates_compare(
    left_id: int,
    right_id: int,
    db: Session = Depends(get_db),
    _principal=Depends(require_scope("read")),
):
    del _principal
    try:
        return service.comparison_payload(db, left_id=left_id, right_id=right_id)
    except DuplicatePairError as exc:
        raise _pair_problem(exc) from exc
    except ValueError as exc:
        raise Problem(404, "Introuvable", "Fiche absente.") from exc


@router.post("/preview")
def duplicates_preview(body: PairIn, db: Session = Depends(get_db), _principal=Depends(require_scope("read"))):
    del _principal
    try:
        return preview_trash_pair(db, keeper_id=body.keeper_id, loser_id=body.loser_id)
    except DuplicatePairError as exc:
        raise _pair_problem(exc) from exc


@router.post("/dismiss")
def duplicates_dismiss(
    body: DismissIn,
    db: Session = Depends(get_db),
    _principal=Depends(require_scope("write")),
):
    del _principal
    try:
        service.dismiss_pair(db, media_id_a=body.media_id_a, media_id_b=body.media_id_b, now=_now())
        db.commit()
    except DuplicatePairError as exc:
        db.rollback()
        raise _pair_problem(exc) from exc
    return {"ok": True}


@router.post("/trash")
def duplicates_trash(
    body: TrashConfirmIn,
    request: Request,
    db: Session = Depends(get_db),
    _principal=Depends(require_scope("write")),
):
    del _principal
    if body.confirm.strip().upper() != "TRASH":
        raise Problem(422, "Requête invalide", "Écrivez TRASH pour confirmer.")
    now = _now()
    try:
        service.trash_loser(
            db,
            request.app.state.settings,
            keeper_id=body.keeper_id,
            loser_id=body.loser_id,
            now=now,
        )
        db.commit()
    except DuplicatePairError as exc:
        db.rollback()
        raise _pair_problem(exc) from exc
    return {"ok": True}


@router.get("/trash/{loser_id}/restore-preview")
def duplicates_restore_preview(
    loser_id: int,
    db: Session = Depends(get_db),
    _principal=Depends(require_scope("read")),
):
    del _principal
    try:
        return preview_restore_trashed_media(db, loser_id=loser_id)
    except ValueError as exc:
        raise Problem(404, "Introuvable", "Fiche absente de la corbeille doublons.") from exc


@router.post("/{loser_id}/restore")
def duplicates_restore(
    loser_id: int,
    db: Session = Depends(get_db),
    _principal=Depends(require_scope("write")),
):
    try:
        service.restore_trashed_media(db, loser_id=loser_id, now=_now())
        db.commit()
    except service.RestoreBlockedError as exc:
        db.rollback()
        raise Problem(409, "Rétablissement impossible", exc.detail) from exc
    except ValueError as exc:
        db.rollback()
        raise Problem(404, "Introuvable", "Fiche absente de la corbeille doublons.") from exc
    return {"ok": True}
