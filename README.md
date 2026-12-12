# QuickBite – Voice of Customer

A web app that reads QuickBite customer feedback, uses AI to label every comment with a **sentiment** and a **theme**, and shows the product team what customers are unhappy about, where, and through which channel. It ends with a one-page **executive summary** that can be shared with leadership.

Built by Team 4 for the Microland Campus Build Challenge (VNIT Nagpur), problem **P4: Voice of Customer – Feedback Analyser**.

---

## What the app does

| # | Screen | Route | What you can do |
|---|---|---|---|
| 1 | **Upload & Analyse** | `/upload` | Upload a CSV, see total / blank / valid / unique counts, run AI analysis with a live progress bar |
| 2 | **Insights Dashboard** | `/` | Sentiment split, rating distribution, monthly trend, city and channel breakdowns – every chart follows the filters |
| 3 | **Themes** | `/themes` | Comment count and sentiment per theme, click a theme to read its comments; a check line confirms theme totals = analysed comments |
| 4 | **Comment Explorer** | `/comments` | Search and filter by city, channel, rating, sentiment, theme and month; rating-vs-sentiment mismatches are highlighted and can be isolated with one filter |
| 5 | **Executive Summary** | `/summary` | AI-written one-page report: headline, top 3 issues with counts and sample comments, recommended actions – copy to clipboard or download as `.md` |

### AI features (live API calls)
1. **Sentiment + theme classification** – every non-blank comment gets one sentiment (`positive`, `negative`, `mixed`) and one theme from a fixed list. Works for English and Hinglish.
2. **Executive summary** – the AI writes the wording; **every number comes from our own SQL**, so the summary always matches the dashboard.

---

## How it works

```
CSV ──► importer ──► feedback table ──► classifier ──► analysis_cache ──► dashboard / themes / explorer / summary
          (normalise text,               (batches of 8 unique texts,        (all screens read the same
           hash comment_key)              validated JSON, cached)            analysed rows)
```

**Batching.** Many comments repeat word-for-word. The importer normalises each comment and stores a SHA-256 `comment_key`. The classifier sends only **unique, not-yet-analysed** texts, **8 per AI call**. The supplied data has 195 valid comments but only 32 unique texts, so a full analysis takes **4 calls instead of 195**.

**Caching.** Results are stored in `analysis_cache` by `(comment_key, analysis_version)`. A comment is never analysed twice: running the analysis again, or uploading a file that contains already-seen comments, makes **0 AI calls**. Every call is logged in `llm_calls`, which is how we prove it.

**Validation.** The AI must return JSON with one result per input id. Sentiment must be one of the three allowed values and theme must be one of the fixed theme keys. Anything else is rejected and the comment stays pending, so theme names can never drift ("Late delivery" vs "Delivery delay").

**Numbers that match.** The dashboard, Themes and Summary all count rows through the same SQL join (`FROM_ANALYSED` in `services/filters.py`). The summary's facts are calculated in code, and the AI's text is checked: any number it writes that is not in those facts is rejected.

**Errors never crash the app.** `services/llm.py` wraps every provider call with a 30 s timeout, one retry for malformed JSON, and a fallback from Gemini to Groq. Failures become friendly messages ("rate limit reached – wait a minute and press Resume"), and the last good summary stays on screen.

---

## Business rules enforced in code

| Rule | Where |
|---|---|
| Blank comments are counted but never sent to the AI | `services/importer.py`, `services/classifier.py` |
| Every valid comment gets exactly one sentiment (positive / negative / mixed) and one theme | `services/classifier.py`, DB `CHECK` constraint in `schema.sql` |
| Theme names come only from the fixed list in `config.THEMES` | `config.py`, `services/classifier.py` |
| A comment is never analysed twice (cache) | `analysis_cache` primary key + `services/classifier.py` |
| Rating mismatch = 5★ rating with negative sentiment | `MISMATCH_SQL` in `services/filters.py` |
| Every number in the executive summary matches the dashboard | `services/summary.py` (`build_facts`, `validate_report`) |
| Invalid uploads are rejected with a clear message | `services/importer.py` |

### Themes
`delivery`, `food_quality`, `order_accuracy`, `payments_refunds`, `pricing_fees`, `app_experience`, `support`, `other`

---

## Supported CSV formats

**1. Feedback export (original data pack)**
`feedback_id, date, city, channel, rating (1–5), comment`

**2. App-store review export (change request)**
`review_id, posted_on, store, app_version, score_out_of_10, review_text`

The importer detects the format from the header and converts review exports to the standard columns:

