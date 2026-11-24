"""Validate ``DocumentService.walk`` and ``get_block`` over the Markdown, DOCX and PDF corpora.

Every document is ingested and parsed into a fresh temporary database, then walked. Checks:

1. **Same structure as parsed:** the walk is the parser's tree in pre-order (each block, then
   its children), with the same depth, type and source location at every step; every
   stored block is walked exactly once.
2. **Reading order:** source locations never go backwards along the walk (Markdown lines,
   DOCX paragraphs of the body part, PDF pages), furniture apart (it is at the end).
3. **Nesting:** every child's source range lies inside its parent section's range; for PDF,
   every section's depth is E+'s.
4. **Lookup:** ``get_block`` returns each walked block unchanged.
5. **Subtrees:** ``walk_subtree`` of every section, every top-level block and the first 25 other
   blocks is exactly the run of the walk from that block up to the next block at its depth or above.
6. **Navigation:** ``NavigationService.next`` from the first block, and ``previous`` from the
   last, visit exactly the walk, forwards and backwards; for PDF, every non-section block is among
   ``blocks_on_page`` for each page in its range, and every page's blocks are in walk order.

PDF parsing uses the research's stored region predictions (identical results to a model run,
see ``eval/baselines/pdf-documents.json``) unless ``--model`` is given.

    uv run python eval/evaluate_traversal.py [--model]
"""

import argparse
import io
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from evaluate_pdf_reconciliation import corpus as pdf_corpus
from evaluate_pdf_reconciliation import model_detector, research_layout

from yada.database import create_db_engine
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import DocumentParser, ParsedBlock, ParsedDocument, create_parser
from yada.providers.parsers.pdf import PdfSourceExtractor
from yada.providers.parsers.pdf.canonical import build_document_tree, to_parsed_blocks
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import PdfSections, discover_sections
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService
from yada.services.navigation_service import NavigationService
from yada.settings import PROJECT_ROOT, Settings

EVAL = Path(__file__).resolve().parent
EXAMPLES = 3


class Fixed:
    """A parser returning a document parsed beforehand (PDF with the research's regions)."""

    def __init__(self, parsed: ParsedDocument) -> None:
        self.parsed = parsed

    def parse(self, stream: Any, progress: Any = None) -> ParsedDocument:
        return self.parsed


def preorder(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[int, BlockType, dict[str, Any]]]:
    rows = []
    for block in blocks:
        rows.append((depth, block.type, block.source_location))
        rows.extend(preorder(block.children, depth + 1))
    return rows


def span(file_type: FileType, location: dict[str, Any]) -> tuple[Any, ...]:
    """The block's range as comparable start and end positions."""
    if file_type is FileType.MD:
        return (location["start_line"],), (location["end_line"],)
    if file_type is FileType.DOCX:
        return (location["part"], location["start_paragraph"]), (location["part"], location["end_paragraph"])
    return (location["start_page"],), (location["end_page"],)


