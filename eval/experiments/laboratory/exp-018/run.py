"""Experiment 018: gpt-6.2-sol and gpt-6-luna under Experiment 017's condition C, through the OpenAI API: 8 sessions.

    uv run python eval/experiments/laboratory/exp-018/run.py --out runs/eval-001 --plan-only
    TAVILY_API_KEY="$(security find-generic-password -s yada-lab-tavily -w)" caffeinate -i \
        uv run python eval/experiments/laboratory/exp-018/run.py --out runs/eval-001

The OpenAI key is YADA's ``llm_api_key`` setting (``YADA_LLM_API_KEY``, from ``.env``). It is never printed or
written.

**Condition C, unchanged.** Each session is Experiment 017's ``run_session`` for condition C:
- the same `investigate()` loop, ``INSTRUCTIONS`` and question;
- the tools: ``bash`` and ``python`` in image ``yada-laboratory:003`` with the persistent kernel, and
  ``web_search`` and ``web_read`` through the host-side broker (Tavily);
- the skill;
- the budgets: 100 responses, a 4-hour wall-clock limit, 400 ``llm_query`` calls of up to 3,600 seconds;
- the records.

**What is replaced, and only that:**
- **The model:** ``laboratory.openai_lab.CostedLlm`` over ``GuardedResponsesLlm`` (the window enforced before each
  request), from the laboratory's own profiles (``laboratory/profiles``).
- **``llm_query``:** ``OpenAiBroker`` (the same model and profile).
- **The rendered description and skill:** ``rendered/<model>``, from ``render.py``. They differ from qwen3.8-27b's
  only in the model's name.
- **Ollama's after-the-fact ``verify``:** not applicable. The window is enforced before each request, and every
  count is kept in ``counts.json``.
- **Ollama's readiness wait and model unloading:** none.

**Plan:** question-major in ``questions.json``'s order (S10, S3, W3, C8). Within a question the two models
alternate which goes first: Sol first for S10 and W3, Luna first for S3 and C8.

**Spending:** every OpenAI response is charged to ``ledger.jsonl`` at ``prices.json``.
- The run stops when the total reaches the ceiling (``--ceiling``, $25 by default). The check comes before every
  request, root or ``llm_query``.
- A session cut short by the ceiling ends with its ``error: ...`` outcome, and the run then stops. It can be resumed
  only with a higher ceiling.
- ``prices.json`` must be confirmed rechecked (``recheck_confirmed: true``) before a run starts (the decision of
  2026-12-24).

**Resilience:** as Experiment 017.
- ``.partial`` folders are renamed when a session completes.
- An interrupted session is moved to ``abandoned/`` and run again.
- Harness failures go to ``failures/``, with at most ``--attempts`` tries per session.
- SIGTERM is handled as Ctrl-C.

**Kept locally** (``.gitignore``): the session records, sub-calls, artefacts, web records and the ledger.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
_spec = importlib.util.spec_from_file_location("exp017_run", HERE.parent / "exp-017" / "run.py")
assert _spec and _spec.loader
exp017 = importlib.util.module_from_spec(_spec)
sys.modules["exp017_run"] = exp017
_spec.loader.exec_module(exp017)  # also puts the repository root and src/ on sys.path

from laboratory.context import ObservedLlm  # noqa: E402
from laboratory.openai_lab import (  # noqa: E402
    CostedLlm,
    GuardedResponsesLlm,
    Ledger,
    OpenAiBroker,
    load_prices,
)
from laboratory.web import WebBroker  # noqa: E402
from yada.llm import Llm  # noqa: E402
from yada.model_profile import ModelProfile, load_model_profile  # noqa: E402

MODELS = ["gpt-6.2-sol", "gpt-6-luna"]
CONDITION = "C"
PROFILES = ROOT / "laboratory" / "profiles"
RENDERED = HERE / "rendered"
PRICES = HERE / "prices.json"
CEILING = 25.0  # USD, the whole run, recursive calls included (decision 2026-12-24)


def plan() -> list[dict[str, Any]]:
    sessions = []
    for q, question in enumerate(exp017.questions()):
        order = MODELS if q % 2 == 0 else list(reversed(MODELS))
        for model in order:
            sessions.append(
                {
                    "id": f"{question['id']}--{model}--{CONDITION}",
                    "question": question["id"],
                    "model": model,
                    "condition": CONDITION,
                }
            )
    return sessions


def profile_for(name: str, _garden: Path | None = None) -> ModelProfile:
    """The laboratory's profile for ``name`` (``laboratory/profiles``), whatever directory the caller names."""
    return load_model_profile(name, PROFILES)


