"""Thin OpenRouter chat client. Never logs or prints the API key."""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

import requests

API_URL = "https://openrouter.ai/api/v1/chat/completions"


class CostCapExceeded(RuntimeError):
    pass


class OpenRouterClient:
    def __init__(self, cost_cap_usd: float, log_path: str) -> None:
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY is not set")
        self._key = key
        self.cost_cap_usd = cost_cap_usd
        self.cost_usd = 0.0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0
        self.log_path = log_path
        self._lock = threading.Lock()

    def remaining(self) -> float:
        return self.cost_cap_usd - self.cost_usd

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float,
        max_tokens: int,
        seed: int | None = None,
        purpose: str = "",
    ) -> dict[str, Any]:
        if self.cost_usd >= self.cost_cap_usd:
            raise CostCapExceeded(f"cost cap reached: ${self.cost_usd:.4f}")

        headers = {
            "Authorization": f"Bearer {self._key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://local.stille-post-pilot",
            "X-Title": "stille-post-pilot-local",
        }
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "usage": {"include": True},
        }
        if seed is not None:
            payload["seed"] = seed

        last_err: Exception | None = None
        for attempt in range(6):
            try:
                resp = requests.post(API_URL, headers=headers, json=payload, timeout=180)
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = min(2 ** attempt, 40)
                    self._log({"event": "retry", "status": resp.status_code, "wait": wait, "purpose": purpose, "model": model})
                    time.sleep(wait)
                    last_err = RuntimeError(f"HTTP {resp.status_code}")
                    continue
                if resp.status_code == 402 and "in_flight" in (resp.text or ""):
                    wait = 20 + attempt * 10
                    retry_after = resp.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait = max(wait, int(float(retry_after)))
                        except ValueError:
                            pass
                    self._log({"event": "retry", "status": 402, "wait": wait, "purpose": purpose, "model": model})
                    time.sleep(wait)
                    last_err = RuntimeError("HTTP 402 in-flight budget")
                    continue
                if resp.status_code >= 400:
                    # Do not log body if it might echo headers; keep a short snippet without auth.
                    raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:400]}")
                data = resp.json()
                text = _extract_text(data)
                cost = _extract_cost(data, resp)
                usage = data.get("usage") or {}
                with self._lock:
                    self.cost_usd += cost
                    self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
                    self.completion_tokens += int(usage.get("completion_tokens") or 0)
                    self.calls += 1
                    total = self.cost_usd
                self._log(
                    {
                        "event": "ok",
                        "purpose": purpose,
                        "model": model,
                        "cost": cost,
                        "total_cost": total,
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens"),
                        "text_len": len(text),
                    }
                )
                if total >= self.cost_cap_usd:
                    raise CostCapExceeded(f"cost cap reached after call: ${total:.4f}")
                return {
                    "text": text,
                    "cost": cost,
                    "usage": usage,
                    "model": data.get("model") or model,
                    "raw_id": data.get("id"),
                }
            except (requests.RequestException, TimeoutError) as exc:
                last_err = exc
                wait = min(2 ** attempt, 30)
                self._log({"event": "network_retry", "wait": wait, "purpose": purpose, "error": type(exc).__name__})
                time.sleep(wait)
        raise RuntimeError(f"OpenRouter failed after retries: {last_err}")

    def _log(self, row: dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _extract_text(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") in (None, "text"):
                parts.append(block.get("text") or "")
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts).strip()
    return (str(content) if content is not None else "").strip()


def _extract_cost(data: dict[str, Any], resp: requests.Response) -> float:
    usage = data.get("usage") or {}
    for key in ("cost", "total_cost"):
        if usage.get(key) is not None:
            try:
                return float(usage[key])
            except (TypeError, ValueError):
                pass
    details = usage.get("cost_details") or {}
    if isinstance(details, dict) and details.get("upstream_inference_cost") is not None:
        try:
            return float(details["upstream_inference_cost"])
        except (TypeError, ValueError):
            pass
    header = resp.headers.get("x-openrouter-cost") or resp.headers.get("x-request-cost")
    if header:
        try:
            return float(header)
        except (TypeError, ValueError):
            pass
    # Fallback estimate from published list prices if the API omits cost.
    # Numbers are USD per token, matching OpenRouter's pricing fields.
    model = (data.get("model") or "")
    pricing = _FALLBACK_PRICES.get(model) or _FALLBACK_PRICES.get(model.split(":")[0], (0.0000003, 0.0000025))
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    return prompt * pricing[0] + completion * pricing[1]


_FALLBACK_PRICES = {
    "google/gemini-2.5-flash-lite": (0.0000001, 0.0000004),
    "google/gemini-2.5-flash": (0.0000003, 0.0000025),
}
