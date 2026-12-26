import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

test("health endpoint is public and identifies EarnPilot", async () => {
  const response = await worker.fetch(new Request("https://example.workers.dev/health"), {});
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { ok: true, app: "EarnPilot", version: "0.1.0" });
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
