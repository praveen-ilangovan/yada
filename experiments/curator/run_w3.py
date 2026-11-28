"""Curate part of the failed W3 investigation (gpt-oss, 12K profile) once, at an 8K budget, and compare it with
what our compaction (AL-02 ``build_context``) keeps at the same budget.

Experiment 2: the agreed system prompt and structured output. The harness (this script) assigns each entry of the
history a reference (E1, E2, ...), validates the output and presents it.

Writes to experiments/curator/runs/<name>/: the curator prompt, the input history, the raw structured output, the
curated history as presented, the compaction output, the curator's thinking, references.json (each entry
reference and what it is in YADA), and tokens.json / validation.json. Token counts are the models' own
(Ollama's prompt_eval_count over the raw text): gpt-oss (the investigator, whose context the budget fills) and
qwen3.6 (the curator).

Usage: uv run python experiments/curator/run_w3.py [--steps N] [--dry-run]
"""

import argparse
import json
import re
import sqlite3
import sys
import unicodedata
import urllib.request
from dataclasses import asdict
from pathlib import Path

from yada.agent import results
from yada.agent.context import build_context
from yada.agent.events import ModelResponded, TurnEvent, TurnStarted, from_json
from yada.llm import Message, Role

sys.path.insert(0, str(Path(__file__).parent))
import curator

DB = Path.home() / ".local/share/yada-benchmark/yada.db"
SESSION = "l9uzry66uvj7tpv94jv44"  # al02r-verify-w3-12k: W3, gpt-oss:20b, 12K profile; paused at step_limit
INVESTIGATOR = "gpt-oss:20b"
CURATOR = "qwen3.6:35b-a3b"
BUDGET = 8192  # investigator (gpt-oss) tokens for the curated history
HISTORY_MAX = 36_000  # curator (qwen) tokens of history given to it: fits its 64K window with room to think and write
CURATOR_OPTIONS = {"num_ctx": 65_536, "num_predict": 24_000, "temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 0}
OUT = Path(__file__).parent / "runs"


def load_events() -> list[TurnEvent]:
    with sqlite3.connect(DB) as db:
        rows = db.execute(
            "select payload from session_events where session_id = ? order by position", (SESSION,)
        ).fetchall()
    return [from_json(json.loads(payload)) for (payload,) in rows]


def tokens(model: str, text: str) -> int:
    """The model's own token count of ``text`` (Ollama, raw prompt, no template)."""
    window = CURATOR_OPTIONS["num_ctx"] if model == CURATOR else 131_072
    options = {"num_predict": 1, "num_ctx": window}
    request = {"model": model, "prompt": text, "raw": True, "stream": False, "options": options}
    with urllib.request.urlopen(
        urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps(request).encode(),
            headers={"Content-Type": "application/json"},
        ),
        timeout=600,
    ) as response:
        return int(json.load(response)["prompt_eval_count"])


def render(messages: list[Message], step_of: dict[str, int]) -> str:
    """The turn's messages (after the question) as a transcript: each model message as [STEP n] with its calls,
    each tool result as shown to the investigator (it starts with its key [R#]); harness messages and the
    investigation-state note as such. Reasoning is not shown (the investigator never saw earlier steps' reasoning)."""
    parts: list[str] = []
    for message in messages:
        if message.role is Role.ASSISTANT:
            step = step_of[message.tool_calls[0].id] if message.tool_calls else None
            calls = "\n".join(
                f"Tool call: {c.name} {json.dumps(c.arguments, ensure_ascii=False)}" for c in message.tool_calls
            )
            said = message.content.strip() or "(no message)"
            parts.append(f"[STEP {step}]\nInvestigator: {said}\n{calls}".rstrip())
        elif message.role is Role.TOOL:
            parts.append(f"Tool result:\n{message.content}")
        elif message.role is Role.STATE:
            parts.append(f"Note from the harness:\n{message.content}")
        elif message.role is Role.USER:
            parts.append(f"Harness:\n{message.content}")
    return "\n\n".join(parts)


def entries_of(messages: list[Message], step_of: dict[str, int]) -> list[tuple[str, str, str]]:
    """The turn's messages (after the question) as history entries (reference, content, what it is in YADA): each
    model message with its calls, and each tool result as shown to the investigator. Reasoning is not shown."""
    entries: list[tuple[str, str, str]] = []
    for message in messages:
        if message.role is Role.ASSISTANT:
            step = step_of[message.tool_calls[0].id] if message.tool_calls else None
            calls = "\n".join(
                f"Tool call: {c.name} {json.dumps(c.arguments, ensure_ascii=False)}" for c in message.tool_calls
            )
            said = message.content.strip() or "(no message)"
            content, label = f"Investigator: {said}\n{calls}".rstrip(), f"STEP {step}"
        elif message.role is Role.TOOL:
            key = re.match(r"\[(R\d+)\]", message.content)
            content, label = f"Tool result:\n{message.content}", key.group(1) if key else "tool result (no key)"
        elif message.role is Role.STATE:
            content, label = f"Note from the harness:\n{message.content}", "state note"
        else:
            content, label = f"Harness:\n{message.content}", "harness message"
        entries.append((f"E{len(entries) + 1}", content, label))
    return entries


def normal(text: str) -> str:
    """Letters and digits only (NFKC, lower case): PDF text loses dashes and spaces that a copy may restore."""
    return re.sub(r"[^0-9a-z]", "", unicodedata.normalize("NFKC", text).lower())