def api_key() -> str:
    from yada.settings import Settings

    secret = Settings().llm_api_key
    if secret is None or not secret.get_secret_value().strip():
        raise SystemExit("YADA_LLM_API_KEY is not set")
    return secret.get_secret_value()


@dataclass
class Clients:
    """Makes each session's root client and broker, and keeps them so their counts can be written."""

    ledger: Ledger
    key: str | None
    transport: Any = None  # a fake transport in the tests; None for the real API
    root: GuardedResponsesLlm | None = None
    broker: OpenAiBroker | None = None
    made: list[str] = field(default_factory=list)

    def _client(self, profile: ModelProfile, **overrides: Any) -> GuardedResponsesLlm:
        if self.transport is not None:
            overrides["transport"] = self.transport
        return GuardedResponsesLlm.for_profile(profile, self.key, **overrides)

    def llm(self, profile: ModelProfile) -> Llm:
        self.root = self._client(profile)
        self.made.append(profile.name)
        return CostedLlm(self.root, self.ledger, profile.name)

    def make_broker(self, profile: ModelProfile) -> OpenAiBroker:
        self.broker = OpenAiBroker(
            profile.name,
            lambda timeout: self._client(profile, timeout=timeout),
            self.ledger,
            call_timeout=exp017.CALL_SECONDS,
            max_calls=exp017.MAX_CALLS,
        )
        return self.broker


def no_verify(observed: ObservedLlm, model: str) -> None:
    """Ollama's replay check does not apply: the window was enforced before each request (``counts.json``)."""
    for record in observed.records:
        record.verified = "not applicable: enforced before the request (counts.json)"


def hooks_for(clients: Clients, web: Callable[[], WebBroker] = WebBroker.default) -> Any:
    return exp017.Hooks(
        llm=clients.llm,
        broker=clients.make_broker,
        verify=no_verify,
        web=web,
        ollama_ready=lambda: True,
        unload=lambda name: None,
    )


def run_session(
    entry: dict[str, Any], folder: Path, hooks: Any, clients: Clients, limit: float | None
) -> dict[str, Any]:
    """Experiment 017's session, with the ledger told which session is running, and the counts and cost written."""
    clients.ledger.session = entry["id"]
    done: dict[str, Any] = exp017.run_session(entry, folder, hooks, limit)
    counts = {
        "root": [vars(c) for c in clients.root.counts] if clients.root else [],
        "llm_query": [vars(c) for c in clients.broker.counts] if clients.broker else [],
    }
    (folder / "counts.json").write_text(json.dumps(counts, indent=1) + "\n", encoding="utf-8")
    done["cost_usd"] = round(clients.ledger.session_total(entry["id"]), 6)
    done["counted_by"] = sorted({c["method"] for c in counts["root"] + counts["llm_query"]})
    (folder / "done.json").write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8")
    return done


