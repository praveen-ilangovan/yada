"""The benchmark's evidence metric: a ground-truth passage counts as read only when a tool that reads the documents
showed it, and as glimpsed only when another tool showing the documents did; notes, coverage, metadata and events
are not document evidence."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType


def load() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "eval" / "benchmark_metrics.py"
    spec = importlib.util.spec_from_file_location("benchmark_metrics", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("benchmark_metrics", module)
    spec.loader.exec_module(module)
    return module


metrics = load()
TRUTH = Path(__file__).resolve().parents[1] / "eval" / "corpus" / "benchmark" / "ground_truth" / "W3.json"


def test_only_document_reads_count_as_read_and_notes_never_count() -> None:
    first, second, third = (item["quote"] for item in json.loads(TRUTH.read_text())["evidence"][:3])

    found = metrics.evidence(
        "W3",
        [
            {"name": "read_note", "result": f"read_note [N1]\n{first}"},  # the model's own writing
            {"name": "create_note", "result": second},
            {"name": "read_coverage", "result": third},
            {"name": "search_collection", "result": second},
            {"name": "read_section", "result": f"read_section [H2]\n{third}"},
            {"name": "read_page", "result": first, "failed": True},
        ],
    )

    ids = [item["id"] for item in json.loads(TRUTH.read_text())["evidence"][:3]]
    assert [found[i] for i in ids] == ["-", "glimpsed", "read"]
