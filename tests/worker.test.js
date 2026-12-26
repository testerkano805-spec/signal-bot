import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

test("health endpoint is public and identifies EarnPilot", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/health"), {});
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true, app: "EarnPilot", version: "0.1.0" });
});

test("readiness fails when the D1 binding is missing", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/ready"), {});
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { ok: false, app: "EarnPilot", error: "database_binding_missing" });
});

test("readiness succeeds only when every required D1 table exists", async () => {
  const names = ["users", "tasks", "ledger", "payouts", "settings", "processed_updates"];
  const env = { DB: { prepare(sql) {
    assert.match(sql, /sqlite_master/);
    return { async all() { return { results: names.map(name => ({ name })) }; } };
  } } };
  const response = await worker.fetch(new Request("https://example.workers.dev/ready"), env);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true, app: "EarnPilot", database: "ready" });
});

test("readiness reports missing schema tables without exposing database errors", async () => {
  const env = { DB: { prepare() { return { async all() { return { results: [{ name: "users" }] }; } }; } } };
  const response = await worker.fetch(new Request("https://example.workers.dev/ready"), env);
  assert.equal(response.status, 503);
  const body = await response.json();
  assert.equal(body.error, "schema_incomplete");
  assert.deepEqual(body.missing, ["tasks", "ledger", "payouts", "settings", "processed_updates"]);
});

test("readiness fails closed when the D1 query throws", async () => {
  const env = { DB: { prepare() { return { async all() { throw new Error("private database detail"); } }; } } };
  const response = await worker.fetch(new Request("https://example.workers.dev/ready"), env);
  assert.equal(response.status, 503);
  assert.deepEqual(await response.json(), { ok: false, app: "EarnPilot", error: "database_unavailable" });
});

test("unknown routes return 404", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/unknown"), {});
  assert.equal(response.status, 404);
});

test("webhook fails closed when its Telegram secret is not configured", async () => {
  const request = new Request("https://example.workers.dev/telegram/webhook", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ update_id: 1 }),
  });
  const response = await worker.fetch(request, {});
  assert.equal(response.status, 503);
});

test("webhook rejects a missing or incorrect Telegram secret when configured", async () => {
  const request = new Request("https://example.workers.dev/telegram/webhook", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ update_id: 1 }),
  });
  const response = await worker.fetch(request, { TELEGRAM_WEBHOOK_SECRET: "expected-secret" });
  assert.equal(response.status, 401);
});


test("webhook accepts authenticated empty Telegram updates", async () => {
  const request = new Request("https://example.workers.dev/telegram/webhook", {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "X-Telegram-Bot-Api-Secret-Token": "expected-secret",
    },
    body: JSON.stringify({ update_id: 2 }),
  });
  const response = await worker.fetch(request, { TELEGRAM_WEBHOOK_SECRET: "expected-secret" });
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true });
});

test("owner commands from group chats are ignored before any Telegram or database action", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error("unexpected Telegram API call"); };
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "X-Telegram-Bot-Api-Secret-Token": "expected-secret",
      },
      body: JSON.stringify({
        update_id: 3,
        message: {
          text: "/balance",
          from: { id: 12345 },
          chat: { id: -100123, type: "supergroup" },
        },
      }),
    });
    const response = await worker.fetch(request, {
      TELEGRAM_WEBHOOK_SECRET: "expected-secret",
      OWNER_TELEGRAM_ID: "12345",
    });
    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { ok: true });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("webhook rejects wrong HTTP method", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/telegram/webhook"), {});
  assert.equal(response.status, 404);
});

test("health endpoint does not require Telegram or database secrets", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/health"), {});
  assert.equal(response.status, 200);
});

test("malformed webhook JSON returns a permanent 400 response", async () => {
  const request = new Request("https://example.workers.dev/telegram/webhook", {
    method: "POST",
    headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
    body: "{not-json",
  });
  const response = await worker.fetch(request, { TELEGRAM_WEBHOOK_SECRET: "secret" });
  assert.equal(response.status, 400);
  assert.deepEqual(await response.json(), { ok: false, error: "invalid_json" });
});

test("private Telegram messages without a valid update_id are rejected before database access", async () => {
  let databaseCalls = 0;
  const db = { prepare() { databaseCalls += 1; throw new Error("database must not be touched"); } };
  for (const update_id of [undefined, -1, 1.5, Number.MAX_SAFE_INTEGER + 1]) {
    const payload = { message: { text: "/balance", from: { id: 12345 }, chat: { id: 12345, type: "private" } } };
    if (update_id !== undefined) payload.update_id = update_id;
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
      body: JSON.stringify(payload),
    });
    const response = await worker.fetch(request, { DB: db, TELEGRAM_WEBHOOK_SECRET: "secret" });
    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), { ok: false, error: "invalid_update_id" });
  }
  assert.equal(databaseCalls, 0);
});

