
"""Insights Dashboard routes."""

from flask import Blueprint, jsonify, render_template, request

from config import SENTIMENTS
from db import get_db
from services.filters import parse_filters
from services.stats import dashboard_filter_options, dashboard_stats, overview_counts

bp = Blueprint("dashboard", __name__)


def _fetch_theme_options():
    """Load dynamically discovered themes from the database."""
    rows = get_db().execute(
        """
        SELECT theme_id, theme_name
        FROM discovered_themes
        ORDER BY theme_name
        """
    ).fetchall()

    return {row["theme_id"]: row["theme_name"] for row in rows}


@bp.get("/")
def index():
    filters = parse_filters(request.args)

    return render_template(
        "dashboard.html",
        filters=filters,
        has_filters=any(filters.values()),
        ratings=range(1, 6),
        sentiments=SENTIMENTS,
        themes=_fetch_theme_options(),
        dashboard_data=_snapshot(filters),
        **dashboard_filter_options(),
    )


@bp.get("/api/stats")
def stats():
    return jsonify(_snapshot(parse_filters(request.args)))


def _snapshot(filters):
    return {**dashboard_stats(filters), "counts": overview_counts(filters)}
