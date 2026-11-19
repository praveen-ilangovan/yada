"""Validate ``DocumentService.get_content`` over the Markdown, DOCX and PDF corpora.

Every document is ingested and parsed into a fresh temporary database, then ``get_content``
is called for every top-level block (so every block is retrieved once, through its sections).
For every document:

1. **Positions:** each call yields one ``Content`` per block of ``walk_subtree``, in order.
2. **Support:** a retrievable block has text of the format's media type; any other has
   ``None``, ``None``.
3. **One read:** each call reads the stored source at most once.

Markdown documents are ingested twice, as they are and with CRLF line endings:

4. **Exact source:** parsing a block's text on its own (given the document's link reference
   and footnote definitions, which retrieval does not add) gives the same markdown-it tokens
   as the block had in the whole document; a section's text is its heading's. Footnotes start at their
   ``[^label]:`` line.
5. **Line endings:** the CRLF copy's content is the original's with ``\\n`` → ``\\r\\n``.

DOCX documents:

6. **Same reading as an independent one:** each section's and body block's text equals the
   text an independent implementation of the agreed rules finds (it builds the main
   document's element tree and walks it, where retrieval streams it through ``PartReader``).
7. **Text where the parser saw text:** no body block is empty (sections may be: a heading
   paragraph without text is still a heading).

PDF documents (parsed from the research's stored region predictions, as in
``evaluate_traversal``, unless ``--model`` is given):

8. **The text the parser read:** each retrievable block's (section, body, table, contents)
   text equals its canonical parts' text in the parse-time extraction of the whole document
   (retrieval re-extracts only the pages it needs, and finds the parts by page and native
   block number), joined as the parser joins them; none is empty.
9. **E+ and reconciliation agree:** a section's text is its E+ heading's text; any other
   retrievable block whose final block was not cut by a recovered heading has its final
   block's text, up to whitespace at the edges of its parts (exact matches counted by type).

    uv run python eval/evaluate_content.py [--model]
"""

import argparse
import copy
import io
import os
import re
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO

from alembic import command
from alembic.config import Config
from evaluate_pdf_reconciliation import corpus as pdf_corpus
from evaluate_pdf_reconciliation import model_detector, research_layout
from markdown_it.token import Token
from markdown_it.tree import SyntaxTreeNode

from yada.content import Content
from yada.database import create_db_engine
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import DocumentParser, ParsedDocument, retrievable_block_types
from yada.providers.parsers.docx.package import DocxPackage
from yada.providers.parsers.markdown import MarkdownParser
from yada.providers.parsers.pdf import PdfSourceExtractor
from yada.providers.parsers.pdf.canonical import PdfDocumentTree, build_document_tree, to_parsed_blocks, walk
from yada.providers.parsers.pdf.models import PdfSource
from yada.providers.parsers.pdf.reconciliation import ReconciledLayout, reconcile
from yada.providers.parsers.pdf.sections import discover_sections
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.services.document_service import DocumentService
from yada.settings import PROJECT_ROOT, Settings

EVAL = Path(__file__).resolve().parent
EXAMPLES = 3
MARKDOWN = MarkdownParser()._markdown  # the parser's own markdown-it configuration


class CountingStorage(LocalDocumentStorage):
    reads = 0

    def get(self, storage_id: str) -> BinaryIO:
        self.reads += 1
        return super().get(storage_id)


def tokens(items: list[Token]) -> list[tuple[Any, ...]]:
    """Tokens without their line maps (a block parsed alone starts at line 0)."""
    return [
        (t.type, t.tag, t.content if t.type != "inline" else None, sorted((t.attrs or {}).items()), t.info, t.markup,
         tokens(t.children or []))
        for t in items
    ]  # fmt: skip


def retrieve(
    service: DocumentService, storage: CountingStorage, document_id: str
) -> tuple[list[Block], list[Content], list[str], float]:
    """Every block and its content, retrieved top-level block by top-level block."""
    walked = list(service.walk(document_id))
    contents: list[Content] = []
    failures: list[str] = []
    seconds = 0.0
    for root in (b for b in walked if b.parent_id is None):
        storage.reads = 0
        started = time.perf_counter()
        found = list(service.get_content(root.id))
        seconds += time.perf_counter() - started
        if [c.block_id for c in found] != [b.id for b in service.walk_subtree(root.id)]:
            failures.append(f"{root.id}: contents are not one per walk_subtree block, in order")
        if storage.reads > 1:
            failures.append(f"{root.id}: the source was read {storage.reads} times")
        contents.extend(found)
    return walked, contents, failures, seconds


