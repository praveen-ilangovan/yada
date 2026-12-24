"""Experiment 018: the runner end to end in real image-003 sessions, with a scripted fake OpenAI and a fake web (no
model is called and nothing leaves the machine).

    uv run python eval/experiments/laboratory/exp-018/smoke.py

The real plan's S3 sessions (one per model) run under condition C, with the real collection, rendered instructions,
skill, ``investigate()`` loop, Docker session, persistent kernel and web broker. The OpenAI side is
``laboratory.openai_lab`` over a fake transport that speaks the Responses API, including reasoning items with
encrypted content, function calls and the input-token count. Checks:
- **The instructions:** each session gets its model's rendered condition C description (name, window, web line).
- **The tools:** the scripted model searches, reads a page, then runs ``python`` with ``llm_query``, which reaches the
  same model through ``OpenAiBroker``, as one user message with no tools. Then it answers.
- **Counting:** every root request and sub-call is counted before it is sent, with its exact input. The model's
  encrypted reasoning is sent back, and counted, in later requests.
- **Records:** ``counts.json``, the ledger (root and ``llm_query`` charges), each session's cost in ``done.json``,
  the sub-call's cost, tokens and snapshot, and the web records.
- **A prompt over the window:** refused before sending, so the session ends with ``error: the prompt is ...
  tokens``.
- **The spending ceiling:** a session cut short ends with an ``error:`` outcome naming the ceiling, the run stops,
  and the next session is not started.
- **The price gate:** ``require_rechecked_prices`` stops a run for an unconfirmed price file. It is tested as a
  function: the smoke test never starts the runner itself.

Writes into a temporary folder, removed afterwards.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp018_run", HERE / "run.py")
assert _spec and _spec.loader
run = importlib.util.module_from_spec(_spec)
sys.modules["exp018_run"] = run
_spec.loader.exec_module(run)
_smoke17 = importlib.util.spec_from_file_location("exp017_smoke", HERE.parent / "exp-017" / "smoke.py")
assert _smoke17 and _smoke17.loader
smoke17 = importlib.util.module_from_spec(_smoke17)
_smoke17.loader.exec_module(smoke17)

from laboratory.openai_lab import Ledger, Price  # noqa: E402


def _module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analyse = _module("exp018_analyse", HERE / "analyse.py")
blind = _module("exp018_blind", HERE / "blind.py")
score = _module("exp018_score", HERE / "score.py")

PRICES = {"gpt-6.2-sol": Price(2.0, 0.1, 10.0), "gpt-6-luna": Price(0.1, 0.01, 0.5)}


class FakeOpenAi:
    """The Responses API for a scripted investigator: per conversation (the first user message), search, read, run
    ``python`` with ``llm_query``, then answer. A request without tools is an ``llm_query`` call, answered at once.
    ``count`` overrides every input-token count (to test the window)."""

    def __init__(self, count: int | None = None, usage: tuple[int, int, int] = (5000, 200, 1000)) -> None:
        self.count, self.usage = count, usage
        self.requests: list[tuple[str, dict[str, Any] | None]] = []

    def __call__(self, method: str, path: str, body: Mapping[str, Any] | None) -> Any:
        sent = json.loads(json.dumps(body)) if body is not None else None
        self.requests.append((path, sent))
        if path == "/models":
            return {"data": [{"id": "gpt-6.2-sol"}, {"id": "gpt-6-luna"}]}
        assert sent is not None
        if path == "/responses/input_tokens":
            return {"input_tokens": self.count if self.count is not None else len(json.dumps(sent["input"])) // 4}
        assert path == "/responses"
        if "tools" not in sent:  # llm_query
            return self._reply(sent, [{"type": "message", "content": [{"type": "output_text", "text": "sub-reply"}]}])
        turn = sum(1 for item in sent["input"] if item.get("type") == "function_call_output")
        script = [
            ("web_search", {"query": "how to total payments to one supplier"}),
            ("web_read", {"url": "https://guide.example/audit"}),
            ("python", {"code": "import os\nprint(sorted(os.listdir('/documents')), llm_query('hello'))"}),
        ]
        reasoning = {"type": "reasoning", "id": f"rs_{turn}", "summary": [], "encrypted_content": f"enc-{turn}"}
        if turn < len(script):
            name, arguments = script[turn]
            call = {"type": "function_call", "call_id": f"c{turn}", "name": name, "arguments": json.dumps(arguments)}
            return self._reply(sent, [reasoning, call])
        answer = {"type": "message", "content": [{"type": "output_text", "text": "Kettlebury: £26,814.63."}]}
        return self._reply(sent, [reasoning, answer])

    def _reply(self, sent: dict[str, Any], output: list[dict[str, Any]]) -> dict[str, Any]:
        inp, out, cached = self.usage
        return {
            "status": "completed",
            "model": f"{sent['model']}-2026-12-01",
            "output": output,
            "usage": {
                "input_tokens": inp,
                "output_tokens": out,
                "input_tokens_details": {"cached_tokens": cached},
                "output_tokens_details": {"reasoning_tokens": 50},
            },
        }


def execute(out: Path, entries: list[dict[str, Any]], fake: FakeOpenAi, ceiling: float = 25.0) -> Any:
    clients = run.Clients(Ledger(PRICES, out / "ledger.jsonl", ceiling), key=None, transport=fake)
    run.execute(out, entries, clients, run.hooks_for(clients, web=smoke17.fake_web), attempts=1, limit=None)
    return clients


def pipeline(run_dir: Path, pool: Path) -> None:
    """Analysis, pooled blinding and scoring on the smoke run's real records, with synthetic judgements."""
    saved = sys.argv
    sys.argv = ["analyse.py", str(run_dir)]
    try:
        analyse.main()
    finally:
        sys.argv = saved
    review = (run_dir / "web-review.md").read_text()
    assert review.count("automated purpose **method**") == 4 and "how to total payments to one supplier" in review
    summary = json.loads((run_dir / "summary.json").read_text())
    assert len(summary) == 2
    for entry in summary:
        assert entry["cost"]["cost_usd"] > 0 and entry["cost"]["root"]["responses"] == 4
        assert entry["cost"]["llm_query"]["responses"] == 1
        assert entry["cost"]["counting"]["methods"] == {"input_tokens": 5}
        assert entry["cost"]["root"]["cache_write_tokens"] == 0  # the fake reports none
        # the scripted model searched "how to total payments to one supplier": a method search, its page likewise
        assert entry["web_purposes"] == {"method": 2}, entry["web_purposes"]
        read = entry["web_calls_classified"][1]
        assert read["tool"] == "web_read" and read["from"] == "search result of call 1"
        assert entry["completion"]["ended"] == "answered" and entry["completion"]["last_tool_before_answer"] == "python"
        assert "verification" in entry and "answer_evidence_complete_at" in entry["verification"]
    key = blind.write_packages(
        pool / "blind",
        blind.answers_of(run_dir / "answers.jsonl", "018")
        + blind.answers_of(blind.EXP017 / "runs" / "eval-001" / "answers.jsonl", "017", "C"),
    )
    per = {q: sum(1 for label in key if label.startswith(q + "-")) for q in ("S10", "S3", "W3", "C8")}
    assert per == {"S10": 4, "S3": 6, "W3": 4, "C8": 4}, per  # S3: the smoke's 2 and Experiment 017's 4
    package = (pool / "blind" / "S3.md").read_text()
    assert "gpt-6" not in package and "qwen" not in package and "018" not in package.split("**Question:**")[0]
    answered = score.answered_sessions(run_dir)
    (pool / "blind" / "judgements").mkdir()
    first_label = next(label for label, source in key.items() if answered[source])
    for question in ("S10", "S3", "W3", "C8"):
        for judge in (1, 2):
            judgements = []
            for label, source in key.items():
                if not label.startswith(question + "-"):
                    continue
                if not answered[source]:
                    judgements.append({"label": label, "no_answer": True})
                    continue
                value = 0 if (judge == 2 and label == first_label) else 2  # one planted disagreement
                entry = {"label": label, "components": {f"{question}-a": value}, "weighted_score": value / 2}
                if question in ("W3", "C8"):
                    entry["hybrid"] = dict.fromkeys(score.HYBRID, 3)
                judgements.append(entry)
            (pool / "blind" / "judgements" / f"{question}-judge{judge}.json").write_text(json.dumps(judgements))
    combined = score.combine(pool / "blind", answered)
    assert len(combined["answers"]) == len(key)
    assert [d["label"] for d in combined["disagreements"]] == [first_label]
    smoke_answers = [a for a in combined["answers"].values() if a["experiment"] == "018"]
    assert len(smoke_answers) == 2 and all(a["answered"] for a in smoke_answers)


