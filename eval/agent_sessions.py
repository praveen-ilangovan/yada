"""Live evaluation of agent sessions through the CLI: several turns, interruptions and resumption, each a process.

Builds a fresh library in a temporary data directory (four Markdown documents of the corpus, ingested and
embedded with the configured embedding provider, and a collection), then runs ``yada ask`` as separate
processes with the configured LLM (by default Ollama's gpt-oss:20b; nothing is downloaded):

1. ``ask -c``: a question (FastAPI request bodies);
2. ``ask -s``: a follow-up referring to the first answer, interrupted with Ctrl-C (SIGINT) once its first tool
   result is shown; a different question is then refused, and ``ask -s`` without a question resumes it;
3. ``ask -s``: a question about another document, interrupted with Ctrl-C while the final answer is being
   written, then resumed;
4. ``ask -s``: a question the documents do not answer;
5. ``ask -s``: a question whose process is killed (SIGKILL) at its first tool result, so it gives up nothing:
   resuming is refused while its lease lasts (30 seconds), then succeeds, reusing what was recorded.

Checks (failures make the script exit 1), from the CLI's exit codes and output and from the session's stored
log (the authoritative record):

- exit codes: 0 answered, 130 interrupted, 1 a new question refused while a turn is unfinished, or a session
  still leased by a killed process; recovery from the kill within the lease (plus retry spacing);
- every turn finishes (a turn paused at the step limit is resumed once, and reported): turns 1-3 and 5
  answered, turn 4 not found; final answers validate (no problems), and
  answered ones have findings, each citing passages; each answered turn cites the document expected;
- the CLI shows the session ID, progress, the answer, findings and sources; a resumed run says what it kept;
- in the log, no tool call is recorded twice, each turn asks for its final answer once, and the session's
  lease is given up.

The model's answers vary from run to run; the checks are about structure, provenance and resumption, plus
which document is cited.

    uv run python eval/agent_sessions.py [--keep]
"""

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "corpus" / "markdown" / "files"
DOCUMENTS = {  # name: what it is about
    "document-001.md": "Requests (Python HTTP library)",
    "document-003.md": "Rust: storing UTF-8 text with strings",
    "document-006.md": "FastAPI: request bodies",
    "document-008.md": "Rust in safety-critical software",
}

failures: list[str] = []
pauses: list[str] = []


def check(condition: bool, what: str) -> None:
    print(f"    {'ok  ' if condition else 'FAIL'} {what}")
    if not condition:
        failures.append(what)


@dataclass
class Run:
    code: int
    stdout: str
    stderr: str
    seconds: float
    interrupted_at: str | None = None


def yada(
    env: dict[str, str], *args: str, interrupt_when: tuple[str, ...] = (), sig: signal.Signals = signal.SIGINT
) -> Run:
    """Run ``python -m yada args`` as its own process; send it SIGINT (Ctrl-C) at the first stderr line that
    starts with one of ``interrupt_when`` (or ``sig``: SIGKILL kills it, as a crash would)."""
    started = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, "-m", "yada", *args],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stderr is not None and process.stdout is not None
    lines: list[str] = []
    interrupted_at = None
    for line in process.stderr:
        lines.append(line)
        if interrupt_when and interrupted_at is None and line.strip().startswith(interrupt_when):
            interrupted_at = line.strip()
            process.send_signal(sig)
    stdout = process.stdout.read()
    code = process.wait()
    return Run(code, stdout, "".join(lines), time.perf_counter() - started, interrupted_at)


def show(run: Run) -> None:
    for line in run.stderr.splitlines():
        print(f"      err| {line}")
    for line in run.stdout.splitlines():
        print(f"      out| {line}")
    print(
        f"      exit {run.code} in {run.seconds:.1f}s"
        + (f", interrupted at: {run.interrupted_at}" if run.interrupted_at else "")
    )


