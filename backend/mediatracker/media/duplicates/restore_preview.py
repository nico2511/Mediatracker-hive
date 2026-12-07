"""Aperçu dry-run du rétablissement d'une fiche en corbeille doublons."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.db.models import Media, MediaDuplicateTrash, MediaItem
from mediatracker.hive.share_policy import item_wants_hive_share


def preview_restore_trashed_media(db: Session, *, loser_id: int) -> dict:
    trash = db.scalar(select(MediaDuplicateTrash).where(MediaDuplicateTrash.loser_id == loser_id))
    if trash is None:
        raise ValueError("not_in_trash")
    loser = db.get(Media, loser_id)
    if loser is None or loser.trashed_at is None:
        raise ValueError("not_in_trash")
    keeper = db.get(Media, trash.keeper_id)
    snap = trash.restore_snapshot
    keeper_trashed = keeper is not None and keeper.trashed_at is not None
    sentences: list[str] = []
    if keeper_trashed:
        keeper_title = keeper.title if keeper else "la fiche conservée"
        sentences.append(
            f"Rétablissement impossible tant que « {keeper_title} » est aussi en corbeille. "
            "Restaurez d'abord la fiche conservée."
        )
        return {
            "loser_id": loser_id,
            "keeper_id": trash.keeper_id,
            "restore_blocked": True,
            "sentences": sentences,
            "dry_run": True,
        }

    followed_before = bool(snap.get("loser_followed_before", False))
    follow_label = "suivie" if followed_before else "non suivie"
    sentences.append(f"« {loser.title} » redeviendra {follow_label}, comme avant la mise en corbeille.")

    items_moved = snap.get("items_moved", [])
    if items_moved and keeper is not None:
        sentences.append(
            f"{len(items_moved)} élément(s) repasseront de « {keeper.title} » vers « {loser.title} »."
        )
        files = 0
        for entry in items_moved:
            item = db.get(MediaItem, entry["id"])
            if item is not None and item.file_path:
                files += 1
        if files:
            sentences.append(f"{files} fichier(s) suivront ces éléments vers la fiche rétablie.")

    watched = snap.get("watched_copied", [])
    if watched and keeper is not None:
        sentences.append(
            f"Le « vu » recopié sur {len(watched)} créneau(x) de « {keeper.title} » sera annulé."
        )

    seasons = snap.get("seasons_moved", [])
    if seasons:
        sentences.append(f"{len(seasons)} saison(s) seront rattachées à nouveau à « {loser.title} ».")

    loser_jf_before = snap.get("loser_jellyfin_series_id_before")
    keeper_jf_before = snap.get("keeper_jellyfin_series_id_before")
    if loser_jf_before:
        sentences.append("L'identifiant de série Jellyfin reviendra sur la fiche rétablie.")
    if keeper is not None and keeper.jellyfin_series_id and keeper_jf_before in (None, "") and loser_jf_before:
        sentences.append(f"L'identifiant Jellyfin sera retiré de « {keeper.title} » pour rétablir l'état d'avant.")

    loser_hive = any(item_wants_hive_share(db, item.id) for item in loser.items)
    keeper_hive = keeper is not None and any(item_wants_hive_share(db, item.id) for item in keeper.items)
    if loser_hive and keeper_hive:
        sentences.append(
            "Les partages Hive sur la fiche conservée restent actifs ; ceux de la fiche rétablie "
            "redeviennent proposés, sans republication automatique."
        )
    elif loser_hive:
        sentences.append(
            "Le partage Hive des épisodes de cette fiche sera à nouveau proposé ; rien n'est republié automatiquement."
        )
    else:
        sentences.append("Aucune publication Hive automatique ne sera déclenchée.")

    return {
        "loser_id": loser_id,
        "keeper_id": trash.keeper_id,
        "restore_blocked": False,
        "sentences": sentences,
        "dry_run": True,
    }