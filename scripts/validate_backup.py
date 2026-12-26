#!/usr/bin/env python3
"""Validate an EarnPilot JSON export by loading it into an isolated in-memory SQLite DB.

This is validation only: it never writes to a live D1 database or modifies the input file.
"""
import argparse
import json
import sqlite3
from pathlib import Path

TABLE_ORDER = ("users", "tasks", "payouts", "settings", "ledger")
REQUIRED_TABLES = set(TABLE_ORDER)
MAX_FILE_BYTES = 45 * 1024 * 1024


def validate_backup(backup_path: Path, schema_path: Path) -> dict:
    if backup_path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("Backup exceeds the 45 MiB validation limit")
    backup = json.loads(backup_path.read_text(encoding="utf-8"))
    if backup.get("application") != "EarnPilot":
        raise ValueError("Not an EarnPilot backup")
    if backup.get("format_version") != 1:
        raise ValueError("Unsupported backup format_version")
    if not isinstance(backup.get("exported_at"), str) or not backup["exported_at"]:
        raise ValueError("Missing exported_at timestamp")
    if backup.get("truncated_tables"):
        raise ValueError("Backup is incomplete: truncated_tables is non-empty")
    data = backup.get("data")
    if not isinstance(data, dict) or not REQUIRED_TABLES.issubset(data):
        raise ValueError("Backup is missing one or more required business tables")

    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(schema_path.read_text(encoding="utf-8"))
    counts = {}
    try:
        with db:
            for table in TABLE_ORDER:
                rows = data[table]
                if not isinstance(rows, list):
                    raise ValueError(f"{table} must be an array")
                columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
                for index, row in enumerate(rows):
                    if not isinstance(row, dict):
                        raise ValueError(f"{table}[{index}] must be an object")
                    if not row or not set(row).issubset(columns):
                        raise ValueError(f"{table}[{index}] has empty or unknown columns")
                    names = list(row)
                    placeholders = ",".join("?" for _ in names)
                    quoted = ",".join('"' + name.replace('"', '""') + '"' for name in names)
                    db.execute(
                        f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders})',
                        [row[name] for name in names],
                    )
                counts[table] = len(rows)
            violations = list(db.execute("PRAGMA foreign_key_check"))
            if violations:
                raise ValueError(f"Foreign-key violations: {len(violations)}")
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise ValueError(f"SQLite integrity check failed: {integrity}")
    finally:
        db.close()
    return {"valid": True, "format_version": 1, "row_counts": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, help="Path to an EarnPilot JSON export")
    parser.add_argument("--schema", type=Path, default=Path("schema.sql"))
    args = parser.parse_args()
    result = validate_backup(args.backup, args.schema)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
