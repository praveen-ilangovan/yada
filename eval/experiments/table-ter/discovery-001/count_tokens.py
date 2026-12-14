"""Counts the tokens of every proposed whole-table representation with YADA's configured embedding model.

The same call YADA's Ollama provider makes (``/api/embed``, ``truncate: false``, ``num_ctx`` = YADA's
``embedding_max_input_tokens``, no document instruction); only ``prompt_eval_count`` is kept and the vectors are
discarded. Nothing is stored or searched. Writes tokens.json.

Usage (from this folder, with Ollama running): python3 count_tokens.py
"""

import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TER = HERE.parent
URL, MODEL, NUM_CTX = "http://localhost:11434", "qwen3-embedding:0.6b", 2048  # YADA's defaults (settings.py)
FILES = ["D.txt", "E.txt", "captioned/D.txt", "captioned/E.txt"]


def call(path: str, body: dict | None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.loads(response.read())


def main() -> None:
    counts = {}
    for tid in ["PGS", "T03", "T05"]:
        for name in FILES:
            path = TER / "representations" / tid / name
            if path.exists():
                text = path.read_text(encoding="utf-8")
                body = {"model": MODEL, "input": [text], "truncate": False, "options": {"num_ctx": NUM_CTX}}
                counts[f"{tid}/{name}"] = {"chars": len(text), "tokens": call("/api/embed", body)["prompt_eval_count"]}
    digest = next(m["digest"] for m in call("/api/tags", None)["models"] if m["name"] == MODEL)
    version = call("/api/version", None)["version"]
    setup = f"{MODEL} (digest {digest[:12]}), Ollama {version}, num_ctx {NUM_CTX}, truncate false"
    out = {"setup": setup, "num_ctx": NUM_CTX, "counts": counts}
    (HERE / "tokens.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
