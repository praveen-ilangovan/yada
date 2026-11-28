"""Experiment 3: relevance selection only. The curator returns the references of the history entries relevant to
the W3 task; the harness retrieves their content. Same task and input history as experiments 1 and 2 (the first
22 steps of the failed gpt-oss 12K run, as 44 entries E1..E44); same model and settings. No condensation, no budget.

As an objective reference, each entry is checked for the W3 ground truth's 14 gold evidence quotes (letters and
digits only, so PDF artefacts do not matter).

Usage: uv run python experiments/curator/select_w3.py [--name NAME] [--seed N]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import curator
from run_w3 import (
    CURATOR,
    CURATOR_OPTIONS,
    INVESTIGATOR,
    OUT,
    entries_of,
    load_events,
    normal,
    tokens,
    turn_messages,
)

from yada.agent import results
from yada.agent.context import build_context
from yada.agent.events import ModelResponded, TurnStarted

GROUND_TRUTH = Path(__file__).parents[2] / "eval/corpus/benchmark/ground_truth/W3.json"
STEPS = 22


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="w3-qwen36-select")
    parser.add_argument("--seed", type=int, default=CURATOR_OPTIONS["seed"])
    parser.add_argument("--model", default=CURATOR, help="the curator model (Ollama name)")
    args = parser.parse_args()

    events = load_events()
    question = next(e for e in events if isinstance(e, TurnStarted)).question
    turn = [e for e in events if not isinstance(e, TurnStarted)]
    responses = [e for e in turn if isinstance(e, ModelResponded)]
    step_of = {c.id: n for n, r in enumerate(responses, 1) for c in r.message.tool_calls}
    part = turn[: turn.index(responses[STEPS])]
    context = build_context("", [], question, part, [], 10**9, stored=results.stored([part]))
    entries = entries_of(turn_messages(context.messages, question), step_of)
    pairs = [(ref, content) for ref, content, _ in entries]
    labels = {ref: label for ref, _, label in entries}
    history = curator.entries_text(pairs)

    gold = json.loads(GROUND_TRUTH.read_text())["evidence"]
    gold_in = {g["id"]: [ref for ref, content in pairs if normal(g["quote"]) in normal(content)] for g in gold}
    evidence_entries = sorted({ref for refs in gold_in.values() for ref in refs}, key=lambda r: int(r[1:]))

    out = OUT / args.name
    out.mkdir(parents=True, exist_ok=True)
    options = {**CURATOR_OPTIONS, "seed": args.seed}
    messages = curator.select_prompt(question, pairs)
    (out / "curator_prompt.md").write_text(
        f"# System\n\n{messages[0]['content']}\n\n# User\n\n{messages[1]['content']}\n"
    )
    result = curator.curate_with_ollama(messages, args.model, options, schema=curator.SELECT_SCHEMA)
    (out / "selection_raw.json").write_text(result.raw + "\n")
    (out / "curator_thinking.md").write_text(result.thinking + "\n")
    checked = curator.check_selection(result.raw, list(labels))
    retrieved = curator.retrieve(checked.selected, pairs)
    (out / "retrieved_history.md").write_text(retrieved + "\n")

    chosen = set(checked.selected)
    report = {
        "valid": checked.valid,
        "parsed": checked.parsed,
        "error": checked.error,
        "selected": [f"{r} ({labels[r]})" for r in checked.selected],
        "unknown_references": checked.unknown,
        "duplicates": checked.duplicates,
        "gold_evidence": {
            "entries_containing_gold": [f"{r} ({labels[r]})" for r in evidence_entries],
            "of_those_selected": [r for r in evidence_entries if r in chosen],
            "gold_quotes_present_in_history": sum(1 for refs in gold_in.values() if refs),
            "gold_quotes_in_selection": sum(1 for refs in gold_in.values() if chosen & set(refs)),
            "per_quote": {gid: {"in": refs, "selected": sorted(chosen & set(refs))} for gid, refs in gold_in.items()},
        },
    }
    (out / "validation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    counts = {
        "model": args.model,
        "options": options,
        "seed": args.seed,
        "entries": len(pairs),
        "selected": len(checked.selected),
        "input_history": {"chars": len(history), "gpt_oss_tokens": tokens(INVESTIGATOR, history)},
        "retrieved": {
            "chars": len(retrieved),
            "gpt_oss_tokens": tokens(INVESTIGATOR, retrieved) if retrieved else 0,
        },
        "curator_call": {
            "prompt_tokens_qwen": result.prompt_tokens,
            "output_tokens_qwen": result.output_tokens,
            "seconds": round(result.seconds, 1),
            "done_reason": result.done_reason,
            "thinking_chars": len(result.thinking),
        },
    }
    (out / "tokens.json").write_text(json.dumps(counts, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({**counts, **report}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
