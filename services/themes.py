
"""Queries for analysed feedback grouped by dynamically discovered themes."""

import config
from db import get_db
from services.filters import FROM_ANALYSED, build_where


def _where_conditions(where_sql):
    """Return the shared filter fragment without an optional WHERE prefix."""
    fragment = where_sql.strip()

    if fragment[:5].upper() == "WHERE" and (
        len(fragment) == 5 or fragment[5].isspace()
    ):
        fragment = fragment[5:].strip()

    return fragment or "1 = 1"


def theme_counts(f=None):
    """Count analysed comments and sentiments for discovered themes."""
    db = get_db()

    where_sql, where_params = build_where(f or {})
    where_conditions = _where_conditions(where_sql)

    themes = db.execute(
        """
        SELECT theme_id, theme_name
        FROM discovered_themes
        ORDER BY theme_name
        """
    ).fetchall()

    counts = {
        row["theme_id"]: {
            "theme": row["theme_id"],
            "label": row["theme_name"],
            "total": 0,
            "positive": 0,
            "negative": 0,
            "mixed": 0,
        }
        for row in themes
    }

    rows = db.execute(
        f"""
        SELECT
            a.theme AS theme,
            a.sentiment AS sentiment,
            COUNT(*) AS total
        FROM {FROM_ANALYSED}
        WHERE {where_conditions}
        GROUP BY a.theme, a.sentiment
        """,
        [config.ANALYSIS_VERSION, *where_params],
    ).fetchall()

    for row in rows:
        theme = row["theme"]
        sentiment = row["sentiment"]

        if theme not in counts:
            raise ValueError(
                f"Unknown theme in analysis cache: {theme}"
            )

        if sentiment not in config.SENTIMENTS:
            raise ValueError(
                f"Unknown sentiment in analysis cache: {sentiment}"
            )

        counts[theme]["total"] += row["total"]
        counts[theme][sentiment] += row["total"]

    return sorted(
        counts.values(),
        key=lambda item: item["total"],
        reverse=True,
    )


def theme_comments(theme, f=None):
    """Return analysed comments belonging to a discovered theme."""
    db = get_db()

    theme_exists = db.execute(
        """
        SELECT 1
        FROM discovered_themes
        WHERE theme_id = ?
        """,
        (theme,),
    ).fetchone()

    if not theme_exists:
        raise ValueError(f"Unknown theme: {theme}")

    where_sql, where_params = build_where(f or {})
    where_conditions = _where_conditions(where_sql)

    rows = db.execute(
        f"""
        SELECT
            f.feedback_id AS feedback_id,
            f.date AS date,
            f.city AS city,
            f.channel AS channel,
            f.rating AS rating,
            f.comment AS comment,
            a.sentiment AS sentiment
        FROM {FROM_ANALYSED}
        WHERE {where_conditions}
          AND a.theme = ?
        ORDER BY f.date DESC, f.feedback_id
        """,
        [config.ANALYSIS_VERSION, *where_params, theme],
    ).fetchall()

    return [dict(row) for row in rows]
