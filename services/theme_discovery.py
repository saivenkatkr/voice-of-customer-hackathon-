
"""Discover dynamic customer feedback themes.

Pipeline:
1. Load and clean customer feedback.
2. Embed unique comments using Sentence Transformers.
3. Use frequency-weighted DBSCAN to discover micro-clusters.
4. Ask the existing Gemini/Groq LLM client to consolidate micro-clusters.
5. Save the discovered theme for every original feedback record.
"""

from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from sklearn.cluster import DBSCAN

import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.llm import generate_json, LLMError


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = PROJECT_ROOT / "data" / "raw" / "customer_feedback.csv"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "feedback_themes.csv"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

EPS = 0.35
MIN_SAMPLES = 2

load_dotenv(PROJECT_ROOT / ".env", override=True)


# ---------------------------------------------------------
# Step 1: Load and prepare feedback
# ---------------------------------------------------------

def load_feedback():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE, encoding="utf-8-sig")

    required_columns = {"feedback_id", "comment"}
    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(f"Missing CSV columns: {missing}")

    df["comment"] = df["comment"].fillna("").astype(str).str.strip()

    valid_comments = df.loc[df["comment"] != "", "comment"]

    if valid_comments.empty:
        raise ValueError("No non-empty customer comments found.")

    print(f"Total feedback records: {len(df)}")
    print(f"Valid comments: {len(valid_comments)}")
    print(f"Blank comments: {len(df) - len(valid_comments)}")
    print(f"Unique comments: {valid_comments.nunique()}")

    return df, valid_comments


# ---------------------------------------------------------
# Step 2: Create embeddings and DBSCAN micro-clusters
# ---------------------------------------------------------

