"""Inspect Fundamental Embedding Units (FEUs) over the Markdown, DOCX and PDF corpora.

Every document is ingested and parsed into a fresh temporary database (PDF from the research's
stored region predictions unless ``--model``), then its FEUs are built for each token budget
(256 and 512 by default) with ``UnitService``. Writes:

- ``eval/reports/units-inspection.md``: per format and budget, unit counts and kinds, token
  distributions, how headings are placed, why units end (what follows them), coverage of the
  blocks, and the validation results;
- ``eval/reports/units/<budget>/<format>/<document>.md``: every unit of every document, with its
  kind, token count, source blocks and text.

Validation (failures are listed and make the script exit 1):

1. **Provenance:** each unit's spans, cut from their blocks' projected text and joined with
   ``BLOCK_SEPARATOR``, give its text exactly; spans follow reading order.
2. **Exactly once:** every section heading and body block with text is tiled by its spans: in
   units, in order, with only whitespace left out between pieces (so a heading is never repeated).
3. **Section boundaries:** a unit's headings come first and are its scope's ancestry (in
   ``section_ids``, in order); its body blocks are all directly in its scope.
4. **Budget:** every unit's ``tokens`` is its text's count, within the budget.
5. **Identity:** each unit's ``document_id`` is its document's; positions run 0, 1, 2, ... in
   document order; IDs are unique across the whole corpus and identical when the units are built
   again.
6. **Pages** (independent of the projection's offsets): PDF spans are on the pages of their
   block's ``fragments``, within its ``start_page``-``end_page``, and a whole block's span is on
   exactly its non-empty fragments' pages; Markdown and DOCX spans have none.

    uv run python eval/inspect_units.py [--model] [--budgets 512 256]
"""

import argparse
import itertools
import os
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from alembic import command
from alembic.config import Config
from evaluate_pdf_reconciliation import corpus as pdf_corpus
from evaluate_pdf_reconciliation import model_detector, research_layout
from evaluate_traversal import Fixed

from yada.database import create_db_engine
from yada.ids import BlockId
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import DocumentParser, ParsedDocument, create_parser
from yada.projection import PROJECTED, create_text_projector
from yada.providers.parsers.pdf import PdfSourceExtractor
from yada.providers.parsers.pdf.canonical import build_document_tree, to_parsed_blocks
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import discover_sections
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import DocumentService
from yada.services.unit_service import UnitService
from yada.settings import PROJECT_ROOT, Settings
from yada.units import BLOCK_SEPARATOR, DEFAULT_BUDGET, EmbeddingUnit, UnitKind, approximate_tokens

EVAL = Path(__file__).resolve().parent
REPORTS = EVAL / "reports"
UNITS = REPORTS / "units"
TINY = 32  # tokens: a unit this small rarely carries enough meaning on its own
EXAMPLES = 5
FORMATS = {FileType.MD: "markdown", FileType.DOCX: "docx", FileType.PDF: "pdf"}


@dataclass
class Stats:
    documents: int = 0
    units: list[EmbeddingUnit] = field(default_factory=list)
    shapes: Counter[str] = field(default_factory=Counter)  # how units hold headings and pieces
    endings: Counter[str] = field(default_factory=Counter)  # what follows each unit
    blocks: Counter[str] = field(default_factory=Counter)  # block coverage, by category
    examples: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    pages: Counter[int] = field(default_factory=Counter)  # PDF units by how many pages they are on
    failures: list[str] = field(default_factory=list)

    def example(self, kind: str, text: str) -> None:
        if len(self.examples[kind]) < EXAMPLES:
            self.examples[kind].append(text)


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--model", action="store_true", help="run PP-DocLayoutV3 instead of the stored regions")
    arguments.add_argument("--budgets", type=int, nargs="+", default=[DEFAULT_BUDGET], help="token budgets to compare")
    options = arguments.parse_args()

    data = Path(tempfile.mkdtemp(prefix="yada-units-"))
    url = f"sqlite:///{data / 'yada.db'}"
    os.environ["YADA_DATABASE_URL"] = url  # the migrations read YADA's settings
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=url, data_dir=data))
    repository, block_repository = DocumentRepository(engine), BlockRepository(engine)
    storage = LocalDocumentStorage(data / "documents")

    stats: dict[tuple[FileType, int], Stats] = defaultdict(Stats)
    seen_ids: dict[int, dict[str, str]] = defaultdict(dict)  # budget -> unit ID -> where it was first seen
    for key, path, file_type, parser in documents(options.model):
        service = DocumentService(repository, block_repository, storage, lambda _, p=parser: p)
        document_id = service.ingest(str(path), SourceType.FILE)
        service.parse(document_id)
        projector = create_text_projector(file_type)
        walked = [
            (block, projector.project(block, content) if content.data is not None else None)
            for block, content in service.walk_content(document_id, PROJECTED)
        ]
        counts: list[str] = []
        for budget in options.budgets:
            units_service = UnitService(service, UnitRepository(engine), budget)  # built, not stored: any budget
            units = units_service.build(document_id)
            counts.append(f"{len(units)} at {budget}")
            entry = stats[file_type, budget]
            entry.documents += 1
            inspect(key, walked, units, budget, entry)
            check_identity(key, document_id, units, units_service.build(document_id), seen_ids[budget], entry)
            check_pages(key, file_type, walked, units, entry)
            write_document(key, file_type, budget, walked, units)
        print(f"{key}: {len(walked):,} blocks; units: {', '.join(counts)}", flush=True)
    failed = write_summary(stats, options.budgets)
    print(f"wrote {REPORTS / 'units-inspection.md'}")
    return 1 if failed else 0


