"""Experiment 016: the paper-era RLM methodology (rlm-minimal), qwen3.8-27b on W3 (see PROTOCOL.md).

    uv run python eval/experiments/laboratory/exp-016/run.py --validate --out runs/validation
    uv run python eval/experiments/laboratory/exp-016/run.py --out runs/eval-001

**``--validate``:**
- checks that the ``context`` string built on the host equals PyMuPDF's extraction inside the session image;
- runs ``rlm-minimal``'s own example, end to end, with the real model, scaled down from 1,000,000 lines to 20,000:
  a magic number hidden among random words. It checks the loop, the REPL, ``llm_query`` and termination.

**The exploratory session (default):**
- **Setup:** ``RLM_REPL.completion(context, query)`` (``laboratory.rlm.loop``), with ``context`` the War and Peace PDF's
  text and ``query`` W3, verbatim.
- **Models:** qwen3.8-27b as the root and the sub-model.
- **Limits:**
  - 100 root iterations;
  - 3,600 s per ``llm_query``, and at most 400 per session;
  - 7,200 s per code block, and 8 hours of code execution in all.

**The context:** the text of every page, in order, concatenated (``page.get_text()``, PyMuPDF 2.1). It is built on the
host from the benchmark PDF, which is checked against the manifest. The collection is not mounted in the session: the
RLM sees only ``context``.

**Kept locally** (``.gitignore``): the raw records (``runs.jsonl``, ``subcalls.jsonl``) and the transcript.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import random
import subprocess
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp013_run", HERE.parent / "exp-013" / "run.py")
assert _spec and _spec.loader
exp013 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp013)  # also puts the repository root on sys.path, for `laboratory`

import pymupdf  # noqa: E402

from laboratory.context import ObservedLlm, verify  # noqa: E402
from laboratory.llm_query import Broker  # noqa: E402
from laboratory.rlm import reference  # noqa: E402
from laboratory.rlm.loop import KernelREPL, RLMRun, completion  # noqa: E402
from laboratory.session import Session  # noqa: E402
from yada.llm import llm_for_profile  # noqa: E402
from yada.model_profile import load_model_profile  # noqa: E402

IMAGE = "yada-laboratory:003"
PROFILE = "qwen3.8-27b"
MAX_ITERATIONS = 100
CALL_SECONDS = 3600.0
MAX_CALLS = 400
BLOCK_SECONDS = 7200.0
SESSION_SECONDS = 8 * 3600.0
PDF = ROOT / "laboratory" / "collections" / exp013.COLLECTION


def book_text() -> str:
    """The War and Peace PDF's text: every page's ``get_text()``, in order, concatenated."""
    document = exp013.checked_collection()
    with pymupdf.open(PDF / document["filename"]) as pdf:
        return "".join(page.get_text() for page in pdf)


def container_text_sha256() -> str:
    """The same extraction, inside the session image, for comparison."""
    code = (
        "import hashlib, pymupdf; doc = pymupdf.open('/documents/tolstoy-war-and-peace-maude.pdf'); "
        "print(hashlib.sha256(''.join(p.get_text() for p in doc).encode('utf-8')).hexdigest())"
    )
    with Session(image=IMAGE, collection=exp013.COLLECTION) as session:
        result = session.execute(f'python3 -c "{code}"', timeout=120)
    if result.exit_code != 0:
        raise RuntimeError(f"the extraction in the image failed: {result.stderr[-500:]}")
    return result.stdout.strip()


def subcall_probe(profile: Any) -> dict[str, Any]:
    """One block calling ``llm_query`` through the vendored ``REPLEnv``, with the real broker and model."""
    broker = Broker(profile.name, profile.context_window, profile.max_output_tokens, call_timeout=CALL_SECONDS,
                    max_calls=MAX_CALLS)  # fmt: skip
    with Session(image=IMAGE, kernel=True) as session:
        repl = KernelREPL(session, broker, BLOCK_SECONDS, SESSION_SECONDS)
        repl.setup("alpha beta gamma")
        block = repl.execute_code("answer = llm_query('Reply with exactly one word: pong')\nprint(answer)", 0)
        value = repl.final_var("answer")
    return {"block": dataclasses.asdict(block), "final_var": value,
            "subcalls": [c.as_record(prompt=False) for c in broker.records]}  # fmt: skip


def magic_context(lines: int = 20_000, answer: str = "1298418") -> str:
    """``rlm-minimal``'s ``generate_massive_context``, scaled down (its main.py uses 1,000,000 lines)."""
    random.seed(0)
    words = ["blah", "random", "text", "data", "content", "information", "sample"]
    rows = [" ".join(random.choice(words) for _ in range(random.randint(3, 8))) for _ in range(lines)]
    rows[random.randint(lines * 4 // 10, lines * 6 // 10)] = f"The magic number is {answer}"
    return "\n".join(rows)


def session_run(profile: Any, context: str, query: str, max_iterations: int) -> tuple[RLMRun, ObservedLlm, Broker]:
    observed = ObservedLlm(llm_for_profile(profile), profile.context_window, profile.max_output_tokens)
    broker = Broker(profile.name, profile.context_window, profile.max_output_tokens, call_timeout=CALL_SECONDS,
                    max_calls=MAX_CALLS)  # fmt: skip
    with Session(image=IMAGE, kernel=True) as session:
        repl = KernelREPL(session, broker, BLOCK_SECONDS, SESSION_SECONDS)
        run = completion(observed, repl, context, query, max_iterations)
        run.restarts = session.kernel_restarts
    verify(observed, profile.name)
    return run, observed, broker


def records(kind: str, run: RLMRun, observed: ObservedLlm, broker: Broker, extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": kind,
        "profile": PROFILE,
        "image": IMAGE,
        "limits": {
            "max_iterations": MAX_ITERATIONS,
            "call_seconds": CALL_SECONDS,
            "max_calls": MAX_CALLS,
            "block_seconds": BLOCK_SECONDS,
            "session_seconds": SESSION_SECONDS,
        },
        "system_prompt_sha256": hashlib.sha256(reference.REPL_SYSTEM_PROMPT.encode()).hexdigest(),
        "context": [r.as_record() for r in observed.records],
        "subcalls": [c.as_record(prompt=False) for c in broker.records],
        **extra,
        **dataclasses.asdict(run),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    out = HERE / args.out
    out.mkdir(parents=True, exist_ok=True)
    profile = load_model_profile(PROFILE, exp013.exp010.GARDEN)
    started = dt.datetime.now(dt.UTC).isoformat()
    if args.validate:
        text = book_text()
        host = hashlib.sha256(text.encode("utf-8")).hexdigest()
        inside = container_text_sha256()
        context = magic_context()
        query = "I'm looking for a magic number. What is it?"  # rlm-minimal's main.py
        probe = subcall_probe(profile)
        run, observed, broker = session_run(profile, context, query, max_iterations=10)
        record = records("validation", run, observed, broker, {
            "started_at": started, "book_text_sha256_host": host, "book_text_sha256_container": inside,
            "book_text_identical": host == inside, "book_text_chars": len(text),
            "context_sha256": hashlib.sha256(context.encode()).hexdigest(), "expected": "1298418",
            "subcall_probe": probe,
        })  # fmt: skip
        name = "validation.jsonl"
    else:
        context = book_text()
        query = exp013.question()
        run, observed, broker = session_run(profile, context, query, MAX_ITERATIONS)
        record = records("W3", run, observed, broker, {
            "started_at": started, "question_id": exp013.QUESTION_ID, "document": exp013.checked_collection(),
            "context_sha256": hashlib.sha256(context.encode("utf-8")).hexdigest(),
        })  # fmt: skip
        name = "runs.jsonl"
    with (out / name).open("a") as log:
        log.write(json.dumps(record) + "\n")
    with (out / "subcalls.jsonl").open("a") as log:
        for call in broker.records:
            log.write(json.dumps({"kind": record["kind"], **call.as_record()}) + "\n")
    with (out / "context.jsonl").open("a") as log:
        log.write(json.dumps({"kind": record["kind"], "responses": record["context"]}) + "\n")
    print(f"{record['kind']}: {run.outcome[:80]}, {len(run.iterations)} iterations, "
          f"{sum(len(i.blocks) for i in run.iterations)} blocks, {len(broker.records)} llm_query calls, "
          f"{run.seconds:.0f} s; answer {str(run.answer)[:120]!r}", flush=True)  # fmt: skip
    subprocess.run(["ollama", "stop", profile.name], check=False)


if __name__ == "__main__":
    main()
