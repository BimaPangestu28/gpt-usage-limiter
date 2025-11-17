-- Create limiters table
CREATE TABLE IF NOT EXISTS limiters (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    limiter_code TEXT UNIQUE NOT NULL,
    base_url TEXT NOT NULL,
    budget_limit REAL NOT NULL,
    period_type TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Create usage_records table
CREATE TABLE IF NOT EXISTS usage_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    total_tokens INTEGER NOT NULL,
    cost REAL NOT NULL,
    timestamp TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_usage_records_user_id_timestamp ON usage_records(user_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_usage_records_timestamp ON usage_records(timestamp);
CREATE INDEX IF NOT EXISTS idx_limiters_code ON limiters(limiter_code);
