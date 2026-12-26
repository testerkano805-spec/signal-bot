export async function freeLlmCompletion(env, messages) {
  const base = String(env.LLM_BASE_URL || "").trim().replace(/\/+$/, "");
  const model = String(env.LLM_MODEL || "auto").trim();
  const apiKey = String(env.LLM_API_KEY || "").trim();
  if (!base || !apiKey) {
    const error = new Error("FreeLLMAPI is not configured");
    error.code = "LLM_NOT_CONFIGURED";
    throw error;
  }
  const endpoint = base.endsWith("/v1") ? base + "/chat/completions" : base + "/v1/chat/completions";
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      authorization: "Bearer " + apiKey,
    },
    body: JSON.stringify({ model, temperature: 0.2, max_tokens: 900, messages }),
    signal: AbortSignal.timeout(30000),
  });
  if (!response.ok) {
    const error = new Error("FreeLLMAPI request failed with HTTP " + response.status);
    error.code = "LLM_UPSTREAM_ERROR";
    throw error;
  }
  const payload = await response.json();
  const content = payload?.choices?.[0]?.message?.content;
  if (typeof content !== "string" || !content.trim()) {
    const error = new Error("FreeLLMAPI returned an empty completion");
    error.code = "LLM_EMPTY_RESPONSE";
    throw error;
  }
  return {
    content: content.trim(),
    model: payload.model || model,
  };
}
