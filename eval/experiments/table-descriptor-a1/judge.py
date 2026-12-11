"""A1 judge runner: two separate judgements per descriptor record, one of the prose description alone and one of the
structured fields alone; the complete record's verdicts are derived from both by ``score.py`` (no third call).

The judge never sees the images (see DESIGN.md §6): for an image arm it gets the PDF text layer of the rendered pages,
labelled as what the image shows, not what the descriptor could read.

Without ``--execute`` it is a dry run: it writes every judge prompt to ``runs/<run>/judge-requests/`` with token and
cost estimates, and calls nothing. With ``--execute`` it calls the hosted judge (OpenAI Responses API, key from the
environment's ``YADA_LLM_API_KEY``, never printed or recorded) and saves
``runs/<run>/judge/<T>/<arm>/r<k>.<view>.json``.

Subjects: model outputs in ``runs/<run>/<T>/<arm>/r<k>.json``; with ``--baselines``, B1-B4 (description view only; T05's
B1 is the bare '(no caption)' and is scored without a call); with ``--planted``, the planted-error items in
``calibration/planted/``.

Usage (from the repository root):

    uv run python eval/experiments/table-descriptor-a1/judge.py --run a1-primary [--baselines] [--planted]
    uv run python eval/experiments/table-descriptor-a1/judge.py --run a1-primary --execute   # after approval
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
import urllib.request
from pathlib import Path

from common import CALIBRATION, EXP01, IMAGE_ARMS, INPUTS, PROMPTS, RUBRIC, RUNS, TABLES, dump, est_tokens, load, sha256

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
JUDGE = "gpt-6.2-sol"
PRICES = load(REPO / "eval" / "corpus" / "benchmark" / "results" / "run-006-prices.json")[JUDGE]
VIEWS = ("description", "fields")
EST_OUT = {"description": 2500, "fields": 3000}  # judge output tokens (estimate, before reasoning tokens)


def view_parts(view: str) -> tuple[str, str, str]:
    text = (PROMPTS / f"judge-view-{view}.md").read_text(encoding="utf-8")
    head, rest = text.split("---TASKS---\n")
    tasks, shape = rest.split("---SHAPE---\n")
    return head.strip(), tasks.strip(), shape.strip()


def rubric_for_judge(short: str) -> str:
    r = load(RUBRIC / f"{short}.json")
    keep = {
        "dimensions": r["dimensions"],
        "description_vs_investigation": r["description_vs_investigation"],
        "targets": [{k: t[k] for k in ("id", "dimension", "statement")} for t in r["targets"]],
        "investigation": [i["statement"] for i in r["investigation"]],
        "absence": [a["statement"] for a in r["absence"]],
        "unsupported_enrichment": r["unsupported_enrichment"],
    }
    return json.dumps(keep, ensure_ascii=False, indent=1)


def input_as_seen(short: str, arm: str | None) -> str:
    """What the descriptor was given, as text. Baselines have no input: they are the input's own text."""
    folder = INPUTS / short
    if arm is None:
        return "(none: this text was produced deterministically from the table, without a model)"
    parts = []
    for part in load(folder / "manifest.json")["arms"][arm]["parts"]:
        if part["kind"] == "images":
            parts.append(
                f"[{len(part['files'])} PAGE IMAGE(S) at 150 dpi. You cannot see them. Below is the PDF text layer of "
                "those pages: it shows what was rendered, which may be more than the descriptor could read, and it "
                "does not show layout (alignment, rules, merged cells).]\n"
                + (folder / "pages.text.txt").read_text(encoding="utf-8")
            )
        else:
            label = part.get("label", "CONTEXT (from the document)")
            parts.append(f"{label}\n{(folder / part['file']).read_text(encoding='utf-8')}")
    return "\n\n".join(parts)


def subject(record: dict, view: str) -> tuple[str, str]:
    if view == "description":
        return "PROSE DESCRIPTION TO JUDGE", record["description"]
    fields = {k: v for k, v in record.items() if k != "description"}
    return "STRUCTURED FIELDS TO JUDGE", json.dumps(fields, ensure_ascii=False, indent=1)


def build(short: str, arm: str | None, record: dict, view: str) -> str:
    head, tasks, shape = view_parts(view)
    label, text = subject(record, view)
    reference = (EXP01 / "dataset" / "representations" / TABLES[short] / "html.ctx.html").read_text(encoding="utf-8")
    t = (PROMPTS / "judge-a1.md").read_text(encoding="utf-8")
    for k, v in {
        "{{VIEW}}": head,
        "{{VIEW_TASKS}}": tasks,
        "{{VIEW_SHAPE}}": shape,
        "{{REFERENCE}}": reference,
        "{{RUBRIC}}": rubric_for_judge(short),
        "{{INPUT}}": input_as_seen(short, arm),
        "{{SUBJECT_LABEL}}": label,
        "{{SUBJECT}}": text,
    }.items():
        t = t.replace(k, v)
    return t


