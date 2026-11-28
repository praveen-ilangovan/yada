"""Experiment 4: conditional condensation of a fixed selection. Reuses Gemma's selection from experiment 3
(runs/w3-gemma4-select; selection is not rerun), retrieves the selected entries, measures them in investigator
(gpt-oss) tokens, and condenses them with Gemma only if they exceed the budget. The harness attaches the selected
references to the output: {"history": "...", "references": [...]}.

Gold evidence coverage before and after: each of the W3 ground truth's quotes, checked in the text (letters and
digits only). A paraphrased quote is not counted; that has to be read.

Usage: uv run python experiments/curator/condense_w3.py [--name NAME]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import curator
from run_w3 import CURATOR_OPTIONS, INVESTIGATOR, OUT, entries_of, load_events, normal, tokens, turn_messages
from select_w3 import GROUND_TRUTH, STEPS

from yada.agent import results
from yada.agent.context import build_context
from yada.agent.events import ModelResponded, TurnStarted

MODEL = "gemma4:31b"
BUDGET = 8192
SELECTION = OUT / "w3-gemma4-select" / "selection_raw.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="w3-gemma4-condense-8k")
    args = parser.parse_args()

    events = load_events()
    question = next(e for e in events if isinstance(e, TurnStarted)).question
    turn = [e for e in events if not isinstance(e, TurnStarted)]
    responses = [e for e in turn if isinstance(e, ModelResponded)]
    step_of = {c.id: n for n, r in enumerate(responses, 1) for c in r.message.tool_calls}
    part = turn[: turn.index(responses[STEPS])]
    context = build_context("", [], question, part, [], 10**9, stored=results.stored([part]))
    pairs = [(ref, content) for ref, content, _ in entries_of(turn_messages(context.messages, question), step_of)]

    selected = list(json.loads(SELECTION.read_text())["references"])
    content = curator.selected_content(selected, pairs)
    content_tokens = tokens(INVESTIGATOR, content)
    gold = json.loads(GROUND_TRUTH.read_text())["evidence"]

    def coverage(text: str) -> dict[str, bool]:
        return {g["id"]: normal(g["quote"]) in normal(text) for g in gold}

    out = OUT / args.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "selected_content.md").write_text(content + "\n")
    counts: dict[str, object] = {
        "selection_from": str(SELECTION.relative_to(OUT.parent)),
        "references": selected,
        "budget_gpt_oss_tokens": BUDGET,
        "selected_content": {"chars": len(content), "gpt_oss_tokens": content_tokens},
    }
    if content_tokens <= BUDGET:
        history, condensed = content, None
    else:
        chars = int(BUDGET * len(content) / content_tokens)
        messages = curator.condense_prompt(content, BUDGET, chars)
        (out / "condense_prompt.md").write_text(
            f"# System\n\n{messages[0]['content']}\n\n# User\n\n{messages[1]['content']}\n"
        )
        condensed = curator.condense_with_ollama(messages, MODEL, CURATOR_OPTIONS)
        (out / "condenser_thinking.md").write_text(condensed.thinking + "\n")
        history = condensed.raw.strip()
        counts["budget_chars_told"] = chars
        counts["condenser_call"] = {
            "model": MODEL,
            "options": CURATOR_OPTIONS,
            "prompt_tokens": condensed.prompt_tokens,
            "output_tokens": condensed.output_tokens,
            "seconds": round(condensed.seconds, 1),
            "done_reason": condensed.done_reason,
            "thinking_chars": len(condensed.thinking),
        }
    history_tokens = tokens(INVESTIGATOR, history) if history else 0
    counts["output_history"] = {
        "condensed": condensed is not None,
        "chars": len(history),
        "gpt_oss_tokens": history_tokens,
        "within_budget": history_tokens <= BUDGET,
    }
    (out / "curator_output.json").write_text(
        json.dumps({"history": history, "references": selected}, indent=2, ensure_ascii=False) + "\n"
    )
    (out / "history.md").write_text(history + "\n")
    before, after = coverage(content), coverage(history)
    counts["gold_quotes_verbatim"] = {
        "before": sum(before.values()),
        "after": sum(after.values()),
        "per_quote": {gid: {"before": before[gid], "after": after[gid]} for gid in before if before[gid]},
    }
    (out / "tokens.json").write_text(json.dumps(counts, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(counts, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