def check(
    service: DocumentService, document_id: str, file_type: FileType, parsed: ParsedDocument, eplus: PdfSections | None
) -> tuple[list[str], int, float, int]:
    failures: list[str] = []
    started = time.perf_counter()
    walked = list(service.walk(document_id))
    seconds = time.perf_counter() - started

    depth: dict[str | None, int] = {None: -1}
    by_id: dict[str, Block] = {}
    for block in walked:
        if block.parent_id not in depth:
            failures.append(f"{block.id} walked before its parent")
            continue
        depth[block.id] = depth[block.parent_id] + 1
        by_id[block.id] = block
    expected = preorder(parsed.blocks)
    actual = [(depth.get(b.id), b.type, b.source_location) for b in walked]
    if actual != expected:
        first = next((i for i, (a, e) in enumerate(zip(actual, expected, strict=False)) if a != e), None)
        failures.append(
            f"walk differs from the parsed tree ({len(actual)} vs {len(expected)} blocks; first at {first})"
        )
    stored = len(service._blocks.list_for_document(document_id))
    if stored != len(walked) or len(by_id) != len(walked):
        failures.append(f"{stored} stored blocks, {len(walked)} walked, {len(by_id)} distinct")

    previous, backwards = None, []
    for block in walked:
        if block.type is BlockType.FURNITURE:
            continue
        start, _ = span(file_type, block.source_location)
        if file_type is FileType.DOCX and start[0] != "word/document.xml":
            continue
        if previous is not None and start < previous:
            backwards.append(block.id)
        previous = start
    if backwards:
        failures.append(f"reading order goes backwards at {len(backwards)} blocks (e.g. {backwards[:EXAMPLES]})")

    outside = []
    for block in walked:
        parent = by_id.get(block.parent_id) if block.parent_id else None
        if parent is None:
            continue
        if parent.type is not BlockType.SECTION:
            outside.append(f"{block.id} under a {parent.type.value}")
            continue
        (start, end), (parent_start, parent_end) = (
            span(file_type, block.source_location),
            span(file_type, parent.source_location),
        )
        if not (parent_start <= start and end <= parent_end):
            outside.append(block.id)
    if outside:
        failures.append(f"{len(outside)} blocks outside their parent section (e.g. {outside[:EXAMPLES]})")

    if eplus is not None:
        section_depths = [depth[b.id] + 1 for b in walked if b.type is BlockType.SECTION]
        if section_depths != [s.depth for s in eplus.sections]:
            failures.append("PDF section depths differ from E+")

    mismatched = [b.id for b in walked if service.get_block(b.id) != b]
    if mismatched:
        failures.append(f"get_block differs for {len(mismatched)} blocks")
    others = [b for b in walked if b.type is not BlockType.SECTION and b.parent_id is not None][:25]
    roots = [b for b in walked if b.type is BlockType.SECTION or b.parent_id is None] + others
    wrong = []
    for block in roots:
        i = walked.index(block)
        end = next((j for j in range(i + 1, len(walked)) if depth[walked[j].id] <= depth[block.id]), len(walked))
        if list(service.walk_subtree(block.id)) != walked[i:end]:
            wrong.append(block.id)
    if wrong:
        failures.append(f"walk_subtree differs for {len(wrong)} of {len(roots)} blocks (e.g. {wrong[:EXAMPLES]})")
    return failures, len(walked), seconds, len(roots)


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--model", action="store_true", help="run PP-DocLayoutV3 instead of the stored regions")
    model = arguments.parse_args().model

    data = Path(tempfile.mkdtemp(prefix="yada-traversal-"))
    url = f"sqlite:///{data / 'yada.db'}"
    os.environ["YADA_DATABASE_URL"] = url  # the migrations read YADA's settings
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=url, data_dir=data))
    repository, blocks = DocumentRepository(engine), BlockRepository(engine)
    storage = LocalDocumentStorage(data / "documents")

    documents: list[tuple[str, Path, FileType]] = []
    for directory, file_type in (("markdown", FileType.MD), ("docx", FileType.DOCX)):
        for path in sorted((EVAL / "corpus" / directory / "files").iterdir()):
            documents.append((f"{directory}/{path.name}", path, file_type))
    detector = model_detector() if model else None
    names = {}
    for key, name, path in pdf_corpus():
        if path.exists():
            documents.append((key, path, FileType.PDF))
            names[key] = name

    failed = 0
    for key, path, file_type in documents:
        eplus = None
        if file_type is FileType.PDF:
            with path.open("rb") as file:
                source = PdfSourceExtractor().extract(file)
            if detector is None:
                layout = research_layout(names[key], source)
            else:
                with path.open("rb") as file:
                    layout = detector.detect(file)
            reconciled = reconcile(source, layout)
            eplus = discover_sections(source, reconciled)
            parsed = ParsedDocument({}, to_parsed_blocks(build_document_tree(source, reconciled, eplus)))
            parser: DocumentParser = Fixed(parsed)
        else:
            parser = create_parser(file_type)
            parsed = parser.parse(io.BytesIO(path.read_bytes()))
        service = DocumentService(repository, blocks, storage, lambda _, p=parser: p)
        document_id = service.ingest(str(path), SourceType.FILE)
        service.parse(document_id)
        failures, count, seconds, subtrees = check(service, document_id, file_type, parsed, eplus)
        start = time.perf_counter()
        failures += check_navigation(NavigationService(service, blocks), service, document_id, file_type)
        navigated = time.perf_counter() - start
        sections = sum(1 for d, t, _ in preorder(parsed.blocks) if t is BlockType.SECTION)
        deepest = max((d for d, t, _ in preorder(parsed.blocks) if t is BlockType.SECTION), default=-1) + 1
        failed += bool(failures)
        print(
            f"{'ok' if not failures else 'FAILED':6} {key}: {count:,} blocks, {sections} sections "
            f"(depth {deepest}), walked in {seconds * 1000:.1f} ms, {subtrees} subtrees checked, "
            f"navigated both ways in {navigated:.1f} s"
        )
        for failure in failures:
            print(f"       {failure}")
    print(f"{failed} documents failed" if failed else "all documents traverse correctly")
    return 1 if failed else 0


def check_navigation(
    navigation: NavigationService, service: DocumentService, document_id: str, file_type: FileType
) -> list[str]:
    failures: list[str] = []
    walked = list(service.walk(document_id))
    ids = [block.id for block in walked]
    for name, step, start, expected in (
        ("next", navigation.next, walked[0], ids),
        ("previous", navigation.previous, walked[-1], ids[::-1]),
    ):
        visited, block = [start.id], start
        while (block := step(block.id)) is not None and len(visited) <= len(ids):
            visited.append(block.id)
        if visited != expected:
            at = next((i for i, (a, b) in enumerate(zip(visited, expected, strict=False)) if a != b), len(visited))
            failures.append(f"{name} leaves the walk at step {at} of {len(expected)}")
    if file_type is FileType.PDF:
        order = {block_id: index for index, block_id in enumerate(ids)}
        last = max(block.source_location["end_page"] for block in walked)
        on_page = {page: navigation.blocks_on_page(document_id, page) for page in range(last + 1)}
        for page, found in on_page.items():
            if [order[b.id] for b in found] != sorted(order[b.id] for b in found):
                failures.append(f"page {page}'s blocks are not in walk order")
        for block in walked:
            location = block.source_location
            if block.type is not BlockType.SECTION and any(
                block.id not in {b.id for b in on_page[page]}
                for page in range(location["start_page"], location["end_page"] + 1)
            ):
                failures.append(f"{block.type.value} {block.id} is missing from a page in its range")
    return failures


if __name__ == "__main__":
    sys.exit(main())
