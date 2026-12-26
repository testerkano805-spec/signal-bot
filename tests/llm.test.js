import test from "node:test";
import assert from "node:assert/strict";
import { freeLlmCompletion } from "../src/llm.js";

test("FreeLLMAPI uses the OpenAI-compatible endpoint and reports the routed model", async () => {
  const originalFetch = globalThis.fetch;
  let captured;
  globalThis.fetch = async (url, options) => {
    captured = { url, options };
    return new Response(JSON.stringify({
      model: "deepseek/deepseek-v4.1-flash",
      choices: [{ message: { content: "Проверить условия; затем отправить вручную." } }],
    }), { status: 200, headers: { "content-type": "application/json" } });
  };
  try {
    const result = await freeLlmCompletion({
      LLM_BASE_URL: "https://llm.example/v1/",
      LLM_API_KEY: "test-secret",
      LLM_MODEL: "auto",
    }, [{ role: "user", content: "test" }]);
    assert.equal(captured.url, "https://llm.example/v1/chat/completions");
    assert.equal(captured.options.headers.authorization, "Bearer test-secret");
    assert.equal(JSON.parse(captured.options.body).model, "auto");
    assert.equal(result.model, "deepseek/deepseek-v4.1-flash");
    assert.match(result.content, /вручную/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("FreeLLMAPI refuses to run without endpoint credentials", async () => {
  await assert.rejects(
    freeLlmCompletion({ LLM_BASE_URL: "https://llm.example/v1" }, []),
    error => error.code === "LLM_NOT_CONFIGURED",
  );
});

test("FreeLLMAPI does not expose upstream response bodies on provider errors", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response("private provider detail", { status: 429 });
  try {
    await assert.rejects(
      freeLlmCompletion({ LLM_BASE_URL: "https://llm.example", LLM_API_KEY: "secret" }, []),
      error => error.code === "LLM_UPSTREAM_ERROR" && !error.message.includes("private"),
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});
