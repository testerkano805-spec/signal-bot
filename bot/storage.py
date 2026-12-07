import os
import sqlite3
import time

LIVE = "('OPEN','PENDING')"


class Store:
    def __init__(self, path):
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS signals(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, symbol TEXT, side INTEGER,
            entry REAL, sl REAL, tp REAL, qty REAL, risk_usd REAL, conf REAL,
            status TEXT DEFAULT 'OPEN', closed_ts REAL, r REAL);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
        """)
        for col, typ in (("mode", "TEXT DEFAULT 'swing'"), ("kind", "TEXT DEFAULT 'market'"),
                         ("expires", "REAL"), ("filled_ts", "REAL"), ("check_ts", "REAL"),
                         ("asked", "INTEGER DEFAULT 0"), ("user_result", "TEXT"), ("user_pnl", "REAL")):
            try:
                self.db.execute(f"ALTER TABLE signals ADD COLUMN {col} {typ}")
            except sqlite3.OperationalError:
                pass
        self.db.commit()

    def add_signal(self, s):
        cur = self.db.execute(
            "INSERT INTO signals(ts,symbol,side,entry,sl,tp,qty,risk_usd,conf,status,mode,kind,expires,filled_ts,check_ts)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (s.ts, s.symbol, s.side, s.entry, s.sl, s.tp, s.qty, s.risk_usd, s.conf,
             "PENDING" if s.kind == "limit" else "OPEN", s.mode, s.kind, s.expires,
             None if s.kind == "limit" else s.ts - 1, s.check_ts))
        self.db.commit()
        return cur.lastrowid

    def open_signals(self):
        return self.db.execute("SELECT * FROM signals WHERE status IN ('OPEN','PENDING')").fetchall()

    def close_signal(self, sid, status, r):
        self.db.execute("UPDATE signals SET status=?, closed_ts=?, r=? WHERE id=?", (status, time.time(), r, sid))
        self.db.commit()

    def get_signal(self, sid):
        return self.db.execute("SELECT * FROM signals WHERE id=?", (sid,)).fetchone()

    def due_checks(self, now, mode):
        return self.db.execute(
            "SELECT * FROM signals WHERE asked=0 AND check_ts>0 AND check_ts<=? AND mode=? AND status!='CANCELLED'",
            (now, mode)).fetchall()

    def mark_asked(self, sid):
        self.db.execute("UPDATE signals SET asked=1 WHERE id=?", (sid,))
        self.db.commit()

    def set_user_result(self, sid, res):
        self.db.execute("UPDATE signals SET user_result=? WHERE id=?", (res, sid))
        self.db.commit()

    def set_user_pnl(self, sid, pnl):
        self.db.execute("UPDATE signals SET user_pnl=? WHERE id=?", (pnl, sid))
        self.db.commit()

    def user_stats(self):
        rows = self.db.execute("SELECT user_result, COUNT(*), COALESCE(SUM(user_pnl),0) FROM signals "
                               "WHERE user_result IS NOT NULL GROUP BY user_result").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def set_filled(self, sid, ft):
        self.db.execute("UPDATE signals SET status='OPEN', filled_ts=? WHERE id=?", (ft, sid))
        self.db.commit()

    def recent(self, n=10):
        return self.db.execute("SELECT * FROM signals ORDER BY id DESC LIMIT ?", (n,)).fetchall()

    def count_since(self, ts, mode=None):
        if mode:
            return self.db.execute("SELECT COUNT(*) FROM signals WHERE ts>=? AND mode=?", (ts, mode)).fetchone()[0]
        return self.db.execute("SELECT COUNT(*) FROM signals WHERE ts>=?", (ts,)).fetchone()[0]

    def last_ts(self, symbol):
        r = self.db.execute("SELECT MAX(ts) FROM signals WHERE symbol=?", (symbol,)).fetchone()[0]
        return r or 0.0

    def open_count(self, side=None):
        if side is None:
            return self.db.execute("SELECT COUNT(*) FROM signals WHERE status IN ('OPEN','PENDING')").fetchone()[0]
        return self.db.execute("SELECT COUNT(*) FROM signals WHERE status IN ('OPEN','PENDING') AND side=?", (side,)).fetchone()[0]

    def open_risk(self):
        r = self.db.execute("SELECT SUM(risk_usd) FROM signals WHERE status IN ('OPEN','PENDING')").fetchone()[0]
        return r or 0.0

    def closed_r_since(self, ts):
        r = self.db.execute("SELECT SUM(r) FROM signals WHERE status NOT IN ('OPEN','PENDING','CANCELLED') AND closed_ts>=?", (ts,)).fetchone()[0]
        return r or 0.0

    def stats(self):
        rows = self.db.execute("SELECT r FROM signals WHERE status NOT IN ('OPEN','PENDING','CANCELLED')").fetchall()
        rs = [x[0] for x in rows if x[0] is not None]
        n = len(rs)
        return {"n": n, "win": (sum(1 for x in rs if x > 0) / n * 100) if n else 0.0,
                "sum_r": sum(rs), "open": self.open_count()}

    def kv_get(self, k, default=None):
        r = self.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def kv_set(self, k, v):
        self.db.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))
        self.db.commit()
