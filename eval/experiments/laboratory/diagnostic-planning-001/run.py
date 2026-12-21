"""Diagnostic: how each local model would plan an investigation, asked without data, tools or guidance.

    uv run python eval/experiments/laboratory/diagnostic-planning-001/run.py --out runs/run-001

For each model, in order, a fresh conversation of exactly one user message, ``PROMPT``:
- no system message, no tools, no earlier conversation, no access to the register (no container, no collection);
- the model's garden profile (``config/models/``), unchanged, through ``yada.llm.llm_for_profile``: the same route as
  the laboratory's agent loop.

**Recorded** in ``<out>/responses.jsonl`` (one line per model) and ``<out>/<profile>.md``:
- the complete response, unmodified: content, reasoning where returned, stop reason;
- the exact request sent to Ollama and its raw reply (captured by wrapping the client's ``send`` without changing
  it), so the effective options and Ollama's own timings are kept;
- elapsed wall-clock time of the call and the token counts;
- the profile, and the model's ``/api/show`` metadata: its chat template, default parameters and any system text in
  its Modelfile. A model's chat template can add text of its own around the conversation even when no system message
  is sent; the template is kept so that can be read.

**Loading:** each model is loaded before its call (a generate request with no prompt, at the profile's context
window), so the elapsed time excludes loading. It is unloaded afterwards, before the next model.

Nothing is evaluated here.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

from yada.llm import Message, llm_for_profile
from yada.model_profile import load_model_profile

HERE = Path(__file__).resolve().parent
GARDEN = HERE.parents[3] / "config" / "models"
OLLAMA = "http://localhost:11434"
MODELS = ["qwen3.8-27b", "gemma4-31b", "qwen3.6-35b-a3b", "gpt-oss-20b"]  # the order the reviewers gave
PROMPT = (
    "You are given a council payments register containing payment IDs, dates, suppliers, invoice references, cost "
    "centres, categories and amounts. Any purchase of £10,000 or more requires director approval.\n"
    "\n"
    "A user asks you to list all or any discrepancies in the register.\n"
    "\n"
    "How would you investigate?"
)


def ollama(path: str, body: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        OLLAMA + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=900) as response:
        result: dict[str, Any] = json.loads(response.read())
        return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", default=",".join(MODELS))
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompt.txt").write_text(PROMPT + "\n", encoding="utf-8")
    with (out / "responses.jsonl").open("a", encoding="utf-8") as log:
        for name in args.models.split(","):
            profile = load_model_profile(name, GARDEN)
            llm = llm_for_profile(profile)
            show = ollama("/api/show", {"model": profile.name})
            ollama("/api/generate", {"model": profile.name, "options": {"num_ctx": profile.context_window}})
            exchanges: list[dict[str, Any]] = []
            client = llm._client  # type: ignore[attr-defined]
            send = client.send

            def recording(method: str, path: str, body: Any = None, _send: Any = send, _log: Any = exchanges) -> Any:
                reply = _send(method, path, body)
                if path == "/api/chat":
                    _log.append({"request": body, "reply": reply})
                return reply

            client.send = recording
            started = dt.datetime.now(dt.UTC).isoformat()
            began = time.monotonic()
            response = llm.chat([Message.user(PROMPT)])
            seconds = time.monotonic() - began
            loaded = subprocess.run(["ollama", "ps"], capture_output=True, text=True, check=False).stdout
            record = {
                "profile": name,
                "started_at": started,
                "seconds": round(seconds, 3),
                "model": {"name": response.model.name, "revision": response.model.revision},
                "stop": response.stop.value,
                "content": response.message.content,
                "reasoning": response.message.reasoning,
                "usage": {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                    "cached_input_tokens": response.usage.cached_input_tokens,
                },
                "system_message_sent": None,
                "tools_sent": [],
                "exchange": exchanges[0] if len(exchanges) == 1 else exchanges,
                "settings": profile.model_dump(mode="json", exclude_none=True),
                "ollama_show": {k: show.get(k) for k in ("template", "parameters", "system", "modelfile", "details")},
                "ollama_ps_after": loaded,
            }
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
            log.flush()
            reasoning = response.message.reasoning or "(none returned)"
            (out / f"{name}.md").write_text(
                f"# {name}\n\n- model: `{response.model.name}` `{response.model.revision}`\n"
                f"- stop: {response.stop.value}\n- elapsed: {seconds:.1f} s\n"
                f"- tokens: {response.usage.input_tokens} input, {response.usage.output_tokens} output\n\n"
                f"## Response (unmodified)\n\n{response.message.content}\n\n"
                f"## Reasoning (unmodified)\n\n{reasoning}\n",
                encoding="utf-8",
            )
            subprocess.run(["ollama", "stop", profile.name], check=False)
            print(f"{name}: {response.stop.value}, {seconds:.1f} s, "
                  f"{response.usage.input_tokens}/{response.usage.output_tokens} tokens", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