def discover_micro_clusters(valid_comments):
    frequencies = valid_comments.value_counts()

    unique_comments = frequencies.index.tolist()
    sample_weights = frequencies.values

    print("\nLoading sentence transformer model...")

    model = SentenceTransformer(MODEL_NAME)

    embeddings = model.encode(
        unique_comments,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    print(f"Embedding matrix shape: {embeddings.shape}")

    clustering = DBSCAN(
        eps=EPS,
        min_samples=MIN_SAMPLES,
        metric="cosine"
    )

    labels = clustering.fit_predict(
        embeddings,
        sample_weight=sample_weights
    )

    comment_to_microcluster = {}
    microclusters = {}

    noise_number = 0

    for comment, label, frequency in zip(
        unique_comments, labels, sample_weights
    ):
        if label == -1:
            # Do not combine all noise comments into one group.
            microcluster_id = f"noise_{noise_number}"
            noise_number += 1
        else:
            microcluster_id = f"cluster_{label}"

        comment_to_microcluster[comment] = microcluster_id

        if microcluster_id not in microclusters:
            microclusters[microcluster_id] = {
                "microcluster_id": microcluster_id,
                "total_feedback": 0,
                "comments": []
            }

        microclusters[microcluster_id]["total_feedback"] += int(frequency)

        microclusters[microcluster_id]["comments"].append({
            "comment": comment,
            "frequency": int(frequency)
        })

    print(f"\nMicro-clusters discovered: {len(microclusters)}")

    for microcluster_id, details in microclusters.items():
        print(
            f"{microcluster_id}: "
            f"{details['total_feedback']} feedback records"
        )

    return comment_to_microcluster, list(microclusters.values())


# ---------------------------------------------------------
# Step 3: Consolidate micro-clusters using the LLM
# ---------------------------------------------------------


def consolidate_themes(microclusters):
    """
    Ask the LLM to discover themes and assign each unique comment
    to exactly one primary theme.
    """

    # Convert micro-clusters into individual comment records.
    comment_records = []
    comment_id_to_text = {}

    counter = 1

    for cluster in microclusters:
        for item in cluster["comments"]:
            comment_id = f"comment_{counter:03d}"

            comment_text = item["comment"]

            comment_records.append({
                "comment_id": comment_id,
                "comment": comment_text,
                "frequency": item["frequency"],
                "microcluster_id": cluster["microcluster_id"]
            })

            comment_id_to_text[comment_id] = comment_text
            counter += 1

    system_prompt = """
You are an expert Voice of Customer analyst.

Your task is to discover meaningful business themes from individual
customer feedback comments.

You will receive:
- Unique customer comments
- Their frequency in the dataset
- Their DBSCAN micro-cluster IDs

IMPORTANT RULES:

1. Discover themes from the actual customer comments.
2. Do not use a predefined or hardcoded theme list.
3. Give each theme a short, meaningful business name.
4. Assign EVERY comment to exactly ONE primary theme.
5. You may assign comments from the same micro-cluster to
   DIFFERENT themes when their actual meanings differ.
6. Do not combine unrelated issues just because they share words.
7. Consider the complete meaning of each comment.
8. Preserve positive and negative feedback.
9. Hinglish comments must also be understood and classified.
10. Use the frequency field as supporting information, not as
    a reason to create a separate theme.
11. Avoid creating a separate theme for every individual comment.
12. Every generated theme must have at least one assigned comment.

Return a single JSON object in this exact structure:

{
  "themes": [
    {
      "theme_id": "theme_1",
      "theme_name": "Example theme",
      "description": "Short business explanation."
    }
  ],
  "assignments": [
    {
      "comment_id": "comment_001",
      "theme_id": "theme_1"
    }
  ]
}

Return JSON only. Do not include markdown or explanations.
"""

    payload = {
        "task": "Discover dynamic themes and assign every unique comment.",
        "comments": comment_records
    }

    print(
        f"\nSending {len(comment_records)} unique comments "
        "to the LLM for individual theme assignment..."
    )

    result, provider, model = generate_json(
        system_prompt,
        payload,
        purpose="themes",
        items=len(comment_records)
    )

    print(f"LLM provider: {provider}")
    print(f"LLM model: {model}")

    themes = result.get("themes")
    assignments = result.get("assignments")

    if not isinstance(themes, list) or not themes:
        raise ValueError("LLM returned no valid themes.")

    if not isinstance(assignments, list):
        raise ValueError("LLM returned invalid assignments.")

    # Validate theme definitions.
    theme_ids = set()

    for theme in themes:
        required = {"theme_id", "theme_name", "description"}

        if not required.issubset(theme):
            raise ValueError("A theme is missing required fields.")

        theme_id = theme["theme_id"]

        if not all(
            isinstance(theme[field], str) and theme[field].strip()
            for field in required
        ):
            raise ValueError("A theme contains empty or invalid fields.")

        if theme_id in theme_ids:
            raise ValueError(f"Duplicate theme ID: {theme_id}")

        theme_ids.add(theme_id)

    # Validate individual comment assignments.
    expected_comment_ids = set(comment_id_to_text)
    assigned_comment_ids = set()

    comment_to_theme = {}

    for assignment in assignments:
        if not isinstance(assignment, dict):
            raise ValueError("Invalid assignment format.")

        comment_id = assignment.get("comment_id")
        theme_id = assignment.get("theme_id")

        if comment_id not in expected_comment_ids:
            raise ValueError(f"Unknown comment ID: {comment_id}")

        if comment_id in assigned_comment_ids:
            raise ValueError(
                f"Comment assigned more than once: {comment_id}"
            )

        if theme_id not in theme_ids:
            raise ValueError(f"Unknown theme ID: {theme_id}")

        assigned_comment_ids.add(comment_id)

        comment_text = comment_id_to_text[comment_id]

        theme_details = next(
            theme for theme in themes
            if theme["theme_id"] == theme_id
        )

        comment_to_theme[comment_text] = theme_details

    # Ensure no comment was omitted.
    missing_comments = expected_comment_ids - assigned_comment_ids

    if missing_comments:
        raise ValueError(
            f"LLM omitted {len(missing_comments)} comments: "
            f"{missing_comments}"
        )

    print(f"\nDynamic themes discovered: {len(themes)}")

    for theme in themes:
        count = sum(
            1 for assigned_theme in comment_to_theme.values()
            if assigned_theme["theme_id"] == theme["theme_id"]
        )

        print(f"\n{theme['theme_name']}")
        print(f"Description: {theme['description']}")
        print(f"Unique comments assigned: {count}")

    return themes, comment_to_theme


# ---------------------------------------------------------
# Step 4: Map discovered themes to original feedback
# ---------------------------------------------------------


def save_results(df, comment_to_microcluster, themes, comment_to_theme):
    """
    Map individual comments to their generated themes
    and save the results for every original feedback record.
    """

    # Preserve the DBSCAN micro-cluster information.
    df["microcluster_id"] = df["comment"].map(
        comment_to_microcluster
    )

    # Assign theme IDs at the individual comment level.
    df["theme_id"] = df["comment"].map(
        lambda comment: (
            comment_to_theme[comment]["theme_id"]
            if comment in comment_to_theme
            else "empty_comment"
        )
    )

    df["theme_name"] = df["comment"].map(
        lambda comment: (
            comment_to_theme[comment]["theme_name"]
            if comment in comment_to_theme
            else "Empty Comment"
        )
    )

    df["theme_description"] = df["comment"].map(
        lambda comment: (
            comment_to_theme[comment]["description"]
            if comment in comment_to_theme
            else "No customer comment was provided."
        )
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n--------------------------------")
    print("THEME DISCOVERY COMPLETED")
    print("--------------------------------")

    print(f"Original records: {len(df)}")
    print(f"Discovered themes: {len(themes)}")
    print(f"Output file: {OUTPUT_FILE}")

    print("\nFeedback count by theme:")
    print(df["theme_name"].value_counts().to_string())


# ---------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------

def main():
    print("STARTING DYNAMIC THEME DISCOVERY")

    try:
        df, valid_comments = load_feedback()

        comment_to_microcluster, microclusters = (
            discover_micro_clusters(valid_comments)
        )

        themes, comment_to_theme = consolidate_themes(microclusters)

        save_results(df, comment_to_microcluster, themes, comment_to_theme)

    except LLMError as error:
        print(f"\nAI ERROR: {error.user_message}")
        raise

    except Exception as error:
        print(f"\nPIPELINE ERROR: {error}")
        raise


if __name__ == "__main__":
    main()
