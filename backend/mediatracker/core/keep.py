"""Effective « Garder » flags for auto-cleanup and manual trash confirmation."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.db.models import Media, MediaItem, MediaSeason

MIGRATION_FLAG_KEY = "cleanup_auto_default_migrated"
MIGRATION_NOTICE_KEY = "cleanup_keep_migration_notice"

_PROTECTED_KEEP_SOURCES = frozenset({"manual", "hive"})


def apply_jellyfin_is_favorite(row: Media | MediaItem, is_favorite: bool) -> bool:
    """Apply Jellyfin ``IsFavorite`` to one ``keep`` row. Returns whether something changed.

    Le cœur Jellyfin fait foi tant qu'il est actif côté Jellyfin : retirer « Garder » dans
    MediaTracker sans enlever le cœur dans Jellyfin sera rétabli à la prochaine synchro.
    Seuls les gardes explicitement ``manual`` ou ``hive`` résistent à un retrait Jellyfin.
    """
    if is_favorite:
        if row.keep and row.keep_source in _PROTECTED_KEEP_SOURCES:
            return False
        if not row.keep:
            row.keep = True
            row.keep_source = "jellyfin"
            return True
        return False
    if row.keep_source != "jellyfin":
        return False
    row.keep = False
    row.keep_source = None
    return True


def note_manual_keep_change(row: Media | MediaItem, keep: bool) -> None:
    """Utilisateur a changé « Garder » via l'API (``keep`` a une nouvelle valeur).

    ``keep_source=manual`` protège un garder actif ; ``keep=False`` n'enregistre pas de refus
    persistant — Jellyfin peut reprendre la main si le cœur reste actif.
    """
    row.keep = keep
    row.keep_source = "manual" if keep else None


def season_keep_map(db: Session, media_id: int) -> dict[int, MediaSeason]:
    return {
        row.number: row
        for row in db.scalars(select(MediaSeason).where(MediaSeason.media_id == media_id)).all()
    }


def season_stored_keep(db: Session, media_id: int, number: int | None) -> bool:
    if number is None:
        return False
    row = db.scalar(select(MediaSeason).where(MediaSeason.media_id == media_id, MediaSeason.number == number))
    return bool(row and row.keep)


def effective_keep(
    media: Media,
    season_number: int | None,
    item: MediaItem | None,
    seasons: dict[int, MediaSeason],
) -> bool:
    if media.keep:
        return True
    if season_number is not None:
        season = seasons.get(season_number)
        if season is not None and season.keep:
            return True
    if item is not None and item.keep:
        return True
    return False


def manual_trash_requires_confirm(
    db: Session,
    media: Media,
    items: list[MediaItem],
    *,
    scope: str,
    season: int | None,
    item_id: int | None,
) -> bool:
    seasons = season_keep_map(db, media.id)
    if scope == "media":
        targets = items
    elif scope == "season":
        targets = [row for row in items if row.season == season]
    elif scope == "episode":
        targets = [row for row in items if row.id == item_id]
    else:
        return True
    if not targets:
        return False
    return any(effective_keep(media, row.season, row, seasons) for row in targets)


def migrate_cleanup_auto_default(db: Session) -> int:
    """Idempotent startup marker. Existing fiches are never auto-marked « Garder »."""
    from datetime import datetime, timezone

    from mediatracker.db.models import Setting

    flag = db.get(Setting, MIGRATION_FLAG_KEY)
    if flag is not None and flag.value == "true":
        return 0

    now = datetime.now(timezone.utc)
    if flag is None:
        db.add(Setting(key=MIGRATION_FLAG_KEY, value="true", is_secret=False, updated_at=now))
    else:
        flag.value = "true"
    return 0
