import sqlite3
from pathlib import Path

schema = Path("schema.sql").read_text(encoding="utf-8")
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript(schema)

tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
assert {"users", "tasks", "ledger", "payouts", "settings"} <= tables

db.execute("INSERT INTO tasks(platform,title,reward_amount,reward_currency,estimated_minutes,status) VALUES('unu','Schema test',150,'RUB',5,'submitted')")
task_id = db.execute("SELECT id FROM tasks").fetchone()[0]
db.execute("INSERT OR IGNORE INTO ledger(task_id,entry_type,amount,currency,status) SELECT id,'earning',reward_amount,reward_currency,'confirmed' FROM tasks WHERE id=? AND status='submitted'", (task_id,))
db.execute("UPDATE tasks SET status='approved' WHERE id=? AND status='submitted'", (task_id,))
db.execute("INSERT OR IGNORE INTO ledger(task_id,entry_type,amount,currency,status) SELECT id,'earning',reward_amount,reward_currency,'confirmed' FROM tasks WHERE id=? AND status='submitted'", (task_id,))
assert db.execute("SELECT COUNT(*) FROM ledger WHERE task_id=? AND entry_type='earning'", (task_id,)).fetchone()[0] == 1

db.execute("INSERT INTO payouts(platform,amount,currency,method,status) VALUES('unu',1000,'RUB','USDT TRC20','sent')")
payout_id = db.execute("SELECT id FROM payouts").fetchone()[0]
db.execute("UPDATE payouts SET status='received',external_reference='test-tx' WHERE id=? AND status='sent'", (payout_id,))
db.execute("INSERT OR IGNORE INTO ledger(payout_id,entry_type,amount,currency,status,reference) SELECT id,'payout',amount,currency,'confirmed',external_reference FROM payouts WHERE id=? AND status='received'", (payout_id,))
assert db.execute("SELECT COUNT(*) FROM ledger WHERE payout_id=? AND entry_type='payout'", (payout_id,)).fetchone()[0] == 1
assert not list(db.execute("PRAGMA foreign_key_check"))


# Payout reservations cannot exceed confirmed earnings, including concurrent pending requests.
db.execute("INSERT INTO ledger(entry_type,amount,currency,status,notes) VALUES('earning',100,'TST','confirmed','test earnings')")
reserve_sql = """
INSERT INTO payouts(platform,amount,currency,method,status)
SELECT ?,?,?,?,'requested' WHERE
(COALESCE((SELECT SUM(amount) FROM ledger WHERE entry_type='earning' AND status='confirmed' AND currency=?),0) -
 COALESCE((SELECT SUM(amount) FROM ledger WHERE entry_type='payout' AND status='confirmed' AND currency=?),0) -
 COALESCE((SELECT SUM(amount) FROM payouts WHERE status IN ('requested','sent') AND currency=?),0)) >= ?
"""
reserve = ("unu", 70, "TST", "wallet", "TST", "TST", "TST", 70)
db.execute(reserve_sql, reserve)
assert db.execute("SELECT COUNT(*) FROM payouts WHERE status='requested'").fetchone()[0] == 1
db.execute(reserve_sql, ("unu", 40, "TST", "wallet", "TST", "TST", "TST", 40))
assert db.execute("SELECT COUNT(*) FROM payouts WHERE status='requested'").fetchone()[0] == 1
db.execute("UPDATE payouts SET status='sent' WHERE status='requested'")
db.execute("UPDATE payouts SET status='received',external_reference='test-tx' WHERE status='sent'")
db.execute("INSERT OR IGNORE INTO ledger(payout_id,entry_type,amount,currency,status,reference) SELECT id,'payout',amount,currency,'confirmed',external_reference FROM payouts WHERE status='received'")
db.execute(reserve_sql, ("unu", 30, "TST", "wallet", "TST", "TST", "TST", 30))
assert db.execute("SELECT COUNT(*) FROM payouts WHERE status='requested'").fetchone()[0] == 1
assert db.execute("SELECT amount FROM payouts WHERE status='requested' AND currency='TST'").fetchone()[0] == 30

print("D1/SQLite schema checks passed")