def setup(env: dict[str, str]) -> str:
    """Migrate a new database, ingest the documents, and make the collection. Returns the collection's ID."""
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True, capture_output=True
    )
    ids = []
    for name in DOCUMENTS:
        run = yada(env, "ingest", "--quiet", str(CORPUS / name))
        if run.code != 0:
            raise SystemExit(f"could not ingest {name}: {run.stderr}")
        ids.append(run.stdout.strip())
    run = yada(env, "collection", "create", "Agent evaluation", *ids)
    if run.code != 0:
        raise SystemExit(f"could not create the collection: {run.stderr}")
    return run.stdout.strip()


def until_finished(env: dict[str, str], session: str, run: Run) -> Run:
    """``run``, or, if its investigation paused at a limit (the model's choices vary), the run that resumes
    it, as a user would with ``yada ask -s``. Pausing is noted; a turn still paused fails the checks later."""
    if run.code == 0 and run.stdout.startswith("The investigation paused"):
        pauses.append(run.stdout.splitlines()[0])
        print("    (paused: resuming it, as a user would)")
        resumed = yada(env, "ask", "-s", session)
        show(resumed)
        return resumed
    return run


def session_id(run: Run) -> str:
    first = run.stderr.splitlines()[0] if run.stderr else ""
    return first.split()[1] if first.startswith("Session ") else ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--keep", action="store_true", help="keep the temporary data directory")
    options = parser.parse_args()
    data = Path(tempfile.mkdtemp(prefix="yada-agent-eval-"))
    env = {**os.environ, "YADA_DATA_DIR": str(data), "PYTHONUNBUFFERED": "1"}
    env.pop("YADA_DATABASE_URL", None)
    env.pop("YADA_STORAGE_URL", None)
    try:
        print(f"data directory {data}")
        collection = setup(env)
        print(f"collection {collection}: {', '.join(DOCUMENTS)}\n")

        print("1. a new session")
        first = yada(env, "ask", "-c", collection, "How do you declare a request body in FastAPI?")
        show(first)
        session = session_id(first)
        first = until_finished(env, session, first)
        check(first.code == 0 and bool(session), "answered, with the session ID shown first")
        check(
            all(part in first.stdout for part in ("Findings", "Sources", f"Session {session}")),
            "answer, findings, sources and session shown",
        )
        check("✓ search_collection" in first.stderr, "progress shown")

        print("\n2. a follow-up, interrupted at its first tool result, then resumed")
        follow = yada(
            env,
            "ask",
            "-s",
            session,
            "What does FastAPI do with that model when a request arrives?",
            interrupt_when=("✓", "✗", "Writing the final answer"),
        )
        show(follow)
        check(
            follow.code == 130 and "Resume with: yada ask -s" in follow.stderr,
            "interrupted by Ctrl-C, with how to resume",
        )
        refused = yada(env, "ask", "-s", session, "Something else?")
        show(refused)
        check(
            refused.code == 1 and "unfinished turn" in refused.stderr,
            "a new question is refused while the turn is unfinished",
        )
        resumed = yada(env, "ask", "-s", session)
        show(resumed)
        resumed = until_finished(env, session, resumed)
        check(
            resumed.code == 0 and "Resuming turn 2" in resumed.stderr, "resumed by a new process, saying what it kept"
        )

        print("\n3. another question, interrupted while the final answer is written, then resumed")
        third = yada(
            env,
            "ask",
            "-s",
            session,
            "Which document discusses Rust for safety-critical systems, and what does it say about certification?",
            interrupt_when=("Writing the final answer",),
        )
        show(third)
        check(third.code == 130 and third.interrupted_at == "Writing the final answer", "interrupted while finalising")
        finished = yada(env, "ask", "-s", session)
        show(finished)
        finished = until_finished(env, session, finished)
        check(
            finished.code == 0
            and "  Writing the final answer" in finished.stderr
            and not any(line.strip().startswith(("✓", "✗")) for line in finished.stderr.splitlines()),
            "resumed with the final call alone (no tool run again)",
        )

        print("\n4. a question the documents do not answer")
        fourth = yada(env, "ask", "-s", session, "What does the collection say about protein folding?")
        show(fourth)
        fourth = until_finished(env, session, fourth)
        check(fourth.code == 0, "finished")

        print("\n5. a question whose process is killed (SIGKILL), resumed once its lease expires")
        killed = yada(
            env,
            "ask",
            "-s",
            session,
            "What does the Requests document say about the Python versions it supports?",
            interrupt_when=("✓", "✗", "Writing the final answer"),
            sig=signal.SIGKILL,
        )
        show(killed)
        check(killed.code == -signal.SIGKILL, "killed: it could give up nothing")
        killed_at = time.perf_counter()
        busy = yada(env, "ask", "-s", session)
        show(busy)
        check(
            busy.code == 1 and "in use by another run" in busy.stderr and "Resuming" not in busy.stderr,
            "resuming is refused while the dead run's lease lasts",
        )
        while True:  # retry as a user would, until the lease expires
            time.sleep(5)
            waited = time.perf_counter() - killed_at  # when this attempt starts
            recovered = yada(env, "ask", "-s", session)
            if "in use by another run" not in recovered.stderr or waited > 90:
                break
        show(recovered)
        recovered = until_finished(env, session, recovered)
        check(recovered.code == 0 and "Resuming turn 5" in recovered.stderr, f"resumed {waited:.0f}s after the kill")
        check(waited <= 36, "within the 30-second lease (plus the 5-second retry spacing)")

        print("\nthe stored session")
        verify(env, session)
    finally:
        if options.keep:
            print(f"\nkept {data}")
        else:
            shutil.rmtree(data, ignore_errors=True)
    if pauses:
        print(f"\n{len(pauses)} investigation(s) paused at a limit and were resumed: {'; '.join(pauses)}")
    print(f"\n{'all checks passed' if not failures else f'{len(failures)} check(s) failed:'}")
    for failure in failures:
        print(f"  - {failure}")
    return 1 if failures else 0


