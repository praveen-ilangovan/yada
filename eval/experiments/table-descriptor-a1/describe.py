"""A1 generation runner: ask a LOCAL model (Ollama on this machine) for a descriptor record per table and arm.

Without ``--execute`` it is a dry run: it builds every request, validates the plan and writes the prompts to
``runs/<run>/requests/`` for inspection, and calls nothing. With ``--execute`` it calls Ollama on localhost only (any
other URL is refused) and saves each result to ``runs/<run>/<T>/<arm>/r<k>.json``: the prompt, the images' hashes, the
raw output, the parsed record, schema problems, real token counts, timings, and the run metadata (model and digest,
Ollama version, prompt version and hash, context block hash, settings). Existing results are skipped, so an interrupted
run resumes. No model is downloaded: a model that is not installed is an error.

Usage (from the repository root):

    uv run python eval/experiments/table-descriptor-a1/describe.py --run a1-primary            # dry run
    uv run python eval/experiments/table-descriptor-a1/describe.py --run a1-primary --execute  # after approval
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from common import INPUTS, MODEL_ARMS, PROMPTS, RUNS, TABLES, dump, est_tokens, load, sha256

HERE = Path(__file__).resolve().parent
SCHEMA = load(HERE / "schema" / "descriptor.schema.json")
PROMPT_VERSION = "describe-v3"


def build(short: str, arm: str, version: str = PROMPT_VERSION) -> tuple[str, list[Path]]:
    """The prompt text and the image files for one table and arm."""
    folder = INPUTS / short
    manifest = load(folder / "manifest.json")
    template = (PROMPTS / f"{version}.md").read_text(encoding="utf-8")
    context, table, images = "", [], []
    for part in manifest["arms"][arm]["parts"]:
        if part["kind"] == "context":
            context = "CONTEXT (from the document)\n" + (folder / part["file"]).read_text(encoding="utf-8")
        elif part["kind"] == "images":
            table.append(part["label"])
            images += [folder / f for f in part["files"]]
        else:
            table.append(f"{part['label']}\n{(folder / part['file']).read_text(encoding='utf-8')}")
    return template.replace("{{CONTEXT}}", context).replace("{{TABLE}}", "\n\n".join(table)), images


def problems(value: Any, schema: dict, path: str = "$") -> list[str]:
    """A minimal JSON-schema check (types, required, enum, additionalProperties): enough for this one schema."""
    t = schema.get("type")
    kinds = {"object": dict, "array": list, "string": str, "boolean": bool}
    if t and not isinstance(value, kinds[t]):
        return [f"{path}: expected {t}"]
    out = []
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{path}: {value!r} not in {schema['enum']}")
    if t == "object":
        out += [f"{path}: missing {k}" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            out += [f"{path}: unexpected {k}" for k in value if k not in schema.get("properties", {})]
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                out += problems(value[k], sub, f"{path}.{k}")
    if t == "array":
        for i, item in enumerate(value):
            out += problems(item, schema["items"], f"{path}[{i}]")
    return out


def ollama(url: str, path: str, payload: dict | None, timeout: int) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(f"{url}{path}", data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--tables", nargs="+", default=list(TABLES))
    ap.add_argument("--arms", nargs="+", default=list(MODEL_ARMS))
    ap.add_argument("--reps", nargs="+", type=int, default=[0], help="repetition indices (r0 is the primary run)")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default="qwen3.6:35b-a3b")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--num-ctx", type=int, default=131072)
    ap.add_argument("--num-predict", type=int, default=8192)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument(
        "--prompt-version", default=PROMPT_VERSION, help="prompt file name in prompts/ (validation variants)"
    )
    ap.add_argument("--prose", action="store_true", help="no structured-output constraint: the output is prose only")
    ap.add_argument("--execute", action="store_true", help="call the local model (otherwise a dry run)")
    args = ap.parse_args()
    if urlparse(args.url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit("describe.py only talks to a local Ollama")
    run = RUNS / args.run
    options = {
        "temperature": args.temperature,
        "seed": args.seed,
        "num_ctx": args.num_ctx,
        "num_predict": args.num_predict,
    }
    prompt_file = PROMPTS / f"{args.prompt_version}.md"
    meta: dict[str, Any] = {
        "prompt_version": args.prompt_version,
        "structured_output": not args.prose,
        "prompt_sha256": sha256(prompt_file.read_bytes()),
        "schema_sha256": None if args.prose else sha256((HERE / "schema" / "descriptor.schema.json").read_bytes()),
        "model": args.model,
        "options": options,
        "think": False,
    }
    if args.execute:
        tags = {m["name"]: m for m in ollama(args.url, "/api/tags", None, 30)["models"]}
        if args.model not in tags:
            raise SystemExit(f"{args.model} is not installed; A1 does not download models")
        meta["model_digest"] = tags[args.model]["digest"]
        meta["ollama_version"] = ollama(args.url, "/api/version", None, 30)["version"]
    total = 0
    for short in args.tables:
        for arm in args.arms:
            prompt, images = build(short, arm, args.prompt_version)
            img_tokens = sum(load(INPUTS / short / "manifest.json")["files"][p.name]["est_tokens"] for p in images)
            total += est_tokens(prompt) + img_tokens
            if not args.execute:
                dump(
                    run / "requests" / f"{short}-{arm}.json",
                    {
                        **meta,
                        "table": short,
                        "arm": arm,
                        "prompt": prompt,
                        "images": [p.name for p in images],
                        "est_tokens_in": est_tokens(prompt) + img_tokens,
                    },
                )
                continue
            for k in args.reps:
                out = run / short / arm / f"r{k}.json"
                if out.exists():
                    print(f"skip {out}")
                    continue
                message: dict[str, Any] = {"role": "user", "content": prompt}
                if images:
                    message["images"] = [base64.b64encode(p.read_bytes()).decode("ascii") for p in images]
                payload = {
                    "model": args.model,
                    "messages": [message],
                    "stream": False,
                    "think": False,
                    "options": options,
                }
                if not args.prose:
                    payload["format"] = SCHEMA
                started = time.time()
                result = ollama(args.url, "/api/chat", payload, args.timeout)
                content = result.get("message", {}).get("content", "")
                if args.prose:
                    record, errors = {"description": content}, []
                else:
                    try:
                        record = json.loads(content)
                        errors = problems(record, SCHEMA)
                    except json.JSONDecodeError as error:
                        record, errors = None, [f"not JSON: {error}"]
                dump(
                    out,
                    {
                        **meta,
                        "table": short,
                        "arm": arm,
                        "rep": k,
                        "context_sha256": sha256((INPUTS / short / "context.txt").read_bytes()),
                        "prompt": prompt,
                        "images": [{"file": p.name, "sha256": sha256(p.read_bytes())} for p in images],
                        "raw": content,
                        "record": record,
                        "schema_problems": errors,
                        "tokens_in": result.get("prompt_eval_count"),
                        "tokens_out": result.get("eval_count"),
                        "done_reason": result.get("done_reason"),
                        "seconds": round(time.time() - started, 1),
                        "load_seconds": round((result.get("load_duration") or 0) / 1e9, 1),
                        "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                    },
                )
                print(
                    f"{short} {arm} r{k}: {result.get('prompt_eval_count')} in, {result.get('eval_count')} out, "
                    f"{time.time() - started:.0f}s, {len(errors)} schema problem(s)"
                )
    if not args.execute:
        print(
            f"dry run: {len(args.tables) * len(args.arms)} request(s) written to {(run / 'requests')}; "
            f"about {total:,} input tokens per repetition (estimate); nothing was called"
        )


if __name__ == "__main__":
    main()
