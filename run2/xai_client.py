"""xAI Chat Completions client. Never logs or prints the API key."""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

import requests

API_URL = "https://api.x.ai/v1/chat/completions"

# Official grok-4.7 rates (USD per token), short context < 200k.
PRICE_INPUT = 2.00 / 1_000_000
PRICE_CACHED = 0.50 / 1_000_000
PRICE_OUTPUT = 6.00 / 1_000_000  # visible completion + reasoning tokens


class CostCapExceeded(RuntimeError):
    pass


class XAIClient:
    def __init__(self, cost_cap_usd: float, log_path: str, reasoning_effort: str = "low") -> None:
        key = os.environ.get("XAI_API_KEY")
        if not key:
            raise RuntimeError("XAI_API_KEY is not set")
        self._key = key
        self.cost_cap_usd = cost_cap_usd
        self.cost_usd = 0.0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.reasoning_tokens = 0
        self.calls = 0
        self.log_path = log_path
        self.reasoning_effort = reasoning_effort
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
        }
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "reasoning_effort": self.reasoning_effort,
        }
        if seed is not None:
            payload["seed"] = seed

        last_err: Exception | None = None
        for attempt in range(6):
            try:
                resp = requests.post(API_URL, headers=headers, json=payload, timeout=180)
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = min(2 ** attempt + 2, 45)
                    retry_after = resp.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait = max(wait, int(float(retry_after)))
                        except ValueError:
                            pass
                    self._log({"event": "retry", "status": resp.status_code, "wait": wait, "purpose": purpose, "model": model})
                    time.sleep(wait)
                    last_err = RuntimeError(f"HTTP {resp.status_code}")
                    continue
                if resp.status_code >= 400:
                    raise RuntimeError(f"xAI HTTP {resp.status_code}: {resp.text[:400]}")
                data = resp.json()
                text = _extract_text(data)
                usage = data.get("usage") or {}
                cost = _extract_cost(usage)
                reasoning = int(((usage.get("completion_tokens_details") or {}).get("reasoning_tokens")) or 0)
                with self._lock:
                    self.cost_usd += cost
                    self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
                    self.completion_tokens += int(usage.get("completion_tokens") or 0)
                    self.reasoning_tokens += reasoning
                    self.calls += 1
                    total = self.cost_usd
                self._log(
                    {
                        "event": "ok",
                        "purpose": purpose,
                        "model": data.get("model") or model,
                        "cost": cost,
                        "total_cost": total,
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens"),
                        "reasoning_tokens": reasoning,
                        "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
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
        raise RuntimeError(f"xAI request failed after retries: {last_err}")

    def _log(self, row: dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.log_path) or ".", exist_ok=True)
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


def _extract_cost(usage: dict[str, Any]) -> float:
    ticks = usage.get("cost_in_usd_ticks")
    if ticks is not None:
        try:
            return float(ticks) / 1e10
        except (TypeError, ValueError):
            pass
    prompt = int(usage.get("prompt_tokens") or 0)
    cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    uncached = max(0, prompt - cached)
    completion = int(usage.get("completion_tokens") or 0)
    reasoning = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
    return uncached * PRICE_INPUT + cached * PRICE_CACHED + (completion + reasoning) * PRICE_OUTPUT
