import os,re,sqlite3,logging,urllib.request,threading
from pathlib import Path
from html.parser import HTMLParser
from telegram import Update,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,CallbackQueryHandler,ContextTypes
import yaml
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
# Suppress HTTP client request URLs: Telegram Bot API URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
log=logging.getLogger("earnpilot")
ROOT=Path(__file__).resolve().parent.parent
CFG=yaml.safe_load((ROOT/"config.yaml").read_text())
DB=os.getenv("DB_PATH","/data/earnpilot.sqlite3")
class TP(HTMLParser):
 def __init__(self): super().__init__(); self.on=False; self.parts=[]
 def handle_starttag(self,t,a):
  if t=="title": self.on=True
 def handle_endtag(self,t):
  if t=="title": self.on=False
 def handle_data(self,d):
  if self.on:self.parts.append(d.strip())
def public_sources():
 out=[]
 for k,p in CFG["platforms"].items():
  status="public_portal"; detail=p["note"]
  try:
   req=urllib.request.Request(p["url"],headers={"User-Agent":"EarnPilot/1.0 public page checker"})
   with urllib.request.urlopen(req,timeout=10) as r:
    h=r.read(250000).decode("utf8","replace"); t=TP(); t.feed(h)
    status="public_page"
    if t.parts: detail="Страница доступна: "+" ".join(t.parts)[:140]+". "+detail
  except Exception as e: detail="Публичный URL; проверка сейчас недоступна ("+type(e).__name__+"). "+detail
  out.append(dict(key=k,title=p["title"],url=p["url"],status=status,detail=detail))
 return out
