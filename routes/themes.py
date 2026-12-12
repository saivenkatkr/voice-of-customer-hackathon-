
"""Routes for dynamic theme analytics and comment details."""

from flask import Blueprint, abort, render_template, request

import config
from db import get_db
from services.filters import FROM_ANALYSED, build_where, parse_filters
from services.themes import theme_comments, theme_counts


bp = Blueprint("themes", __name__)


def _where_conditions(where_sql):
    """Return the shared filter fragment without an optional WHERE prefix."""
    fragment = where_sql.strip()

    if fragment[:5].upper() == "WHERE" and (
        len(fragment) == 5 or fragment[5].isspace()
    ):
        fragment = fragment[5:].strip()

    return fragment or "1 = 1"


def _filter_options():
    """Return dropdown values for the shared filter form."""
    db = get_db()

    theme_rows = db.execute(
        """
        SELECT theme_id, theme_name
        FROM discovered_themes
        ORDER BY theme_name
        """
    ).fetchall()

    return {
        "cities": [
            r[0] for r in db.execute(
                "SELECT DISTINCT city FROM feedback ORDER BY city"
            )
        ],
        "channels": [
            r[0] for r in db.execute(
                "SELECT DISTINCT channel FROM feedback ORDER BY channel"
            )
        ],
        "months": [
            r[0] for r in db.execute(
                """
                SELECT DISTINCT substr(date, 1, 7) AS month
                FROM feedback
                ORDER BY month
                """
            )
        ],
        "ratings": [5, 4, 3, 2, 1],
        "sentiments": config.SENTIMENTS,
        "themes": {
            row["theme_id"]: row["theme_name"]
            for row in theme_rows
        },
    }


@bp.get("/themes")
def index():
    """Render the filtered dynamic theme summary."""
    filters = parse_filters(request.args)
    counts = theme_counts(filters)

    where_sql, where_params = build_where(filters)
    where_conditions = _where_conditions(where_sql)

    result = get_db().execute(
        f"""
        SELECT COUNT(*) AS total
        FROM {FROM_ANALYSED}
        WHERE {where_conditions}
        """,
        [config.ANALYSIS_VERSION, *where_params],
    ).fetchone()

    analysed_total = result["total"]
    theme_total = sum(item["total"] for item in counts)

    return render_template(
        "themes.html",
        theme_rows=counts,
        filters=filters,
        analysed_total=analysed_total,
        theme_total=theme_total,
        totals_match=theme_total == analysed_total,
        **_filter_options(),
    )


@bp.get("/themes/<theme>")
def detail(theme):
    """Render analysed comments for one discovered theme."""
    theme_row = get_db().execute(
        """
        SELECT theme_id, theme_name
        FROM discovered_themes
        WHERE theme_id = ?
        """,
        (theme,),
    ).fetchone()

    if not theme_row:
        abort(404)

    filters = parse_filters(request.args)
    comments = theme_comments(theme, filters)

    return render_template(
        "theme_detail.html",
        theme=theme,
        theme_label=theme_row["theme_name"],
        comments=comments,
        mismatch_min_rating=config.MISMATCH_MIN_RATING,
    )
