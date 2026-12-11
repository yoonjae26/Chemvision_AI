"""LLM provider adapters. API keys are read from server-side settings only and are
never sent to the browser.  Every provider returns JSON text; validation happens
in the caller (pydantic) with a controlled retry."""
import json
import logging
import re
import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

log = logging.getLogger("chemvision.ai")


class ProviderError(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    model: str
    tokens: int | None
    latency_ms: int


class OpenAIProvider:
    name = "openai"

    def __init__(self):
        s = get_settings()
        self.key, self.model, self.base, self.timeout = s.openai_api_key, s.openai_model, s.openai_base_url, s.ai_timeout_seconds
        self.max_tokens = s.ai_max_output_tokens

    def complete_json(self, system: str, messages: list[dict]) -> LLMResult:
        t0 = time.perf_counter()
        r = httpx.post(f"{self.base.rstrip('/')}/chat/completions", timeout=self.timeout,
                       headers={"Authorization": f"Bearer {self.key}"},
                       json={"model": self.model, "temperature": 0.3, "max_tokens": self.max_tokens,
                             "response_format": {"type": "json_object"},
                             "messages": [{"role": "system", "content": system}, *messages]})
        if r.status_code >= 400:
            raise ProviderError(f"OpenAI HTTP {r.status_code}")
        data = r.json()
        return LLMResult(data["choices"][0]["message"]["content"], self.model,
                         (data.get("usage") or {}).get("total_tokens"), int((time.perf_counter() - t0) * 1000))


class LocalProvider(OpenAIProvider):
    """Private inference server speaking the OpenAI-compatible API (vLLM `vllm serve`,
    Ollama, llama.cpp server).  Runs on the private network with an internal token;
    no data leaves the institution's infrastructure."""
    name = "local"

    def __init__(self):
        s = get_settings()
        self.key, self.model, self.base = s.local_llm_api_key, s.local_llm_model, s.local_llm_base_url
        self.timeout, self.max_tokens = s.local_llm_timeout_seconds, s.ai_max_output_tokens
        self.extra = {"chat_template_kwargs": {"enable_thinking": False}} if s.local_llm_disable_thinking else {}

    def complete_json(self, system: str, messages: list[dict]) -> LLMResult:
        t0 = time.perf_counter()
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        body = {"model": self.model, "temperature": 0.2, "max_tokens": self.max_tokens,
                "response_format": {"type": "json_object"}, **self.extra,
                "messages": [{"role": "system", "content": system}, *messages]}
        r = httpx.post(f"{self.base.rstrip('/')}/chat/completions", timeout=self.timeout, headers=headers, json=body)
        if r.status_code == 400 and "response_format" in r.text:  # older servers without JSON mode
            body.pop("response_format")
            r = httpx.post(f"{self.base.rstrip('/')}/chat/completions", timeout=self.timeout, headers=headers, json=body)
        if r.status_code >= 400:
            raise ProviderError(f"local LLM HTTP {r.status_code}")
        data = r.json()
        text = data["choices"][0]["message"]["content"] or ""
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)  # Qwen3 thinking blocks
        return LLMResult(text, data.get("model") or self.model, (data.get("usage") or {}).get("total_tokens"),
                         int((time.perf_counter() - t0) * 1000))

    def stream_text(self, system: str, messages: list[dict]):
        """Yields text deltas (Server-Sent Events from the inference server)."""
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        body = {"model": self.model, "temperature": 0.2, "max_tokens": self.max_tokens, "stream": True, **self.extra,
                "messages": [{"role": "system", "content": system}, *messages]}
        with httpx.stream("POST", f"{self.base.rstrip('/')}/chat/completions", timeout=self.timeout,
                          headers=headers, json=body) as r:
            if r.status_code >= 400:
                raise ProviderError(f"local LLM HTTP {r.status_code}")
            for line in r.iter_lines():
                if not line.startswith("data:") or line.strip() == "data: [DONE]":
                    continue
                try:
                    delta = json.loads(line[5:])["choices"][0]["delta"].get("content")
                except (ValueError, KeyError, IndexError):
                    continue
                if delta:
                    yield delta


class GeminiProvider:
    name = "gemini"

    def __init__(self):
        s = get_settings()
        self.key, self.model, self.timeout, self.max_tokens = s.gemini_api_key, s.gemini_model, s.ai_timeout_seconds, s.ai_max_output_tokens

    def complete_json(self, system: str, messages: list[dict]) -> LLMResult:
        t0 = time.perf_counter()
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                       timeout=self.timeout, headers={"x-goog-api-key": self.key},
                       json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                             "generationConfig": {"temperature": 0.3, "maxOutputTokens": self.max_tokens,
                                                  "responseMimeType": "application/json"}})
        if r.status_code >= 400:
            raise ProviderError(f"Gemini HTTP {r.status_code}")
        data = r.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            raise ProviderError("Gemini returned no content")
        return LLMResult(text, self.model, (data.get("usageMetadata") or {}).get("totalTokenCount"),
                         int((time.perf_counter() - t0) * 1000))


def get_provider():
    """Returns an LLM provider, or None to use the offline verified-content engine.
    External commercial APIs are only used when ALLOW_EXTERNAL_LLM=true is set explicitly."""
    s = get_settings()
    choice = s.ai_provider.lower()
    if choice == "offline":
        return None
    if choice in ("local", "auto") and s.local_llm_base_url:
        return LocalProvider()
    if not s.allow_external_llm:
        if choice in ("openai", "gemini"):
            log.warning("AI_PROVIDER=%s refused: external LLM APIs are disabled (ALLOW_EXTERNAL_LLM=false)", choice)
        return None
    if choice in ("openai", "auto") and s.openai_api_key:
        return OpenAIProvider()
    if choice in ("gemini", "auto") and s.gemini_api_key:
        return GeminiProvider()
    return None


def parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no JSON object in output")
    return json.loads(text[start:end + 1])


def call_validated(provider, system: str, messages: list[dict], model_cls, retries: int = 1):
    """Call the LLM and validate against a pydantic model; on invalid output send one
    controlled repair request. Raises ProviderError if output is still invalid."""
    msgs = list(messages)
    last_err = None
    for attempt in range(retries + 1):
        try:
            res = provider.complete_json(system, msgs)
        except (httpx.HTTPError, ProviderError) as e:
            log.warning("LLM request failed: %s", e)
            raise ProviderError(str(e))
        try:
            obj = model_cls.model_validate(parse_json(res.text))
            return obj, res
        except Exception as e:  # invalid JSON or schema violation
            last_err = e
            log.warning("Invalid LLM output (attempt %d): %s", attempt + 1, str(e)[:300])
            msgs = msgs + [{"role": "assistant", "content": res.text[:4000]},
                           {"role": "user", "content": "Your previous output was not valid for the required JSON schema: "
                            f"{str(e)[:500]}. Return ONLY a corrected JSON object."}]
    raise ProviderError(f"invalid structured output: {last_err}")