| Review export | Stored as |
|---|---|
| `review_id` | `feedback_id` |
| `posted_on` (`2026-11-13 19:00`) | `date` (`2026-11-13`) |
| `store` iOS / Android | `channel` App Store / Play Store |
| — (no city in this export) | `city` = `Unknown` |
| `score_out_of_10` 1–10 | `rating` 1–5 (`(score + 1) // 2`, so 9–10 → 5★) |
| `review_text` | `comment` |

Uploading a second file adds to the existing data (rows are upserted by id). To look at one file on its own, stop the app, delete `instance/quickbite.db`, start again and upload.

---

## Getting started (Windows)

**Requirements:** Python 3.11+ and a free API key from [Groq](https://console.groq.com) and/or [Google AI Studio](https://aistudio.google.com) (Gemini).

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and add at least one key (never commit this file):

```
GEMINI_API_KEY=your-gemini-key
GEMINI_MODEL=gemini-3.5-flash-lite
GROQ_API_KEY=your-groq-key
GROQ_MODEL=openai/gpt-oss-20b
```

With both keys, Gemini is tried first and Groq is the fallback. With one key, that provider is used.

Run the app:

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app run
```

Open http://127.0.0.1:5000. The SQLite database is created automatically in `instance/quickbite.db`.

Optional – import from the command line instead of the Upload page:

```powershell
.\.venv\Scripts\python.exe -m flask --app app:create_app import-feedback "path\to\customer_feedback.csv"
```

---

## Demo walk-through

1. **Upload & Analyse** → upload `customer_feedback.csv` → *Imported 195 valid comments (200 total, 5 blank, 32 unique texts)*.
2. Click **Analyse all** → 4 batches → 195 / 195 analysed. Click again → *All comments already analysed – 0 AI calls (served from cache)*.
3. **Insights Dashboard** → pick City = Mumbai → every chart and card updates (35 rows).
4. **Themes** → *Theme total = 195 = analysed comments ✓* → click **Delivery time & rider** to read its comments.
5. **Comment Explorer** → tick **Mismatches only** → 5 highlighted rows, e.g. **FB088**: 5★ but *"bhai 1 ghanta lag gaya delivery mein, khana thanda tha"* (Hinglish: delivery took an hour, food was cold).
6. **Executive Summary** → **Generate** → the top issue's count matches the Themes page → **Copy** / **Download**. Press Generate again → reused, 0 AI calls.

### Expected numbers on the supplied data

| Metric | Value |
|---|---|
| Feedback rows | 200 |
| Blank comments (excluded from AI) | 5 |
| Valid / analysed comments | 195 |
| Unique comment texts | 32 (→ 4 AI calls) |
| Rating mismatches (5★ + negative) | 5 – FB022, FB078, FB088, FB134, FB138 |

Exact sentiment and theme counts can vary slightly between fresh analyses, because they come from a live model. Once cached they stay fixed.

---

## Project structure

```
app.py                  Flask app factory, blueprint registration, import-feedback CLI
config.py               Shared constants: themes, sentiments, batch size, versions, mismatch rule
db.py                   SQLite connection per request + schema initialisation
schema.sql              feedback, analysis_cache, llm_calls, summary_cache
services/
  text_utils.py         Comment normalisation + SHA-256 comment_key
  importer.py           CSV validation, format detection, upsert
  filters.py            Shared filter parsing, WHERE builder, FROM_ANALYSED, MISMATCH_SQL
  llm.py                Shared AI client: Gemini/Groq, timeout, retry, fallback, call log
  classifier.py         Batching, prompt, output validation, cache writes, progress
  stats.py              Dashboard numbers
  themes.py             Theme counts and theme drill-down
  summary.py            Facts in SQL, AI report, validation, cache, Markdown export
routes/                 One Flask blueprint per screen
templates/              Jinja templates (base layout + one per screen + shared filter form)
static/                 site.css and one JS file per screen (Chart.js from CDN)
```

---

## Team

| Member | GitHub | Module owned |
|---|---|---|
| Arpit Singh | arpitKSi | Insights Dashboard, app skeleton (app factory, schema, config, `db.py`), `stats.py`, integration |
| Kapil Mahale | Kapilmahale | Comment Explorer, CSV importer, text normalisation, shared filters |
| Rishabh | Rishabh-0909 | Upload & Analyse, classifier (batching, cache, validation), change-request import support |
| Meghana | talelma-meghana | Themes screen and theme drill-down |
| Sai Venkat | saivenkatkr | Executive Summary, shared LLM client (`llm.py`), slides |

## AI usage
We used AI coding assistants while building this app. Each member's real prompts, an AI mistake they caught, and how they fixed it are recorded in [`PROMPTS.md`](PROMPTS.md).

## Known limitations
- Sentiment and theme labels come from a live model and are not hand-verified for every comment.
- The app-store review export has no city, so those rows appear as `Unknown`. `app_version` is read but not stored yet.
- A single local user. There is no login and no multi-user locking on the SQLite database.
