"""Experiment 018, stage B: the API probes (approved 2026-12-24, under $0.05 in all).

    uv run python eval/experiments/laboratory/exp-018/probe.py

For each model (``gpt-6.2-sol``, ``gpt-6-luna``), through the laboratory's own client (``laboratory.openai_lab``)
and profile (``high`` effort):
1. **Count, then call with a tool.** A tiny conversation with the ``bash`` tool, which the model is asked to call.
   The request is counted first (``POST /responses/input_tokens``), and the guard's count is compared with the
   input tokens billed.
2. **The tool result back.** Including the model's encrypted reasoning, which is counted too. The model then
   answers.
3. **``llm_query``.** One call through ``OpenAiBroker``, as one user message with no tools.

Each probe call's output is capped at 1,000 tokens, reasoning included, to keep the cost down; the run uses 16,384.
The probe has its own ledger with a $0.05 ceiling.

**Recorded** (``probe/probe.json``; no key, and encrypted reasoning reduced to its length):
- every raw request and response;
- the model each response names (the snapshot);
- the reasoning setting the response reports;
- the usage details exactly as returned (to find cache-write and reasoning fields);
- counts against bills;
- the time and cost of each call.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp018_run", HERE / "run.py")
assert _spec and _spec.loader
run = importlib.util.module_from_spec(_spec)
sys.modules["exp018_run"] = run
_spec.loader.exec_module(run)

from laboratory.openai_lab import GuardedResponsesLlm, Ledger, OpenAiBroker, load_prices  # noqa: E402
from yada.llm import Message, Role, ToolSpec  # noqa: E402
from yada.providers.llm.openai_compatible import DEFAULT_URL, http_transport  # noqa: E402

BASH = ToolSpec(
    "bash",
    "Run a shell command and return its output.",
    {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]},
)
PROBE_OUTPUT = 1_000
PROBE_CEILING = 0.05
OUT = HERE / "probe"


def scrub(value: Any) -> Any:
    """``value`` with encrypted reasoning replaced by its length."""
    if isinstance(value, dict):
        return {
            k: (f"<{len(v)} chars>" if k == "encrypted_content" and isinstance(v, str) else scrub(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def main() -> None:
    key = run.api_key()
    OUT.mkdir(exist_ok=True)
    ledger = Ledger(load_prices(HERE / "prices.json"), OUT / "ledger.jsonl", PROBE_CEILING)
    if ledger.path.exists():
        ledger.path.unlink()
    exchanges: list[dict[str, Any]] = []
    real = http_transport(DEFAULT_URL, key, 600.0)

    def transport(method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        started = time.monotonic()
        reply = real(method, path, body)
        if path != "/models":
            exchanges.append(
                {
                    "model_asked": (body or {}).get("model"),
                    "path": path,
                    "request": scrub(body),
                    "response": scrub(reply),
                    "seconds": round(time.monotonic() - started, 2),
                }
            )
        return reply

    results: dict[str, Any] = {}
    for name in run.MODELS:
        profile = run.profile_for(name)
        ledger.session = f"probe--{name}"
        result: dict[str, Any] = {
            "profile_effort": profile.reasoning_effort.value if profile.reasoning_effort else None
        }
        llm = GuardedResponsesLlm.for_profile(profile, key, transport=transport, fallback=False)
        conversation = [
            Message(Role.SYSTEM, "You are testing a tool connection. Use the bash tool when asked."),
            Message(Role.USER, "Call the bash tool once with the command: echo probe-ok. Then report its output."),
        ]
        ledger.check()
        first = llm.chat(conversation, [BASH], max_output_tokens=PROBE_OUTPUT)
        ledger.charge("root", name, first)
        result["first"] = {
            "stop": first.stop.value,
            "calls": [(c.name, c.arguments) for c in first.message.tool_calls],
            "snapshot": first.model.revision,
            "reasoning_tokens": first.model.properties.get("reasoning_tokens"),
            "summary": first.message.reasoning,
        }
        if first.message.tool_calls:
            call = first.message.tool_calls[0]
            conversation += [first.message, Message(Role.TOOL, "probe-ok\n", tool_call_id=call.id)]
            ledger.check()
            second = llm.chat(conversation, [BASH], max_output_tokens=PROBE_OUTPUT)
            ledger.charge("root", name, second)
            result["second"] = {
                "stop": second.stop.value,
                "text": second.message.content[:300],
                "snapshot": second.model.revision,
            }
        result["counts"] = [vars(c) for c in llm.counts]
        broker = OpenAiBroker(
            name,
            lambda timeout, p=profile: GuardedResponsesLlm.for_profile(
                p, key, transport=transport, fallback=False, timeout=timeout, max_output_tokens=PROBE_OUTPUT
            ),
            ledger,
        )
        reply = broker("Reply with exactly the word: pong", remaining=600.0)
        result["llm_query"] = {
            "reply": reply,
            "record": broker.records[0].as_record(),
            "counts": [vars(c) for c in broker.counts],
        }
        result["cost_usd"] = ledger.session_total(f"probe--{name}")
        results[name] = result
    report = {"results": results, "total_cost_usd": ledger.total, "exchanges": exchanges}
    text = json.dumps(report, indent=1, default=str)
    assert key not in text
    (OUT / "probe.json").write_text(text + "\n", encoding="utf-8")
    for name, result in results.items():
        print(name, json.dumps({k: v for k, v in result.items() if k in ("first", "second", "cost_usd")})[:600])
    print("total cost:", round(ledger.total, 5))


if __name__ == "__main__":
    main()
