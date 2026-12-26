import json, os, time, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

PLATFORMS = {
 "Prolific": "https://www.prolific.com/",
 "UserTesting": "https://www.usertesting.com/",
 "Yandex Tasks": "https://tasks.yandex.com/",
 "Mindrift": "https://mindrift.ai/"
}
def collect():
    # Synthetic examples only. No account access or platform scraping.
    return [{"platform": name, "url": url, "mode": "mock",
             "title": "DEMO: пример задачи", "eligible": False}
            for name, url in PLATFORMS.items()]
def log(msg):
    print(msg, flush=True)
def telegram(token, method, payload):
    req = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        data=json.dumps(payload).encode(),
        headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=40) as response:
        result = json.load(response)
    if not result.get("ok"):
        raise RuntimeError("telegram request failed")
    return result["result"]
def poll():
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        log("telegram: disabled (no token); mock mode")
        return
    try:
        me = telegram(token, "getMe", {})
        log("telegram: connected @" + me["username"])
    except Exception:
        log("telegram: connection failed")
        return
    offset = 0
    while True:
        try:
            updates = telegram(token, "getUpdates", {"offset":offset,"timeout":25})
            for update in updates:
                msg = update.get("message", {})
                chat = msg.get("chat", {})
                if chat.get("type") == "private" and msg.get("text","").split(" ")[0] in ("/start","/tasks"):
                    rows = collect()
                    buttons = [[{"text":r["platform"]+" (демо)","url":r["url"]}] for r in rows]
                    telegram(token,"sendMessage",{"chat_id":chat["id"],"text":"Каталог демонстрационных источников. Реальных заданий нет.","reply_markup":{"inline_keyboard":buttons}})
                offset = max(offset, update["update_id"]+1)
        except Exception:
            log("telegram: polling error; retry")
            time.sleep(5)
class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(b"ok")
    def log_message(self,*args): pass
def main():
    for r in collect(): log("collector mock: " + r["platform"] + " synthetic=1 eligible=false")
    threading.Thread(target=poll,daemon=True).start()
    HTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),Health).serve_forever()
if __name__ == "__main__": main()
