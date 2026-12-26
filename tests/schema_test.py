import sqlite3
from pathlib import Path

schema = Path("schema.sql").read_text(encoding="utf-8")
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript(schema)

tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
assert {"users", "tasks", "ledger", "payouts", "settings", "processed_updates"} <= tables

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

# Database-level lifecycle constraints: positive rewards and valid status transitions.
try:
    db.execute("INSERT INTO tasks(platform,title,reward_amount,reward_currency,estimated_minutes) VALUES('unu','Zero reward',0,'RUB',5)")
    raise AssertionError("zero-value task was accepted by schema")
except sqlite3.IntegrityError:
    pass

db.execute("INSERT INTO tasks(platform,title,reward_amount,reward_currency,estimated_minutes,status) VALUES('unu','Lifecycle test',25,'RUB',5,'available')")
lifecycle_id = db.execute("SELECT id FROM tasks WHERE title='Lifecycle test'").fetchone()[0]
assert db.execute("UPDATE tasks SET status='submitted' WHERE id=? AND status='in_progress'", (lifecycle_id,)).rowcount == 0
assert db.execute("UPDATE tasks SET status='in_progress' WHERE id=? AND status='available'", (lifecycle_id,)).rowcount == 1
assert db.execute("UPDATE tasks SET status='submitted' WHERE id=? AND status='in_progress'", (lifecycle_id,)).rowcount == 1
assert db.execute("UPDATE tasks SET status='approved' WHERE id=? AND status='submitted'", (lifecycle_id,)).rowcount == 1
assert db.execute("UPDATE tasks SET status='rejected' WHERE id=? AND status='submitted'", (lifecycle_id,)).rowcount == 0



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


# A cancelled payout request releases its reservation without creating a payout ledger debit.
db.execute("INSERT INTO ledger(entry_type,amount,currency,status,notes) VALUES('earning',55,'CAN','confirmed','cancellation test earnings')")
db.execute("INSERT INTO payouts(platform,amount,currency,method,status) VALUES('unu',50,'CAN','wallet','requested')")
cancel_id = db.execute("SELECT id FROM payouts WHERE currency='CAN' AND status='requested'").fetchone()[0]
db.execute("UPDATE payouts SET status='failed' WHERE id=? AND status='requested'", (cancel_id,))
assert db.execute("SELECT status FROM payouts WHERE id=?", (cancel_id,)).fetchone()[0] == 'failed'
assert db.execute("SELECT COUNT(*) FROM ledger WHERE payout_id=? AND entry_type='payout'", (cancel_id,)).fetchone()[0] == 0
db.execute(reserve_sql, ("unu", 55, "CAN", "wallet", "CAN", "CAN", "CAN", 55))
assert db.execute("SELECT COUNT(*) FROM payouts WHERE currency='CAN' AND status='requested'").fetchone()[0] == 1

# Payout state transitions are conditional and idempotent under retries.
db.execute("INSERT INTO ledger(entry_type,amount,currency,status) VALUES('earning',25,'SENT','confirmed')")
db.execute("INSERT INTO payouts(platform,amount,currency,method,status) VALUES('unu',10,'SENT','wallet','requested')")
sent_id = db.execute("SELECT id FROM payouts WHERE currency='SENT'").fetchone()[0]
assert db.execute("UPDATE payouts SET status='sent' WHERE id=? AND status='requested'", (sent_id,)).rowcount == 1
assert db.execute("UPDATE payouts SET status='sent' WHERE id=? AND status='requested'", (sent_id,)).rowcount == 0
assert db.execute("SELECT status FROM payouts WHERE id=?", (sent_id,)).fetchone()[0] == 'sent'

# The balance currency set must include currencies present only in payout requests.
db.execute("INSERT INTO payouts(platform,amount,currency,method,status) VALUES('unu',3,'ONLYPAYOUT','wallet','requested')")
balance_sql = """
WITH currencies AS (SELECT currency FROM ledger UNION SELECT currency FROM payouts),
totals AS (
 SELECT c.currency,
 COALESCE((SELECT SUM(l.amount) FROM ledger l WHERE l.currency=c.currency AND l.entry_type='earning' AND l.status='confirmed'),0) AS earned,
 COALESCE((SELECT SUM(l.amount) FROM ledger l WHERE l.currency=c.currency AND l.entry_type='payout' AND l.status='confirmed'),0) AS paid,
 COALESCE((SELECT SUM(p.amount) FROM payouts p WHERE p.currency=c.currency AND p.status IN ('requested','sent')),0) AS reserved
 FROM currencies c
)
SELECT currency,earned,paid,reserved FROM totals ORDER BY currency
"""
balance = {row[0]: row[1:] for row in db.execute(balance_sql)}
assert balance["ONLYPAYOUT"] == (0, 0, 3)
assert balance["SENT"] == (25, 0, 10)

print("D1/SQLite schema checks passed")

# Telegram webhook delivery deduplication is durable and update IDs are unique.
db.execute("INSERT INTO processed_updates(update_id) VALUES(987654)")
try:
    db.execute("INSERT INTO processed_updates(update_id) VALUES(987654)")
    raise AssertionError("duplicate Telegram update_id was accepted")
except sqlite3.IntegrityError:
    pass
db.execute("DELETE FROM processed_updates WHERE received_at < datetime('now','-30 days')")
assert db.execute("SELECT COUNT(*) FROM processed_updates WHERE update_id=987654").fetchone()[0] == 1

