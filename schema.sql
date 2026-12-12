CREATE TABLE IF NOT EXISTS feedback (
    feedback_id TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    city TEXT NOT NULL,
    channel TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT NOT NULL DEFAULT '',
    comment_key TEXT
);

CREATE TABLE IF NOT EXISTS analysis_cache (
    comment_key TEXT NOT NULL,
    analysis_version TEXT NOT NULL,
    sentiment TEXT NOT NULL CHECK (sentiment IN ('positive', 'negative', 'mixed')),
    theme TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    analysed_at TEXT NOT NULL,
    PRIMARY KEY (comment_key, analysis_version)
);

CREATE TABLE IF NOT EXISTS llm_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purpose TEXT NOT NULL,
    items INTEGER,
    provider TEXT,
    model TEXT,
    ok INTEGER NOT NULL,
    error TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS summary_cache (
    snapshot_key TEXT PRIMARY KEY,
    facts_json TEXT NOT NULL,
    report_json TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
