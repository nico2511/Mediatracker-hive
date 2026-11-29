"""Read-only snapshot of library automations for the État tab."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mediatracker.config import Settings
from mediatracker.core.cleanup import auto_delete_globally_enabled
from mediatracker.db.models import Download, Setting, TrashEntry
from mediatracker.integrations.jellyfin_sync import LAST_POLL_AT
from mediatracker.library.jellyfin_align import auto_rename_enabled
from mediatracker.library.scanner import _last_scan
from mediatracker.settings_int import int_setting, trash_retention_days

_INCOMPLETE_AT = "incomplete_cleanup_at"


def _bool(db: Session, key: str, default: bool) -> bool:
    row = db.get(Setting, key)
    if row is None or row.value is None or not str(row.value).strip():
        return default
    return str(row.value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_time(db: Session, key: str) -> datetime | None:
    row = db.get(Setting, key)
    if row is None or not row.value:
        return None
    try:
        parsed = datetime.fromisoformat(str(row.value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _next_daily(hour: int, now: datetime) -> datetime:
    base = now.astimezone(timezone.utc)
    candidate = base.replace(hour=hour, minute=0, second=0, microsecond=0)
    if candidate <= base:
        candidate += timedelta(days=1)
    return candidate


def _trash_summary(db: Session) -> tuple[int, float]:
    count, total = db.execute(
        select(func.count(TrashEntry.id), func.coalesce(func.sum(TrashEntry.size), 0)).select_from(TrashEntry)
    ).one()
    gib = round((int(total or 0)) / (1024**3), 1)
    return int(count or 0), gib


def library_automations(db: Session, settings: Settings, *, now: datetime | None = None) -> dict:
    moment = now or datetime.now(timezone.utc)
    scan_enabled = _bool(db, "library_scan_enabled", settings.library_scan_enabled)
    scan_hours = int_setting(db, "library_scan_interval_hours", settings.library_scan_interval_hours)
    last_scan = _last_scan(db)
    next_scan = last_scan + timedelta(hours=max(scan_hours, 1)) if last_scan is not None else None

    last_deposit = db.scalar(select(func.max(Download.finished_at)).where(Download.state == "done"))

    jellyfin_auto = auto_rename_enabled(db)
    incomplete_auto = _bool(db, "incomplete_cleanup_enabled", settings.incomplete_cleanup_enabled)
    incomplete_last = _parse_time(db, _INCOMPLETE_AT)
    incomplete_next = incomplete_last + timedelta(hours=1) if incomplete_last is not None else None

    auto_delete = auto_delete_globally_enabled(db)
    delete_days = int_setting(db, "auto_delete_days", settings.auto_delete_days)
    notice_hours = int_setting(db, "cleanup_notice_hours", settings.cleanup_notice_hours)
    next_cleanup = _next_daily(7, moment) if auto_delete else None
    last_poll = _parse_time(db, LAST_POLL_AT)

    trash_count, trash_gib = _trash_summary(db)
    retention = trash_retention_days(db, settings)

    trash_info = (
        f"{trash_count} élément{'s' if trash_count != 1 else ''} · {trash_gib} Go"
        if trash_count
        else "Vide"
    )

    items = [
        {
            "id": "disk-scan",
            "label": "Scan du disque",
            "description": f"Passe complète toutes les {scan_hours} h, sinon sur les dossiers modifiés",
            "active": scan_enabled,
            "badge": "Actif" if scan_enabled else "Désactivé",
            "last_at": last_scan,
            "next_at": next_scan,
            "last_label": "Dernier",
            "next_label": "prochain",
            "info_line": None,
            "settings_href": "/reglages/bibliotheque",
            "settings_label": "Réglages › Bibliothèque",
        },
        {
            "id": "deposit-watch",
            "label": "Surveillance des dépôts",
            "description": "Réveille le scan à chaque fichier déposé",
            "active": scan_enabled,
            "badge": "Actif" if scan_enabled else "Désactivé",
            "last_at": last_deposit,
            "next_at": None,
            "last_label": "Dernier dépôt",
            "next_label": None,
            "info_line": None,
            "settings_href": "/reglages/bibliotheque",
            "settings_label": "Réglages › Bibliothèque",
        },
        {
            "id": "jellyfin-auto-rename",
            "label": "Renommage automatique Jellyfin",
            "description": "Renomme sans passer par l'étape 2",
            "active": jellyfin_auto,
            "badge": "Actif" if jellyfin_auto else "Désactivé",
            "last_at": None,
            "next_at": None,
            "last_label": None,
            "next_label": None,
            "info_line": None,
            "settings_href": "/reglages/bibliotheque",
            "settings_label": "Réglages › Bibliothèque",
        },
        {
            "id": "incomplete-auto",
            "label": "Nettoyage automatique des incomplets",
            "description": "Corbeille horaire après aperçu des règles",
            "active": incomplete_auto,
            "badge": "Actif" if incomplete_auto else "Désactivé",
            "last_at": incomplete_last,
            "next_at": incomplete_next,
            "last_label": "Dernier",
            "next_label": "prochain",
            "info_line": None,
            "settings_href": "/reglages/bibliotheque",
            "settings_label": "Réglages › Bibliothèque",
        },
        {
            "id": "watched-auto",
            "label": "Suppression automatique du vu",
            "description": f"Après {delete_days} jours, préavis {notice_hours} h",
            "active": auto_delete,
            "badge": "Actif" if auto_delete else "Désactivé",
            "last_at": last_poll,
            "next_at": next_cleanup,
            "last_label": "Dernière passe",
            "next_label": "Prochaine passe",
            "info_line": None,
            "settings_href": "/reglages/corbeille",
            "settings_label": "Réglages › Corbeille",
        },
        {
            "id": "trash",
            "label": "Corbeille",
            "description": f"Purge définitive après {retention} jours",
            "active": False,
            "badge": f"{retention} jours",
            "last_at": None,
            "next_at": None,
            "last_label": None,
            "next_label": None,
            "info_line": trash_info,
            "settings_href": "/reglages/corbeille",
            "settings_label": "Réglages › Corbeille",
        },
    ]
    active_count = sum(1 for row in items if row["active"])
    return {
        "items": items,
        "active_count": active_count,
        "total_count": len(items),
        "last_scan_at": last_scan,
    }