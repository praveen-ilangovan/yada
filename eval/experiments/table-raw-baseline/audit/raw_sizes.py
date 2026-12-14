"""Sizes of table blocks exactly as YADA's parsers and content readers return them (read-only, no model called).

Reads the extractions Track B1 saved with YADA's production parsers (``table-access-b1/results/run-002/extractions``)
and writes ``raw_sizes.json``: for every table block, its characters and an estimated token count. The estimate is the
one calibrated in discovery-001, ``(digits + other / 4) * 1.3``; actual counts come from Ollama at freeze.

Usage: ``python3 eval/experiments/table-raw-baseline/audit/raw_sizes.py``
"""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTRACTIONS = HERE.parents[1] / "table-access-b1" / "results" / "run-002" / "extractions"
LIMIT = 2048  # YADA's embedding_max_input_tokens (num_ctx)


def estimate(text: str) -> int:
    digits = sum(c.isdigit() for c in text)
    return round((digits + (len(text) - digits) / 4) * 1.3)


def main() -> None:
    out = []
    for path in sorted(EXTRACTIONS.glob("*.json")):
        data = json.loads(path.read_text())
        for block in data["blocks"]:
            if block["type"] != "table":
                continue
            content = block["content"]
            preview = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", content)).strip()[:60]
            tokens = estimate(content)
            out.append(
                {
                    "extraction": path.stem,
                    "parser": data["provenance"]["parser"],
                    "block": block["index"],
                    "pages": block["pages"],
                    "chars": len(content),
                    "est_tokens": tokens,
                    "fits_2048": tokens <= LIMIT,
                    "preview": preview,
                }
            )
    (HERE / "raw_sizes.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for parser in ("markdown", "docx", "pdf"):
        rows = [r for r in out if r["parser"] == parser]
        fit = sum(r["fits_2048"] for r in rows)
        sizes = sorted(r["est_tokens"] for r in rows)
        print(f"{parser}: {len(rows)} tables, {fit} fit 2048 by estimate, est. {sizes[0]}-{sizes[-1]} tokens")


if __name__ == "__main__":
    main()
