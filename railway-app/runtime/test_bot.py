import os,sys
os.environ["DB_PATH"]="/tmp/earnpilot-runtime-test.sqlite3"
sys.path.insert(0,os.path.dirname(__file__))
import bot
def test_sources_are_real_public_urls():
 assert len(bot.CFG["platforms"])==4
 assert all(x["url"].startswith("https://") for x in bot.CFG["platforms"].values())
def test_draft_owner_approval_isolated():
 bot.db();i=bot.draft(101,"Mindrift","I can evaluate AI answers.")
 assert not bot.decide(202,i,"approved")
 assert bot.decide(101,i,"approved")
 assert not bot.decide(101,i,"rejected")
def test_block_paid_and_abusive():
 for s in ["deposit required","платный отклик","fake review","captcha bypass"]:
  try:bot.draft(303,"x",s)
  except ValueError:pass
  else:assert False
def test_payout_log_idempotent():
 import sqlite3
 bot.payout(404,2.5,"USD","receipt-abc")
 assert len(bot.payout_rows(404))==1
 try:bot.payout(404,2.5,"USD","receipt-abc")
 except sqlite3.IntegrityError:pass
 else:assert False
