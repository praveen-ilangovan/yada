"""Experiment 018, stage B, second probe: reasoning carried across turns, and prompt caching, with condition C's real
instructions and tools.

    uv run python eval/experiments/laboratory/exp-018/probe_reasoning.py

The first probe (``probe.py``) used trivial prompts, on which neither model reasoned (0 reasoning tokens). So the
encrypted reasoning was never sent back. And its prompts were too short to be cached.

For each model, this probe sends:
- condition C's actual system instructions (``instructions_for(model, web=True)``: the rendered environment
  description with the web line, and the skill catalogue);
- the four tools as the run offers them (``bash``, ``python``, ``web_search``, ``web_read``);
- a small task that takes thought: a count with a condition, to be computed with ``python``.

Then it sends the tool's result back and lets the model answer. It checks that:
- the model reasons (reasoning tokens above 0) at ``high``;
- its reasoning item, with encrypted content, is sent back in the second request and accepted;
- the second request is counted with that item, and the count matches the bill;
- the fixed prefix is cached (``cached_tokens``), and how cache writes are reported.

**Cost:** each output is capped at 1,000 tokens. The probe ledger is shared with ``probe.py``, under the same $0.05
ceiling, so the two probes together stay below it. The results go to ``probe/probe_reasoning.json``.

``--puzzle`` sends instead a task that needs reasoning before the tool call (``probe/probe_puzzle.json``), and
``--only=<model>`` probes one model. With ``--puzzle``, a reply without a tool call gets one follow-up turn, so that
the next request carries the reply's reasoning item: this tests sending the reasoning back even when the model
skips the tool.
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
_probe = importlib.util.spec_from_file_location("exp018_probe", HERE / "probe.py")
assert _probe and _probe.loader
probe = importlib.util.module_from_spec(_probe)
_probe.loader.exec_module(probe)

from laboratory.agent import BASH  # noqa: E402
from laboratory.openai_lab import GuardedResponsesLlm, Ledger, load_prices  # noqa: E402
from laboratory.python_tool import python_spec  # noqa: E402
from laboratory.web import READ_SPEC, SEARCH_SPEC  # noqa: E402
from yada.llm import Message, Role  # noqa: E402
from yada.providers.llm.openai_compatible import DEFAULT_URL, http_transport  # noqa: E402

PUZZLE = (
    "Without using any tool first, work out the smallest positive integer n such that n! ends in exactly 28 "
    "zeros, and check your reasoning. Then call the bash tool once to echo your n, and finally state n."
)
TASK = (
    "How many integers from 1 to 10,000 inclusive are divisible by 7 but not by 11? Compute it with the python "
    "tool, then give the number."
)


def main() -> None:
    puzzle = "--puzzle" in sys.argv  # a task that needs reasoning before the tool call
    task, label = (PUZZLE, "probe-puzzle") if puzzle else (TASK, "probe-reasoning")
    if any(a.startswith("--only=") for a in sys.argv):
        label += "-" + "-".join(a.removeprefix("--only=") for a in sys.argv if a.startswith("--only="))
    run.configure()
    key = run.api_key()
    ledger = Ledger(load_prices(HERE / "prices.json"), probe.OUT / "ledger.jsonl", probe.PROBE_CEILING)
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
                    "request": probe.scrub(body),
                    "response": probe.scrub(reply),
                    "seconds": round(time.monotonic() - started, 2),
                }
            )
        return reply

    tools = [BASH, python_spec(), SEARCH_SPEC, READ_SPEC]
    results: dict[str, Any] = {}
    only = [a.removeprefix("--only=") for a in sys.argv if a.startswith("--only=")]
    for name in [m for m in run.MODELS if not only or m in only]:
        profile = run.profile_for(name)
        ledger.session = f"{label}--{name}"
        llm = GuardedResponsesLlm.for_profile(profile, key, transport=transport, fallback=False)
        instructions = run.exp017.instructions_for(name, web=True)
        conversation = [Message(Role.SYSTEM, instructions), Message(Role.USER, task)]
        steps: list[dict[str, Any]] = []
        for _ in range(3):
            ledger.check()
            response = llm.chat(conversation, tools, max_output_tokens=probe.PROBE_OUTPUT)
            entry = ledger.charge("root", name, response, llm.last_usage)
            steps.append(
                {
                    "stop": response.stop.value,
                    "text": response.message.content[:300],
                    "calls": [(c.name, c.arguments) for c in response.message.tool_calls],
                    "reasoning_summary": response.message.reasoning,
                    "ledger": entry,
                }
            )
            if not response.message.tool_calls:
                if puzzle and len(steps) == 1 and response.message.reasoning is not None:
                    # no tool call: a follow-up turn, so the next request carries this message's reasoning item
                    conversation += [response.message, Message(Role.USER, "Now call the bash tool to echo your n.")]
                    continue
                break
            conversation.append(response.message)
            for call in response.message.tool_calls:
                conversation.append(
                    Message(Role.TOOL, f"status: ok\nstdout:\n{'120' if puzzle else '1299'}\n", tool_call_id=call.id)
                )
        results[name] = {
            "instructions_chars": len(instructions),
            "steps": steps,
            "counts": [vars(c) for c in llm.counts],
            "cost_usd": ledger.session_total(f"{label}--{name}"),
        }
    report = {"results": results, "probe_ledger_total_usd": ledger.total, "exchanges": exchanges}
    text = json.dumps(report, indent=1, default=str)
    assert key not in text
    (probe.OUT / f"{label.replace('-', '_')}.json").write_text(text + "\n", encoding="utf-8")
    for name, result in results.items():
        for step in result["steps"]:
            led = step["ledger"]
            print(
                name,
                step["stop"],
                step["calls"],
                repr(step["text"][:80]),
                "| in",
                led["input_tokens"],
                "cached",
                led["cached_input_tokens"],
                "write",
                led["cache_write_tokens"],
                led["cache_write_ttl"],
                "out",
                led["output_tokens"],
                "reason",
                led["reasoning_tokens"],
                "$",
                round(led["cost_usd"], 5),
            )
        print(name, "counts:", [(c["method"], c["tokens"], c["billed_input_tokens"]) for c in result["counts"]])
    print("probe ledger total:", round(ledger.total, 5))


if __name__ == "__main__":
    main()
