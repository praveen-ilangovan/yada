"""Descriptor condition: the eight BERT tables' descriptions, by the approved validation-011 method, unchanged.

Validation 011 (``table-descriptor-a1/runs/validation-011``) is the descriptor baseline: prompt describe-v4, input
assembled by its ``assemble`` (document metadata, section path, the containing section's blocks in canonical order,
the target table rendered from its PDF regions at 150 dpi with an ``[img]`` placeholder at its position), model
``qwen3.6:35b-a3b`` with its options (temperature 0, seed 0, ``num_ctx`` 131072, ``num_predict`` 8192, no thinking).
This script imports that runner's ``assemble`` and validation 009's helpers and calls them as validation 011 does; the
only difference is how the target block is chosen: validation 011 matched Experiment 02's transcriptions, which exist
for five of the eight tables (BT1, BT2, BT3, BT6, BT8); here each table is chosen by its block index in the parsed
document (the indices validation 011 recorded for those five, checked below).

Writes ``T<n>/record.json`` (prompt, images' hashes, description, tokens, settings) and ``T<n>/table-<k>.png``, and
``reproduction.json``: for the five tables validation 011 described, whether this run's prompt, images and description
are identical to validation 011's. Validation 011's descriptions are used for those five (the approved baseline); this
run's for T4, T5 and T7 (``descriptions.json``).

Usage (from the repository root): uv run python eval/experiments/table-raw-baseline/descriptor/generate.py
"""

import base64
import datetime as dt
import importlib.util
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parents[1]
V11 = EXPERIMENTS / "table-descriptor-a1" / "runs" / "validation-011"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


v11 = load("validation011", V11 / "run.py")  # puts A1, B1 and validation 009 on sys.path, imports them
v9, b1 = v11.v9, v11.b1
from common import sha256  # noqa: E402  (A1)
from describe import ollama  # noqa: E402  (A1)

# Table n of the paper -> its block index in the parsed document; the validation-011 id where one exists.
TABLES = {
    1: (57, "BT1"),
    2: (67, "BT2"),
    3: (68, "BT3"),
    4: (73, None),
    5: (82, None),
    6: (100, "BT6"),
    7: (101, None),
    8: (235, "BT8"),
}


def main() -> None:
    fmt, path, _ = b1.EXP02_SOURCES["bert"]
    template = (v9.A1 / "prompts" / "describe-v4.md").read_text(encoding="utf-8")
    digest = {m["name"]: m["digest"] for m in ollama(v9.URL, "/api/tags", None, 30)["models"]}[v9.MODEL]
    version = ollama(v9.URL, "/api/version", None, 30)["version"]
    blocks, meta = v9.parse(path, fmt)
    reproduction, descriptions = {}, {}
    for n, (index, vid) in TABLES.items():
        out = HERE / f"T{n}"
        out.mkdir(parents=True, exist_ok=True)
        t = blocks[index]
        if t["type"] != "table":
            sys.exit(f"T{n}: block {index} is a {t['type']}, not a table")
        if vid is not None:
            picked = v9.pick(blocks, fmt, vid)
            if picked["index"] != index:
                sys.exit(f"T{n}: validation 011 would pick block {picked['index']}, not {index}")
        ctx, seq, images, span = v11.assemble(blocks, meta, t, fmt, path)
        prompt = template.replace("{{CONTEXT}}", ctx).replace("{{TABLE}}", seq)
        assert prompt.count("[img") == prompt.count("[img]") == len(images), n
        record_path = out / "record.json"
        if record_path.exists():
            rec = json.loads(record_path.read_text())
        else:
            for k, png in enumerate(images):
                (out / f"table-{k + 1}.png").write_bytes(png)
            msg = {"role": "user", "content": prompt, "images": [base64.b64encode(p).decode() for p in images]}
            start = time.time()
            r = ollama(
                v9.URL,
                "/api/chat",
                {"model": v9.MODEL, "messages": [msg], "stream": False, "think": False, "options": v9.OPTIONS},
                3600,
            )
            rec = {
                "table": n,
                "validation_011_id": vid,
                "document": path.name,
                "format": fmt,
                "table_block": index,
                "section_blocks": span,
                "regions": t["loc"].get("regions"),
                "images": [sha256(p) for p in images],
                "prompt_chars": len(prompt),
                "prompt_version": "describe-v4",
                "prompt_sha256": sha256(prompt),
                "image_placement": "[img] placeholder at the target position",
                "model": v9.MODEL,
                "model_digest": digest,
                "ollama_version": version,
                "options": v9.OPTIONS,
                "think": False,
                "prompt": prompt,
                "description": r["message"]["content"],
                "tokens_in": r.get("prompt_eval_count"),
                "tokens_out": r.get("eval_count"),
                "done_reason": r.get("done_reason"),
                "seconds": round(time.time() - start, 1),
                "timestamp": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            }
            record_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"T{n}: {rec['tokens_in']} in, {rec['tokens_out']} out, {rec['seconds']} s, {rec['done_reason']}")
        if vid is not None:
            old = json.loads((V11 / "inputs" / vid / "record.json").read_text())
            reproduction[f"T{n}"] = {
                "validation_011_id": vid,
                "prompt_identical": old["prompt_sha256"] == rec["prompt_sha256"],
                "images_identical": old["images"] == rec["images"],
                "model_digest_identical": old["model_digest"] == rec["model_digest"],
                "description_identical": old["description"] == rec["description"],
                "description_chars": [len(old["description"]), len(rec["description"])],
            }
            descriptions[f"T{n}"] = {"source": f"validation-011/{vid}", "description": old["description"]}
        else:
            descriptions[f"T{n}"] = {"source": f"descriptor/T{n} (this run)", "description": rec["description"]}
    (HERE / "reproduction.json").write_text(json.dumps(reproduction, indent=1) + "\n")
    (HERE / "descriptions.json").write_text(json.dumps(descriptions, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(reproduction, indent=1))


if __name__ == "__main__":
    main()
