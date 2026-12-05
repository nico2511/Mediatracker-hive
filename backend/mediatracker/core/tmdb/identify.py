"""Match TMDB search hits while scanning the local library."""

from dataclasses import dataclass

from mediatracker.library.parse import ParsedName, normalize_title


@dataclass(frozen=True)
class IdentifyResult:
    hit: object | None = None
    candidates: tuple[dict, ...] = ()
    pending: bool = False
    no_results: bool = False


def glance_hit(tmdb, hit):
    try:
        detailed = tmdb.glance(hit.tmdb_id, hit.media_type)
    except Exception:
        return hit
    return detailed or hit


def candidate_payload(hit) -> dict:
    from mediatracker.core.library_plan import _suggestion

    item = _suggestion(hit, getattr(hit, "media_type", None) or "series")
    return {
        "tmdb_id": item.tmdb_id,
        "title": item.title,
        "original_title": item.original_title,
        "year": item.year,
        "media_type": item.media_type,
        "poster_url": item.poster_url,
        "overview": item.overview,
        "season_count": item.season_count,
        "episode_count": item.episode_count,
        "runtime": item.runtime,
    }


def hit_years_differ(hits, parsed: ParsedName) -> bool:
    wanted = normalize_title(parsed.title)
    years = {hit.year for hit in hits if normalize_title(hit.title) == wanted}
    return len(years) > 1


def exact_hit(hits, parsed: ParsedName):
    wanted = normalize_title(parsed.title)
    if not wanted or wanted == "inconnu":
        return None
    exact = [
        hit
        for hit in hits
        if normalize_title(hit.title) == wanted and parsed.year is not None and hit.year == parsed.year
    ]
    if len(exact) == 1:
        return exact[0]
    titled = [hit for hit in hits if normalize_title(hit.title) == wanted]
    if parsed.year is None and len({hit.tmdb_id for hit in titled}) == 1 and len(titled) >= 1:
        return titled[0]
    return None


def identify(
    hits,
    parsed: ParsedName,
    *,
    tmdb=None,
    max_candidates: int = 5,
    with_glance: bool = True,
) -> IdentifyResult:
    """One identification rule: exact title+year match, else pending with candidates."""
    exact = exact_hit(hits, parsed)
    if exact is not None:
        return IdentifyResult(hit=exact)
    if not hits:
        return IdentifyResult(no_results=True)
    pool = list(hits[:max_candidates])
    if with_glance and tmdb is not None and hasattr(tmdb, "glance"):
        pool = [glance_hit(tmdb, hit) for hit in pool]
    return IdentifyResult(candidates=tuple(candidate_payload(hit) for hit in pool), pending=True)


def identify_search(
    tmdb,
    title: str,
    year: int | None,
    media_type: str,
    *,
    max_candidates: int = 5,
    with_glance: bool = True,
) -> IdentifyResult:
    parsed = ParsedName(
        title=title,
        year=year,
        season=None,
        episode=None,
        tmdb_id=None,
        quality=None,
        language=None,
        media_type=media_type,
    )
    if tmdb is None or not (title or "").strip():
        return IdentifyResult(no_results=True)
    from mediatracker.integrations.tmdb import TmdbError

    try:
        hits = tmdb.search(title, media_type)
    except TmdbError as exc:
        if exc.code == "RATE_LIMIT":
            raise
        hits = []
    except Exception:
        hits = []
    return identify(hits, parsed, tmdb=tmdb, max_candidates=max_candidates, with_glance=with_glance)


def year_delta(record_year: int | None, candidate_year: int | None) -> int | None:
    if record_year is None or candidate_year is None:
        return None
    return candidate_year - record_year


def year_delta_label(delta: int | None, *, record_year: int | None) -> str | None:
    if record_year is None:
        return None
    if delta is None:
        return None
    if delta == 0:
        return "même année"
    if delta == 1:
        return "+1 an"
    if delta == -1:
        return "−1 an"
    sign = "+" if delta > 0 else "−"
    years = abs(delta)
    suffix = " · hors tolérance"
    return f"{sign}{years} an{'s' if years > 1 else ''}{suffix}"


def _title_matches(record_title: str, candidate_title: str) -> bool:
    wanted = normalize_title(record_title)
    other = normalize_title(candidate_title)
    return bool(wanted and other and wanted == other)


