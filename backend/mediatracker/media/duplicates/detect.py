"""Détection des groupes de fiches en double (motifs non exclusifs)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediatracker.db.models import Media, MediaDuplicateDismissal, MediaItem
from mediatracker.library.parse import normalize_title

REASON_SAME_TMDB = "same_tmdb"
REASON_SAME_EXTERNAL = "same_external_id"
REASON_PENDING_TMDB_TITLE = "pending_tmdb_title"
REASON_SAME_JELLYFIN = "same_jellyfin"
REASON_SAME_TITLE_YEAR = "same_title_year"

ALL_REASONS = (
    REASON_SAME_TMDB,
    REASON_SAME_EXTERNAL,
    REASON_PENDING_TMDB_TITLE,
    REASON_SAME_JELLYFIN,
    REASON_SAME_TITLE_YEAR,
)


@dataclass
class DuplicateGroup:
    media_ids: list[int]
    reasons: set[str] = field(default_factory=set)


def _pair_key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _load_dismissed(db: Session) -> set[tuple[int, int]]:
    rows = db.scalars(select(MediaDuplicateDismissal)).all()
    return {(row.media_id_low, row.media_id_high) for row in rows}


def _active_media(db: Session) -> list[Media]:
    return list(
        db.scalars(select(Media).where(Media.trashed_at.is_(None), Media.hidden_at.is_(None)).order_by(Media.id)).all()
    )


def _union_find_components(edges: list[tuple[int, int]]) -> dict[int, set[int]]:
    parent: dict[int, int] = {}

    def find(x: int) -> int:
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a, b in edges:
        union(a, b)
    groups: dict[int, set[int]] = defaultdict(set)
    for node in parent:
        groups[find(node)].add(node)
    for a, b in edges:
        groups[find(a)].add(a)
        groups[find(a)].add(b)
    return {k: v for k, v in groups.items() if len(v) > 1}


def scan_duplicate_groups(
    db: Session,
) -> tuple[list[DuplicateGroup], dict[str, int], dict[tuple[int, int], set[str]]]:
    """Retourne les groupes (>=2 fiches), les effectifs par motif, et les arêtes actives."""
    medias = _active_media(db)
    by_id = {row.id: row for row in medias}
    dismissed = _load_dismissed(db)
    reason_by_edge: dict[tuple[int, int], set[str]] = defaultdict(set)

    def link(a: int, b: int, reason: str) -> None:
        if a == b:
            return
        key = _pair_key(a, b)
        if key in dismissed:
            return
        reason_by_edge[key].add(reason)

    # 1. même tmdb_id + type ; second imdb ou tvdb
    by_tmdb: dict[tuple[str, int], list[Media]] = defaultdict(list)
    for row in medias:
        if row.tmdb_id is not None:
            by_tmdb[(row.type, row.tmdb_id)].append(row)
    for bucket in by_tmdb.values():
        if len(bucket) < 2:
            continue
        for i, left in enumerate(bucket):
            for right in bucket[i + 1 :]:
                link(left.id, right.id, REASON_SAME_TMDB)

    by_imdb: dict[tuple[str, str], list[Media]] = defaultdict(list)
    by_tvdb: dict[tuple[str, int], list[Media]] = defaultdict(list)
    for row in medias:
        if row.imdb_id:
            by_imdb[(row.type, row.imdb_id.casefold())].append(row)
        if row.tvdb_id is not None:
            by_tvdb[(row.type, row.tvdb_id)].append(row)
    for bucket in list(by_imdb.values()) + list(by_tvdb.values()):
        if len(bucket) < 2:
            continue
        for i, left in enumerate(bucket):
            for right in bucket[i + 1 :]:
                link(left.id, right.id, REASON_SAME_EXTERNAL)

    # 2. sans tmdb_id vs suivie avec tmdb_id, titre normalisé + année (index linéaire)
    pending = [row for row in medias if row.tmdb_id is None]
    with_tmdb_by_title_year: dict[tuple[str, str, int | None], list[Media]] = defaultdict(list)
    for row in medias:
        if row.tmdb_id is not None and row.followed:
            folded = normalize_title(row.title)
            if folded:
                with_tmdb_by_title_year[(row.type, folded, row.year)].append(row)
    for left in pending:
        folded = normalize_title(left.title)
        if not folded:
            continue
        for right in with_tmdb_by_title_year.get((left.type, folded, left.year), []):
            link(left.id, right.id, REASON_PENDING_TMDB_TITLE)

    # 3. jellyfin_series_id ou jellyfin_item_id identique
    by_jf_series: dict[str, list[Media]] = defaultdict(list)
    for row in medias:
        if row.jellyfin_series_id:
            by_jf_series[row.jellyfin_series_id].append(row)
    for bucket in by_jf_series.values():
        if len(bucket) < 2:
            continue
        for i, left in enumerate(bucket):
            for right in bucket[i + 1 :]:
                link(left.id, right.id, REASON_SAME_JELLYFIN)

    items = list(db.scalars(select(MediaItem).where(MediaItem.jellyfin_item_id.is_not(None))).all())
    by_jf_item: dict[str, list[int]] = defaultdict(list)
    for item in items:
        if item.jellyfin_item_id and item.media_id in by_id:
            by_jf_item[item.jellyfin_item_id].append(item.media_id)
    for media_ids in by_jf_item.values():
        uniq = sorted(set(media_ids))
        if len(uniq) < 2:
            continue
        for i, left in enumerate(uniq):
            for right in uniq[i + 1 :]:
                link(left, right, REASON_SAME_JELLYFIN)

    # 4. titre + année sans identifiant commun
    by_title_year: dict[tuple[str, str, int | None], list[Media]] = defaultdict(list)
    for row in medias:
        key = (row.type, normalize_title(row.title), row.year)
        if key[1]:
            by_title_year[key].append(row)

    def shares_identifier(a: Media, b: Media) -> bool:
        if a.tmdb_id is not None and b.tmdb_id is not None and a.tmdb_id == b.tmdb_id:
            return True
        if a.imdb_id and b.imdb_id and a.imdb_id.casefold() == b.imdb_id.casefold():
            return True
        if a.tvdb_id is not None and b.tvdb_id is not None and a.tvdb_id == b.tvdb_id:
            return True
        if a.jellyfin_series_id and b.jellyfin_series_id and a.jellyfin_series_id == b.jellyfin_series_id:
            return True
        return False

    for bucket in by_title_year.values():
        if len(bucket) < 2:
            continue
        for i, left in enumerate(bucket):
            for right in bucket[i + 1 :]:
                if shares_identifier(left, right):
                    continue
                link(left.id, right.id, REASON_SAME_TITLE_YEAR)

    edges = list(reason_by_edge.keys())
    components = _union_find_components(edges)
    groups: list[DuplicateGroup] = []
    reason_counts: dict[str, int] = {reason: 0 for reason in ALL_REASONS}

    for member_ids in components.values():
        ordered = sorted(member_ids)
        reasons: set[str] = set()
        for i, left in enumerate(ordered):
            for right in ordered[i + 1 :]:
                reasons.update(reason_by_edge.get(_pair_key(left, right), set()))
        group = DuplicateGroup(media_ids=ordered, reasons=reasons)
        groups.append(group)
        for reason in reasons:
            reason_counts[reason] += 1

    groups.sort(key=lambda g: (len(g.media_ids), g.media_ids[0]), reverse=True)
    return groups, reason_counts, dict(reason_by_edge)


def media_ids_in_duplicate_groups(db: Session) -> set[int]:
    groups, _, _ = scan_duplicate_groups(db)
    out: set[int] = set()
    for group in groups:
        out.update(group.media_ids)
    return out
