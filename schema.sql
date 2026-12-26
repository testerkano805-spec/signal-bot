PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  telegram_id TEXT PRIMARY KEY,
  username TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  platform TEXT NOT NULL CHECK(platform IN ('yandex_tasks','unu','sproutgigs')),
  title TEXT NOT NULL,
  reward_amount REAL NOT NULL CHECK(reward_amount > 0),
  reward_currency TEXT NOT NULL DEFAULT 'RUB',
  estimated_minutes INTEGER NOT NULL DEFAULT 5 CHECK(estimated_minutes > 0),
  task_url TEXT,
  status TEXT NOT NULL DEFAULT 'available'
    CHECK(status IN ('available','in_progress','submitted','approved','rejected','cancelled')),
  evidence_url TEXT,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER REFERENCES tasks(id),
  payout_id INTEGER REFERENCES payouts(id),
  entry_type TEXT NOT NULL CHECK(entry_type IN ('earning','payout','adjustment')),
  amount REAL NOT NULL,
  currency TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('pending','confirmed','failed')),
  reference TEXT,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ledger_task_earning
  ON ledger(task_id) WHERE task_id IS NOT NULL AND entry_type='earning';

CREATE TABLE IF NOT EXISTS payouts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  platform TEXT NOT NULL,
  amount REAL NOT NULL CHECK(amount > 0),
  currency TEXT NOT NULL,
  method TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('requested','sent','received','failed')),
  external_reference TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ledger_payout ON ledger(payout_id) WHERE payout_id IS NOT NULL AND entry_type='payout';

CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_ledger_status ON ledger(status);
CREATE INDEX IF NOT EXISTS idx_payouts_status ON payouts(status);

-- Telegram retries the same update_id until it receives a successful response.
-- Retain processed IDs for 30 days to make webhook command handling idempotent.
CREATE TABLE IF NOT EXISTS processed_updates (
  update_id INTEGER PRIMARY KEY,
  received_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_processed_updates_received_at ON processed_updates(received_at);
