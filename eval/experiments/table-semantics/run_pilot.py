"""Ask a LOCAL model (Ollama on this machine) to describe tables from chosen representations.

LOCAL ONLY: the runner refuses any Ollama URL that is not on localhost. Hosted providers (OpenAI, Vertex) are
deliberately not implemented here: adding them is an open decision for review (see PLAN.md).

Usage (from the repository root):

    uv run python eval/experiments/table-semantics/run_pilot.py --model gpt-oss:20b \
        --tables t01_seed_bank_tiny t05_timetable_merged_nocaption --reps html.cap yada_pdf page_image \
        --run smoke-2026-12-10

Each call is saved as ``runs/<run>/<model>/<table>/<rep>.json`` with the prompt, the description, token counts and
timings. Existing results are skipped, so an interrupted run can be resumed.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset"


def build_prompt(table: str, rep: str) -> tuple[str, list[str]]:
    template = (HERE / "prompts" / "describe.md").read_text(encoding="utf-8")
    rep_dir = DATASET / "representations" / table
    manifest = {m["id"]: m for m in json.loads((rep_dir / "manifest.json").read_text(encoding="utf-8"))}
    entry = manifest[rep]
    images: list[str] = []
    if rep == "page_image":
        body, label = "(the table is in the attached page image(s))", "PAGE IMAGES:"
        images = [base64.b64encode((rep_dir / f).read_bytes()).decode("ascii") for f in entry["files"]]
        with_ = " as an image of the page(s) it is printed on"
    else:
        body, label = (rep_dir / entry["file"]).read_text(encoding="utf-8"), "INPUT:"
        with_ = ""
        if entry["carries"].get("context") == "yes":
            with_ = ", with its caption, notes and the text around it"
        elif entry["carries"].get("caption") == "yes":
            with_ = ", with its caption and notes"
    prompt = template.replace("{{WITH}}", with_).replace("{{INPUT_LABEL}}", label).replace("{{INPUT}}", body)
    return prompt, images


def chat(url: str, model: str, prompt: str, images: list[str], args: argparse.Namespace) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "user", "content": prompt}
    if images:
        message["images"] = images
    payload: dict[str, Any] = {
        "model": model,
        "messages": [message],
        "stream": False,
        "options": {"temperature": 0, "seed": 0, "num_ctx": args.num_ctx, "num_predict": args.num_predict},
    }
    if args.think is not None:
        payload["think"] = {"true": True, "false": False}.get(args.think, args.think)
    request = urllib.request.Request(
        f"{url}/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=args.timeout) as response:
        return json.loads(response.read())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="an Ollama model name, e.g. gpt-oss:20b")
    ap.add_argument("--tables", nargs="+", required=True)
    ap.add_argument("--reps", nargs="+", required=True)
    ap.add_argument("--run", required=True, help="run name (output folder under runs/)")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--num-ctx", type=int, default=32768)
    ap.add_argument("--num-predict", type=int, default=4096)
    ap.add_argument("--think", default=None, help="Ollama 'think' value (true, false, low, medium, high)")
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()
    if urlparse(args.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit("run_pilot.py only talks to a local Ollama; hosted providers are not enabled")
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "_", args.model)
    for table in args.tables:
        for rep in args.reps:
            out = HERE / "runs" / args.run / safe_model / table / f"{rep}.json"
            if out.exists():
                print(f"skip {out.relative_to(HERE)}")
                continue
            prompt, images = build_prompt(table, rep)
            started = time.time()
            result = chat(args.url, args.model, prompt, images, args)
            elapsed = time.time() - started
            message = result.get("message", {})
            record = {
                "model": args.model,
                "table": table,
                "representation": rep,
                "options": {
                    "temperature": 0,
                    "seed": 0,
                    "num_ctx": args.num_ctx,
                    "num_predict": args.num_predict,
                    "think": args.think,
                },
                "prompt": prompt,
                "images": len(images),
                "description": message.get("content", ""),
                "thinking_chars": len(message.get("thinking", "") or ""),
                "prompt_tokens": result.get("prompt_eval_count"),
                "output_tokens": result.get("eval_count"),
                "done_reason": result.get("done_reason"),
                "seconds": round(elapsed, 1),
            }
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{table} {rep}: {record['prompt_tokens']} in, {record['output_tokens']} out, {elapsed:.0f}s")


if __name__ == "__main__":
    main()
