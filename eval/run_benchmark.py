"""Run benchmark questions through YADA's reasoning agent, as a user would, and record everything it did.

Each question (from ``eval/corpus/benchmark/questions.json``) is asked with ``yada ask -c <collection> "<question>"``
as its own process, in the benchmark data directory set up by ``setup_benchmark.py``; the agent is given the
question text only (never the ground truth or scoring). An investigation that pauses at a limit, or that an error
interrupts when ``yada ask`` says it can be resumed (the model timing out, say), is resumed with
``yada ask -s <session>``, as a user would, up to ``--resumes`` times. Each question is asked in the smallest
benchmark collection holding all its documents (``all`` for one spanning ``literature`` and ``reference``); a
question no collection holds is recorded as not runnable (a session searches one collection).

For each question, writes to ``eval/corpus/benchmark/results/<run id>/<question id>/``:

- ``answer.md``: what ``yada ask`` printed (answer, sources, citations' validation), and ``process.json``: each
  process's command, exit code, time, and stderr (progress, warnings, errors);
- ``session.json``: from the session's stored log, the turn's outcome, answer, what it cites (``citations``: its
  citation expressions as written, each a key or a range such as ``S3-S5``), the sources they resolved to
  (documents, blocks and pages), the citations' validation and warnings, tool calls (with their arguments and
  results), model calls and token usage, and the full event log.

Then ``run.json`` summarises the run: per question, among others, ``citation_expressions`` (how many keys and
ranges the answer cites, a range counting once) apart from ``sources`` (how many distinct keys resolved; a range
contributes each key shown that it covers); runs before 2026-11-29's AL-21 fix name the first ``citations``, when a
range was not read at all. It also records the LLM settings (``llm``: ``null`` for a sampling or reasoning option
not configured, where the model's own default applies) and the investigation budget (``agent``) it ran under.
Scoring is separate (``scores.json``, against ``ground_truth/``).

    uv run python eval/run_benchmark.py --run-id ID (--questions W3 R4 ... | --all-questions) [--data-dir DIR]
        [--resumes N]

Which questions is always an explicit choice: ``--questions`` with their IDs, or ``--all-questions``; neither, both, or
an ID the benchmark does not have, and it stops before anything runs. Before asking, it prints the model and how many
questions it will ask.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "eval" / "corpus" / "benchmark"
DEFAULT_DATA_DIR = Path("~/.local/share/yada-benchmark").expanduser()


def parse(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """The command line; exits (status 2) unless exactly one of ``--questions`` and ``--all-questions`` is given."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-id", required=True)
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--questions", nargs="+", metavar="ID", help="the questions to ask, by ID (e.g. W3 R4)")
    which.add_argument("--all-questions", action="store_true", help="ask every benchmark question")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument(
        "--resumes", type=int, default=3, help="how many times to resume a paused or interrupted investigation"
    )
    parser.add_argument(
        "--spend-limit",
        type=float,
        help="stop API spending at this many USD, counted across every run sharing --spend-ledger (needs --prices)",
    )
    parser.add_argument("--spend-ledger", type=Path, help="the JSON file the spending of every run is added to")
    parser.add_argument("--prices", type=Path, help="JSON: {model: {input, cached, output}} in USD per 1M tokens")
    parser.add_argument(
        "--ollama-log",
        type=Path,
        default=OLLAMA_LOG,
        help="Ollama's server log, read for the tool calls its parsers drop (recorded per investigation)",
    )
    options = parser.parse_args(argv)
    if options.spend_limit is not None and (options.spend_ledger is None or options.prices is None):
        parser.error("--spend-limit needs --spend-ledger and --prices")
    return options


def select(questions: list[dict[str, Any]], ids: Sequence[str] | None) -> list[dict[str, Any]]:
    """The questions to ask: those named (in the benchmark's order), or all when ``ids`` is ``None``. Raises
    ``SystemExit`` for an ID the benchmark does not have."""
    if ids is None:
        return questions
    unknown = sorted(set(ids) - {q["id"] for q in questions})
    if unknown:
        raise SystemExit(f"run_benchmark.py: no such question: {', '.join(unknown)}")
    return [q for q in questions if q["id"] in ids]


