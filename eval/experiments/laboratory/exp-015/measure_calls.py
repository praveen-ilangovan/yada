"""Experiment 015: how long one llm_query call takes at three prompt sizes, with no time limit.

    uv run python eval/experiments/laboratory/exp-015/measure_calls.py

The 600 s per-call limit failed validation: a 525,000-character prompt timed out. This measures:
- Ollama's own prompt-processing and generation durations, for the same model, window and options as llm_query;
- prompts of seeded random words, with the same question as the validation probe.

Writes ``call-timing.json``.
"""

from __future__ import annotations

import json
import random
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOCABULARY = ["river", "stone", "window", "garden", "letter", "morning", "silver", "harbour", "candle", "meadow"]


def call(prompt: str) -> dict[str, object]:
    body = {"model": "qwen3.8:27b", "messages": [{"role": "user", "content": prompt}], "stream": False,
            "truncate": False, "options": {"num_ctx": 262144, "num_predict": 16384}}  # fmt: skip
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})  # fmt: skip
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=7200) as response:
        reply = json.load(response)
    return {
        "wall_seconds": round(time.monotonic() - started, 1),
        "prompt_tokens": reply.get("prompt_eval_count"),
        "prompt_seconds": round(reply.get("prompt_eval_duration", 0) / 1e9, 1),
        "output_tokens": reply.get("eval_count"),
        "output_seconds": round(reply.get("eval_duration", 0) / 1e9, 1),
        "load_seconds": round(reply.get("load_duration", 0) / 1e9, 1),
        "reply": (reply.get("message") or {}).get("content", "")[:60],
    }


def main() -> None:
    results = []
    for words in (15_000, 37_500, 75_000):
        random.seed(0)
        text = " ".join(random.choice(VOCABULARY) for _ in range(words))
        prompt = f"Here is a text:\n\n{text}\n\nWhat is the first word of the text? Answer with that word only."
        result = {"prompt_chars": len(prompt), **call(prompt)}
        print(result, flush=True)
        results.append(result)
    (HERE / "call-timing.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