def copied(content: str, sources: str) -> float:
    """The share of the content's characters, in segments split at elisions, found in its cited sources (a
    lenient match: letters and digits only). An observation only, not part of the contract."""
    segments = [normal(s) for s in re.split(r"\.\.\.|…|\n", content) if normal(s)]
    total = sum(len(s) for s in segments)
    found = sum(len(s) for s in segments if s in normal(sources))
    return found / total if total else 0.0


def turn_messages(context_messages: tuple[Message, ...], question: str) -> list[Message]:
    """The messages after the question (build_context puts the system message, then the question, first)."""
    at = next(i for i, m in enumerate(context_messages) if m.role is Role.USER and m.content == question)
    return list(context_messages[at + 1 :])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=22, help="curate the first N steps (experiment 1 used 22)")
    parser.add_argument("--name", default="w3-qwen36-8k-structured")
    parser.add_argument("--dry-run", action="store_true", help="prepare and count, but do not run the curator")
    args = parser.parse_args()

    events = load_events()
    started = next(e for e in events if isinstance(e, TurnStarted))
    question = started.question
    turn = [e for e in events if not isinstance(e, TurnStarted)]
    responses = [e for e in turn if isinstance(e, ModelResponded)]
    step_of = {c.id: n for n, r in enumerate(responses, 1) for c in r.message.tool_calls}
    steps = args.steps
    part = turn if steps >= len(responses) else turn[: turn.index(responses[steps])]

    stored = results.stored([part])
    context = build_context("", [], question, part, [], 10**9, stored=stored)
    entries = entries_of(turn_messages(context.messages, question), step_of)
    pairs = [(ref, content) for ref, content, _ in entries]
    sources = dict(pairs)
    history = curator.entries_text(pairs)
    chars = int(BUDGET * len(history) / tokens(INVESTIGATOR, history))

    out = OUT / args.name
    out.mkdir(parents=True, exist_ok=True)
    messages = curator.prompt(question, pairs, BUDGET, chars)
    (out / "curator_prompt.md").write_text(
        f"# System\n\n{messages[0]['content']}\n\n# User\n\n{messages[1]['content']}\n"
    )
    (out / "input_history.md").write_text(history + "\n")
    (out / "references.json").write_text(
        json.dumps({ref: label for ref, _, label in entries}, indent=2, ensure_ascii=False) + "\n"
    )

    # Our compaction (AL-02) at the same budget: the largest build_context budget whose output after the question
    # (the turn's messages, stubs and the left-out note) is within BUDGET gpt-oss tokens.
    def compacted(budget: int) -> str:
        context = build_context("", [], question, part, [], budget, stored=stored)
        return render(turn_messages(context.messages, question), step_of)

    question_cost = round(len(question) / 4) + 4
    low, high = question_cost, question_cost + 4 * BUDGET
    best = None
    while high - low > 64:
        middle = (low + high) // 2
        try:
            text = compacted(middle)
        except Exception:  # ContextFullError: the latest round alone does not fit
            low = middle
            continue
        if tokens(INVESTIGATOR, text) <= BUDGET:
            best, low = (middle, text), middle
        else:
            high = middle
    compaction = best[1] if best else "(compaction could not fit the budget)"
    (out / "compaction.md").write_text(compaction + "\n")

    counts: dict[str, object] = {
        "question": question,
        "session": SESSION,
        "steps_in_log": len(responses),
        "steps_curated": steps,
        "entries": len(entries),
        "budget_tokens_gpt_oss": BUDGET,
        "budget_chars_told_to_curator": chars,
        "input_history": {
            "chars": len(history),
            "gpt_oss_tokens": tokens(INVESTIGATOR, history),
            "qwen_tokens": tokens(CURATOR, history),
        },
        "compaction": {
            "build_context_budget": best[0] if best else None,
            "chars": len(compaction),
            "gpt_oss_tokens": tokens(INVESTIGATOR, compaction),
        },
        "curator_model": CURATOR,
        "curator_options": CURATOR_OPTIONS,
    }
    if not args.dry_run:
        result = curator.curate_with_ollama(messages, CURATOR, CURATOR_OPTIONS)
        (out / "curated_raw.json").write_text(result.raw + "\n")
        (out / "curator_thinking.md").write_text(result.thinking + "\n")
        counts["curator_call"] = {
            "prompt_tokens_qwen": result.prompt_tokens,
            "output_tokens_qwen": result.output_tokens,
            "seconds": round(result.seconds, 1),
            "done_reason": result.done_reason,
            "thinking_chars": len(result.thinking),
        }
        validation = curator.validate(result.raw, list(sources))
        report: dict[str, object] = {**asdict(validation), "valid": validation.valid}
        if validation.parsed:
            presented = curator.present(result.raw)
            (out / "curated_history.md").write_text(presented + "\n")
            content = "\n\n".join(e["content"] for e in curator.parse(result.raw))
            counts["curated"] = {
                "presented_chars": len(presented),
                "presented_gpt_oss_tokens": tokens(INVESTIGATOR, presented),
                "content_only_gpt_oss_tokens": tokens(INVESTIGATOR, content) if content else 0,
                "raw_json_qwen_tokens": tokens(CURATOR, result.raw),
            }
            report["copied_from_cited_sources"] = [
                {
                    "references": e["references"],
                    "chars": len(e["content"]),
                    "copied_share": round(
                        copied(e["content"], "\n".join(sources.get(r, "") for r in e["references"])), 2
                    ),
                    "copied_share_any_source": round(copied(e["content"], history), 2),
                }
                for e in curator.parse(result.raw)
            ]
        (out / "validation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    (out / "tokens.json").write_text(json.dumps(counts, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(counts, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