def documents(model: bool) -> list[tuple[str, Path, FileType, DocumentParser]]:
    found: list[tuple[str, Path, FileType, DocumentParser]] = []
    for directory, file_type in (("markdown", FileType.MD), ("docx", FileType.DOCX)):
        for path in sorted((EVAL / "corpus" / directory / "files").iterdir()):
            found.append((f"{directory}/{path.name}", path, file_type, create_parser(file_type)))
    detector = model_detector() if model else None
    for key, name, path in pdf_corpus():
        if not path.exists():
            continue
        with path.open("rb") as file:
            source = PdfSourceExtractor().extract(file)
        if detector is None:
            layout = research_layout(name, source)
        else:
            with path.open("rb") as file:
                layout = detector.detect(file)
        reconciled = reconcile(source, layout)
        tree = build_document_tree(source, reconciled, discover_sections(source, reconciled))
        found.append((key, path, FileType.PDF, Fixed(ParsedDocument({}, to_parsed_blocks(tree)))))
    return found


def inspect(
    key: str, walked: list[tuple[Block, str | None]], units: list[EmbeddingUnit], budget: int, stats: Stats
) -> None:
    texts = {block.id: text for block, text in walked}
    by_id = {block.id: block for block, _ in walked}
    order = {block.id: index for index, (block, _) in enumerate(walked)}
    stats.units.extend(units)
    fail = stats.failures.append

    covered: dict[BlockId, list[tuple[int, int]]] = defaultdict(list)
    previous = (-1, -1)
    for number, unit in enumerate(units):
        where = f"{key} unit {number}"
        # 1. Provenance.
        if BLOCK_SEPARATOR.join((texts[s.block_id] or "")[s.start : s.end] for s in unit.spans) != unit.text:
            fail(f"{where}: spans do not rebuild its text")
        for span in unit.spans:
            position = (order[span.block_id], span.start)
            if position <= previous:
                fail(f"{where}: spans go backwards in reading order")
            previous = position
            covered[span.block_id].append((span.start, span.end))
        # 3. Section boundaries.
        kinds = [by_id[s.block_id].type for s in unit.spans]
        headings = [s.block_id for s in unit.spans if by_id[s.block_id].type is BlockType.SECTION]
        scope = unit.section_ids[-1] if unit.section_ids else None
        if kinds != sorted(kinds, key=lambda t: t is not BlockType.SECTION):
            fail(f"{where}: a heading follows body text")
        if [h for h in unit.section_ids if h in headings] != headings:
            fail(f"{where}: its headings are not its scope's ancestry, in order")
        if any(by_id[s.block_id].parent_id != scope for s in unit.spans if by_id[s.block_id].type is BlockType.BODY):
            fail(f"{where}: body text from outside its scope")
        # 4. Budget.
        if unit.tokens != approximate_tokens(unit.text) or unit.tokens > budget:
            fail(f"{where}: {unit.tokens} tokens, over the {budget} budget or miscounted")

        partial = [s for s in unit.spans if (s.start, s.end) != (0, len(texts[s.block_id] or ""))]
        if kinds and all(k is BlockType.SECTION for k in kinds):
            stats.shapes["heading only"] += 1
            stats.example("heading only", f"`{key}` {excerpt(unit.text)}")
        elif kinds and kinds[0] is BlockType.SECTION:
            stats.shapes["starts with its heading"] += 1
        else:
            stats.shapes["no heading (more of a section, or before any heading)"] += 1
        if len(headings) > 1:
            stats.shapes["leads in from a heading with no content (2+ headings)"] += 1
            stats.example("lead-in", f"`{key}` {excerpt(unit.text)}")
        if partial and len(unit.spans) > 1:
            stats.shapes["holds a split piece packed with other content"] += 1
            stats.example("packed piece", f"`{key}` {excerpt(unit.text)}")
        if unit.tokens < TINY and number % 5 == 0:
            stats.example("tiny", f"`{key}` ({unit.tokens} tok) {excerpt(unit.text)}")

    # 2. Exactly once, and coverage.
    for block, text in walked:
        if block.type in (BlockType.SECTION, BlockType.BODY):
            spans = sorted(covered.get(block.id, []))
            if not (text or "").strip():
                stats.blocks[f"{block.type.value}: no text"] += 1
                if spans:
                    fail(f"{key}: {block.type.value} {block.id} has no text but is in a unit")
                continue
            if not spans:
                fail(f"{key}: {block.type.value} {block.id} is in no unit")
                continue
            between = [text[: spans[0][0]], *(text[e:s] for (_, e), (s, _) in itertools.pairwise(spans))]
            if "".join([*between, text[spans[-1][1] :]]).strip() or any(
                s < e0 for (_, e0), (s, _) in itertools.pairwise(spans)
            ):
                fail(f"{key}: {block.type.value} {block.id} is not covered exactly once")
            label = "whole" if len(spans) == 1 else "split"
            stats.blocks[f"{block.type.value}: {label}"] += 1
            if label == "split" and block.type is BlockType.BODY:
                sizes = ", ".join(str(approximate_tokens((text or "")[s:e])) for s, e in spans)
                stats.example("split", f"`{key}` {len(spans)} pieces ({sizes} tok) {excerpt(text or '')}")
        else:
            stats.blocks[f"not projected: {block.type.value}"] += 1

    # Why each unit ends: what follows it in reading order (blocks with no text aside).
    blocks = [block for block, text in walked if text is None or text.strip()]
    position = {block.id: index for index, block in enumerate(blocks)}
    for unit in units:
        last = unit.spans[-1]
        if last.end != len(texts[last.block_id] or ""):
            stats.endings["budget full, inside a block"] += 1
            continue
        index = position[last.block_id] + 1
        following = blocks[index] if index < len(blocks) else None
        if following is None:
            reason = "end of document"
        elif following.type is BlockType.SECTION:
            reason = "next block starts a section"
        elif following.type is not BlockType.BODY or texts[following.id] is None:
            reason = f"next block is not projected ({following.type.value})"
        else:
            reason = "budget full, between blocks"
        stats.endings[reason] += 1