def describe(llm: dict[str, Any], questions: list[dict[str, Any]]) -> str:
    """What is about to run: the model and the questions."""
    options = [
        f"{name} {llm[name]}" for name in ("reasoning_effort", "temperature", "seed") if llm.get(name) is not None
    ]
    model = f"{llm['provider']} {llm['model']}" + (f" ({', '.join(options)})" if options else "")
    ids = " ".join(q["id"] for q in questions)
    return f"model: {model}\nquestions: {len(questions)} ({ids})"


def main(argv: Sequence[str] | None = None) -> int:
    options = parse(argv)
    data_dir = options.data_dir.expanduser().resolve()
    state = json.loads((data_dir / "benchmark-state.json").read_text())
    questions = select(
        json.loads((BENCHMARK / "questions.json").read_text())["questions"],
        None if options.all_questions else options.questions,
    )
    manifest = json.loads((BENCHMARK / "manifest.json").read_text())
    out = BENCHMARK / "results" / options.run_id
    out.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, "YADA_DATA_DIR": str(data_dir), "YADA_STORAGE_PROVIDER": "local", "PYTHONUNBUFFERED": "1"}
    for setting in ("YADA_DATABASE_URL", "YADA_STORAGE_URL", "YADA_STORAGE_ENDPOINT"):
        env.pop(setting, None)
    os.environ.update({k: env[k] for k in ("YADA_DATA_DIR", "YADA_STORAGE_PROVIDER")})

    llm = llm_settings()
    print(describe(llm, questions), flush=True)
    prices = json.loads(options.prices.read_text()) if options.prices else None
    spending = (
        Spending(options.spend_limit, options.spend_ledger, prices or {}) if options.spend_limit is not None else None
    )
    run: dict[str, Any] = {
        "run_id": options.run_id,
        "started_at": now(),
        "data_dir": str(data_dir),
        "llm": llm,
        "agent": agent_settings(),
        "questions": {},
    }
    for question in questions:
        print(f"\n{question['id']}: {question['question']}", flush=True)
        folder = out / question["id"]
        folder.mkdir()
        name = collection_for(question, manifest, state)
        if name is None:
            reason = (
                f"not runnable: no collection holds all its documents ({', '.join(question['documents'])}); "
                "a session searches one collection"
            )
            print(f"  {reason}", flush=True)
            run["questions"][question["id"]] = {"status": "not runnable", "reason": reason}
            continue
        print(f"  in collection {name}", flush=True)
        if spending is not None and spending.exhausted():
            reason = f"not run: the spending limit is reached (${spending.spent():.2f} of ${spending.limit:.2f})"
            print(f"  {reason}", flush=True)
            run["questions"][question["id"]] = {"status": "not run", "reason": reason, "collection": name}
            continue
        collection = state["collections"][name]
        log_at = log_size(options.ollama_log)
        processes, session = ask(env, collection, question["question"], options.resumes, spending=spending)
        failures = parser_failures(options.ollama_log, log_at)
        if failures is not None:
            (folder / "ollama_parser_failures.json").write_text(
                json.dumps(failures, indent=2, ensure_ascii=False) + "\n"
            )
        (folder / "answer.md").write_text(processes[-1]["stdout"])
        (folder / "process.json").write_text(json.dumps(processes, indent=2, ensure_ascii=False) + "\n")
        record = export(session, folder) if session else {}
        seconds = round(sum(p["seconds"] for p in processes), 1)
        cost = session_cost(session, prices) if session and prices is not None else None
        if spending is not None and cost is not None:
            spending.record(f"{options.run_id}/{question['id']}", cost)
        run["questions"][question["id"]] = {
            "status": record.get("state", "failed"),
            "outcome": record.get("outcome"),
            "collection": name,
            "session_id": session,
            "processes": len(processes),
            "exit_codes": [p["exit_code"] for p in processes],
            "seconds": seconds,
            "tool_calls": len(record.get("tool_calls", [])),
            "model_calls": record.get("model_calls"),
            "citation_expressions": len(record.get("citations", [])),
            "sources": len(record.get("sources", [])),
            "validation": record.get("validation"),
            "warnings": record.get("warnings", []),
            "ollama_parser_failures": failure_counts(failures),
            "cost_usd": round(cost, 4) if cost is not None else None,
            "stopped_by_spending_limit": any(p.get("stopped_by_spending_limit") for p in processes),
        }
        print(
            f"  -> {run['questions'][question['id']]['status']} / {record.get('outcome')} in {seconds:.0f}s, "
            f"{len(record.get('tool_calls', []))} tool calls",
            flush=True,
        )
    if spending is not None:
        run["spending"] = {
            "limit_usd": spending.limit,
            "spent_usd": round(spending.spent(), 4),
            "ledger": str(spending.ledger),
        }
    run["finished_at"] = now()
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    print(f"\nresults in {out}")
    return 0


