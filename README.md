
## AI Features

1. **Dynamic Theme Discovery** – Sentence Transformers generate semantic embeddings from customer feedback. DBSCAN groups similar comments into microclusters, and an LLM identifies meaningful themes from the actual feedback.
2. **Sentiment Classification** – The LLM classifies each non-empty comment as positive, negative, or mixed.
3. **Executive Summary** – Generates a one-page AI-written report using metrics calculated directly from SQL data.

## Dynamic Theme Discovery

Themes are not restricted to a predefined list.

The application:
- Generates sentence embeddings using `all-MiniLM-L6-v2`.
- Groups semantically similar comments using DBSCAN.
- Uses an LLM to identify and name meaningful themes.
- Assigns each unique comment one primary theme.
- Stores discovered themes and comment assignments in SQLite.
- Reuses stored assignments during sentiment analysis.

This allows the application to discover themes from new customer feedback instead of relying on manually defined categories.

## Data Processing and Caching

The supplied dataset contains 200 feedback rows:
- 195 non-empty comments.
- 5 blank comments excluded from AI analysis.
- 32 unique non-empty comment texts.
- 8 dynamically discovered themes.

Repeated comments are processed once using a SHA-256 comment key. Analysis results are cached in SQLite to reduce unnecessary LLM API calls.

## Validation

The application validates:
- Blank comments are excluded from AI analysis.
- Every non-empty unique comment has one primary theme.
- Every analysed comment has a valid sentiment.
- Theme assignments remain consistent across repeated comments.
- Rating-versus-sentiment mismatches are highlighted.

## Technology Stack

- **Backend:** Python, Flask
- **Database:** SQLite
- **Data Processing:** Pandas
- **NLP:** Sentence Transformers
- **Clustering:** Scikit-learn (DBSCAN)
- **AI:** Gemini API with Groq fallback
- **Frontend:** HTML, CSS, JavaScript
