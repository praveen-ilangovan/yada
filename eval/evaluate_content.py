"""Validate ``DocumentService.get_content`` over the Markdown corpus.

Every document is ingested and parsed into a fresh temporary database, twice: as it is,
and with its line endings changed to CRLF. Then ``get_content`` is called for every
top-level block (so every block is retrieved once, through its sections). Checks:

1. **Positions:** each call yields one ``Content`` per block of ``walk_subtree``, in order.
2. **Support:** a retrievable block has ``text/markdown`` text; any other has ``None``, ``None``.
3. **Exact source:** parsing a block's text on its own (given the document's link reference
   and footnote definitions, which retrieval does not add) gives the same markdown-it tokens
   as the block had in the whole document; a section's text is its heading's. Footnotes start at their
   ``[^label]:`` line.
4. **Line endings:** the CRLF copy's content is the original's with ``\\n`` → ``\\r\\n``.
5. **One read:** each call reads the stored source at most once.

    uv run python eval/evaluate_content.py
"""

import copy
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, BinaryIO

from alembic import command
from alembic.config import Config
from markdown_it.token import Token
from markdown_it.tree import SyntaxTreeNode

from yada.content import Content
from yada.database import create_db_engine
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import retrievable_block_types
from yada.providers.parsers.markdown import MarkdownParser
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


def main() -> int:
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
    print(f"{failed} documents failed" if failed else "all Markdown content is retrieved exactly")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