test("database claim failure returns 500 so Telegram can retry the update", async () => {
  let commandCalls = 0;
  const db = { prepare(sql) {
    return {
      async run() {
        if (sql.startsWith("DELETE FROM processed_updates")) return { meta: { changes: 0 } };
        throw new Error("temporary D1 outage");
      },
    };
  } };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    commandCalls += 1;
    return new Response(JSON.stringify({ ok: true, result: { message_id: 1 } }), { status: 200 });
  };
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
      body: JSON.stringify({ update_id: 7001, message: { text: "/help", from: { id: 12345 }, chat: { id: 12345, type: "private" } } }),
    });
    const response = await worker.fetch(request, { DB: db, TELEGRAM_WEBHOOK_SECRET: "secret", TELEGRAM_BOT_TOKEN: "token", OWNER_TELEGRAM_ID: "12345" });
    assert.equal(response.status, 500);
    assert.deepEqual(await response.json(), { ok: false });
    assert.equal(commandCalls, 0);
  } finally { globalThis.fetch = originalFetch; }
});

test("Telegram send failure after a claimed command returns 500 and retains deduplication claim", async () => {
  let claimCount = 0;
  let telegramCalls = 0;
  const db = { prepare(sql) {
    return { bind() { return { async run() {
      if (sql.startsWith("INSERT OR IGNORE INTO processed_updates")) { claimCount++; return { meta: { changes: claimCount === 1 ? 1 : 0 } }; }
      return { meta: { changes: 0 } };
    } }; }, async run() { return { meta: { changes: 0 } }; } };
  } };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    telegramCalls++;
    return new Response(JSON.stringify({ ok: false, description: "temporary Telegram outage" }), { status: 503, headers: { "content-type": "application/json" } });
  };
  try {
    const body = JSON.stringify({ update_id: 7002, message: { text: "/help", from: { id: 12345 }, chat: { id: 12345, type: "private" } } });
    const makeRequest = () => new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
      body,
    });
    const env = { DB: db, TELEGRAM_WEBHOOK_SECRET: "secret", TELEGRAM_BOT_TOKEN: "token", OWNER_TELEGRAM_ID: "12345" };
    const first = await worker.fetch(makeRequest(), env);
    assert.equal(first.status, 500);
    const retry = await worker.fetch(makeRequest(), env);
    assert.equal(retry.status, 200);
    assert.deepEqual(await retry.json(), { ok: true, duplicate: true });
    assert.equal(claimCount, 2);
    assert.equal(telegramCalls, 1);
  } finally { globalThis.fetch = originalFetch; }
});

test("duplicate Telegram update_id is acknowledged without repeating the command", async () => {
  let claimCount = 0;
  let telegramCalls = 0;
  const db = {
    prepare(sql) {
      return {
        bind(value) {
          return {
            async run() {
              if (sql.startsWith("INSERT OR IGNORE INTO processed_updates")) {
                claimCount += 1;
                return { meta: { changes: claimCount === 1 ? 1 : 0 } };
              }
              return { meta: { changes: 0 } };
            },
            async all() { return { results: [] }; },
          };
        },
        async run() { return { meta: { changes: 0 } }; },
        async all() { return { results: [] }; },
      };
    },
  };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    telegramCalls += 1;
    return new Response(JSON.stringify({ ok: true, result: { message_id: 1 } }), {
      status: 200, headers: { "content-type": "application/json" },
    });
  };
  try {
    const env = { DB: db, TELEGRAM_BOT_TOKEN: "test-token", TELEGRAM_WEBHOOK_SECRET: "expected-secret", OWNER_TELEGRAM_ID: "12345" };
    const body = JSON.stringify({
      update_id: 987654,
      message: { text: "/balance", from: { id: 12345 }, chat: { id: 12345, type: "private" } },
    });
    const makeRequest = () => new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "expected-secret" },
      body,
    });
    const first = await worker.fetch(makeRequest(), env);
    const second = await worker.fetch(makeRequest(), env);
    assert.equal(first.status, 200);
    assert.deepEqual(await first.json(), { ok: true });
    assert.equal(second.status, 200);
    assert.deepEqual(await second.json(), { ok: true, duplicate: true });
    assert.equal(claimCount, 2);
    assert.equal(telegramCalls, 1);
  } finally {
    globalThis.fetch = originalFetch;
  }
});


