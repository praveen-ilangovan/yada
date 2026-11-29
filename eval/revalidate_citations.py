"""Revalidate recorded final answers' citations with the current extraction (``yada.agent.final``), against their
sessions' stored logs, without rerunning anything or changing the logs or the results.

For each run and question: the session (``session_id`` in ``results/<run>/<question>/session.json``) is read from the
data directory's database; its final answer, exactly as recorded, is extracted and validated as the harness does now
(the keys shown in the session; a key resolves when it names an FEU or block shown, whose entity can be described);
each resolved key is described as ``run_benchmark.py`` records sources. Writes ``OUT/<run>/<question>.json``:
``citations``, ``sources``, ``validation``, ``warnings``, and the recorded ones (``recorded``) for comparison. Prints a
summary of what changed.

    YADA_DATA_DIR=DIR uv run python eval/revalidate_citations.py --out OUT RUN [RUN ...]
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

RESULTS = Path(__file__).resolve().parent / "corpus" / "benchmark" / "results"


def revalidate(session_id: str) -> dict[str, Any]:
    from yada.agent import create_toolbox, final
    from yada.agent.refs import RefKind
    from yada.agent.toolbox import ToolError
    from yada.ids import SessionId
    from yada.services.session_service import create_session_service
    from yada.settings import Settings

    settings = Settings()
    history = create_session_service(settings).history(SessionId(session_id))
    toolbox = create_toolbox(settings, history.session.collection_id)
    refs = history.references
    finished = history.turns[-1].finished
    assert finished is not None, f"{session_id}: no final answer"

    def unresolved(key: str) -> str | None:  # as the harness (``Harness.unresolved``)
        ref = refs.get(key)
        if ref is None or ref.kind is not RefKind.PASSAGE:
            return f"{key} was never shown in this session"
        try:
            toolbox.describe(ref)
        except ToolError as error:
            return f"{key} could not be resolved: {error}"
        return None

    def described(key: str) -> dict[str, Any]:  # as ``run_benchmark.export`` records a source
        ref = refs.get(key)
        assert ref is not None
        d = toolbox.describe(ref)
        return {
            "key": key,
            "label": d.label,
            "document_id": d.document_id,
            "block_ids": list(d.block_ids),
            "pages": [p + 1 for p in d.pages],
            "unit_id": d.unit_id,
        }

    cited = final.citations(finished.answer)
    checked = final.check(cited.citations, unresolved, cited.reported, refs.keys(RefKind.PASSAGE))
    return {
        "session_id": session_id,
        "citations": list(cited.citations),
        "sources": [described(key) for key in checked.sources],
        "validation": checked.validation.value,
        "warnings": list(checked.warnings),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("runs", nargs="+")
    options = parser.parse_args()
    for run in options.runs:
        for path in sorted((RESULTS / run).glob("*/session.json")):
            recorded = json.loads(path.read_text())
            revised = revalidate(recorded["session_id"])
            revised["recorded"] = {
                "citations": recorded["citations"],
                "sources": [s["key"] for s in recorded["sources"]],
                "validation": recorded["validation"],
                "warnings": recorded["warnings"],
            }
            target = options.out / run / f"{path.parent.name}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(revised, indent=1, ensure_ascii=False) + "\n")
            before, after = revised["recorded"], revised
            if (before["sources"], before["validation"], before["warnings"]) != (
                [s["key"] for s in after["sources"]],
                after["validation"],
                after["warnings"],
            ):
                print(
                    f"{run} {path.parent.name}: sources {len(before['sources'])} -> {len(after['sources'])}, "
                    f"{before['validation']} -> {after['validation']}, warnings {len(before['warnings'])} -> "
                    f"{len(after['warnings'])}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
