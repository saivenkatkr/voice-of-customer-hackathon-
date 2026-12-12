"""Shared constants from the team contract."""

from pathlib import Path

ANALYSIS_VERSION = "v1"
SENTIMENTS = ("positive", "negative", "mixed")
THEMES = {
    "delivery": "Delivery time & rider",
    "food_quality": "Food quality",
    "order_accuracy": "Wrong / missing items & quantity",
    "payments_refunds": "Payments & refunds",
    "pricing_fees": "Prices, fees & coupons",
    "app_experience": "App performance & login",
    "support": "Customer support",
    "other": "Other",
}
BATCH_SIZE = 8
MISMATCH_MIN_RATING = 5
SUMMARY_PROMPT_VERSION = "s1"
DB_PATH = Path(__file__).resolve().parent / "instance" / "quickbite.db"