def check_identity(
    key: str,
    document_id: str,
    units: list[EmbeddingUnit],
    again: list[EmbeddingUnit],
    seen: dict[str, str],
    stats: Stats,
) -> None:
    """5. Identity."""
    if [unit.position for unit in units] != list(range(len(units))):
        stats.failures.append(f"{key}: positions are not 0, 1, 2, ... in document order")
    if any(unit.document_id != document_id for unit in units):
        stats.failures.append(f"{key}: a unit names another document")
    if [unit.id for unit in again] != [unit.id for unit in units]:
        stats.failures.append(f"{key}: unit IDs change when the units are built again")
    for unit in units:
        if unit.id in seen:
            stats.failures.append(f"{key} unit {unit.position}: ID {unit.id} is also {seen[unit.id]}'s")
        seen[unit.id] = f"{key} unit {unit.position}"


def check_pages(
    key: str, file_type: FileType, walked: list[tuple[Block, str | None]], units: list[EmbeddingUnit], stats: Stats
) -> None:
    """6. Pages, against the blocks' stored source locations."""
    blocks = {block.id: block for block, _ in walked}
    lengths = {block.id: len(text or "") for block, text in walked}
    for unit in units:
        where = f"{key} unit {unit.position}"
        if file_type is not FileType.PDF:
            if unit.pages:
                stats.failures.append(f"{where}: pages for a format without pages")
            continue
        stats.pages[len(unit.pages)] += 1
        for span in unit.spans:
            location = blocks[span.block_id].source_location
            fragments = [f for f in location.get("fragments", []) if f[3] > f[2]]
            allowed = list(dict.fromkeys(f[0] for f in fragments))
            if not span.pages or not set(span.pages) <= set(allowed):
                stats.failures.append(f"{where}: span pages {span.pages} are not its fragments' {allowed}")
            if not all(location["start_page"] <= page <= location["end_page"] for page in span.pages):
                stats.failures.append(f"{where}: span pages {span.pages} outside the block's page range")
            if (span.start, span.end) == (0, lengths[span.block_id]) and list(span.pages) != allowed:
                stats.failures.append(f"{where}: whole-block span pages {span.pages}, fragments say {allowed}")


