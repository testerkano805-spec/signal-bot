import json, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; GENERATOR=ROOT/"scripts"/"prepare_restore.py"
class RestorePreparationTests(unittest.TestCase):
 def run_gen(self,b):
  d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
  src=Path(d.name)/"backup.json"; out=Path(d.name)/"restore.sql"; src.write_text(json.dumps(b),encoding="utf-8")
  r=subprocess.run([sys.executable,str(GENERATOR),str(src),"--schema",str(ROOT/"schema.sql"),"--output",str(out)],capture_output=True,text=True)
  return r,out
 def base(self):
  return {"application":"EarnPilot","format_version":1,"exported_at":"2026-12-26T00:00:00Z","truncated_tables":[],"data":{"users":[],"tasks":[],"payouts":[],"settings":[],"ledger":[]}}
 def test_generated_sql_executes_in_fresh_isolated_database_and_matches_counts(self):
  b=self.base()
  b["data"]["users"]=[{"telegram_id":"42","username":"owner;'); DROP TABLE users; --"}]
  b["data"]["tasks"]=[{"id":7,"platform":"unu","title":"Task","reward_amount":10,"reward_currency":"RUB","estimated_minutes":5,"status":"approved"}]
  b["data"]["payouts"]=[{"id":3,"platform":"unu","amount":4,"currency":"RUB","method":"wallet","status":"received","external_reference":"tx-3"}]
  b["data"]["settings"]=[{"key":"theme","value":"dark"}]
  b["data"]["ledger"]=[
   {"task_id":7,"entry_type":"earning","amount":10,"currency":"RUB","status":"confirmed"},
   {"payout_id":3,"entry_type":"payout","amount":4,"currency":"RUB","status":"confirmed","reference":"tx-3"}
  ]
  result,sql_path=self.run_gen(b); self.assertEqual(result.returncode,0,result.stderr)
  with tempfile.TemporaryDirectory() as directory:
   db_path=Path(directory)/"isolated-recovery.sqlite"
   db=sqlite3.connect(db_path); db.execute("PRAGMA foreign_keys=ON")
   db.executescript((ROOT/"schema.sql").read_text(encoding="utf-8"))
   self.assertEqual(db.execute("SELECT COUNT(*) FROM users").fetchone()[0],0)
   db.executescript(sql_path.read_text(encoding="utf-8"))
   expected={"users":1,"tasks":1,"payouts":1,"settings":1,"ledger":2}
   actual={table:db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in expected}
   self.assertEqual(actual,expected)
   self.assertEqual(list(db.execute("PRAGMA foreign_key_check")),[])
   self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
   self.assertEqual(db.execute("SELECT username FROM users WHERE telegram_id='42'").fetchone()[0],b["data"]["users"][0]["username"])
   db.close()

 def test_empty_export(self):
  r,o=self.run_gen(self.base()); self.assertEqual(r.returncode,0,r.stderr)
  sql=o.read_text(); self.assertIn("INSERT-only",sql)
  statements = "\\n".join(line for line in sql.splitlines() if line.strip() and not line.lstrip().startswith("--"))
  self.assertNotRegex(statements.upper(),r"\b(DROP|DELETE|UPDATE|REPLACE)\b")
 def test_order_and_escaping(self):
  b=self.base(); b["data"]["users"]=[{"telegram_id":"42","username":"owner's account"}]
  b["data"]["tasks"]=[{"id":7,"platform":"unu","title":"Task","reward_amount":10,"reward_currency":"RUB","estimated_minutes":5,"status":"approved"}]
  b["data"]["ledger"]=[{"task_id":7,"entry_type":"earning","amount":10,"currency":"RUB","status":"confirmed"}]
  r,o=self.run_gen(b); self.assertEqual(r.returncode,0,r.stderr); s=o.read_text()
  self.assertIn("'owner''s account'",s); self.assertLess(s.index('INSERT INTO "users"'),s.index('INSERT INTO "tasks"')); self.assertLess(s.index('INSERT INTO "tasks"'),s.index('INSERT INTO "ledger"'))
 def test_sql_injection_payload_is_data_not_executable_sql(self):
  b=self.base(); payload="x'); DELETE FROM users; --"
  b["data"]["users"]=[{"telegram_id":"77","username":payload}]
  r,o=self.run_gen(b); self.assertEqual(r.returncode,0,r.stderr)
  with tempfile.TemporaryDirectory() as directory:
   db=sqlite3.connect(Path(directory)/"recovery.sqlite"); db.execute("PRAGMA foreign_keys=ON")
   db.executescript((ROOT/"schema.sql").read_text(encoding="utf-8")); db.executescript(o.read_text(encoding="utf-8"))
   self.assertEqual(db.execute("SELECT username FROM users WHERE telegram_id='77'").fetchone()[0],payload)
   self.assertEqual(db.execute("SELECT COUNT(*) FROM users").fetchone()[0],1); db.close()
 def test_truncated_rejected(self):
  b=self.base(); b["truncated_tables"]=["ledger"]; r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("incomplete",r.stderr)
 def test_bad_foreign_key_rejected(self):
  b=self.base(); b["data"]["ledger"]=[{"task_id":404,"entry_type":"earning","amount":2,"currency":"RUB","status":"confirmed"}]
  r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("foreign key constraint",r.stderr.lower())
 def test_unknown_column_rejected(self):
  b=self.base(); b["data"]["users"]=[{"telegram_id":"1","password":"bad"}]
  r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("invalid or unknown columns",r.stderr)
if __name__=="__main__": unittest.main()