def check(text: str, walked: list[Block], contents: list[Content]) -> list[str]:
    failures: list[str] = []
    retrievable = retrievable_block_types(FileType.MD)
    env: dict[str, Any] = {}
    parsed = MARKDOWN.parse(text, env)
    if parsed and parsed[0].type == "front_matter":
        parsed.pop(0)
    nodes = {node.map[0] + 1: node for node in SyntaxTreeNode(parsed).children if node.map}
    wrong: dict[str, list[str]] = {}
    for block, content in zip(walked, contents, strict=True):
        if block.type not in retrievable:
            if (content.media_type, content.data) != (None, None):
                wrong.setdefault("unsupported block with content", []).append(block.id)
            continue
        if content.media_type != "text/markdown" or not isinstance(content.data, str) or not content.data:
            wrong.setdefault("retrievable block without text", []).append(block.id)
            continue
        if block.type is BlockType.FURNITURE:
            if not content.data.lstrip().startswith("[^"):
                wrong.setdefault("footnote not starting at its label", []).append(block.id)
            continue
        node = nodes.get(block.source_location["start_line"])
        alone = MARKDOWN.parse(content.data, copy.deepcopy(env))
        # The footnote plugin appends the document's footnotes: not part of the block.
        alone = alone[: next((i for i, t in enumerate(alone) if t.type == "footnote_block_open"), len(alone))]
        if node is None or tokens(alone) != tokens(node.to_tokens()):
            wrong.setdefault(f"{block.type.value} differs from the document's", []).append(block.id)
    failures.extend(f"{what}: {len(ids)} (e.g. {ids[:EXAMPLES]})" for what, ids in wrong.items())
    return failures


# ---- DOCX: an independent reading, on the element tree ----

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
M_T = "{http://schemas.openxmlformats.org/officeDocument/2006/math}t"
CHARACTERS = {f"{W}tab": "\t", f"{W}ptab": "\t", f"{W}cr": "\n", f"{W}noBreakHyphen": chr(0x2011),
              f"{W}softHyphen": chr(0x00AD)}  # fmt: skip


@dataclass
class Element:
    name: str
    attributes: dict[str, str]
    children: list["Element | str"] = field(default_factory=list)


def element_tree(raw: bytes) -> Element:
    """The main document part as a tree (read with the package's secure XML events)."""
    root = Element("", {})
    stack = [root]
    with DocxPackage(io.BytesIO(raw)) as package:
        for event in package.iter_xml(package.document_part):
            if event.kind == "start":
                element = Element(event.name, dict(event.attributes))
                stack[-1].children.append(element)
                stack.append(element)
            elif event.kind == "end":
                stack.pop()
            else:
                stack[-1].children.append(event.text)
    return root


def docx_lines(raw: bytes) -> dict[int, list[str]]:
    """Each top-level paragraph's lines: its own text, then each paragraph inside it, without empty ones."""
    lines: dict[int, list[str]] = {}
    count = 0

    def own_text(paragraph: Element, removed: bool) -> str:
        out: list[str] = []

        def walk(node: Element, removed: bool) -> None:
            for child in node.children:
                if isinstance(child, str):
                    if node.name in (f"{W}t", M_T) and not removed:
                        out.append(child)
                    continue
                if (child.name == f"{MC}Choice" and node.name == f"{MC}AlternateContent") or child.name == f"{W}p":
                    continue  # skipped, or a paragraph of its own
                gone = removed or (child.name in (f"{W}del", f"{W}moveFrom") and node.name != f"{W}rPr")
                if not gone:
                    if child.name in CHARACTERS:
                        out.append(CHARACTERS[child.name])
                    elif child.name == f"{W}br" and child.attributes.get(f"{W}type", "textWrapping") == "textWrapping":
                        out.append("\n")
                    elif child.name == f"{W}sym":
                        code = int(child.attributes.get(f"{W}char", "0"), 16)
                        out.append("" if code == 0 or 0xE000 <= code <= 0xF8FF else chr(code))
                walk(child, gone)

        walk(paragraph, removed)
        return "".join(out)

    def visit(node: Element, skipped: bool, removed: bool, owner: int | None, in_table: bool) -> None:
        nonlocal count
        for child in node.children:
            if isinstance(child, str):
                continue
            child_skipped = skipped or (child.name == f"{MC}Choice" and node.name == f"{MC}AlternateContent")
            child_removed = removed or (child.name in (f"{W}del", f"{W}moveFrom") and node.name != f"{W}rPr")
            child_owner, child_table = owner, in_table or child.name == f"{W}tbl"
            if child.name == f"{W}p":
                index, count = count, count + 1  # every paragraph counts, skipped or not
                if not child_skipped:
                    if owner is None and not in_table:  # top level
                        child_owner = index
                        lines[index] = []
                    if child_owner is not None:
                        text = own_text(child, child_removed)
                        if text.strip():
                            lines[child_owner].append(text)
            visit(child, child_skipped, child_removed, child_owner, child_table)

    visit(element_tree(raw), False, False, None, False)
    return lines


