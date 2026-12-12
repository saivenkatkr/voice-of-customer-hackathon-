import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from services.theme_store import import_theme_csv


def main():
    csv_path = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "feedback_themes.csv"
    )

    app = create_app()

    with app.app_context():
        result = import_theme_csv(csv_path)

    print("\nTheme import completed successfully.")
    print(f"Dynamic themes imported: {result['themes_imported']}")
    print(f"Unique comments assigned: {result['comments_assigned']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"\nTheme import failed: {error}")
        raise