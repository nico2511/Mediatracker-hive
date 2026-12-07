"""Report doublon vers la fiche gardée : aucune suppression, journal pour rétablissement."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from mediatracker.db.models import Media, MediaItem
from mediatracker.hive.share_policy import item_wants_hive_share
from mediatracker.media.duplicates.validate import validate_trash_pair


@dataclass
class FoldPreview:
    files_rattached: int = 0
    items_moved: int = 0
    watched_copied: int = 0
    slot_collisions: int = 0
    seasons_moved: int = 0
    jellyfin_series_transferred: bool = False
    hive_note: str = ""
    jellyfin_single_fiche_warning: str = ""
    sentences: list[str] = field(default_factory=list)


def _copy_watched_only(keeper_item: MediaItem, loser_item: MediaItem, journal: dict) -> bool:
    if not loser_item.watched or keeper_item.watched:
        return False
    journal.setdefault("watched_copied", []).append(
        {
            "keeper_item_id": keeper_item.id,
            "keeper_watched_before": keeper_item.watched,
            "keeper_watched_at_before": keeper_item.watched_at.isoformat() if keeper_item.watched_at else None,
        }
    )
    keeper_item.watched = True
    keeper_item.watched_at = keeper_item.watched_at or loser_item.watched_at
    if keeper_item.state in (None, "missing", "downloaded"):
        keeper_item.state = "watched"
    return True


def _hive_preview_note(db: Session, keeper: Media, loser: Media) -> str:
    keeper_ids = [item.id for item in keeper.items]
    loser_ids = [item.id for item in loser.items]
    keeper_shared = any(item_wants_hive_share(db, item_id) for item_id in keeper_ids)
    loser_shared = any(item_wants_hive_share(db, item_id) for item_id in loser_ids)
    parts = [
        "Rien n'est publié ni retiré sur Hive automatiquement.",
        "Les éléments déplacés vers la fiche gardée gardent leur intention de partage.",
    ]
    if loser_shared:
        parts.append(
            "Les éléments restés sur la fiche en corbeille conservent leur partage Hive "
            "mais ne sont plus proposés tant qu'elle est en corbeille."
        )
    if keeper_shared and loser_shared:
        parts.append(
            "Si les deux fiches avaient des épisodes partagés, chaque épisode reste sur sa fiche "
            "(gardée ou en corbeille) sans double publication."
        )
    return " ".join(parts)


def _apply_fold(db: Session, keeper: Media, loser: Media, journal: dict) -> FoldPreview:
    preview = FoldPreview()
    keeper_shared_note = _hive_preview_note(db, keeper, loser)
    preview.hive_note = keeper_shared_note
    preview.jellyfin_single_fiche_warning = (
        "L'identifiant de série Jellyfin actif côté MediaTracker sera sur la fiche gardée ; "
        "rien n'est poussé vers Jellyfin."
    )

    slots = {(item.season, item.episode): item for item in list(keeper.items)}
    for item in list(loser.items):
        slot = (item.season, item.episode)
        current = slots.get(slot)
        if current is None:
            journal.setdefault("items_moved", []).append(
                {"id": item.id, "from_media_id": loser.id, "state_before": item.state}
            )
            item.media_id = keeper.id
            slots[slot] = item
            preview.items_moved += 1
            if item.file_path:
                preview.files_rattached += 1
            continue
        preview.slot_collisions += 1
        if _copy_watched_only(current, item, journal):
            preview.watched_copied += 1

    keeper_numbers = {season.number for season in keeper.seasons}
    for season in list(loser.seasons):
        if season.number in keeper_numbers:
            continue
        journal.setdefault("seasons_moved", []).append({"id": season.id, "from_media_id": loser.id})
        season.media_id = keeper.id
        keeper_numbers.add(season.number)
        preview.seasons_moved += 1

    if loser.jellyfin_series_id and not keeper.jellyfin_series_id:
        keeper.jellyfin_series_id = loser.jellyfin_series_id
        loser.jellyfin_series_id = None
        preview.jellyfin_series_transferred = True

    _fill_sentences(preview, keeper.title, loser.title)
    return preview


def _fill_sentences(preview: FoldPreview, keeper_title: str, loser_title: str) -> None:
    lines: list[str] = []
    if preview.files_rattached:
        lines.append(
            f"{preview.files_rattached} fichier(s) seront rattachés à « {keeper_title} » "
            f"(éléments sans conflit sur la fiche gardée)."
        )
    elif preview.items_moved:
        lines.append(f"{preview.items_moved} élément(s) seront rattachés à « {keeper_title} ».")
    if preview.watched_copied:
        lines.append(
            f"Le « vu » sera recopié sur {preview.watched_copied} créneau(x) de « {keeper_title} » "
            f"sans déplacer les fichiers en conflit."
        )
    if preview.slot_collisions:
        lines.append(
            f"{preview.slot_collisions} créneau(x) en doublon resteront sur « {loser_title} » "
            f"(fichiers, liens Jellyfin et partage Hive inchangés sur la fiche écartée)."
        )
    if preview.seasons_moved:
        lines.append(f"{preview.seasons_moved} saison(s) seront rattachées à « {keeper_title} ».")
    if preview.jellyfin_series_transferred:
        lines.append(f"L'identifiant de série Jellyfin sera porté par « {keeper_title} ».")
    lines.append(f"« {loser_title} » passera en corbeille doublons (non suivie, rétablissable).")
    preview.sentences = lines


def _journal_start(keeper: Media, loser: Media) -> dict:
    return {
        "keeper_id": keeper.id,
        "loser_id": loser.id,
        "loser_followed_before": loser.followed,
        "keeper_jellyfin_series_id_before": keeper.jellyfin_series_id,
        "loser_jellyfin_series_id_before": loser.jellyfin_series_id,
        "items_moved": [],
        "watched_copied": [],
        "seasons_moved": [],
    }


def _fold_media_preserve_loser(db: Session, keeper: Media, loser: Media, journal: dict) -> FoldPreview:
    return _apply_fold(db, keeper, loser, journal)


def preview_trash_pair(db: Session, *, keeper_id: int, loser_id: int) -> dict:
    keeper, loser = validate_trash_pair(db, keeper_id=keeper_id, loser_id=loser_id)
    nested = db.begin_nested()
    try:
        journal = _journal_start(keeper, loser)
        preview = _fold_media_preserve_loser(db, keeper, loser, journal)
        loser.trashed_at = datetime.now().astimezone()
        loser.followed = False
    finally:
        nested.rollback()
    return _preview_dict(keeper_id, loser_id, preview)


def apply_trash_pair(
    db: Session,
    *,
    keeper_id: int,
    loser_id: int,
    now: datetime,
) -> tuple[FoldPreview, dict]:
    keeper, loser = validate_trash_pair(db, keeper_id=keeper_id, loser_id=loser_id)
    journal = _journal_start(keeper, loser)
    preview = _fold_media_preserve_loser(db, keeper, loser, journal)
    loser.trashed_at = now
    loser.followed = False
    db.flush()
    return preview, journal


def _preview_dict(keeper_id: int, loser_id: int, preview: FoldPreview) -> dict:
    return {
        "keeper_id": keeper_id,
        "loser_id": loser_id,
        "files_rattached": preview.files_rattached,
        "items_moved": preview.items_moved,
        "watched_copied": preview.watched_copied,
        "slot_collisions": preview.slot_collisions,
        "seasons_moved": preview.seasons_moved,
        "jellyfin_series_transferred": preview.jellyfin_series_transferred,
        "hive_note": preview.hive_note,
        "jellyfin_single_fiche_warning": preview.jellyfin_single_fiche_warning,
        "sentences": preview.sentences,
        "dry_run": True,
    }