def check_docx(raw: bytes, walked: list[Block], contents: list[Content]) -> list[str]:
    retrievable = retrievable_block_types(FileType.DOCX)
    lines = docx_lines(raw)
    wrong: dict[str, list[str]] = {}
    for block, content in zip(walked, contents, strict=True):
        if block.type not in retrievable:
            if (content.media_type, content.data) != (None, None):
                wrong.setdefault("unsupported block with content", []).append(block.id)
            continue
        location = block.source_location
        if block.type is BlockType.SECTION:
            first = last = location["heading_paragraph"]
        else:
            first, last = location["start_paragraph"], location["end_paragraph"]
        expected = "\n".join(line for index in range(first, last + 1) for line in lines.get(index, []))
        if content.media_type != "text/plain" or content.data != expected:
            wrong.setdefault(f"{block.type.value} differs from the independent reading", []).append(block.id)
        if block.type is BlockType.BODY and not (isinstance(content.data, str) and content.data.strip()):
            wrong.setdefault("empty body block", []).append(block.id)
    return [f"{what}: {len(ids)} (e.g. {ids[:EXAMPLES]})" for what, ids in wrong.items()]


# ---- PDF ----


class Fixed:
    """A parser returning a document parsed beforehand (from the research's regions)."""

    def __init__(self, parsed: ParsedDocument) -> None:
        self.parsed = parsed

    def parse(self, stream: Any) -> ParsedDocument:
        return self.parsed


def check_pdf(
    source: PdfSource, reconciled: ReconciledLayout, tree: PdfDocumentTree, walked: list[Block], contents: list[Content]
) -> tuple[list[str], Counter[str], Counter[str]]:
    """Failures, and by block type: uncut blocks with their final block's exact text, and uncut blocks."""
    retrievable = retrievable_block_types(FileType.PDF)
    finals = {final.id: final for final in reconciled.blocks}
    cut = {split.final_block for split in tree.heading_splits}
    nodes = [node for node, _ in walk(tree.blocks)]
    wrong: dict[str, list[str]] = {}
    exact: Counter[str] = Counter()
    uncut: Counter[str] = Counter()
    for block, content, node in zip(walked, contents, nodes, strict=True):
        if block.type is not node.type:
            wrong.setdefault("walk and tree differ", []).append(block.id)
            continue
        if block.type not in retrievable:
            if (content.media_type, content.data) != (None, None):
                wrong.setdefault("unsupported block with content", []).append(block.id)
            continue
        joiner = " " if node.section is not None else "\n"
        expected = joiner.join(source.blocks[part.block].text[part.start : part.end] for part in node.parts)
        if content.media_type != "text/plain" or content.data != expected:
            wrong.setdefault(f"{block.type.value} differs from the parse-time text", []).append(block.id)
            continue
        if not expected.strip():
            wrong.setdefault(f"empty {block.type.value}", []).append(block.id)
        if node.section is not None:
            if expected != node.section.heading.text:
                wrong.setdefault("section differs from its E+ heading", []).append(block.id)
        elif node.final_block not in cut:
            uncut[block.type.value] += 1
            final_text = finals[node.final_block].text
            exact[block.type.value] += expected == final_text
            if expected.split() != final_text.split():
                wrong.setdefault(f"{block.type.value} differs from its final block beyond whitespace", []).append(
                    block.id
                )
    return [f"{what}: {len(ids)} (e.g. {ids[:EXAMPLES]})" for what, ids in wrong.items()], exact, uncut


def pdf_documents(model: bool) -> list[tuple[str, Path, PdfSource, ReconciledLayout, PdfDocumentTree]]:
    detector = model_detector() if model else None
    documents = []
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
        documents.append((key, path, source, reconciled, tree))
    return documents