def verify(env: dict[str, str], session: str) -> None:
    """Check the session's stored log, as the authoritative record."""
    os.environ["YADA_DATA_DIR"] = env["YADA_DATA_DIR"]
    from yada.agent import create_toolbox
    from yada.agent.events import FinalRequested, Outcome, ToolStarted
    from yada.database import create_db_engine
    from yada.ids import SessionId
    from yada.repositories.session_repository import SessionRepository
    from yada.services.session_service import create_session_service
    from yada.settings import Settings

    settings = Settings()
    history = create_session_service(settings).history(SessionId(session))
    toolbox = create_toolbox(settings, history.session.collection_id)
    expected = [
        (Outcome.ANSWERED, "document-006.md"),
        (Outcome.ANSWERED, "document-006.md"),
        (Outcome.ANSWERED, "document-008.md"),
        (Outcome.NOT_FOUND, None),
        (Outcome.ANSWERED, "document-001.md"),
    ]
    check(len(history.turns) == 5 and history.unfinished is None, "5 turns, all finished")
    for turn, (outcome, document) in zip(history.turns, expected, strict=False):
        finished = turn.finished
        assert finished is not None
        keys = dict.fromkeys(key for f in finished.findings for key in f.citations)
        cited = [history.references.get(key) for key in keys]
        documents = {toolbox.describe(ref).label.split(" > ")[0] for ref in cited if ref is not None}
        problems = f", problems: {'; '.join(finished.problems)}" if finished.problems else ""
        cites = sorted(documents) or "nothing"
        found = f"{finished.outcome.value}, {len(finished.findings)} finding(s)"
        print(f"    turn {turn.number}: {found}, cites {cites}{problems}")
        check(finished.outcome is outcome, f"turn {turn.number} is {outcome.value}")
        check(not finished.problems, f"turn {turn.number}'s final answer validates")
        if outcome is Outcome.ANSWERED:
            check(document in documents, f"turn {turn.number} cites {document}")
        check(
            sum(isinstance(e, FinalRequested) for e in turn.events) == 1,
            f"turn {turn.number} asked for its final answer once",
        )
        calls = Counter(e.call.id for e in turn.events if isinstance(e, ToolStarted))
        check(
            all(n == 1 for n in calls.values()), f"turn {turn.number} recorded no tool call twice ({len(calls)} calls)"
        )
    stored = SessionRepository(create_db_engine(settings)).get(SessionId(session))
    check(stored.lease_owner is None, "the session's lease was given up")


if __name__ == "__main__":
    sys.exit(main())