def db():
 Path(DB).parent.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY);
 CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,platform TEXT,body TEXT,status TEXT DEFAULT 'pending');
 CREATE TABLE IF NOT EXISTS payouts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,amount REAL,currency TEXT,ref TEXT,UNIQUE(user_id,ref));
 CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,platform TEXT,title TEXT,url TEXT,UNIQUE(user_id,platform,title));""")
 c.commit();return c
def add_user(uid):
 with db() as c:c.execute("INSERT OR IGNORE INTO users VALUES(?)",(uid,))
def draft(uid,platform,body):
 if re.search(r"(?i)deposit|платн\w+ отклик|fake review|captcha|пополнить",body):raise ValueError("Запрещены депозиты, платные отклики, отзывы и обход CAPTCHA.")
 with db() as c:return c.execute("INSERT INTO drafts(user_id,platform,body) VALUES(?,?,?)",(uid,platform,body)).lastrowid
def decide(uid,i,status):
 with db() as c:return c.execute("UPDATE drafts SET status=? WHERE id=? AND user_id=? AND status='pending'",(status,i,uid)).rowcount==1
def payout(uid,amount,currency,ref):
 if amount<=0 or not ref.strip():raise ValueError()
 with db() as c:c.execute("INSERT INTO payouts(user_id,amount,currency,ref) VALUES(?,?,?,?)",(uid,amount,currency.upper(),ref.strip()))
def payout_rows(uid):
 with db() as c:return c.execute("SELECT amount,currency,ref FROM payouts WHERE user_id=? ORDER BY id DESC LIMIT 30",(uid,)).fetchall()
async def start(u,c):
 add_user(u.effective_user.id)
 await u.message.reply_text("EarnPilot работает. Команды: /tasks /draft Площадка | текст /payments /paid СУММА ВАЛЮТА РЕФЕРЕНС. Доступ к данным изолирован по Telegram ID.")
async def tasks(u,c):
 uid=u.effective_user.id;add_user(uid); rows=public_sources()
 with db() as con:
  for p in rows:con.execute("INSERT OR IGNORE INTO tasks(user_id,platform,title,url) VALUES(?,?,?,?)",(uid,p["title"],p["title"]+" — публичная страница",p["url"]))
 text=["Публичные страницы источников; это не обещание наличия доступных аккаунту заданий:"]
 kb=[]
 for p in rows:
  text.append(f"• {p['title']} [{p['status']}] — {p['detail']}")
  kb.append([InlineKeyboardButton("Открыть "+p["title"],url=p["url"])])
 await u.message.reply_text("\n".join(text),reply_markup=InlineKeyboardMarkup(kb))
async def make_draft(u,c):
 raw=" ".join(c.args)
 if "|" not in raw:await u.message.reply_text("Формат: /draft Площадка | текст");return
 platform,body=raw.split("|",1)
 try:i=draft(u.effective_user.id,platform.strip(),body.strip())
 except ValueError as e:await u.message.reply_text(str(e));return
 kb=InlineKeyboardMarkup([[InlineKeyboardButton("Одобрить",callback_data=f"a:{i}"),InlineKeyboardButton("Отклонить",callback_data=f"r:{i}")]])
 await u.message.reply_text(f"Черновик #{i}. Требуется одобрение. Отправка автоматически не выполняется.\n{body.strip()}",reply_markup=kb)
async def decision(u,c):
 q=u.callback_query;await q.answer();a,i=q.data.split(":");ok=decide(q.from_user.id,int(i),"approved" if a=="a" else "rejected")
 await q.edit_message_text(("Одобрено. Отправьте вручную на платформе." if a=="a" else "Отклонено.") if ok else "Недоступно: уже решено или чужой черновик.")
async def paid(u,c):
 if len(c.args)!=3:await u.message.reply_text("Формат: /paid СУММА ВАЛЮТА РЕФЕРЕНС");return
 try:payout(u.effective_user.id,float(c.args[0]),c.args[1],c.args[2])
 except Exception:await u.message.reply_text("Не удалось записать выплату. Проверьте сумму и уникальный референс.");return
 await u.message.reply_text("Фактическая выплата записана.")
async def analyze(u,c):
 uid=u.effective_user.id
 if len(c.args)!=1 or not c.args[0].isdigit():
  await u.message.reply_text("Формат: /analyze ID");return
 task_id=int(c.args[0])
 with db() as con:
  row=con.execute("SELECT id,platform,title,url FROM tasks WHERE id=? AND user_id=?",(task_id,uid)).fetchone()
 if not row:
  await u.message.reply_text("Задание не найдено или принадлежит другому пользователю.");return
 provider="local_mock"
 log.info("analyze_request user_id=%s task_id=%s provider=%s model=%s",uid,task_id,provider,"earnpilot-local-mock")
 answer=(f"АНАЛИЗ #{row['id']} — локальный mock\n"
         f"Площадка: {row['platform']}\n"
         f"Источник: {row['title']}\n"
         f"Ссылка: {row['url']}\n\n"
         "Оценка: это публичная страница платформы, а не подтверждённое оплачиваемое задание. "
         "Проверьте доступность заданий, требования, оплату и правила аккаунта на сайте. "
         "Не вносите депозит и не оплачивайте отклики.\n"
         "Провайдер: local_mock (FreeLLMAPI пока не подключён).")
 log.info("analyze_response task_id=%s provider=%s chars=%s",task_id,provider,len(answer))
 await u.message.reply_text(answer)
async def payments(u,c):
 rows=payout_rows(u.effective_user.id)
 await u.message.reply_text("Фактические выплаты:\n"+"\n".join(f"• {r['amount']} {r['currency']} — {r['ref']}" for r in rows) if rows else "Фактических выплат пока нет.")
def health():
 from http.server import BaseHTTPRequestHandler,HTTPServer
 class H(BaseHTTPRequestHandler):
  def do_GET(self):
   self.send_response(200 if self.path=="/health" else 404);self.end_headers();self.wfile.write(b"ok")
  def log_message(self,*a):pass
 HTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),H).serve_forever()
def main():
 threading.Thread(target=health,daemon=False).start()
 db()
 for p in public_sources():log.info("source=%s status=%s url=%s",p["title"],p["status"],p["url"])
 token=os.getenv("TELEGRAM_BOT_TOKEN")
 if not token:log.error("TELEGRAM_BOT_TOKEN missing; polling disabled");return
 app=Application.builder().token(token).build()
 for name,fn in [("start",start),("tasks",tasks),("draft",make_draft),("paid",paid),("payments",payments),("analyze",analyze)]:app.add_handler(CommandHandler(name,fn))
 app.add_handler(CallbackQueryHandler(decision,pattern="^[ar]:"))
 log.info("Telegram polling starting")
 app.run_polling()
if __name__=="__main__":main()