def main() -> None:
    run.configure()
    out = Path(tempfile.mkdtemp(prefix="exp018-smoke-"))
    try:
        entries = [e for e in run.plan() if e["question"] == "S3"]
        assert [e["model"] for e in entries] == ["gpt-6-luna", "gpt-6.2-sol"], entries  # S3: Luna first
        fake = FakeOpenAi()
        (out / "main").mkdir()
        (out / "main" / "plan.json").write_text(json.dumps(run.plan()))
        execute(out / "main", entries, fake)
        responses = [b for p, b in fake.requests if p == "/responses" and b and "tools" in b]
        counted = [b for p, b in fake.requests if p == "/responses/input_tokens" and b]
        subcalls = [b for p, b in fake.requests if p == "/responses" and b and "tools" not in b]
        assert len(responses) == 8 and len(subcalls) == 2, (len(responses), len(subcalls))
        assert len(counted) == len(responses) + len(subcalls)  # every request counted first
        later = responses[3]  # the fourth root request carries the earlier encrypted reasoning, and so does its count
        assert any(i.get("encrypted_content") == "enc-0" for i in later["input"])
        assert any(i.get("encrypted_content") == "enc-0" for b in counted for i in b["input"])
        assert (
            subcalls[0]["input"] == [{"role": "user", "content": "hello"}]
            and subcalls[0]["reasoning"]["effort"] == "high"
        )
        for entry in entries:
            folder = out / "main" / "sessions" / entry["id"]
            record = json.loads((folder / "record.json").read_text())
            done = json.loads((folder / "done.json").read_text())
            counts = json.loads((folder / "counts.json").read_text())
            assert record["outcome"] == "answered" and "26,814.63" in record["answer"], record["outcome"]
            assert f"({entry['model']}, with a context window of 262,144 tokens" in record["instructions"]
            assert "- Web: besides bash and python" in record["instructions"]
            assert record["settings"]["reasoning_effort"] == "high" and record["settings"]["name"] == entry["model"]
            assert done["web_calls"] == {"web_search": 1, "web_read": 1} and done["subcalls"] == 1
            assert len(counts["root"]) == 4 and len(counts["llm_query"]) == 1
            assert all(c["method"] == "input_tokens" and not c["refused"] for c in counts["root"])
            assert done["cost_usd"] > 0 and done["counted_by"] == ["input_tokens"]
            sub = record["subcalls"][0]
            assert sub["outcome"] == "ok" and sub["cost_usd"] > 0 and sub["snapshot"].startswith(entry["model"])
            assert all(c["verified"].startswith("not applicable") for c in record["context"])
        ledger = [json.loads(x) for x in (out / "main" / "ledger.jsonl").read_text().splitlines()]
        assert sorted({e["kind"] for e in ledger}) == ["llm_query", "root"] and len(ledger) == 10
        assert {e["session"] for e in ledger} == {e["id"] for e in entries}

        refused = FakeOpenAi(count=262_145)
        execute(out / "window", entries[:1], refused)
        record = json.loads((out / "window" / "sessions" / entries[0]["id"] / "record.json").read_text())
        assert record["outcome"] == "error: the prompt is 262145 tokens; the model's context window is 262144 tokens"
        assert not any(p == "/responses" for p, _ in refused.requests)

        costly = FakeOpenAi(usage=(1_000_000, 0, 0))  # Sol: $2 a response; Luna: $0.10
        execute(out / "ceiling", list(reversed(entries)), costly, ceiling=3.0)
        progress = [json.loads(x) for x in (out / "ceiling" / "progress.jsonl").read_text().splitlines()]
        first = json.loads((out / "ceiling" / "sessions" / entries[1]["id"] / "record.json").read_text())
        assert first["outcome"].startswith("error: the run's spending ceiling of $3.00 was reached"), first["outcome"]
        assert progress[-1]["event"] == "stopped" and progress[-1]["reason"] == "spending ceiling"
        assert not (out / "ceiling" / "sessions" / entries[0]["id"]).exists()

        for confirmed in (False, True):  # the price gate, as a function: the runner itself is never started here
            prices = out / f"prices-{confirmed}.json"
            prices.write_text(json.dumps({"recheck_confirmed": confirmed, "models": {}}))
            try:
                run.require_rechecked_prices(prices)
                assert confirmed, "an unconfirmed price file must stop the run"
            except SystemExit as stop:
                assert not confirmed and "has not been rechecked" in str(stop)
        pipeline(out / "main", out / "pool")
        print("smoke: all checks passed")
    finally:
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    main()