def _candidate_row(record_title: str, record_year: int | None, raw: dict) -> dict:
    cand_year = raw.get("year")
    delta = year_delta(record_year, cand_year)
    title_match = _title_matches(record_title, str(raw.get("title") or ""))
    proposed = (
        title_match
        and record_year is not None
        and cand_year is not None
        and abs(delta) <= 1
    )
    row = dict(raw)
    row["year_delta"] = delta
    row["year_label"] = year_delta_label(delta, record_year=record_year)
    row["title_match"] = title_match
    row["proposed"] = proposed
    row["within_tolerance"] = proposed or (title_match and delta == 0)
    return row


def normalize_identify_status(status: str | None) -> str:
    if status is None or status == "":
        return "pending"
    return status


def store_identify_search_outcome(row, outcome: IdentifyResult) -> None:
    """Write pending / no_results + candidates ; never associates TMDB (exact_hit excluded)."""
    if outcome.no_results:
        row.tmdb_identify_status = "no_results"
        row.tmdb_identify_candidates = None
    else:
        row.tmdb_identify_status = "pending"
        row.tmdb_identify_candidates = list(outcome.candidates) if outcome.candidates else None
    row.last_repair_summary = "À identifier TMDB."


def mark_identify_no_token(row) -> None:
    row.tmdb_identify_status = "no_token"
    row.tmdb_identify_candidates = None


def classify_tmdb_identify(
    *,
    status: str | None,
    record_title: str,
    record_year: int | None,
    candidates: list[dict] | None,
) -> dict | None:
    """Classify stored TMDB search hits for the « à identifier » UI (read-time only)."""
    raw_status = status
    status = normalize_identify_status(status)
    if raw_status == "ignored":
        pool = list(candidates or [])
        rows = [_candidate_row(record_title, record_year, item) for item in pool]
        proposed = [row for row in rows if row["proposed"]]
        others = [row for row in rows if not row["proposed"]]
        return {
            "motif": "ignored",
            "why": "fiche ignorée : elle n'est pas reprise par le rattrapage automatique.",
            "proposed": proposed,
            "others": others,
        }
    if status == "pending" and not candidates:
        return {
            "motif": "pending",
            "why": "validez un candidat pour associer la fiche : rien n'est associé automatiquement.",
            "proposed": [],
            "others": [],
        }
    if status == "no_results":
        return {
            "motif": "no_results",
            "why": "la recherche TMDB n'a rien renvoyé pour ce titre.",
            "proposed": [],
            "others": [],
        }
    if status == "no_token":
        return {
            "motif": "no_token",
            "why": "configurez le jeton TMDB dans les réglages pour proposer des candidats.",
            "proposed": [],
            "others": [],
        }
    pool = list(candidates or [])
    rows = [_candidate_row(record_title, record_year, item) for item in pool]
    proposed = [row for row in rows if row["proposed"]]
    others = [row for row in rows if not row["proposed"]]
    title_years = {
        row.get("year")
        for row in rows
        if row["title_match"] and row.get("year") is not None
    }
    if record_year is None and len(title_years) > 1:
        motif = "multiple_years"
        why = (
            "le titre existe pour plusieurs années et la fiche n'a pas d'année. "
            "Écart non calculable : choisissez le bon titre."
        )
    elif proposed:
        motif = "year_plus_minus_one"
        why = "le titre correspond, l'année diffère d'un an au plus. Rien n'est associé sans votre clic."
    elif record_year is not None and any(
        row["title_match"] and row.get("year_delta") is not None and abs(row["year_delta"]) > 1 for row in rows
    ):
        motif = "year_different"
        why = (
            "le titre correspond mais l'écart d'année dépasse la tolérance (±1 an). "
            "Aucune proposition automatique ; les résultats restent consultables."
        )
    elif status == "pending":
        motif = "pending"
        why = "validez un candidat pour associer la fiche : rien n'est associé automatiquement."
    else:
        motif = status or "pending"
        why = "validez un candidat pour associer la fiche : rien n'est associé automatiquement."
    return {
        "motif": motif,
        "why": why,
        "proposed": proposed,
        "others": others,
    }