def collection_for(question: dict[str, Any], manifest: list[dict[str, Any]], state: dict[str, Any]) -> str | None:
    """The smallest benchmark collection (created by ``setup_benchmark.py``) holding all the question's documents."""
    candidates = []
    for name in state["collections"]:
        members = {e["id"] for e in manifest if name in (e["collection"], "all")}
        if set(question["documents"]) <= members:
            candidates.append((len(members), name))
    return min(candidates)[1] if candidates else None


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def yada(env: dict[str, str], *args: str, watch: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """Run ``yada`` with ``args``: its exit code, time, stdout and stderr. With ``watch``, it is asked every
    ``WATCH_SECONDS`` with the stderr so far whether to stop the process; if so it is sent Ctrl-C (SIGINT), which ends
    a ``yada ask`` with its log intact, resumable."""
    started = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, "-m", "yada", *args],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out: list[str] = []
    err: list[str] = []
    readers = [
        threading.Thread(target=lambda: out.extend(process.stdout or ()), daemon=True),
        threading.Thread(target=lambda: err.extend(process.stderr or ()), daemon=True),
    ]
    for reader in readers:
        reader.start()
    stopped = False
    while True:
        try:
            process.wait(timeout=WATCH_SECONDS if watch is not None and not stopped else None)
            break
        except subprocess.TimeoutExpired:
            if watch is not None and watch("".join(err)):
                print("  the spending limit is reached: stopping the investigation (Ctrl-C)", flush=True)
                process.send_signal(signal.SIGINT)
                stopped = True
    for reader in readers:
        reader.join()
    seconds = round(time.perf_counter() - started, 1)
    stderr = "".join(err)
    for line in stderr.splitlines():
        if line.strip().startswith(("✓", "✗", "Writing", "Resuming", "Error", "Warning")):
            print(f"  {line.strip()[:160]}", flush=True)
    record: dict[str, Any] = {
        "command": ["yada", *args],
        "exit_code": process.returncode,
        "seconds": seconds,
        "stdout": "".join(out),
        "stderr": stderr,
    }
    if stopped:
        record["stopped_by_spending_limit"] = True
    return record


WATCH_SECONDS = 15
"""How often a running investigation's spending is checked against the limit."""


@dataclass
class Spending:
    """A cumulative API spending limit, shared by every run that records to the same ledger (a JSON file of each
    question's cost, by ``<run id>/<question>``). Costs come from the model calls each session recorded (``prices``)."""

    limit: float
    ledger: Path
    prices: dict[str, dict[str, float]]

    def spent(self) -> float:
        """What the questions recorded so far cost."""
        try:
            return float(sum(json.loads(self.ledger.read_text())["questions"].values()))
        except (OSError, ValueError, KeyError):
            return 0.0

    def exhausted(self, current: float = 0.0) -> bool:
        """Whether what was recorded, and ``current`` (the running question's cost so far), reach the limit."""
        return self.spent() + current >= self.limit

    def record(self, key: str, cost: float) -> None:
        try:
            questions = json.loads(self.ledger.read_text())["questions"]
        except (OSError, ValueError, KeyError):
            questions = {}
        questions[key] = round(cost, 6)
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        draft = self.ledger.with_suffix(".tmp")
        draft.write_text(json.dumps({"limit_usd": self.limit, "questions": questions}, indent=1) + "\n")
        draft.replace(self.ledger)