def main() -> int:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--model", action="store_true", help="run PP-DocLayoutV3 instead of the stored regions")
    model = arguments.parse_args().model
    data = Path(tempfile.mkdtemp(prefix="yada-content-"))
    url = f"sqlite:///{data / 'yada.db'}"
    os.environ["YADA_DATABASE_URL"] = url  # the migrations read YADA's settings
    command.upgrade(Config(PROJECT_ROOT / "alembic.ini"), "head")
    engine = create_db_engine(Settings(_env_file=None, database_url=url, data_dir=data))
    storage = CountingStorage(data / "documents")
    service = DocumentService(DocumentRepository(engine), BlockRepository(engine), storage)
    retrievable = retrievable_block_types(FileType.MD)

    failed = 0
    for path in sorted((EVAL / "corpus" / "markdown" / "files").iterdir()):
        raw = path.read_bytes()
        crlf = data / "crlf" / path.name
        crlf.parent.mkdir(exist_ok=True)
        crlf.write_bytes(re.sub(rb"\r\n|\r|\n", b"\r\n", raw))
        results = []
        for source in (path, crlf):
            document_id = service.ingest(str(source), SourceType.FILE)
            service.parse(document_id)
            results.append(retrieve(service, storage, document_id))
        (walked, contents, failures, seconds), (_, crlf_contents, crlf_failures, _) = results
        failures += crlf_failures + check(raw.decode("utf-8-sig"), walked, contents)
        endings = [
            c.block_id
            for c, r in zip(contents, crlf_contents, strict=True)
            if isinstance(c.data, str) and re.sub(r"\r\n|\r|\n", "\r\n", c.data) != r.data
        ]
        if endings:
            failures.append(f"CRLF content differs from the original's for {len(endings)} blocks")
        supported = sum(1 for b in walked if b.type in retrievable)
        failed += bool(failures)
        print(
            f"{'ok' if not failures else 'FAILED':6} {path.name}: {len(walked):,} blocks, {supported:,} retrievable, "
            f"{len(walked) - supported} not; all retrieved in {seconds * 1000:.1f} ms"
        )
        for failure in failures:
            print(f"       {failure}")

    for path in sorted((EVAL / "corpus" / "docx" / "files").iterdir()):
        raw = path.read_bytes()
        document_id = service.ingest(str(path), SourceType.FILE)
        service.parse(document_id)
        walked, contents, failures, seconds = retrieve(service, storage, document_id)
        failures += check_docx(raw, walked, contents)
        supported = [
            c for b, c in zip(walked, contents, strict=True) if b.type in retrievable_block_types(FileType.DOCX)
        ]
        empty = sum(1 for c in supported if c.data == "")
        failed += bool(failures)
        print(
            f"{'ok' if not failures else 'FAILED':6} {path.name}: {len(walked):,} blocks, "
            f"{len(supported):,} retrievable ({empty} empty headings), {len(walked) - len(supported):,} not; "
            f"all retrieved in {seconds:.1f} s"
        )
        for failure in failures:
            print(f"       {failure}")
    for key, path, source, reconciled, tree in pdf_documents(model):
        parser: DocumentParser = Fixed(ParsedDocument({}, to_parsed_blocks(tree)))
        pdf_service = DocumentService(service._repository, service._blocks, storage, lambda _, p=parser: p)
        document_id = pdf_service.ingest(str(path), SourceType.FILE)
        pdf_service.parse(document_id)
        walked, contents, failures, seconds = retrieve(pdf_service, storage, document_id)
        found, exact, uncut = check_pdf(source, reconciled, tree, walked, contents)
        failures += found
        supported = sum(1 for b in walked if b.type in retrievable_block_types(FileType.PDF))
        failed += bool(failures)
        print(
            f"{'ok' if not failures else 'FAILED':6} {key}: {len(walked):,} blocks, {supported:,} retrievable, "
            f"{len(walked) - supported:,} not; exactly their final block's text: "
            f"{', '.join(f'{exact[t]:,}/{uncut[t]:,} {t}' for t in sorted(uncut))}; "
            f"all retrieved in {seconds:.1f} s"
        )
        for failure in failures:
            print(f"       {failure}")
    print(f"{failed} documents failed" if failed else "all Markdown, DOCX and PDF content is retrieved as agreed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
