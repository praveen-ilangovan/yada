"""Experiment 017: the collections, the RLM ``context`` of each question, and the new question's ground truth.

    uv run python eval/experiments/laboratory/exp-017/build.py

**Collections** (``laboratory/collections/``, kept locally: the benchmark editions are not distributed):
- ``exp017-rfc9110``: the benchmark's RFC 9110 PDF, copied and checked against the benchmark manifest's SHA-256;
- reused, unchanged: ``exp013-war-and-peace`` (Experiments 013 to 016) and ``payments-r1000-with-context`` (Experiment
  006), each checked against its recorded digest.

**The RLM ``context``** (``context_for``), the same source the investigator reads in ``/documents``:
- one document: one string, as in Experiment 016;
- several documents (the register and its context file): a dict from file name to text, which the reference
  passes to ``REPLEnv`` as ``context_json``;
- a PDF's text: every page's ``get_text()``, in order, concatenated (PyMuPDF), as in Experiment 016;
- CSV and text files: their bytes, decoded as UTF-8.

Writes ``build.json``.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pymupdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BENCHMARK = ROOT / "eval" / "corpus" / "benchmark"
COLLECTIONS = ROOT / "laboratory" / "collections"
QUESTIONS = HERE / "questions.json"

# collection -> benchmark document IDs (copied from the benchmark) or None (an existing collection, reused)
BUILT = {"exp017-rfc9110": ["rfc9110"]}
REUSED = {
    "exp013-war-and-peace": {
        "tolstoy-war-and-peace-maude.pdf": "cb4e9d2b33682eb7106a8d2c2e39c40380e347f8cf526c26a5e5d41de22033b1"
    },
    "payments-r1000-with-context": None,  # digests from Experiment 006's build.json
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest() -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in json.loads((BENCHMARK / "manifest.json").read_text(encoding="utf-8"))}


def exp006_digests() -> dict[str, str]:
    build = json.loads((HERE.parent / "exp-006" / "build.json").read_text(encoding="utf-8"))
    return {name: entry["sha256"] for name, entry in build["files"].items()}


def files(collection: str) -> list[Path]:
    return sorted(p for p in (COLLECTIONS / collection).iterdir() if p.is_file())


def checked(collection: str) -> dict[str, str]:
    """The collection's files and their SHA-256, checked against the source digests."""
    found = {p.name: sha256(p) for p in files(collection)}
    if collection in BUILT:
        entries = manifest()
        expected = {entries[i]["filename"]: entries[i]["sha256"] for i in BUILT[collection]}
    elif collection == "payments-r1000-with-context":
        expected = exp006_digests()
    else:
        expected = REUSED[collection] or {}
    assert found == expected, f"{collection}: {found} is not {expected}"
    return found


def build_collections() -> dict[str, dict[str, str]]:
    entries = manifest()
    for collection, documents in BUILT.items():
        target = COLLECTIONS / collection
        target.mkdir(parents=True, exist_ok=True)
        for document in documents:
            source = BENCHMARK / "files" / entries[document]["filename"]
            if not (target / source.name).exists():
                shutil.copyfile(source, target / source.name)
    return {c: checked(c) for c in [*BUILT, *REUSED]}


def text_of(path: Path) -> str:
    if path.suffix == ".pdf":
        with pymupdf.open(path) as pdf:
            return "".join(page.get_text() for page in pdf)
    return path.read_text(encoding="utf-8")


def context_for(collection: str) -> str | dict[str, str]:
    """The RLM ``context`` for a collection: one document's text, or {file name: text} for several."""
    texts = {p.name: text_of(p) for p in files(collection)}
    return next(iter(texts.values())) if len(texts) == 1 else texts


def context_digest(context: str | dict[str, str]) -> dict[str, Any]:
    if isinstance(context, str):
        return {"type": "str", "chars": len(context), "sha256": hashlib.sha256(context.encode()).hexdigest()}
    return {"type": "dict", "files": {k: {"chars": len(v), "sha256": hashlib.sha256(v.encode()).hexdigest()}
                                      for k, v in context.items()}}  # fmt: skip


def main() -> None:
    collections = build_collections()
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    contexts = {}
    for question in questions:
        if question["collection"] not in contexts:
            contexts[question["collection"]] = context_digest(context_for(question["collection"]))
    record = {"collections": collections, "contexts": contexts}
    (HERE / "build.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record, indent=1))


if __name__ == "__main__":
    main()