def write_document(
    key: str, file_type: FileType, budget: int, walked: list[tuple[Block, str | None]], units: list[EmbeddingUnit]
) -> None:
    types = {block.id: block.type.value for block, _ in walked}
    lengths = {block.id: len(text or "") for block, text in walked}
    path = UNITS / str(budget) / FORMATS[file_type] / f"{Path(key).stem}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {key}: FEUs at {budget} tokens", "", f"{len(units)} units from {len(walked)} blocks.", ""]
    for unit in units:
        sources = ", ".join(
            f"{types[s.block_id]} `{s.block_id}`"
            + ("" if (s.start, s.end) == (0, lengths[s.block_id]) else f" [{s.start}:{s.end}]")
            for s in unit.spans
        )
        scope = f"`{unit.section_ids[-1]}` (depth {len(unit.section_ids)})" if unit.section_ids else "top level"
        pages = f" Pages (0-based) {', '.join(map(str, unit.pages))}." if unit.pages else ""
        lines += [f"## Unit {unit.position} · {unit.kind.value} · {unit.tokens} tokens", ""]
        lines += [f"ID `{unit.id}`. Scope {scope}.{pages} From {sources}.", "", "~~~~text", unit.text, "~~~~", ""]
    path.write_text("\n".join(lines))


def write_summary(stats: dict[tuple[FileType, int], Stats], budgets: list[int]) -> bool:
    lines = [
        "# FEU inspection",
        "",
        "Generated by `eval/inspect_units.py`. Tokens are `approximate_tokens` (characters / 4) of the unit's",
        f"text, which is what is embedded. A unit under {TINY} tokens is counted as tiny.",
        "",
    ]
    failed = False
    for file_type, name in FORMATS.items():
        lines += [f"## {name}", ""]
        rows: dict[str, list[str]] = defaultdict(list)
        for budget in budgets:
            entry = stats[file_type, budget]
            tokens = sorted(unit.tokens for unit in entry.units) or [0]
            kinds = Counter(unit.kind for unit in entry.units)
            count = len(entry.units)
            q = statistics.quantiles(tokens, n=10) if len(tokens) > 1 else [tokens[0]] * 9
            rows["documents"].append(str(entry.documents))
            rows["units"].append(f"{count:,}")
            for kind in UnitKind:
                rows[f"kind: {kind.value}"].append(f"{kinds[kind]:,} ({percent(kinds[kind], count)})")
            for shape, number in sorted(entry.shapes.items()):
                rows[f"units: {shape}"].append(f"{number:,} ({percent(number, count)})")
            tiny = sum(1 for t in tokens if t < TINY)
            rows[f"tiny units (< {TINY} tokens)"].append(f"{tiny:,} ({percent(tiny, count)})")
            rows["tokens: p10 / median / p90 / max"].append(
                f"{q[0]:.0f} / {statistics.median(tokens):.0f} / {q[8]:.0f} / {tokens[-1]}"
            )
            rows["median budget use"].append(f"{statistics.median(tokens) / budget:.0%}")
            texts = Counter(u.text for u in entry.units)
            duplicates = sum(n for n in texts.values() if n > 1)
            rows["units whose text is not unique"].append(f"{duplicates:,} ({percent(duplicates, count)})")
            for reason, number in sorted(entry.endings.items()):
                rows[f"ends: {reason}"].append(f"{number:,}")
            if entry.pages:
                rows["PDF units on 1 / 2 / 3+ pages"].append(
                    f"{entry.pages[1]:,} / {entry.pages[2]:,} / {sum(n for k, n in entry.pages.items() if k >= 3):,}"
                )
            for category, number in sorted(entry.blocks.items()):
                rows[f"blocks: {category}"].append(f"{number:,}")
            failed |= bool(entry.failures)
        lines += ["| | " + " | ".join(f"{b} tokens" for b in budgets) + " |", "|---|" + "---|" * len(budgets)]
        for label, values in rows.items():
            values += ["0"] * (len(budgets) - len(values))
            lines.append(f"| {label} | " + " | ".join(values) + " |")
        entry = stats[file_type, budgets[0]]
        for kind, title in (
            ("lead-in", "Units leading in from headings with no content"),
            ("packed piece", "Split pieces packed with other content"),
            ("heading only", "Heading-only units"),
            ("tiny", "Tiny units"),
            ("split", "Split blocks"),
        ):
            lines += ["", f"{title} at {budgets[0]} tokens (sample):", ""]
            lines += [f"- {example}" for example in entry.examples.get(kind, [])] or ["- none"]
        failures = [f for budget in budgets for f in stats[file_type, budget].failures]
        lines += ["", f"Validation: {'all checks passed' if not failures else f'{len(failures)} failures'}", ""]
        lines += [f"- {failure}" for failure in failures[:20]]
        lines.append("")
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "units-inspection.md").write_text("\n".join(lines))
    return failed


def percent(part: int, whole: int) -> str:
    return f"{part / whole:.0%}" if whole else "-"


def excerpt(text: str, width: int = 110) -> str:
    flat = " ".join(text.split()).replace("`", "'").replace("|", "\\|")
    return f"“{flat[:width]}{'…' if len(flat) > width else ''}”"


if __name__ == "__main__":
    sys.exit(main())
