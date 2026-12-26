import { PLATFORMS, normalizePlatform, parseMoney, escapeHtml, taskValuePerMinute } from "./domain.js";

const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { "content-type": "application/json; charset=utf-8" },
});

async function telegram(env, method, payload) {
  if (!env.TELEGRAM_BOT_TOKEN) throw new Error("TELEGRAM_BOT_TOKEN is not configured");
  const response = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok || !result.ok) throw new Error(result.description || "Telegram API error");
  return result;
}

async function send(env, chatId, text) {
  return telegram(env, "sendMessage", { chat_id: chatId, text, parse_mode: "HTML", disable_web_page_preview: true });
}

function helpText() {
  return [
    "<b>EarnPilot — управление заданиями</b>",
    "/platforms — три подключённые площадки",
    "/new platform | название | сумма | валюта | минуты | ссылка — добавить найденное задание",
    "/tasks — список заданий",
    "/starttask ID — отметить начало работы",
    "/submit ID | ссылка_на_доказательство | заметка — отметить отправку",
    "/approve ID — подтвердить принятие и начислить сумму задания",
    "/reject ID — отметить отклонение",
    "/balance — подтверждённый заработок по валютам",
    "/payout platform | сумма | валюта | способ — зарегистрировать запрос вывода",
    "/received ID | reference — подтвердить фактическое получение выплаты",
    "/stats — сводка",
    "",
    "EarnPilot не входит в аккаунты бирж и не отправляет отзывы за исполнителя. Выполнение, отправка и проверка остаются ручными и соответствуют правилам площадок.",
  ].join("\n");
}