def usage_cost(responses: Sequence[tuple[str, int | None, int | None, int | None]], prices: dict[str, Any]) -> float:
    """What model calls cost, each ``(model, input, cached input, output)`` tokens as the provider reported them, at
    ``prices`` (USD per 1M tokens); a model without a price (a local one) costs nothing."""
    total = 0.0
    for model, input_tokens, cached, output in responses:
        price = prices.get(model)
        if price is None:
            continue
        fresh = (input_tokens or 0) - (cached or 0)
        total += (fresh * price["input"] + (cached or 0) * price["cached"] + (output or 0) * price["output"]) / 1e6
    return total


@cache
def _sessions() -> Any:
    from yada.database import create_db_engine
    from yada.repositories.session_repository import SessionRepository
    from yada.settings import Settings

    return SessionRepository(create_db_engine(Settings()))


def session_cost(session: str | None, prices: dict[str, Any]) -> float:
    """What a session's model calls cost so far, from its stored log (the investigator's; the curator is local)."""
    if not session:
        return 0.0
    from yada.agent.events import ModelResponded
    from yada.ids import SessionId

    responses = [
        (e.model.name, e.usage.input_tokens, e.usage.cached_input_tokens, e.usage.output_tokens)
        for _, e in _sessions().events(SessionId(session))
        if isinstance(e, ModelResponded)
    ]
    return usage_cost(responses, prices)


OLLAMA_LOG = Path(os.environ.get("YADA_OLLAMA_LOG", "/opt/homebrew/var/log/ollama.log"))
"""Where Ollama (a Homebrew service) logs: stdout and stderr (``eval/model-runtime-options.md``)."""
PARSE_FAILURE = re.compile(
    r'^time=(?P<time>\S+) .*msg="(?P<parser>\w+) tool call parsing failed" error="(?P<error>(?:[^"\\]|\\.)*)"'
)
CALL = re.compile(r'content="call:(?P<name>[A-Za-z_]+)')
CURATOR_TOOLS = {"submit_selection"}
SHARED_TOOLS = {"list_events", "read_event", "search_events"}


def log_size(path: Path) -> int | None:
    """Where Ollama's log ends now (``None`` when there is none to read)."""
    try:
        return path.stat().st_size
    except OSError:
        return None


def parser_failures(path: Path, since: int | None) -> list[dict[str, Any]] | None:
    """The tool calls Ollama's parsers dropped since offset ``since`` of its log (``None`` when the log cannot be read):
    each with its time, parser, error, the tool it called and whose call it was (``investigator``, ``curator``, or
    ``either`` for the event tools both have). Ollama returns such a response as an empty reply, without an error, so
    YADA cannot see them: they are recorded here, apart from the investigation. Another client of the same server in the
    meantime would be counted too."""
    if since is None:
        return None
    try:
        with path.open("rb") as log:
            log.seek(since)
            text = log.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    failures = []
    for line in text.splitlines():
        found = PARSE_FAILURE.match(line)
        if found is None:
            continue
        call = CALL.search(line)
        name = call.group("name") if call else None
        role = (
            "curator" if name in CURATOR_TOOLS else "either" if name in SHARED_TOOLS or name is None else "investigator"
        )
        failures.append(
            {"time": found["time"], "parser": found["parser"], "error": found["error"], "tool": name, "role": role}
        )
    return failures


def failure_counts(failures: list[dict[str, Any]] | None) -> dict[str, int] | None:
    """How many dropped calls were the investigator's, the curator's, or either's (``None``: the log was not read)."""
    if failures is None:
        return None
    return {role: sum(f["role"] == role for f in failures) for role in ("investigator", "curator", "either")}


def session_id(stderr: str) -> str | None:
    first = stderr.splitlines()[0] if stderr else ""
    return first.split()[1] if first.startswith("Session ") else None