test("owner export sends a JSON backup containing business tables", async () => {
  const originalFetch = globalThis.fetch;
  let uploaded = null;
  globalThis.fetch = async (url, options) => {
    assert.match(String(url), /sendDocument$/);
    uploaded = await options.body.get("document").text();
    return new Response(JSON.stringify({ ok: true, result: { message_id: 2 } }), {
      status: 200, headers: { "content-type": "application/json" },
    });
  };
  const db = {
    prepare(sql) {
      return {
        bind() { return { async run() { return { meta: { changes: 1 } }; } }; },
        async run() { return { meta: { changes: 0 } }; },
      };
    },
    async batch(statements) {
      return statements.map((statement, index) => {
        if (index === 0) return { results: [{ telegram_id: "12345" }] };
        if (index === 1) return { results: [{ id: 1, title: "Test" }] };
        return { results: [] };
      });
    },
  };
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "expected-secret" },
      body: JSON.stringify({
        update_id: 987655,
        message: { text: "/export", from: { id: 12345 }, chat: { id: 12345, type: "private" } },
      }),
    });
    const response = await worker.fetch(request, {
      DB: db, TELEGRAM_BOT_TOKEN: "test-token", TELEGRAM_WEBHOOK_SECRET: "expected-secret", OWNER_TELEGRAM_ID: "12345",
    });
    assert.equal(response.status, 200);
    const backup = JSON.parse(uploaded);
    assert.equal(backup.application, "EarnPilot");
    assert.equal(backup.format_version, 1);
    assert.equal(backup.data.users[0].telegram_id, "12345");
    assert.equal(backup.data.tasks[0].title, "Test");
    assert.ok(Array.isArray(backup.data.ledger));
    assert.ok(Array.isArray(backup.data.payouts));
    assert.ok(Array.isArray(backup.data.settings));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("export is not available to non-owner Telegram accounts", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ ok: true, result: { message_id: 3 } }), { status: 200, headers: { "content-type": "application/json" } });
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "expected-secret" },
      body: JSON.stringify({
        update_id: 987656,
        message: { text: "/export", from: { id: 999 }, chat: { id: 999, type: "private" } },
      }),
    });
    const response = await worker.fetch(request, {
      DB: { prepare() { return { bind() { return { async run() { return { meta: { changes: 1 } }; } }; }, async run() { return { meta: { changes: 0 } }; } }; } },
      TELEGRAM_BOT_TOKEN: "test-token",
      TELEGRAM_WEBHOOK_SECRET: "expected-secret", OWNER_TELEGRAM_ID: "12345",
    });
    assert.equal(response.status, 200);
  } finally {
    globalThis.fetch = originalFetch;
  }
});


test("received payout rejects control characters before database reads", async () => {
  const originalFetch = globalThis.fetch;
  let messages = 0;
  let payoutReads = 0;
  globalThis.fetch = async (_url, options) => {
    messages += 1;
    assert.match(JSON.parse(options.body).text, /1–200 символов/);
    return new Response(JSON.stringify({ ok: true, result: { message_id: messages } }), { status: 200, headers: { "content-type": "application/json" } });
  };
  const db = {
    prepare(sql) {
      return {
        bind() {
          return {
            async run() { return { meta: { changes: 1 } }; },
            async first() { payoutReads += 1; return { id: 4 }; },
          };
        },
        async run() { return { meta: { changes: 1 } }; },
      };
    },
  };
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
      body: JSON.stringify({ update_id: 991001, message: { text: "/received 4 | bad\u0000reference", from: { id: 12345 }, chat: { id: 12345, type: "private" } } }),
    });
    const response = await worker.fetch(request, { DB: db, TELEGRAM_BOT_TOKEN: "token", TELEGRAM_WEBHOOK_SECRET: "secret", OWNER_TELEGRAM_ID: "12345" });
    assert.equal(response.status, 200);
    assert.equal(messages, 1);
    assert.equal(payoutReads, 0);
  } finally { globalThis.fetch = originalFetch; }
});

test("payout request rejects control characters before reserving funds", async () => {
  const originalFetch = globalThis.fetch;
  let messages = 0;
  let reserveWrites = 0;
  globalThis.fetch = async (_url, options) => {
    messages += 1;
    assert.match(JSON.parse(options.body).text, /1–80 символов/);
    return new Response(JSON.stringify({ ok: true, result: { message_id: messages } }), { status: 200, headers: { "content-type": "application/json" } });
  };
  const db = {
    prepare(sql) {
      return {
        bind() {
          return {
            async run() {
              if (sql.startsWith("INSERT INTO payouts")) reserveWrites += 1;
              return { meta: { changes: 1 } };
            },
          };
        },
        async run() { return { meta: { changes: 1 } }; },
      };
    },
  };
  try {
    const request = new Request("https://example.workers.dev/telegram/webhook", {
      method: "POST",
      headers: { "content-type": "application/json", "X-Telegram-Bot-Api-Secret-Token": "secret" },
      body: JSON.stringify({ update_id: 991002, message: { text: "/payout UNU | 10 | RUB | wallet\u0001injection", from: { id: 12345 }, chat: { id: 12345, type: "private" } } }),
    });
    const response = await worker.fetch(request, { DB: db, TELEGRAM_BOT_TOKEN: "token", TELEGRAM_WEBHOOK_SECRET: "secret", OWNER_TELEGRAM_ID: "12345" });
    assert.equal(response.status, 200);
    assert.equal(messages, 1);
    assert.equal(reserveWrites, 0);
  } finally { globalThis.fetch = originalFetch; }
});
