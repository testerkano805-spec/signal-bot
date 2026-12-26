import json, subprocess, sys, tempfile, unittest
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
 def test_truncated_rejected(self):
  b=self.base(); b["truncated_tables"]=["ledger"]; r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("incomplete",r.stderr)
 def test_bad_foreign_key_rejected(self):
  b=self.base(); b["data"]["ledger"]=[{"task_id":404,"entry_type":"earning","amount":2,"currency":"RUB","status":"confirmed"}]
  r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("foreign key constraint",r.stderr.lower())
 def test_unknown_column_rejected(self):
  b=self.base(); b["data"]["users"]=[{"telegram_id":"1","password":"bad"}]
  r,_=self.run_gen(b); self.assertNotEqual(r.returncode,0); self.assertIn("invalid or unknown columns",r.stderr)
if __name__=="__main__": unittest.main()
