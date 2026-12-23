"""Experiment 004: model-controlled Bash execution. Each model gets the same collection, instructions, tool and
questions.

    uv run python eval/experiments/laboratory/exp-004/run.py --check
    uv run python eval/experiments/laboratory/exp-004/run.py --models gpt-oss-20b --questions Q1 --out runs/<id>

``--check`` reports which models in the garden (``config/models``) can take part. It loads each profile and asks the
provider for the model, without generating anything: OpenAI's model listing, or Ollama's model information.

A run gives each (model, question) a fresh session on collection ``alpha`` and a fresh conversation. It writes one
JSON line per run to ``<out>/runs.jsonl``. Correctness is judged afterwards, against ``expected.json``.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from yada.llm import llm_for_profile
from yada.model_profile import ModelProfile, load_model_profile
from yada.settings import LlmProvider, Settings

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))  # the repository root, for `laboratory`

from laboratory.agent import INSTRUCTIONS, investigate
from laboratory.session import IMAGE, Session

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GARDEN = ROOT / "config" / "models"
COLLECTION = "alpha"
QUESTIONS = {q["id"]: q["question"] for q in json.loads((HERE / "expected.json").read_text())["questions"]}


def key_for(profile: ModelProfile, settings: Settings) -> str | None:
    if profile.provider is LlmProvider.OLLAMA or settings.llm_api_key is None:
        return None
    return settings.llm_api_key.get_secret_value()


def check() -> list[dict[str, Any]]:
    settings = Settings()
    found = []
    for path in sorted(GARDEN.glob("*.toml")):
        entry: dict[str, Any] = {"profile": path.stem}
        try:
            profile = load_model_profile(path.stem, GARDEN)
            entry |= {
                "provider": profile.provider.value,
                "model": profile.name,
                "context_window": profile.context_window,
                "reasoning_effort": profile.reasoning_effort,
            }
            if profile.provider is not LlmProvider.OLLAMA and settings.llm_api_key is None:
                entry["ready"], entry["reason"] = False, "no API key configured (YADA_LLM_API_KEY)"
            else:
                model = llm_for_profile(profile, key_for(profile, settings)).model()
                tools = "tools" in model.capabilities
                entry |= {"revision": model.revision, "capabilities": sorted(model.capabilities), "ready": tools}
                if not tools:
                    entry["reason"] = "the provider reports no tool calling"
        except Exception as error:  # the readiness report records any failure, per model
            entry["ready"], entry["reason"] = False, f"{type(error).__name__}: {error}"
        found.append(entry)
    return found


def evaluate(models: list[str], questions: list[str], out: Path) -> None:
    settings = Settings()
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.jsonl").open("a") as log:
        for name in models:
            profile = load_model_profile(name, GARDEN)
            llm = llm_for_profile(profile, key_for(profile, settings))
            for qid in questions:
                started = dt.datetime.now(dt.UTC).isoformat()
                with Session(collection=COLLECTION) as session:
                    run = investigate(llm, session, QUESTIONS[qid], max_steps=20)
                record = {"profile": name, "question_id": qid, "started_at": started, "collection": COLLECTION,
                          "image": IMAGE, "instructions": INSTRUCTIONS,
                          "settings": profile.model_dump(mode="json", exclude_none=True),
                          **dataclasses.asdict(run)}  # fmt: skip
                log.write(json.dumps(record) + "\n")
                log.flush()
                print(f"{name} {qid}: {run.outcome}, {len(run.steps)} steps, {run.seconds:.1f} s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--models", default="")
    parser.add_argument("--questions", default=",".join(QUESTIONS))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.check:
        print(json.dumps(check(), indent=1))
        return
    if not args.models or args.out is None:
        sys.exit("give --check, or --models and --out")
    evaluate(args.models.split(","), args.questions.split(","), HERE / args.out)


if __name__ == "__main__":
    main()