def subjects(run: Path, baselines: bool, planted: bool) -> list[dict]:
    """Every item to judge: (table, arm or baseline, rep, view, record)."""
    items = []
    for f in sorted(run.glob("T*/I*/r*.json")):
        g = load(f)
        if g.get("record") is None:
            continue
        for view in VIEWS:
            items.append(
                {
                    "table": g["table"],
                    "arm": g["arm"],
                    "rep": g["rep"],
                    "view": view,
                    "record": g["record"],
                    "out": run / "judge" / g["table"] / g["arm"] / f"r{g['rep']}.{view}.json",
                }
            )
    if baselines:
        for short in TABLES:
            for b in ("B1", "B2", "B3", "B4"):
                text = (INPUTS / short / f"{b}.txt").read_text(encoding="utf-8")
                if text.strip() == "(no caption)":
                    continue
                items.append(
                    {
                        "table": short,
                        "arm": b,
                        "rep": 0,
                        "view": "description",
                        "record": {"description": text},
                        "out": run / "judge" / short / b / "r0.description.json",
                        "baseline": True,
                    }
                )
    if planted:
        for f in sorted((CALIBRATION / "planted").glob("*.json")):
            p = load(f)
            items.append(
                {
                    "table": p["table"],
                    "arm": p["arm"],
                    "rep": p["rep"],
                    "view": p["view"],
                    "record": p["record"],
                    "out": run / "judge" / "planted" / f"{f.stem}.json",
                }
            )
    return items


def api_key() -> str:
    """The key from the environment only; this script never opens .env and never prints or records the key."""
    key = os.environ.get("YADA_LLM_API_KEY")
    if not key:
        raise SystemExit("YADA_LLM_API_KEY is not set in the environment")
    return key


def call(prompt: str, key: str, timeout: int) -> dict:
    body = {
        "model": JUDGE,
        "input": [{"role": "user", "content": prompt}],
        "store": False,
        "text": {"format": {"type": "json_object"}},
        "max_output_tokens": 32000,
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--baselines", action="store_true")
    ap.add_argument("--planted", action="store_true")
    ap.add_argument(
        "--repeat", nargs="*", default=[], help="item output paths (relative to the run) to judge a second time"
    )
    ap.add_argument("--execute", action="store_true", help="call the hosted judge (otherwise a dry run)")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()
    run = RUNS / args.run
    items = subjects(run, args.baselines, args.planted)
    key = api_key() if args.execute else ""
    tin = tout = 0
    for it in items:
        arm = None if it.get("baseline") else it["arm"]
        prompt = build(it["table"], arm, it["record"], it["view"])
        tin += est_tokens(prompt)
        tout += EST_OUT[it["view"]]
        if not args.execute:
            rel = it["out"].relative_to(run / "judge")
            dump(
                run / "judge-requests" / rel,
                {
                    "judge": JUDGE,
                    "prompt": prompt,
                    "est_tokens_in": est_tokens(prompt),
                    "image_arm": it["arm"] in IMAGE_ARMS,
                },
            )
            continue
        outs = [it["out"]] + (
            [it["out"].with_suffix(".repeat.json")] if str(it["out"].relative_to(run)) in args.repeat else []
        )
        for out in outs:
            if out.exists():
                continue
            started = time.time()
            result = call(prompt, key, args.timeout)
            text = "".join(
                p.get("text", "")
                for o in result.get("output", [])
                if o.get("type") == "message"
                for p in o.get("content", [])
            )
            try:
                verdict = json.loads(text)
            except json.JSONDecodeError:
                verdict = None
            usage = result.get("usage", {})
            dump(
                out,
                {
                    "judge": JUDGE,
                    "model_returned": result.get("model"),
                    "table": it["table"],
                    "arm": it["arm"],
                    "rep": it["rep"],
                    "view": it["view"],
                    "prompt_sha256": sha256(prompt),
                    "raw": text,
                    "verdict": verdict,
                    "usage": usage,
                    "seconds": round(time.time() - started, 1),
                    "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                },
            )
            print(f"{out.relative_to(run)}: {usage.get('input_tokens')} in, {usage.get('output_tokens')} out")
    cost = tin / 1e6 * PRICES["input"] + tout / 1e6 * PRICES["output"]
    print(
        f"{'judged' if args.execute else 'dry run'}: {len(items)} item(s); about {tin:,} input and {tout:,} output "
        f"tokens "
        f"(estimate, before reasoning tokens); about ${cost:.2f} at {JUDGE} prices"
    )


if __name__ == "__main__":
    main()
