import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_backup.py"


class BackupValidationTests(unittest.TestCase):
    def run_validator(self, backup):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "backup.json"
            path.write_text(json.dumps(backup), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(VALIDATOR), str(path), "--schema", str(ROOT / "schema.sql")],
                capture_output=True, text=True,
            )

    def base_backup(self):
        return {
            "application": "EarnPilot",
            "format_version": 1,
            "exported_at": "2026-12-26T00:00:00.000Z",
            "truncated_tables": [],
            "data": {"users": [], "tasks": [], "payouts": [], "settings": [], "ledger": []},
        }

    def test_valid_empty_backup_passes_in_isolated_database(self):
        result = self.run_validator(self.base_backup())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"valid": true', result.stdout)

    def test_truncated_backup_is_rejected(self):
        backup = self.base_backup()
        backup["truncated_tables"] = ["tasks"]
        result = self.run_validator(backup)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("incomplete", result.stderr)

    def test_unknown_columns_are_rejected(self):
        backup = self.base_backup()
        backup["data"]["users"] = [{"telegram_id": "1", "password": "never"}]
        result = self.run_validator(backup)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown columns", result.stderr)

    def test_broken_foreign_key_is_rejected(self):
        backup = self.base_backup()
        backup["data"]["ledger"] = [{
            "task_id": 999, "entry_type": "earning", "amount": 5,
            "currency": "RUB", "status": "confirmed",
        }]
        result = self.run_validator(backup)
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
