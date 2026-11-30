"""Router client: Gemini 4 Neon via Antigravity CLI (agy) for chain/artist, xAI for judge.

Same .chat() interface as XAIClient. agy has no temperature/seed control; those
arguments are recorded but not applied. Never prints keys.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import threading
import time
from typing import Any

from xai_client import CostCapExceeded, XAIClient  # noqa: F401

AGY = os.environ.get("AGY_BIN", "agy")  # path to the Antigravity CLI
SCRATCH = "/tmp/agy-neon-scratch"

PREFIX = (
    "SYSTEM-ANWEISUNG (befolge sie strikt; antworte direkt als reiner Text, "
    "benutze keine Werkzeuge, lies oder schreibe keine Dateien):\n"
)


def flatten(messages: list[dict[str, Any]]) -> str:
    sys_parts, user_parts = [], []
    for m in messages:
        c = m.get("content")
        if not isinstance(c, str):
            raise ValueError("agy client supports text messages only")
        (sys_parts if m["role"] == "system" else user_parts).append(c)
    return PREFIX + "\n\n".join(sys_parts) + "\n\nNACHRICHT:\n" + "\n\n".join(user_parts)


class QuotaExceeded(RuntimeError):
    pass


QUOTA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "quota_reset_epoch.txt")


def _note_quota(msg: str) -> None:
    import re as _re
    m = _re.search(r"Resets in (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", msg)
    secs = 3600
    if m:
        secs = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
    with open(QUOTA_FILE, "w") as f:
        f.write(str(int(time.time()) + secs))


class RouterClient(XAIClient):
    def __init__(self, *a, agy_log_path: str, max_agy_parallel: int = 6, **kw) -> None:
        super().__init__(*a, **kw)
        self.agy_log_path = agy_log_path
        self._sem = threading.Semaphore(max_agy_parallel)
        self.agy_calls = 0
        self.agy_input_tokens = 0
        self.agy_output_tokens = 0
        self.agy_thinking_tokens = 0
        self.agy_seconds = 0.0
        self.agy_failures = 0
        os.makedirs(SCRATCH, exist_ok=True)

    def chat(self, *, model: str, messages, temperature: float, max_tokens: int,
             seed: int | None = None, purpose: str = "") -> dict[str, Any]:
        if not model.startswith("gemini"):
            return super().chat(model=model, messages=messages, temperature=temperature,
                                max_tokens=max_tokens, seed=seed, purpose=purpose)
        if getattr(self, "quota_hit", False):
            raise QuotaExceeded("quota hit earlier in this session")
        prompt = flatten(messages)
        last = ""
        for attempt in range(10):
            with self._sem:
                t0 = time.time()
                try:
                    p = subprocess.run(
                        [AGY, "-p", prompt, "--model", model, "--output-format", "json",
                         "--disable-slash-commands", "--print-timeout", "300s"],
                        cwd=SCRATCH, capture_output=True, text=True, timeout=420,
                    )
                    out, err, rc = p.stdout, p.stderr, p.returncode
                except subprocess.TimeoutExpired:
                    out, err, rc = "", "timeout", -9
                dt = time.time() - t0
            data = None
            try:
                data = json.loads(out.strip().splitlines()[-1]) if out.strip() else None
            except Exception:  # noqa: BLE001
                data = None
            text = (data or {}).get("response") or ""
            ok = rc == 0 and data and data.get("status") == "SUCCESS" and text.strip()
            if ok:
                u = data.get("usage") or {}
                with self._lock:
                    self.agy_calls += 1
                    self.agy_input_tokens += int(u.get("input_tokens") or 0)
                    self.agy_output_tokens += int(u.get("output_tokens") or 0)
                    self.agy_thinking_tokens += int(u.get("thinking_tokens") or 0)
                    self.agy_seconds += dt
                self._alog({"event": "ok", "purpose": purpose, "model": model, "secs": round(dt, 1),
                            "usage": u, "turns": data.get("num_turns"), "conv": data.get("conversation_id"),
                            "text_len": len(text), "seed_ignored": seed, "temp_ignored": temperature})
                return {"text": text.strip(), "cost": 0.0, "usage": u, "model": model,
                        "raw_id": data.get("conversation_id")}
            last = (err or "")[-400:] + " | " + (out or "")[-400:]
            if "quota reached" in last.lower():
                self.quota_hit = True
                _note_quota(last)
                self._alog({"event": "quota", "purpose": purpose, "tail": last[-300:]})
                raise QuotaExceeded(last[-300:])
            wait = min(15 * (2 ** attempt), 600) + random.uniform(0, 10)
            with self._lock:
                self.agy_failures += 1
            self._alog({"event": "retry", "purpose": purpose, "rc": rc, "attempt": attempt,
                        "wait": round(wait), "status": (data or {}).get("status"), "tail": last})
            time.sleep(wait)
        raise RuntimeError(f"agy failed after retries for {purpose}: {last}")

    def _alog(self, row: dict) -> None:
        row["at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with self._lock:
            with open(self.agy_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