def llm_settings() -> dict[str, Any]:
    """The model the questions are asked with (as ``yada ask`` reads its settings: the environment and ``.env``): the
    selected profile and its configuration, never the API key."""
    from yada.model_profile import configured_profile
    from yada.settings import LlmProvider, Settings

    settings = Settings()
    profile = configured_profile(settings)
    return {
        "profile": settings.llm_profile,
        "provider": profile.provider.value,
        "model": profile.name,
        "model_revision": profile.revision,
        "url": str(profile.url) if profile.url is not None else None,
        "context_window": profile.context_window,
        "max_output_tokens": profile.max_output_tokens,
        "temperature": profile.temperature,
        "seed": profile.seed,
        "reasoning_effort": profile.reasoning_effort.value  # only the OpenAI providers send it
        if profile.reasoning_effort
        and profile.provider in (LlmProvider.OPENAI_COMPATIBLE, LlmProvider.OPENAI_RESPONSES)
        else None,
    }


def agent_settings() -> dict[str, Any]:
    """The investigation budget and tool limits the questions are asked under, with the call budget the model
    profile's bounds give."""
    from yada.agent import tool_limits
    from yada.agent.budget import FixedBudget
    from yada.model_profile import configured_profile
    from yada.settings import Settings

    settings = Settings()
    profile = configured_profile(settings)
    call = FixedBudget().within(profile.context_window, profile.max_output_tokens)
    return {
        "max_steps": settings.agent_max_steps,
        "call_budget": {"prompt_tokens": call.prompt_tokens, "output_tokens": call.output_tokens},
        "search_results": settings.agent_search_results,
        "search_results_max": settings.agent_search_results_max,
        "documents_listed": settings.agent_documents_listed,
        "documents_listed_max": settings.agent_documents_listed_max,
        "read_chars": settings.agent_read_chars,
        "read_chars_max": tool_limits(settings, call.prompt_tokens).read_chars_max,
        "read_before_max": settings.agent_read_before_max,
        "children_listed": settings.agent_children_listed,
        "children_listed_max": settings.agent_children_listed_max,
        "preview_chars": settings.agent_preview_chars,
        "blocks_listed": settings.agent_blocks_listed,
        "blocks_listed_max": settings.agent_blocks_listed_max,
        "feus_listed": settings.agent_feus_listed,
        "feus_listed_max": settings.agent_feus_listed_max,
        "sections_found": settings.agent_sections_found,
        "sections_found_max": settings.agent_sections_found_max,
        "sections_listed": settings.agent_sections_listed,
        "sections_listed_max": settings.agent_sections_listed_max,
        "coverage_listed": settings.agent_coverage_listed,
        "coverage_listed_max": settings.agent_coverage_listed_max,
        "events_listed": settings.agent_events_listed,
        "events_listed_max": settings.agent_events_listed_max,
        "events_found": settings.agent_events_found,
        "events_found_max": settings.agent_events_found_max,
        "notes_listed": settings.agent_notes_listed,
        "notes_listed_max": settings.agent_notes_listed_max,
        "note_chars_max": settings.agent_note_chars_max,
        "note_title_chars_max": settings.agent_note_title_chars_max,
        "context": "curation, then compaction if curating fails",
        "curator": {
            "model": settings.curator_model,
            "context_window": settings.curator_context_window,
            "max_output_tokens": settings.curator_max_output_tokens,
        },
    }


def paused(process: dict[str, Any]) -> bool:
    return process["exit_code"] == 0 and process["stdout"].startswith("The investigation paused")


RESUMABLE_ERROR = "; resume the investigation with: yada ask -s "
"""How ``yada ask`` ends an error the investigation can be resumed from (its log intact: e.g. the model timing out)."""


def interrupted(process: dict[str, Any]) -> bool:
    """Whether an error stopped the investigation and ``yada ask`` says it can be resumed. Not a Ctrl-C (exit 130): the
    run itself was stopped."""
    lines = process["stderr"].strip().splitlines()
    return process["exit_code"] == 1 and bool(lines) and RESUMABLE_ERROR in lines[-1]