async function command(env, message) {
  const chatId = message.chat?.id;
  const userId = String(message.from?.id ?? "");
  const text = String(message.text || "").trim();
  if (!chatId || !text.startsWith("/")) return;
  const [rawCmd, ...rest] = text.split(/\s+/);
  const cmd = rawCmd.split("@")[0].toLowerCase();

  if (cmd === "/start" || cmd === "/help") {
    await send(env, chatId, helpText());
    return;
  }
  if (env.OWNER_TELEGRAM_ID && userId !== String(env.OWNER_TELEGRAM_ID)) {
    await send(env, chatId, "Доступ закрыт: этот бот предназначен только владельцу.");
    return;
  }
  if (!env.OWNER_TELEGRAM_ID) {
    await send(env, chatId, "Администратор ещё не настроил OWNER_TELEGRAM_ID. Команды управления временно закрыты.");
    return;
  }

  if (cmd === "/platforms") {
    await send(env, chatId, "<b>Подключённые площадки</b>\n• Yandex Tasks — ручной учёт заданий и OSON\n• UNU — ручной учёт и проверка доступности криптовывода\n• SproutGigs — ручной учёт и проверка доступности метода вывода\n\nАвтоматический сбор данных включается только через официально разрешённые интерфейсы.");
    return;
  }

  if (cmd === "/new") {
    const fields = text.slice(rawCmd.length).trim().split("|").map(x => x.trim());
    const [platformInput, title, amountInput, currencyInput, minutesInput, url] = fields;
    const platform = normalizePlatform(platformInput);
    const amount = parseMoney(amountInput);
    const minutes = Number(minutesInput);
    if (!platform || !title || amount === null || !/^[A-Za-z]{3,8}$/.test(currencyInput || "") || !Number.isInteger(minutes) || minutes <= 0) {
      await send(env, chatId, "Формат: <code>/new UNU | Проверить карточку товара | 150 | RUB | 5 | https://...</code>");
      return;
    }
    const result = await env.DB.prepare(
      "INSERT INTO tasks(platform,title,reward_amount,reward_currency,estimated_minutes,task_url) VALUES(?,?,?,?,?,?)"
    ).bind(platform, title, amount, currencyInput.toUpperCase(), minutes, url || null).run();
    await send(env, chatId, `Задание #${result.meta.last_row_id} добавлено. Оценка: ${taskValuePerMinute(amount, minutes)} ${currencyInput.toUpperCase()}/мин. Это оценка, не гарантированный доход.`);
    return;
  }

  if (cmd === "/tasks") {
    const { results } = await env.DB.prepare("SELECT * FROM tasks WHERE status IN ('available','in_progress','submitted') ORDER BY created_at DESC LIMIT 20").all();
    const lines = (results || []).map(t => `#${t.id} [${t.status}] ${escapeHtml(PLATFORMS[t.platform])}: ${escapeHtml(t.title)} — ${t.reward_amount} ${t.reward_currency}${t.task_url ? "\n" + escapeHtml(t.task_url) : ""}`);
    await send(env, chatId, lines.length ? lines.join("\n\n") : "Активных заданий пока нет. Добавь первое через /new.");
    return;
  }

  const idMatch = text.match(/^\/(starttask|submit|approve|reject|received)\s+(\d+)(.*)$/i);
  if (idMatch) {
    const [, action, id, tail] = idMatch;
    const taskId = Number(id);
    if (action === "starttask") {
      const r = await env.DB.prepare("UPDATE tasks SET status='in_progress',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='available'").bind(taskId).run();
      await send(env, chatId, r.meta.changes ? `Задание #${id}: отмечено как выполняемое.` : "Не найдено доступное задание с таким ID.");
    } else if (action === "submit") {
      const fields = tail.trim().replace(/^\|/, "").split("|").map(x => x.trim());
      const [evidence, notes] = fields;
      const r = await env.DB.prepare("UPDATE tasks SET status='submitted',evidence_url=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('in_progress','available')").bind(evidence || null, notes || null, taskId).run();
      await send(env, chatId, r.meta.changes ? `Задание #${id}: отправка отмечена. Проверь фактический статус на платформе.` : "Нельзя отметить отправку: проверь ID и статус задания.");
    } else if (action === "approve") {
      const task = await env.DB.prepare("SELECT * FROM tasks WHERE id=? AND status='submitted'").bind(taskId).first();
      if (!task) { await send(env, chatId, "Нет отправленного задания с таким ID."); return; }
      await env.DB.batch([
        env.DB.prepare("INSERT OR IGNORE INTO ledger(task_id,entry_type,amount,currency,status,notes) SELECT id,'earning',reward_amount,reward_currency,'confirmed','Ручное подтверждение владельцем по данным платформы' FROM tasks WHERE id=? AND status='submitted'").bind(taskId),
        env.DB.prepare("UPDATE tasks SET status='approved',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='submitted'").bind(taskId),
      ]);
      await send(env, chatId, `Задание #${id} принято и начислено в учёте: ${task.reward_amount} ${task.reward_currency}. Подтверждай только после проверки баланса платформы.`);
    } else if (action === "reject") {
      const r = await env.DB.prepare("UPDATE tasks SET status='rejected',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='submitted'").bind(taskId).run();
      await send(env, chatId, r.meta.changes ? `Задание #${id} отмечено отклонённым.` : "Не найдено отправленное задание с таким ID.");
    } else if (action === "received") {
      const reference = tail.trim().replace(/^\|/, "").trim();
      const payout = await env.DB.prepare("SELECT * FROM payouts WHERE id=? AND status='sent'").bind(taskId).first();
      if (!payout) { await send(env, chatId, "Не найдена выплата со статусом sent. Сначала зарегистрируй её."); return; }
      await env.DB.batch([
        env.DB.prepare("UPDATE payouts SET status='received',external_reference=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='sent'").bind(reference || null, taskId),
        env.DB.prepare("INSERT OR IGNORE INTO ledger(payout_id,entry_type,amount,currency,status,reference,notes) SELECT id,'payout',amount,currency,'confirmed',external_reference,'Фактическое получение подтверждено владельцем' FROM payouts WHERE id=? AND status='received'").bind(taskId),
      ]);
      await send(env, chatId, `Выплата #${id} отмечена как фактически полученная. Укажи reference/txid для аудита.`);
    }
    return;
  }

  if (cmd === "/payout") {
    const fields = text.slice(rawCmd.length).trim().split("|").map(x => x.trim());
    const [platformInput, amountInput, currencyInput, method] = fields;
    const platform = normalizePlatform(platformInput);
    const amount = parseMoney(amountInput);
    if (!platform || !amount || !/^[A-Za-z]{3,8}$/.test(currencyInput || "") || !method) {
      await send(env, chatId, "Формат: <code>/payout UNU | 1000 | RUB | USDT TRC20</code>");
      return;
    }
    const result = await env.DB.prepare("INSERT INTO payouts(platform,amount,currency,method,status) VALUES(?,?,?,?, 'requested')").bind(platform, amount, currencyInput.toUpperCase(), method).run();
    await send(env, chatId, `Запрос вывода #${result.meta.last_row_id} записан. После отправки денег отметь его командой /sent ID.`);
    return;
  }

  if (cmd === "/sent") {
    const id = Number(rest[0]);
    const r = await env.DB.prepare("UPDATE payouts SET status='sent',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='requested'").bind(id).run();
    await send(env, chatId, r.meta.changes ? `Выплата #${id} отмечена как отправленная. Получение ещё не подтверждено.` : "Не найден запрос выплаты с таким ID.");
    return;
  }

  if (cmd === "/balance") {
    const { results } = await env.DB.prepare("SELECT currency,SUM(CASE WHEN entry_type='earning' AND status='confirmed' THEN amount WHEN entry_type='payout' AND status='confirmed' THEN -amount ELSE 0 END) AS total FROM ledger GROUP BY currency").all();
    const lines = (results || []).map(x => `${x.currency}: ${Number(x.total || 0).toFixed(2)}`);
    await send(env, chatId, lines.length ? lines.join("\n") : "Подтверждённых начислений пока нет.");
    return;
  }

  if (cmd === "/stats") {
    const tasks = await env.DB.prepare("SELECT status,COUNT(*) AS n FROM tasks GROUP BY status").all();
    const earnings = await env.DB.prepare("SELECT currency,SUM(amount) AS total FROM ledger WHERE entry_type='earning' AND status='confirmed' GROUP BY currency").all();
    const payouts = await env.DB.prepare("SELECT status,COUNT(*) AS n FROM payouts GROUP BY status").all();
    const fmt = rows => (rows.results || []).map(x => `${x.status || x.currency}: ${x.n ?? Number(x.total || 0).toFixed(2)}`).join("\n") || "—";
    await send(env, chatId, "<b>Статистика EarnPilot</b>\nЗадания:\n" + fmt(tasks) + "\nНачисления:\n" + fmt(earnings) + "\nВыплаты:\n" + fmt(payouts));
    return;
  }

  await send(env, chatId, "Неизвестная команда. Используй /help.");
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/health") return json({ ok: true, app: "EarnPilot", version: "0.1.0" });
    if (url.pathname === "/") return new Response("EarnPilot Telegram backend is running.", { status: 200 });
    if (url.pathname !== "/telegram/webhook" || request.method !== "POST") return json({ error: "not_found" }, 404);
    if (env.TELEGRAM_WEBHOOK_SECRET) {
      const supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token");
      if (supplied !== env.TELEGRAM_WEBHOOK_SECRET) return json({ error: "unauthorized" }, 401);
    }
    try {
      const update = await request.json();
      if (update.message) await command(env, update.message);
      return json({ ok: true });
    } catch (error) {
      console.error("webhook_error", error?.message || error);
      return json({ ok: false }, 500);
    }
  },
};
