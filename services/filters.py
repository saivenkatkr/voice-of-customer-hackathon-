
"""Shared filter and SQL helpers."""

from datetime import datetime
from typing import Any, Mapping

import config

FILTER_KEYS = (
    "city",
    "channel",
    "rating",
    "sentiment",
    "theme",
    "month",
    "mismatch",
    "q",
)

FROM_ANALYSED = (
    "feedback f JOIN analysis_cache a "
    "ON a.comment_key = f.comment_key AND a.analysis_version = ?"
)

MISMATCH_SQL = "(f.rating >= ? AND a.sentiment = 'negative')"


def _escape_like(value: str) -> str:
    """Escape SQLite LIKE wildcard characters."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _is_valid_month(value: str) -> bool:
    """Return True if value is a valid YYYY-MM month string."""
    if len(value) != 7:
        return False

    try:
        datetime.strptime(value, "%Y-%m")
        return True
    except ValueError:
        return False


def parse_filters(args: Mapping[str, Any] | None) -> dict[str, str]:
    """Extract and normalise supported filter parameters."""
    source = args or {}
    parsed: dict[str, str] = {}

    for key in FILTER_KEYS:
        raw = source.get(key, "")
        parsed[key] = str(raw).strip() if raw is not None else ""

    mismatch_val = parsed["mismatch"].lower()
    parsed["mismatch"] = "1" if mismatch_val in ("1", "true", "on") else ""

    return parsed


def build_where(f: Mapping[str, Any] | None) -> tuple[str, list[Any]]:
    """Build a parameterised SQL WHERE clause and params list."""
    filters = f or {}
    clauses: list[str] = []
    params: list[Any] = []

    city = str(filters.get("city") or "").strip()
    if city:
        clauses.append("f.city = ?")
        params.append(city)

    channel = str(filters.get("channel") or "").strip()
    if channel:
        clauses.append("f.channel = ?")
        params.append(channel)

    rating_raw = str(filters.get("rating") or "").strip()
    if rating_raw:
        try:
            rating = int(rating_raw)
        except ValueError:
            rating = 0

        if 1 <= rating <= 5:
            clauses.append("f.rating = ?")
            params.append(rating)

    sentiment = str(filters.get("sentiment") or "").strip()
    if sentiment and sentiment in config.SENTIMENTS:
        clauses.append("a.sentiment = ?")
        params.append(sentiment)

    # Theme IDs are dynamically discovered and stored in analysis_cache.
    # Do not validate against a hard-coded theme dictionary.
    theme = str(filters.get("theme") or "").strip()
    if theme:
        clauses.append("a.theme = ?")
        params.append(theme)

    month = str(filters.get("month") or "").strip()
    if month and _is_valid_month(month):
        clauses.append("substr(f.date, 1, 7) = ?")
        params.append(month)

    if str(filters.get("mismatch") or "").strip() == "1":
        clauses.append(MISMATCH_SQL)
        params.append(config.MISMATCH_MIN_RATING)

    q = str(filters.get("q") or "").strip()
    if q:
        pattern = f"%{_escape_like(q)}%"
        clauses.append(
            "(f.feedback_id LIKE ? ESCAPE '\\' "
            "OR f.comment LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern])

    if not clauses:
        return "", []

    return "WHERE " + " AND ".join(clauses), params
