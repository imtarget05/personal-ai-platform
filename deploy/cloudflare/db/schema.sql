-- News articles (from RSS cron)
CREATE TABLE IF NOT EXISTS news (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL,
  title TEXT NOT NULL,
  url TEXT UNIQUE NOT NULL,
  summary TEXT,
  published_at TEXT,
  crawled_at TEXT DEFAULT (datetime('now')),
  category TEXT
);
CREATE INDEX IF NOT EXISTS idx_news_crawled ON news(crawled_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_source ON news(source);

-- Edge sessions metadata
CREATE TABLE IF NOT EXISTS edge_sessions (
  session_id TEXT PRIMARY KEY,
  user_agent TEXT,
  ip_address TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  last_active_at TEXT DEFAULT (datetime('now'))
);

-- Cost snapshots (synced from local cost_tracker)
CREATE TABLE IF NOT EXISTS cost_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  snapshot_at TEXT DEFAULT (datetime('now')),
  total_cost_usd REAL,
  by_provider TEXT,
  by_model TEXT
);
CREATE INDEX IF NOT EXISTS idx_cost_snapshot ON cost_snapshots(snapshot_at DESC);
