"""Experiment 017: three conditions, four local models, four questions: 48 sessions (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-017/run.py --out runs/eval-001 --plan-only   # write and show the plan
    TAVILY_API_KEY="$(security find-generic-password -s yada-lab-tavily -w)" caffeinate -i \
        uv run python eval/experiments/laboratory/exp-017/run.py --out runs/eval-001  # run, or resume

**The conditions, each as its experiment ran it:**
- **A** (Experiment 015, arm C): ``investigate()`` with ``bash`` and ``python`` (``llm_query``) in image 003; the
  collection at ``/documents``; ``INSTRUCTIONS``, the environment description and the one-entry skill catalogue;
  ``/skills/persistent-python`` mounted read-only; 100 responses.
- **B** (Experiment 016, the paper-era RLM): ``completion()`` (``laboratory/rlm``) in image 003, the collection not
  mounted; ``context`` from ``build.context_for``; 100 iterations.
- **C** (A plus the web): as A, with ``web_search`` (Tavily, basic; ``TAVILY_API_KEY`` in the environment) and
  ``web_read`` offered as host-side tools
  (``laboratory/web.py``; the container keeps no network), and A's environment description with the web line
  (``render.with_web``). Every web call, page body and extracted text is kept in ``sessions/<id>/web/``.

For all three, the profile's model is the investigator and the sub-model, at its garden profile's window and output
limit. Each model's facts in the environment description and the skill are its own (``render.py``).

**The matrix** (``plan.json``): question-major, in ``questions.json``'s order; within a question, the models from the
fastest; within a model, the three conditions, rotating (A-B-C, B-C-A, C-A-B) so that each comes first equally often.

**Resilience:**
- each session is written to ``sessions/<id>.partial/`` and renamed to ``sessions/<id>/`` when complete, so a
  finished session is never run again;
- a ``.partial`` folder found at start (an interrupted session) is moved to ``abandoned/`` and the session runs again;
- an exception in the harness (Docker, the kernel, the runner) is written to ``failures/`` and the run goes on; a
  session is attempted at most ``--attempts`` times. A model's own error is a result, not a failure;
- before each session, Ollama must answer (waiting up to 10 minutes; otherwise the run stops, to be resumed);
- SIGTERM stops the run as Ctrl-C does: the session's container is removed, and its partial folder kept;
- the previous model is unloaded when the model changes.

**Session time limit** (``--session-limit``, seconds; 14,400 by default, decision D1): after it, the next root model
call raises an error, which each loop records as its ``error: ...`` outcome.

**Kept locally** (``.gitignore``): every session's full record, sub-calls, artefacts and web records, which
reproduce the benchmark editions' text.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import time
import traceback
import urllib.request
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp013_run", HERE.parent / "exp-013" / "run.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)  # also puts the repository root on sys.path, for `laboratory`
_build_spec = importlib.util.spec_from_file_location("exp017_build", HERE / "build.py")
assert _build_spec and _build_spec.loader
build = importlib.util.module_from_spec(_build_spec)
_build_spec.loader.exec_module(build)

from laboratory.agent import INSTRUCTIONS, investigate  # noqa: E402
from laboratory.context import ObservedLlm, verify  # noqa: E402
from laboratory.llm_query import Broker  # noqa: E402
from laboratory.python_tool import PythonTool  # noqa: E402
from laboratory.rlm import reference  # noqa: E402
from laboratory.rlm.loop import KernelREPL, completion  # noqa: E402
from laboratory.session import Session  # noqa: E402
from laboratory.web import WebBroker  # noqa: E402
from yada.llm import ChatResponse, Llm, LlmError, LlmModel, Message, ToolSpec, llm_for_profile  # noqa: E402
from yada.model_profile import ModelProfile, load_model_profile  # noqa: E402

IMAGE = "yada-laboratory:003"
MODELS = ["qwen3.6-35b-a3b", "gpt-oss-20b", "gemma4-31b", "qwen3.8-27b"]  # fastest first (speeds.json)
CONDITIONS = ["A", "B", "C"]  # A: Experiment 015 C; B: the paper-era RLM; C: A plus web search and reading
MAX_STEPS = 100  # Experiment 015 C's responses, and Experiment 016's iterations
CALL_SECONDS, MAX_CALLS = 3600.0, 400  # llm_query, as in Experiments 015 and 016
BLOCK_SECONDS, RLM_SESSION_SECONDS = 7200.0, 8 * 3600.0  # Experiment 016's code limits (C: PythonTool's defaults)
SKILL = "persistent-python"
RENDERED = HERE / "rendered"
OLLAMA = "http://127.0.0.1:11434"
SESSION_LIMIT = 14_400.0  # D1: the existing four-hour session limit, as a wall-clock limit on every session


def questions() -> list[dict[str, Any]]:
    return list(json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"])


def plan() -> list[dict[str, Any]]:
    sessions = []
    for q, question in enumerate(questions()):
        for m, model in enumerate(MODELS):
            shift = (q + m) % len(CONDITIONS)
            order = CONDITIONS[shift:] + CONDITIONS[:shift]
            for condition in order:
                sessions.append({"id": f"{question['id']}--{model}--{condition}", "question": question["id"],
                                 "model": model, "condition": condition})  # fmt: skip
    return sessions


def skill_description(skill_file: Path) -> str:
    for line in skill_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("description:"):
            return line.removeprefix("description:").strip()
    raise ValueError("the skill has no description")


def instructions_for(model: str, web: bool = False) -> str:
    """Experiment 015 C's system instructions, with the model's own environment description and skill; for condition
    C, the description with the web line."""
    name = "environment-web.txt" if web else "environment.txt"
    environment = (RENDERED / model / name).read_text(encoding="utf-8").rstrip("\n")
    skill_file = RENDERED / model / "skills" / SKILL / "SKILL.md"
    catalogue = ("Skills: documentation for this environment is in /skills (read-only).\n"
                 f"- {SKILL} (/skills/{SKILL}/SKILL.md): {skill_description(skill_file)}")  # fmt: skip
    return f"{INSTRUCTIONS}\n\n{environment}\n\n{catalogue}"


@dataclasses.dataclass
class TimeLimited:
    """``llm``, unchanged, until ``deadline`` (``time.monotonic()``); after it, a call raises ``LlmError``."""

    llm: Llm
    deadline: float | None
    limit: float | None

    def model(self) -> LlmModel:
        return self.llm.model()

    def chat(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] = (),
        max_output_tokens: int | None = None,
        response_schema: Mapping[str, Any] | None = None,
    ) -> ChatResponse:
        if self.deadline is not None and time.monotonic() > self.deadline:
            raise LlmError(f"the session time limit of {self.limit:.0f} seconds was reached")
        return self.llm.chat(messages, tools, max_output_tokens, response_schema)


@dataclasses.dataclass
class Hooks:
    """What a session uses from outside: replaced by scripted versions in the smoke test."""

    llm: Callable[[ModelProfile], Llm] = llm_for_profile
    broker: Callable[[ModelProfile], Broker] = lambda p: Broker(
        p.name, p.context_window, p.max_output_tokens, call_timeout=CALL_SECONDS, max_calls=MAX_CALLS
    )
    verify: Callable[[ObservedLlm, str], None] = verify
    web: Callable[[], WebBroker] = WebBroker.default
    ollama_ready: Callable[[], bool] = lambda: _ollama_ready()
    unload: Callable[[str], None] = lambda name: _unload(name)


def _ollama_ready() -> bool:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/version", timeout=10) as response:
            return bool(response.status == 200)
    except OSError:
        return False


def _unload(name: str) -> None:
    subprocess.run(["ollama", "stop", name], check=False, capture_output=True)


def run_session(entry: dict[str, Any], folder: Path, hooks: Hooks, limit: float | None) -> dict[str, Any]:
    """One session; writes its records into ``folder`` and returns its summary line."""
    question = next(q for q in questions() if q["id"] == entry["question"])
    profile = load_model_profile(entry["model"], exp013.exp010.GARDEN)
    started_at = dt.datetime.now(dt.UTC).isoformat()
    started = time.monotonic()
    observed = ObservedLlm(hooks.llm(profile), profile.context_window, profile.max_output_tokens)
    llm = TimeLimited(observed, None if limit is None else started + limit, limit)
    broker = hooks.broker(profile)
    record: dict[str, Any] = {**entry, "question_id": entry["question"], "question_text": question["question"],
                              "collection": question["collection"],
                              "image": IMAGE, "started_at": started_at, "session_limit": limit,
                              "settings": profile.model_dump(mode="json", exclude_none=True)}  # fmt: skip
    web = hooks.web() if entry["condition"] == "C" else None
    if entry["condition"] in ("A", "C"):
        instructions = instructions_for(entry["model"], web=web is not None)
        skills_root = RENDERED / entry["model"] / "skills"
        with Session(image=IMAGE, collection=question["collection"], kernel=True, skills=[SKILL],
                     skills_root=skills_root) as session:  # fmt: skip
            tool = PythonTool(session, broker)
            run = investigate(llm, session, question["question"], max_steps=MAX_STEPS, instructions=instructions,
                              python=tool, host_tools=web.tools() if web else ())  # fmt: skip
            artefacts = exp013.exp010.keep_artefacts(session, folder / "artefacts")
            restarts = session.kernel_restarts
        record |= {"instructions": instructions, "artefacts": artefacts, "kernel_restarts": restarts,
                   "skill_sha256": hashlib.sha256((skills_root / SKILL / "SKILL.md").read_bytes()).hexdigest(),
                   "python_executions": tool.executions, "python_seconds": round(tool.used_seconds, 1),
                   **dataclasses.asdict(run)}  # fmt: skip
        outcome, responses, answer = run.outcome, len(run.steps), run.answer
    else:
        context = build.context_for(question["collection"])
        with Session(image=IMAGE, kernel=True) as session:
            repl = KernelREPL(session, broker, BLOCK_SECONDS, RLM_SESSION_SECONDS)
            rlm = completion(llm, repl, context, question["question"], MAX_STEPS)
            rlm.restarts = session.kernel_restarts
        record |= {"system_prompt_sha256": hashlib.sha256(reference.REPL_SYSTEM_PROMPT.encode()).hexdigest(),
                   "context_digest": build.context_digest(context), "code_seconds": round(repl.used_seconds, 1),
                   **dataclasses.asdict(rlm)}  # fmt: skip
        outcome, responses, answer = rlm.outcome, len(rlm.iterations), rlm.answer
    verified_at = dt.datetime.now(dt.UTC).isoformat()
    hooks.verify(observed, profile.name)
    context_records = [r.as_record() for r in observed.records]
    record |= {"verified_at": verified_at, "context": context_records,
               "subcalls": [c.as_record(prompt=False) for c in broker.records],
               "wall_seconds": round(time.monotonic() - started, 1)}  # fmt: skip
    (folder / "record.json").write_text(json.dumps(record) + "\n", encoding="utf-8")
    (folder / "context.json").write_text(json.dumps(context_records, indent=1) + "\n", encoding="utf-8")
    with (folder / "subcalls.jsonl").open("w", encoding="utf-8") as log:
        for call in broker.records:
            log.write(json.dumps(call.as_record()) + "\n")
    if web is not None:
        keep_web(web, folder / "web")
        record["search_provider"] = getattr(web.searcher, "provider", None)
        record["search_credits"] = web.credits
        (folder / "record.json").write_text(json.dumps(record) + "\n", encoding="utf-8")
    done = {"id": entry["id"], "outcome": outcome, "responses": responses, "subcalls": len(broker.records),
            "web_calls": dict(Counter(c.tool for c in web.records)) if web else None,
            "search_credits": web.credits if web else None,
            "answered": bool(answer), "wall_seconds": record["wall_seconds"], "started_at": started_at,
            "finished_at": dt.datetime.now(dt.UTC).isoformat(),
            "truncation": sorted({r["truncation"] for r in context_records})}  # fmt: skip
    (folder / "done.json").write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8")
    return done


def keep_web(web: WebBroker, folder: Path) -> None:
    """Every web call (``calls.jsonl``: arguments, outcome, the text shown, chain, raw search response, extracted
    text) and every page body as received (``bodies/<call>.bin``)."""
    (folder / "bodies").mkdir(parents=True, exist_ok=True)
    with (folder / "calls.jsonl").open("w", encoding="utf-8") as log:
        for call in web.records:
            log.write(json.dumps(call.as_record()) + "\n")
            if call.body is not None:
                (folder / "bodies" / f"{call.number:03d}.bin").write_bytes(call.body)


def _log(out: Path, event: dict[str, Any]) -> None:
    event = {"at": dt.datetime.now(dt.UTC).isoformat(), **event}
    with (out / "progress.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(event) + "\n")
    print(json.dumps(event), flush=True)


def _terminate(signum: int, frame: Any) -> None:
    raise KeyboardInterrupt(f"signal {signum}")


def execute(out: Path, entries: list[dict[str, Any]], hooks: Hooks, attempts: int, limit: float | None) -> int:
    """Run every entry not yet done; returns the number of sessions completed in this call."""
    sessions, failures, abandoned = out / "sessions", out / "failures", out / "abandoned"
    for folder in (sessions, failures, abandoned):
        folder.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    for partial in sessions.glob("*.partial"):
        shutil.move(partial, abandoned / f"{partial.name.removesuffix('.partial')}--{stamp}")
        _log(out, {"event": "abandoned", "id": partial.name.removesuffix(".partial")})
    completed, previous_model = 0, None
    _log(out, {"event": "start", "pending": sum(1 for e in entries if not (sessions / e["id"]).exists())})
    for entry in entries:
        if (sessions / entry["id"]).exists():
            continue
        tried = len(list(failures.glob(f"{entry['id']}--*.json")))
        if tried >= attempts:
            _log(out, {"event": "skipped", "id": entry["id"], "failures": tried})
            continue
        waited = 0
        while not hooks.ollama_ready():
            if waited >= 600:
                _log(out, {"event": "stopped", "reason": "Ollama did not answer for 10 minutes"})
                return completed
            time.sleep(30)
            waited += 30
        if previous_model is not None and entry["model"] != previous_model:
            hooks.unload(load_model_profile(previous_model, exp013.exp010.GARDEN).name)
        previous_model = entry["model"]
        partial = sessions / f"{entry['id']}.partial"
        partial.mkdir()
        _log(out, {"event": "session", "id": entry["id"]})
        try:
            done = run_session(entry, partial, hooks, limit)
        except KeyboardInterrupt:
            _log(out, {"event": "interrupted", "id": entry["id"]})
            raise
        except Exception as error:  # a harness failure: recorded, and the run goes on
            failure = {"id": entry["id"], "error": repr(error), "traceback": traceback.format_exc()}
            (failures / f"{entry['id']}--{stamp}-{tried + 1}.json").write_text(json.dumps(failure, indent=1) + "\n")
            shutil.move(partial, abandoned / f"{entry['id']}--{stamp}-failed")
            _log(out, {"event": "failed", "id": entry["id"], "error": repr(error)[:300]})
            continue
        partial.rename(sessions / entry["id"])
        completed += 1
        _log(out, {"event": "done", **done})
    if previous_model is not None:
        hooks.unload(load_model_profile(previous_model, exp013.exp010.GARDEN).name)
    _log(out, {"event": "finished", "completed_now": completed,
               "done": sum(1 for e in entries if (sessions / e["id"]).exists()), "planned": len(entries)})  # fmt: skip
    return completed


def environment_record(out: Path) -> None:
    """The image and Ollama version, once per run folder."""
    if not (out / "image.json").exists():
        image = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, text=True, check=True)
        (out / "image.json").write_text(image.stdout)
    if not (out / "ollama-version.txt").exists():
        version = subprocess.run(["ollama", "--version"], capture_output=True, text=True, check=False)
        (out / "ollama-version.txt").write_text(version.stdout + version.stderr)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--only", help="comma-separated session IDs, question IDs or model names to run")
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--session-limit", type=float, default=SESSION_LIMIT, help="seconds (D1: 14,400)")
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    entries = plan()
    if (out / "plan.json").exists():
        assert json.loads((out / "plan.json").read_text()) == entries, "plan.json differs from this plan"
    else:
        (out / "plan.json").write_text(json.dumps(entries, indent=1) + "\n")
    if args.only:
        wanted = set(args.only.split(","))
        entries = [e for e in entries if wanted & {e["id"], e["question"], e["model"]}]
    if args.plan_only:
        for entry in entries:
            state = "done" if (out / "sessions" / entry["id"]).exists() else "pending"
            print(f"{entry['id']:45} {state}")
        return
    for collection in {q["collection"] for q in questions()}:
        build.checked(collection)
    if any(e["condition"] == "C" for e in entries):
        WebBroker.default()  # fails now, not mid-run, if TAVILY_API_KEY is not set
        proxies = sorted(k for k in os.environ if "proxy" in k.lower())
        _log(out, {"event": "environment", "search_provider": "Tavily (basic)", "proxy_variables": proxies})
    environment_record(out)
    signal.signal(signal.SIGTERM, _terminate)
    execute(out, entries, Hooks(), args.attempts, args.session_limit)


if __name__ == "__main__":
    main()
