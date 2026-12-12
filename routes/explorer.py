
"""Comment explorer routes."""

import math
import sqlite3
from typing import Any

from flask import Blueprint, abort, current_app, render_template, request

import config
import db
from services.filters import FROM_ANALYSED, MISMATCH_SQL, build_where, parse_filters

bp = Blueprint("explorer", __name__)

PAGE_SIZE = 50
EMPTY_COMMENT_TEXT = "(empty – not analysed)"
_LEFT_JOIN_FEEDBACK = FROM_ANALYSED.replace(" JOIN ", " LEFT JOIN ", 1)


def _parse_page(raw_page: str | None) -> int:
    """Parse a positive 1-based page number from query parameters."""
    if not raw_page:
        return 1

    try:
        page = int(raw_page)
    except ValueError:
        return 1

    return max(1, page)


def _format_row(
    row: sqlite3.Row,
    theme_names: dict[str, str],
) -> dict[str, Any]:
    """Convert a database row into a template-ready comment dictionary."""
    is_blank = (
        row["comment_key"] is None
        or not str(row["comment"] or "").strip()
    )

    theme_key = row["theme"]

    return {
        "feedback_id": row["feedback_id"],
        "date": row["date"],
        "city": row["city"],
        "channel": row["channel"],
        "rating": row["rating"],
        "comment": row["comment"],
        "display_comment": EMPTY_COMMENT_TEXT if is_blank else row["comment"],
        "is_blank": is_blank,
        "sentiment": row["sentiment"],
        "theme": theme_key,
        "theme_label": theme_names.get(theme_key, theme_key) if theme_key else None,
        "is_mismatch": bool(row["is_mismatch"]),
    }


def _fetch_filter_options(
    conn: sqlite3.Connection,
) -> tuple[list[str], list[str], list[str]]:
    """Return distinct city, channel, and month options from feedback."""
    cities = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT city FROM feedback ORDER BY city ASC"
        )
    ]

    channels = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT channel FROM feedback ORDER BY channel ASC"
        )
    ]

    months = [
        r[0]
        for r in conn.execute(
            """
            SELECT DISTINCT substr(date, 1, 7) AS month
            FROM feedback
            ORDER BY month DESC
            """
        )
    ]

    return cities, channels, months


def _fetch_theme_options(
    conn: sqlite3.Connection,
) -> dict[str, str]:
    """Return dynamically discovered theme IDs and their display names."""
    rows = conn.execute(
        """
        SELECT theme_id, theme_name
        FROM discovered_themes
        ORDER BY theme_name
        """
    ).fetchall()

    return {
        row["theme_id"]: row["theme_name"]
        for row in rows
    }


@bp.route("/comments", methods=["GET"])
def comments():
    """Render the Comment Explorer screen with filtering and pagination."""
    filters = parse_filters(request.args)
    page = _parse_page(request.args.get("page"))
    where_sql, where_params = build_where(filters)

    try:
        conn = db.get_db()

        count_sql = f"""
            SELECT
                COUNT(*) AS total_count,
                SUM(CASE WHEN a.comment_key IS NOT NULL THEN 1 ELSE 0 END) AS analysed_count,
                SUM(CASE WHEN a.sentiment = 'negative' THEN 1 ELSE 0 END) AS negative_count,
                SUM(CASE WHEN {MISMATCH_SQL} THEN 1 ELSE 0 END) AS mismatch_count
            FROM {_LEFT_JOIN_FEEDBACK}
            {where_sql}
        """

        counts_row = conn.execute(
            count_sql,
            [
                config.MISMATCH_MIN_RATING,
                config.ANALYSIS_VERSION,
                *where_params,
            ],
        ).fetchone()

        total_count = counts_row["total_count"] or 0

        summary = {
            "total": total_count,
            "analysed": counts_row["analysed_count"] or 0,
            "negative": counts_row["negative_count"] or 0,
            "mismatches": counts_row["mismatch_count"] or 0,
        }

        total_pages = max(1, math.ceil(total_count / PAGE_SIZE))
        page = min(page, total_pages)
        offset = (page - 1) * PAGE_SIZE

        data_sql = f"""
            SELECT
                f.feedback_id,
                f.date,
                f.city,
                f.channel,
                f.rating,
                f.comment,
                f.comment_key,
                a.sentiment,
                a.theme,
                CASE WHEN {MISMATCH_SQL} THEN 1 ELSE 0 END AS is_mismatch
            FROM {_LEFT_JOIN_FEEDBACK}
            {where_sql}
            ORDER BY f.date DESC, f.feedback_id ASC
            LIMIT ? OFFSET ?
        """

        rows = conn.execute(
            data_sql,
            [
                config.MISMATCH_MIN_RATING,
                config.ANALYSIS_VERSION,
                *where_params,
                PAGE_SIZE,
                offset,
            ],
        ).fetchall()

        cities, channels, months = _fetch_filter_options(conn)
        theme_names = _fetch_theme_options(conn)

    except sqlite3.Error:
        current_app.logger.exception("Database error in Comment Explorer")
        abort(500, description="Unable to load comments right now.")

    formatted_comments = [
        _format_row(row, theme_names)
        for row in rows
    ]

    base_query = {
        key: value
        for key, value in filters.items()
        if value
    }

    return render_template(
        "explorer.html",
        comments=formatted_comments,
        filters=filters,
        summary=summary,
        total_count=total_count,
        page=page,
        total_pages=total_pages,
        page_size=PAGE_SIZE,
        shown_count=len(formatted_comments),
        cities=cities,
        channels=channels,
        months=months,
        ratings=[5, 4, 3, 2, 1],
        sentiments=config.SENTIMENTS,
        themes=theme_names,
        base_query=base_query,
    )
