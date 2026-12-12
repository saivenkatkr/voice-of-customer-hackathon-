"""Insights Dashboard routes owned by Arpit."""

from flask import Blueprint, jsonify, render_template, request

from config import SENTIMENTS, THEMES
from services.filters import parse_filters
from services.stats import dashboard_filter_options, dashboard_stats, overview_counts

bp = Blueprint("dashboard", __name__)


@bp.get("/")
def index():
    filters = parse_filters(request.args)
    return render_template(
        "dashboard.html",
        filters=filters,
        has_filters=any(filters.values()),
        ratings=range(1, 6),
        sentiments=SENTIMENTS,
        themes=THEMES,
        dashboard_data=_snapshot(filters),
        **dashboard_filter_options(),
    )


@bp.get("/api/stats")
def stats():
    return jsonify(_snapshot(parse_filters(request.args)))


def _snapshot(filters):
    return {**dashboard_stats(filters), "counts": overview_counts(filters)}
