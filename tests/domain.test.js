import test from "node:test";
import assert from "node:assert/strict";
import { normalizePlatform, parseMoney, escapeHtml, taskValuePerMinute } from "../src/domain.js";

test("platform aliases normalize safely", () => {
  assert.equal(normalizePlatform("Yandex Tasks"), "yandex_tasks");
  assert.equal(normalizePlatform("UNU"), "unu");
  assert.equal(normalizePlatform("SproutGigs"), "sproutgigs");
  assert.equal(normalizePlatform("unknown"), null);
});

test("money parser accepts decimal comma and rejects invalid values", () => {
  assert.equal(parseMoney("12,5"), 12.5);
  assert.equal(parseMoney("-1"), null);
  assert.equal(parseMoney("abc"), null);
});

test("HTML escaping prevents Telegram markup injection", () => {
  assert.equal(escapeHtml('<b>"x"&</b>'), "&lt;b&gt;&quot;x&quot;&amp;&lt;/b&gt;");
});

test("value per minute is computed without claiming guaranteed earnings", () => {
  assert.equal(taskValuePerMinute(150, 5), 30);
  assert.equal(taskValuePerMinute(10, 0), null);
});
