"""Experiment 017: the runner end to end with scripted models (no model is called), in real image-003 sessions.

    uv run python eval/experiments/laboratory/exp-017/smoke.py

Uses the real plan's S3 sessions (all three conditions) for two models, the real collections, contexts, rendered
instructions and skills, and checks:
- all three conditions run and write their records; the investigator's ``python`` call and the RLM block each reach
  ``llm_query`` (a scripted broker); C's web calls go through the web broker (a fake provider and site) and are
  kept with their bodies, and only C's instructions carry the web line;
- an interrupted session (a leftover ``.partial`` folder) is moved to ``abandoned/`` and run again;
- a harness failure is recorded in ``failures/``, the run goes on, and the next run retries it;
- a second run repeats no completed session;
- the session time limit ends a session with an ``error:`` outcome.

Writes into a temporary folder, removed afterwards.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("exp017_run", HERE / "run.py")
assert _spec and _spec.loader
run = importlib.util.module_from_spec(_spec)
sys.modules["exp017_run"] = run  # dataclasses look their module up by name
_spec.loader.exec_module(run)

from laboratory.llm_query import Broker  # noqa: E402
from laboratory.web import Pacer, Response, SearchReply, WebBroker  # noqa: E402
from yada.llm import (  # noqa: E402
    ChatResponse,
    LlmError,
    LlmModel,
    Message,
    Role,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
)

MODEL = LlmModel("scripted", "scripted-model", "r1", 262_144, frozenset())


class Scripted:
    """Under A, calls ``python`` once and answers; under C, first searches and reads a page; under B (RLM's prompt,
    no tools), writes one block."""

    def __init__(self) -> None:
        self.calls = 0

    def model(self) -> LlmModel:
        return MODEL

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        self.calls += 1
        names = [t.name for t in tools]
        if "web_search" in names and self.calls <= 2:  # condition C: search, then read the first result
            call = (ToolCall("w1", "web_search", {"query": "duplicate payment audit"}) if self.calls == 1 else
                    ToolCall("w2", "web_read", {"url": "https://guide.example/audit"}))  # fmt: skip
            return ChatResponse(Message(Role.ASSISTANT, tool_calls=(call,)), StopReason.TOOL_CALLS, Usage(100, 10, 0),
                                MODEL)  # fmt: skip
        if tools:  # condition A, and C after its web calls
            if self.calls == (3 if "web_search" in names else 1):
                code = "import os\nnames = sorted(os.listdir('/documents'))\nprint(names, llm_query('hello'))"
                message = Message(Role.ASSISTANT, tool_calls=(ToolCall("c1", "python", {"code": code}),))
                return ChatResponse(message, StopReason.TOOL_CALLS, Usage(100, 10, 0), MODEL)
            return ChatResponse(Message(Role.ASSISTANT, "PAY-00431 was £6,404.18."), StopReason.END,
                                Usage(100, 10, 0), MODEL)  # fmt: skip
        block = "```repl\nrows = context['register.csv'].splitlines()\nhit = [r for r in rows if 'PAY-00431' in r][0]\n"
        block += "note = llm_query('hello')\nprint(hit, note)\n```\nFINAL_VAR(hit)"
        return ChatResponse(Message(Role.ASSISTANT, block), StopReason.END, Usage(100, 10, 0), MODEL)


def fake_post(url: str, body: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any]]:
    return 200, {"message": {"content": "sub-reply"}, "prompt_eval_count": 3, "eval_count": 2}


def fake_web() -> WebBroker:
    pages = {
        "https://guide.example/robots.txt": Response(404, {}, b"", False),
        "https://guide.example/audit": Response(200, {"content-type": "text/html"}, b"<p>Check invoice numbers.</p>",
                                                False),
    }  # fmt: skip

    def transport(scheme: str, host: str, port: int, address: str, target: str, timeout: float) -> Response:
        return pages.get(f"{scheme}://{host}{target}", Response(404, {}, b"", False))

    def searcher(query: str, count: int) -> SearchReply:
        return SearchReply(200, [{"title": "Audit guide", "url": "https://guide.example/audit", "snippet": "d"}], b"p")

    return WebBroker(searcher, transport=transport, resolver=lambda host, port: ["93.184.216.34"],
                     pacer=Pacer(sleep=lambda seconds: None))  # fmt: skip


def hooks(fail_once: set[str] | None = None) -> Any:
    failing = set(fail_once or ())

    def llm(profile: Any) -> Any:
        if profile.name in failing:
            failing.discard(profile.name)
            raise RuntimeError("injected harness failure")
        return Scripted()

    return run.Hooks(
        llm=llm,
        broker=lambda p: Broker(p.name, p.context_window, p.max_output_tokens, post=fake_post),
        verify=lambda observed, name: None,
        web=fake_web,
        ollama_ready=lambda: True,
        unload=lambda name: None,
    )


def main() -> None:
    out = Path(tempfile.mkdtemp(prefix="exp017-smoke-"))
    try:
        entries = [e for e in run.plan() if e["question"] == "S3" and e["model"] in ("qwen3.6-35b-a3b", "gpt-oss-20b")]
        assert len(entries) == 6 and {e["condition"] for e in entries} == {"A", "B", "C"}
        (out / "sessions" / f"{entries[0]['id']}.partial").mkdir(parents=True)  # an interrupted session

        first = run.execute(out, entries, hooks(fail_once={"gpt-oss:20b"}), attempts=2, limit=None)
        assert first == 5, first
        assert len(list((out / "abandoned").iterdir())) == 2  # the interrupted one and the failed one
        assert len(list((out / "failures").glob("*.json"))) == 1

        second = run.execute(out, entries, hooks(), attempts=2, limit=None)
        assert second == 1, second  # only the failed session; nothing completed is repeated
        for entry in entries:
            folder = out / "sessions" / entry["id"]
            record = json.loads((folder / "record.json").read_text())
            done = json.loads((folder / "done.json").read_text())
            assert done["answered"] and done["subcalls"] == 1, (entry["id"], done)
            if entry["condition"] in ("A", "C"):
                assert record["outcome"] == "answered" and record["python_executions"] == 1
                python = next(c for s in record["steps"] for c in s["commands"] if c["tool"] == "python")
                assert "register.csv" in python["result"]
                assert "gpt-oss-20b, with a context window of 32,768" in record["instructions"] or \
                    entry["model"] != "gpt-oss-20b"  # fmt: skip
            if entry["condition"] == "C":
                assert done["web_calls"] == {"web_search": 1, "web_read": 1}
                assert done["search_credits"] == 1 and record["search_credits"] == 1
                assert "- Web: besides bash and python" in record["instructions"]
                calls = [json.loads(x) for x in (folder / "web" / "calls.jsonl").read_text().splitlines()]
                assert (
                    calls[1]["shown"].startswith("[EXTERNAL WEB CONTENT")
                    and "Check invoice numbers." in calls[1]["shown"]
                )
                assert (folder / "web" / "bodies" / "001.bin").read_bytes() == b"p"  # the provider's page
                assert (folder / "web" / "bodies" / "002.bin").read_bytes() == b"<p>Check invoice numbers.</p>"
            elif entry["condition"] == "A":
                assert "- Web:" not in record["instructions"] and done["web_calls"] is None
            else:
                assert record["outcome"] == "FINAL_VAR" and "Corvane Facilities Ltd" in record["answer"]
                assert record["context_digest"]["type"] == "dict"
        assert run.execute(out, entries, hooks(), attempts=2, limit=None) == 0

        limited = out / "limited"
        entry = [{**entries[0], "id": "limited"}]
        run.execute(limited, entry, hooks(), attempts=1, limit=-1.0)
        record = json.loads((limited / "sessions" / "limited" / "record.json").read_text())
        assert record["outcome"].startswith("error: the session time limit"), record["outcome"]
        print("smoke: all checks passed")
    finally:
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except LlmError as error:
        raise SystemExit(f"unexpected model error: {error}") from error