def execute(
    out: Path, entries: list[dict[str, Any]], clients: Clients, hooks: Any, attempts: int, limit: float | None
) -> int:
    """Run every entry not yet done, stopping at the spending ceiling; returns the sessions completed now."""
    sessions, failures, abandoned = out / "sessions", out / "failures", out / "abandoned"
    for folder in (sessions, failures, abandoned):
        folder.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    for partial in sessions.glob("*.partial"):
        shutil.move(partial, abandoned / f"{partial.name.removesuffix('.partial')}--{stamp}")
        exp017._log(out, {"event": "abandoned", "id": partial.name.removesuffix(".partial")})
    completed = 0
    exp017._log(
        out,
        {
            "event": "start",
            "pending": sum(1 for e in entries if not (sessions / e["id"]).exists()),
            "spent_usd": round(clients.ledger.total, 6),
            "ceiling_usd": clients.ledger.ceiling,
        },
    )
    for entry in entries:
        if (sessions / entry["id"]).exists():
            continue
        if clients.ledger.total >= clients.ledger.ceiling:
            exp017._log(
                out, {"event": "stopped", "reason": "spending ceiling", "spent_usd": round(clients.ledger.total, 6)}
            )
            return completed
        tried = len(list(failures.glob(f"{entry['id']}--*.json")))
        if tried >= attempts:
            exp017._log(out, {"event": "skipped", "id": entry["id"], "failures": tried})
            continue
        partial = sessions / f"{entry['id']}.partial"
        partial.mkdir()
        exp017._log(out, {"event": "session", "id": entry["id"]})
        try:
            done = run_session(entry, partial, hooks, clients, limit)
        except KeyboardInterrupt:
            exp017._log(out, {"event": "interrupted", "id": entry["id"]})
            raise
        except Exception as error:  # a harness failure: recorded, and the run goes on
            failure = {"id": entry["id"], "error": repr(error), "traceback": traceback.format_exc()}
            (failures / f"{entry['id']}--{stamp}-{tried + 1}.json").write_text(json.dumps(failure, indent=1) + "\n")
            shutil.move(partial, abandoned / f"{entry['id']}--{stamp}-failed")
            exp017._log(out, {"event": "failed", "id": entry["id"], "error": repr(error)[:300]})
            continue
        partial.rename(sessions / entry["id"])
        completed += 1
        exp017._log(out, {"event": "done", **done, "spent_usd": round(clients.ledger.total, 6)})
    finished = sum(1 for e in entries if (sessions / e["id"]).exists())
    exp017._log(
        out,
        {
            "event": "finished",
            "completed_now": completed,
            "spent_usd": round(clients.ledger.total, 6),
            "done": finished,
            "planned": len(entries),
        },
    )
    return completed


def environment_record(out: Path) -> None:
    """The image, the prices and the profiles, once per run folder."""
    if not (out / "image.json").exists():
        image = subprocess.run(["docker", "image", "inspect", exp017.IMAGE], capture_output=True, text=True, check=True)
        (out / "image.json").write_text(image.stdout)
    record = {
        "prices": json.loads(PRICES.read_text(encoding="utf-8")),
        "profiles": {m: hashlib.sha256((PROFILES / f"{m}.toml").read_bytes()).hexdigest() for m in MODELS},
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip(),
    }
    (out / "environment.json").write_text(json.dumps(record, indent=1) + "\n")


def require_rechecked_prices(path: Path) -> None:
    """Stop unless the price file is confirmed rechecked (the decision of 2026-12-24)."""
    if not json.loads(path.read_text(encoding="utf-8")).get("recheck_confirmed"):
        raise SystemExit(f"{path.name} has not been rechecked (recheck_confirmed is false): recheck before running")


def configure() -> None:
    """Point Experiment 017's session at Experiment 018's profiles and rendered texts."""
    exp017.RENDERED = RENDERED
    exp017.load_model_profile = profile_for


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--only", help="comma-separated session IDs, question IDs or model names to run")
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument("--session-limit", type=float, default=exp017.SESSION_LIMIT)
    parser.add_argument("--ceiling", type=float, default=CEILING, help="USD for the whole run")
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
            print(f"{entry['id']:40} {state}")
        return
    require_rechecked_prices(PRICES)
    configure()
    for collection in {q["collection"] for q in exp017.questions()}:
        exp017.build.checked(collection)
    WebBroker.default()  # fails now, not mid-run, if TAVILY_API_KEY is not set
    proxies = sorted(k for k in os.environ if "proxy" in k.lower())
    exp017._log(out, {"event": "environment", "search_provider": "Tavily (basic)", "proxy_variables": proxies})
    environment_record(out)
    ledger = Ledger(load_prices(PRICES), out / "ledger.jsonl", args.ceiling)
    clients = Clients(ledger, api_key())
    signal.signal(signal.SIGTERM, exp017._terminate)
    execute(out, entries, clients, hooks_for(clients), args.attempts, args.session_limit)


if __name__ == "__main__":
    main()