def ask(
    env: dict[str, str],
    collection: str,
    question: str,
    resumes: int,
    run: Callable[..., dict[str, Any]] | None = None,
    spending: "Spending | None" = None,
    cost: Callable[[str | None], float] | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Ask ``question`` in a new session, then resume it, as a user would, while it paused at a limit or was interrupted
    by an error it can be resumed from, at most ``resumes`` times: every process, and the session. With ``spending``,
    a process is stopped (Ctrl-C: its log kept, resumable) as soon as the spending recorded so far and this session's
    (``cost``) reach the limit, and no resume starts once they have."""
    run = run or yada
    if spending is not None:
        cost = cost or (lambda session: session_cost(session, spending.prices) if session else 0.0)
    watching: Callable[[str], bool] | None = None
    if spending is not None and cost is not None:
        priced = cost

        def watching(stderr: str) -> bool:
            return spending.exhausted(priced(session_id(stderr)))

    processes = [run(env, "ask", "-c", collection, question, watch=watching)]
    session = session_id(processes[0]["stderr"])
    while session and len(processes) <= resumes and (paused(processes[-1]) or interrupted(processes[-1])):
        if spending is not None and cost is not None and spending.exhausted(cost(session)):
            print("  the spending limit is reached: not resumed", flush=True)
            break
        print(f"  {'paused' if paused(processes[-1]) else 'interrupted'}: resuming", flush=True)
        processes.append(run(env, "ask", "-s", session, watch=watching))
    return processes, session


def export(session: str, folder: Path) -> dict[str, Any]:
    """The session's single turn, from its stored log."""
    from yada.agent import create_toolbox
    from yada.agent.events import ModelResponded, ToolFinished, ToolStarted, to_json
    from yada.ids import SessionId
    from yada.services.session_service import create_session_service
    from yada.settings import Settings

    settings = Settings()
    history = create_session_service(settings).history(SessionId(session))
    toolbox = create_toolbox(settings, history.session.collection_id)
    turn = history.turns[-1]
    finished = turn.finished
    refs = history.references
    results = {e.call_id: e for e in turn.events if isinstance(e, ToolFinished)}
    calls = [
        {
            "name": e.call.name,
            "arguments": e.call.arguments,
            "failed": results[e.call.id].failed if e.call.id in results else None,
            "result": results[e.call.id].content if e.call.id in results else None,
        }
        for e in turn.events
        if isinstance(e, ToolStarted)
    ]
    responses = [e for e in turn.events if isinstance(e, ModelResponded)]

    def resolve(key: str) -> dict[str, Any]:
        """A cited passage, resolved from the entity its key names."""
        ref = refs.get(key)
        if ref is None:
            return {"key": key, "resolved": False}
        described = toolbox.describe(ref)
        return {
            "key": key,
            "label": described.label,
            "document_id": described.document_id,
            "block_ids": list(described.block_ids),
            "pages": [p + 1 for p in described.pages],
            "unit_id": described.unit_id,
        }

    record = {
        "session_id": session,
        "question": turn.question,
        "state": turn.state.value,
        "outcome": turn.outcome.value if turn.outcome else None,
        "answer": finished.answer if finished else None,
        "citations": list(finished.citations) if finished else [],
        "sources": [resolve(k) for k in finished.sources or ()] if finished else [],
        "validation": finished.validation.value if finished and finished.validation else None,
        "warnings": list(finished.warnings) if finished else [],
        "tool_calls": calls,
        "model_calls": len(responses),
        "tokens": {
            role: {"input": used.input_tokens, "output": used.output_tokens, "cached": used.cached_input_tokens}
            for role, used in (("model", turn.usage.investigator), ("curator", turn.usage.curator))
        },
        "model": responses[-1].model.name + "@" + responses[-1].model.revision if responses else None,
        "events": [to_json(e) for e in turn.events],
    }
    (folder / "session.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    return record


if __name__ == "__main__":
    sys.exit(main())
