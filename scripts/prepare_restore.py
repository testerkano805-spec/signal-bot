#!/usr/bin/env python3
"""Generate INSERT-only SQL from a validated EarnPilot backup. Never connects to a database."""
import argparse, json, math, sqlite3, sys
from pathlib import Path
TABLE_ORDER = ("users", "tasks", "payouts", "settings", "ledger")
MAX_FILE_BYTES = 45 * 1024 * 1024

def literal(value):
    if value is None: return "NULL"
    if isinstance(value, bool): return "1" if value else "0"
    if isinstance(value, int): return str(value)
    if isinstance(value, float):
        if not math.isfinite(value): raise ValueError("Non-finite number")
        return repr(value)
    if isinstance(value, str): return "'" + value.replace("'", "''") + "'"
    raise ValueError(f"Unsupported SQL value type: {type(value).__name__}")

def prepare_restore(backup_path, schema_path):
    if backup_path.stat().st_size > MAX_FILE_BYTES: raise ValueError("Backup exceeds the 45 MiB validation limit")
    backup = json.loads(backup_path.read_text(encoding="utf-8"))
    if backup.get("application") != "EarnPilot" or backup.get("format_version") != 1: raise ValueError("Unsupported backup application or format_version")
    if not isinstance(backup.get("exported_at"), str) or not backup["exported_at"]: raise ValueError("Missing exported_at timestamp")
    if backup.get("truncated_tables"): raise ValueError("Backup is incomplete: truncated_tables is non-empty")
    data = backup.get("data")
    if not isinstance(data, dict) or not set(TABLE_ORDER).issubset(data): raise ValueError("Backup is missing required business tables")
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(schema_path.read_text(encoding="utf-8"))
    try:
        for table in TABLE_ORDER:
            rows = data[table]
            if not isinstance(rows, list): raise ValueError(f"{table} must be an array")
            columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
            for i, row in enumerate(rows):
                if not isinstance(row, dict) or not row or not set(row).issubset(columns): raise ValueError(f"{table}[{i}] has invalid or unknown columns")
                names = list(row); quoted = ",".join('"'+n.replace('"','""')+'"' for n in names)
                db.execute(f'INSERT INTO "{table}" ({quoted}) VALUES ({",".join("?" for _ in names)})', [row[n] for n in names])
        violations = list(db.execute("PRAGMA foreign_key_check"))
        if violations: raise ValueError(f"Foreign-key violations: {len(violations)}")
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok": raise ValueError("SQLite integrity check failed")
    finally: db.close()
    out = ["-- EarnPilot recovery import from a validated format_version=1 backup.",
      "-- SAFETY: import only into a NEW, ISOLATED database with matching schema.",
      "-- INSERT-only: no DROP, DELETE, UPDATE, connection, or execution is performed.",
      f"-- Source export timestamp: {backup['exported_at']}",
      "-- processed_updates is excluded (operational webhook state).", "PRAGMA foreign_keys = ON;"]
    counts = {}
    for table in TABLE_ORDER:
        counts[table] = len(data[table])
        for row in data[table]:
            names = list(row); quoted = ",".join('"'+n.replace('"','""')+'"' for n in names)
            out.append(f'INSERT INTO "{table}" ({quoted}) VALUES ({",".join(literal(row[n]) for n in names)});')
    out.append("-- Expected imported row counts: " + json.dumps(counts, sort_keys=True))
    return "\n".join(out) + "\n"

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("backup",type=Path)
    p.add_argument("--schema",type=Path,default=Path("schema.sql")); p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(); sql=prepare_restore(a.backup,a.schema); a.output.write_text(sql,encoding="utf-8")
    print(json.dumps({"prepared":True,"output":str(a.output),"bytes":len(sql.encode()),"mode":"INSERT-only; no database connection or execution"}))
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,json.JSONDecodeError,sqlite3.Error) as e:
        print(f"restore preparation failed: {e}",file=sys.stderr); raise SystemExit(1)
