import csv
from datetime import datetime, timezone
from pathlib import Path

from db import get_db
from services.text_utils import comment_key


REQUIRED_COLUMNS = {
    "comment",
    "theme_id",
    "theme_name",
    "theme_description",
}


def import_theme_csv(csv_path):
    """
    Import discovered themes and comment-to-theme assignments.

    Blank comments are ignored. Every non-empty comment must have
    exactly one valid discovered theme.
    """
    path = Path(csv_path)

    if not path.exists():
        raise FileNotFoundError(f"Theme CSV not found: {path}")

    theme_definitions = {}
    assignments = {}

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("The theme CSV is empty or has no header.")

        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(
                "Theme CSV is missing required columns: "
                + ", ".join(sorted(missing))
            )

        for line_number, row in enumerate(reader, start=2):
            key = comment_key(row.get("comment"))

            # Blank comments are intentionally excluded from theme analysis.
            if key is None:
                continue

            theme_id = (row.get("theme_id") or "").strip()
            theme_name = (row.get("theme_name") or "").strip()
            description = (row.get("theme_description") or "").strip()

            if not theme_id or not theme_name:
                raise ValueError(
                    f"Missing theme ID or name on CSV line {line_number}."
                )

            if not description:
                description = theme_name

            definition = {
                "theme_name": theme_name,
                "description": description,
            }

            if theme_id in theme_definitions:
                if theme_definitions[theme_id] != definition:
                    raise ValueError(
                        f"Inconsistent details for theme '{theme_id}' "
                        f"on CSV line {line_number}."
                    )
            else:
                theme_definitions[theme_id] = definition

            if key in assignments and assignments[key] != theme_id:
                raise ValueError(
                    f"The same comment has multiple themes on CSV "
                    f"line {line_number}."
                )

            assignments[key] = theme_id

    if not assignments:
        raise ValueError("No non-empty comments with theme assignments found.")

    # Verify that every theme assignment belongs to a comment already
    # imported into the application's feedback table.
    db = get_db()

    feedback_keys = {
        row["comment_key"]
        for row in db.execute(
            """
            SELECT DISTINCT comment_key
            FROM feedback
            WHERE comment_key IS NOT NULL AND comment_key != ''
            """
        ).fetchall()
    }

    missing_feedback = set(assignments) - feedback_keys
    if missing_feedback:
        raise ValueError(
            f"{len(missing_feedback)} comments in the theme CSV are not "
            "present in the feedback table. Import the feedback CSV first."
        )

    missing_assignments = feedback_keys - set(assignments)
    if missing_assignments:
        raise ValueError(
            f"{len(missing_assignments)} non-empty feedback comments have "
            "no theme assignment in the theme CSV."
        )

    created_at = datetime.now(timezone.utc).isoformat()

    # Replace the stored theme registry and assignments only after all
    # CSV and database validation has succeeded.
    with db:
        db.execute("DELETE FROM comment_theme_assignments")
        db.execute("DELETE FROM discovered_themes")

        db.executemany(
            """
            INSERT INTO discovered_themes
                (theme_id, theme_name, description, created_at)
            VALUES (?, ?, ?, ?)
            """,
            [
                (theme_id, details["theme_name"], details["description"], created_at)
                for theme_id, details in theme_definitions.items()
            ],
        )

        db.executemany(
            """
            INSERT INTO comment_theme_assignments (comment_key, theme_id)
            VALUES (?, ?)
            """,
            list(assignments.items()),
        )

    return {
        "themes_imported": len(theme_definitions),
        "comments_assigned": len(assignments),
    }