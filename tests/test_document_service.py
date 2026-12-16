"""DocumentService ingestion and parsing, with real local storage and a migrated database."""

import hashlib
import importlib.metadata
import io
import os
import platform
from collections import defaultdict
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any, BinaryIO

import pytest
from docx_samples import LIST_ITEM, docx, p
from sqlalchemy import Engine, text
from sqlmodel import Session, select

from yada.content import Content, ContentUnavailableError
from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType, FileType, SourceType
from yada.parsers import ParsedBlock, retrievable_block_types
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.markdown import MarkdownParser
from yada.providers.parsers.markdown.content import MarkdownContentReader
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockNotFoundError, BlockRepository
from yada.repositories.document_repository import DocumentNotFoundError, DocumentRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import (
    DocumentAlreadyParsedError,
    DocumentService,
    InvalidSourceError,
    UnsupportedFileTypeError,
)
from yada.services.unit_service import UnitService


@pytest.fixture
def storage(tmp_path: Path) -> LocalDocumentStorage:
    return LocalDocumentStorage(tmp_path / "documents")


@pytest.fixture
def repository(engine: Engine) -> DocumentRepository:
    return DocumentRepository(engine)


@pytest.fixture
def service(repository: DocumentRepository, engine: Engine, storage: LocalDocumentStorage) -> DocumentService:
    return DocumentService(repository, BlockRepository(engine), storage)


def test_ingesting_a_file_stores_it_and_records_the_document(
    service: DocumentService, repository: DocumentRepository, storage: LocalDocumentStorage, tmp_path: Path
) -> None:
    source = tmp_path / "My Papers" / "Report.PDF"
    source.parent.mkdir()
    source.write_bytes(b"%PDF-1.7 " + os.urandom(1000))

    document_id = service.ingest(str(source), SourceType.FILE)

    document = repository.get(document_id)
    assert document.storage_id != document.id
    assert document.source_type is SourceType.FILE
    assert document.location == str(source)
    assert document.file_type is FileType.PDF  # from the extension, ignoring case
    with storage.get(document.storage_id) as stored:
        assert stored.read() == source.read_bytes()


@pytest.mark.parametrize(
    ("name", "error"),
    [("missing.pdf", InvalidSourceError), ("folder.pdf", InvalidSourceError), ("notes.txt", UnsupportedFileTypeError)],
    ids=["missing", "directory", "unsupported-type"],
)
def test_rejected_source_leaves_nothing_behind(
    service: DocumentService,
    storage: LocalDocumentStorage,
    engine: Engine,
    tmp_path: Path,
    name: str,
    error: type[Exception],
) -> None:
    (tmp_path / "folder.pdf").mkdir()
    (tmp_path / "notes.txt").write_text("plain text")

    with pytest.raises(error):
        service.ingest(str(tmp_path / name), SourceType.FILE)

    assert not storage.root.exists()  # nothing stored
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM documents")).scalar() == 0  # nothing recorded


NOTES = b"""---
title: Notes
---
Intro.

# Setup

- install
- configure

## Details

| key | value |
|-----|-------|
| a   | 1     |

# Usage

```python
run()
```

See the note[^1].

[^1]: A footnote.
"""


def parsed_tree(blocks: list[ParsedBlock]) -> list[tuple[Any, ...]]:
    return [(block.type, block.source_location, parsed_tree(block.children)) for block in blocks]


def stored_tree(engine: Engine, document_id: DocumentId) -> list[tuple[Any, ...]]:
    """The document's stored blocks as a tree, checking that sibling positions are 0, 1, 2, ..."""
    with Session(engine) as session:
        rows = session.exec(select(Block).where(Block.document_id == document_id)).all()
    children: dict[BlockId | None, list[Block]] = defaultdict(list)
    for row in rows:
        children[row.parent_id].append(row)

    def build(parent_id: BlockId | None) -> list[tuple[Any, ...]]:
        siblings = sorted(children[parent_id], key=lambda row: row.position)
        assert [row.position for row in siblings] == list(range(len(siblings)))
        return [(row.type, row.source_location, build(row.id)) for row in siblings]

    return build(None)


def ingest_markdown(service: DocumentService, tmp_path: Path, content: bytes) -> DocumentId:
    source = tmp_path / "notes.md"
    source.write_bytes(content)
    return service.ingest(str(source), SourceType.FILE)


def test_parse_stores_the_extracted_block_tree(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)

    stored = service.parse(document_id)

    expected = parsed_tree(MarkdownParser().parse(io.BytesIO(NOTES)).blocks)
    assert stored_tree(engine, document_id) == expected  # same hierarchy, order, types and source locations
    assert len(stored) == 9
    assert [block.type.value for block in stored if block.parent_id is None] == [
        "body",
        "section",
        "section",
        "furniture",
    ]


def test_parse_stores_docx_blocks(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    package = docx().getvalue()  # every DOCX block type: sections, list, image, chart, table, contents, furniture
    source = tmp_path / "guide.docx"
    source.write_bytes(package)
    document_id = service.ingest(str(source), SourceType.FILE)

    stored = service.parse(document_id)

    assert stored_tree(engine, document_id) == parsed_tree(DocxParser().parse(io.BytesIO(package)).blocks)
    assert {block.type.value for block in stored} == {
        "section", "body", "image", "chart", "table", "contents", "furniture"
    }  # fmt: skip


def test_parse_stores_each_section_with_its_heading_as_projected(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(
        service, tmp_path, b"# Guide  *one*\n\nIntro.\n\n## Setup\n\n- a\n\n#\n\nUnder an empty heading.\n"
    )

    stored = service.parse(document_id)

    assert [(b.type.value, b.heading) for b in stored if b.type is BlockType.SECTION] == [
        ("section", "Guide *one*"),  # the heading's projected text, as an FEU holds it
        ("section", "Setup"),
        ("section", ""),  # an empty heading: known to be empty, not unknown
    ]
    assert all(b.heading is None for b in stored if b.type is not BlockType.SECTION)


def test_parse_stores_docx_section_headings(service: DocumentService, tmp_path: Path) -> None:
    source = tmp_path / "report.docx"
    source.write_bytes(docx().getvalue())

    stored = service.parse(service.ingest(str(source), SourceType.FILE))

    assert [b.heading for b in stored if b.type is BlockType.SECTION] == ["Intro", "Detail", "Chapter two"]


def test_a_heading_that_cannot_be_read_back_fails_the_parse_and_stores_nothing(
    repository: DocumentRepository, engine: Engine, storage: LocalDocumentStorage, tmp_path: Path
) -> None:
    class Unreadable:
        def read(self, stream: BinaryIO, blocks: Sequence[Block]) -> Iterator[Content]:
            raise ContentUnavailableError("the heading is not where the parser said")

    service = DocumentService(repository, BlockRepository(engine), storage, readers=lambda _: Unreadable())
    document_id = ingest_markdown(service, tmp_path, NOTES)

    with pytest.raises(ContentUnavailableError):
        service.parse(document_id)

    assert not service.is_parsed(document_id)
    assert service.get_document(document_id).source_metadata is None  # stored with the blocks, or not at all
    assert service.get_document(document_id).parse_provenance is None


def test_parse_stores_the_documents_own_metadata_as_json(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, b"---\ntitle: Notes\ndate: 2024-01-05\n1: a\n'1': b\n---\nText.\n")
    assert service.get_document(document_id).source_metadata is None  # not parsed yet: not recorded

    service.parse(document_id)

    # a YAML date as ISO 8601; 1 and '1' are both written "1": ambiguous, so neither is kept
    assert service.get_document(document_id).source_metadata == {"title": "Notes", "date": "2024-01-05"}


@pytest.mark.parametrize(
    "source",
    [b"# Notes\n\nText.\n", b"---\ntitle: [unclosed\n---\nText.\n"],
    ids=["no-front-matter", "invalid-front-matter"],
)
def test_a_parsed_document_without_metadata_that_can_be_kept_stores_none_and_is_parsed(
    service: DocumentService, tmp_path: Path, source: bytes
) -> None:
    document_id = ingest_markdown(service, tmp_path, source)

    stored = service.parse(document_id)

    assert stored and service.get_document(document_id).source_metadata == {}  # parsed: none, unlike None


def test_docx_document_properties_are_stored(service: DocumentService, tmp_path: Path) -> None:
    rels = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
    custom = (
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"'
        ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Client"><vt:lpwstr>Acme</vt:lpwstr>'
        "</property></Properties>"
    )
    source = tmp_path / "report.docx"
    source.write_bytes(
        docx(
            package_relationships=f'<Relationship Id="rId9" Type="{rels}" Target="docProps/custom.xml"/>',
            parts={"docProps/custom.xml": custom},
        ).getvalue()
    )
    document_id = service.ingest(str(source), SourceType.FILE)

    service.parse(document_id)

    assert service.get_document(document_id).source_metadata == {"custom": {"Client": {"vt:lpwstr": "Acme"}}}


def test_storing_records_the_originals_sha256_and_size(service: DocumentService, tmp_path: Path) -> None:
    content = b"# Notes\n\nText.\n"
    document_id = ingest_markdown(service, tmp_path, content)
    uploaded = service.store(io.BytesIO(b"prefix" + content), "upload.md")  # as an upload is, from a stream

    stored = service.get_document(document_id)
    assert (stored.sha256, stored.byte_size) == (hashlib.sha256(content).hexdigest(), len(content))
    assert (uploaded.sha256, uploaded.byte_size) == (hashlib.sha256(b"prefix" + content).hexdigest(), 6 + len(content))


def test_parse_records_what_produced_the_blocks(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)
    assert service.get_document(document_id).parse_provenance is None  # not parsed yet: not recorded

    service.parse(document_id)

    provenance = service.get_document(document_id).parse_provenance
    assert provenance == {
        "yada": importlib.metadata.version("yada"),
        "python": platform.python_version(),
        **MarkdownParser().parse(io.BytesIO(b"")).provenance,
    }


def test_formats_without_intrinsic_pages_store_no_page_count(service: DocumentService, tmp_path: Path) -> None:
    markdown = ingest_markdown(service, tmp_path, NOTES)
    source = tmp_path / "report.docx"
    source.write_bytes(docx().getvalue())
    document = service.ingest(str(source), SourceType.FILE)

    service.parse(markdown)
    service.parse(document)

    assert service.get_document(markdown).page_count is None
    assert service.get_document(document).page_count is None


def test_parse_uses_the_stored_copy(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, b"# Stored\n\nText.\n")
    (tmp_path / "notes.md").write_bytes(b"Edited later.\n")

    service.parse(document_id)

    assert [(block_type.value, len(children)) for block_type, _, children in stored_tree(engine, document_id)] == [
        ("section", 1)
    ]


def test_document_is_parsed_only_once(service: DocumentService, engine: Engine, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)
    service.parse(document_id)

    with pytest.raises(DocumentAlreadyParsedError):
        service.parse(document_id)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM blocks")).scalar() == 9


def preorder(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[Any, ...]]:
    """``(depth, type, source location)`` for every parsed block, each before its children."""
    return [
        row
        for block in blocks
        for row in [(depth, block.type, block.source_location), *preorder(block.children, depth + 1)]
    ]


def test_walk_yields_the_stored_blocks_in_reading_order(service: DocumentService, tmp_path: Path) -> None:
    source = NOTES + b"\n![diagram](diagram.png)\n"  # an image: stored and walked, though not retrievable
    document_id = ingest_markdown(service, tmp_path, source)
    service.parse(document_id)

    walked = list(service.walk(document_id))

    depths: dict[BlockId | None, int] = {None: -1}
    for block in walked:  # every parent is walked before its children
        depths[block.id] = depths[block.parent_id] + 1
    assert [(depths[b.id], b.type, b.source_location) for b in walked] == preorder(
        MarkdownParser().parse(io.BytesIO(source)).blocks
    )  # nested sections included, footnotes last
    # Blocks are stored and walked whether or not their content is retrievable.
    assert BlockType.IMAGE in {b.type for b in walked} - retrievable_block_types(FileType.MD)


def test_walk_and_get_block_report_missing_ids(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, b"# Only\n")
    assert list(service.walk(document_id)) == []  # not parsed yet

    (block,) = service.parse(document_id)
    assert service.get_block(block.id) == block
    with pytest.raises(BlockNotFoundError):
        service.get_block(BlockId("missing"))
    with pytest.raises(DocumentNotFoundError):
        service.walk(DocumentId("missing"))  # raised when called, not when first iterated


def test_walk_subtree_yields_a_block_and_its_descendants(service: DocumentService, tmp_path: Path) -> None:
    document_id = ingest_markdown(service, tmp_path, NOTES)
    service.parse(document_id)
    walked = list(service.walk(document_id))
    section = next(b for b in walked if b.type is BlockType.SECTION)
    later = walked.index(next(b for b in walked[walked.index(section) + 1 :] if b.parent_id == section.parent_id))

    assert list(service.walk_subtree(section.id)) == walked[walked.index(section) : later]  # nested sections too
    assert list(service.walk_subtree(walked[-1].id)) == [walked[-1]]  # a leaf: just itself
    with pytest.raises(BlockNotFoundError):
        service.walk_subtree(BlockId("missing"))


class CountingStorage(LocalDocumentStorage):
    """Local storage that counts how often stored sources are read."""

    reads = 0

    def get(self, storage_id: str) -> BinaryIO:
        self.reads += 1
        return super().get(storage_id)


GUIDE_CRLF = (
    b"# Guide\r\n\r\nIntro\r\nover two lines.\r\n\r\n## Setup\r\n\r\n- one\r\n- two\r\n\r\n"
    b"![diagram](diagram.png)\r\n\r\n| a |\r\n|---|\r\n| 1 |\r\n\r\n# Usage\r\n\r\n```sh\r\nrun\r\n```"
)  # no final line ending


def test_get_content_of_a_section_is_its_heading_then_its_descendants_exactly(
    engine: Engine, repository: DocumentRepository, tmp_path: Path
) -> None:
    storage = CountingStorage(tmp_path / "documents")
    service = DocumentService(repository, BlockRepository(engine), storage)
    document_id = ingest_markdown(service, tmp_path, GUIDE_CRLF)
    service.parse(document_id)
    guide, *_, usage, code = list(service.walk(document_id))
    storage.reads = 0

    contents = list(service.get_content(guide.id))

    assert storage.reads == 1  # the source is read once for the whole section
    assert [c.block_id for c in contents] == [b.id for b in service.walk_subtree(guide.id)]  # positions kept
    assert [(c.media_type, c.data) for c in contents] == [
        ("text/markdown", "# Guide\r\n"),  # the heading only: its descendants follow
        ("text/markdown", "Intro\r\nover two lines.\r\n"),
        ("text/markdown", "## Setup\r\n"),
        ("text/markdown", "- one\r\n- two\r\n"),
        (None, None),  # an image is not retrievable, but keeps its place
        ("text/markdown", "| a |\r\n|---|\r\n| 1 |\r\n"),
    ]
    assert list(service.get_content(code.id)) == [Content(code.id, "text/markdown", "```sh\r\nrun\r\n```")]
    assert [c.data for c in service.get_content(usage.id)] == ["# Usage\r\n", "```sh\r\nrun\r\n```"]


def test_get_content_fails_when_called_for_a_missing_block_or_a_location_off_the_source(
    service: DocumentService, tmp_path: Path
) -> None:
    with pytest.raises(BlockNotFoundError):
        service.get_content(BlockId("missing"))  # raised when called, not when first iterated

    beyond = Block(
        document_id=DocumentId("d"), type=BlockType.BODY, position=0, source_location={"start_line": 2, "end_line": 3}
    )
    with pytest.raises(ContentUnavailableError, match="does not fit"):
        MarkdownContentReader().read(io.BytesIO(b"one\ntwo\n"), [beyond])


def test_an_unsupported_block_yields_empty_content_without_reading(
    engine: Engine, repository: DocumentRepository, tmp_path: Path
) -> None:
    def no_reader(file_type: FileType) -> Any:
        raise AssertionError("no reader is needed")

    storage = CountingStorage(tmp_path / "documents")
    service = DocumentService(repository, BlockRepository(engine), storage, readers=no_reader)
    document_id = ingest_markdown(service, tmp_path, b"![diagram](diagram.png)\n")
    (image,) = service.parse(document_id)
    storage.reads = 0

    assert list(service.get_content(image.id)) == [Content(image.id, None, None)]  # Markdown images: not retrievable
    assert storage.reads == 0


def test_get_content_of_a_docx_section_is_its_blocks_wordprocessingml(service: DocumentService, tmp_path: Path) -> None:
    source = tmp_path / "guide.docx"
    source.write_bytes(docx().getvalue())
    document_id = service.ingest(str(source), SourceType.FILE)
    service.parse(document_id)
    intro = next(b for b in service.walk(document_id) if b.type is BlockType.SECTION)

    contents = list(service.get_content(intro.id))

    xml = "application/xml-external-parsed-entity"
    assert [c.block_id for c in contents] == [b.id for b in service.walk_subtree(intro.id)]
    assert [(c.media_type, c.data) for c in contents] == [
        (xml, p("Intro", "Heading1").encode()),  # the heading paragraph, as stored
        (xml, p("Some text.").encode()),
        (xml, (LIST_ITEM * 2).encode()),  # a list: its paragraphs
        (xml, p("Detail", "Heading3").encode()),
        (None, None),  # image
        (None, None),  # chart
        (xml, f"<w:tbl><w:tr><w:tc>{p('In table', 'Heading1')}</w:tc><w:tc>{p('cell')}</w:tc></w:tr></w:tbl>".encode()),
    ]


def test_walk_content_reads_the_wanted_types_once_and_keeps_every_block_in_reading_order(
    engine: Engine, repository: DocumentRepository, tmp_path: Path
) -> None:
    storage = CountingStorage(tmp_path / "documents")
    service = DocumentService(repository, BlockRepository(engine), storage)
    document_id = ingest_markdown(service, tmp_path, GUIDE_CRLF)
    service.parse(document_id)
    storage.reads = 0

    walked = list(service.walk_content(document_id, frozenset({BlockType.SECTION, BlockType.BODY})))

    assert storage.reads == 1
    assert [block.id for block, _ in walked] == [block.id for block in service.walk(document_id)]
    assert all(content.block_id == block.id for block, content in walked)
    assert [(block.type, content.data) for block, content in walked] == [
        (BlockType.SECTION, "# Guide\r\n"),
        (BlockType.BODY, "Intro\r\nover two lines.\r\n"),
        (BlockType.SECTION, "## Setup\r\n"),
        (BlockType.BODY, "- one\r\n- two\r\n"),
        (BlockType.IMAGE, None),  # not retrievable
        (BlockType.TABLE, None),  # retrievable, but not wanted
        (BlockType.SECTION, "# Usage\r\n"),
        (BlockType.CODE, None),
    ]


def test_units_of_a_markdown_document_hold_each_heading_once_and_stop_at_other_blocks(
    service: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    document_id = ingest_markdown(service, tmp_path, GUIDE_CRLF + b"\r\nAfter the code.\r\n")
    service.parse(document_id)
    guide, _, setup, *_ = service.walk(document_id)

    units = UnitService(service, UnitRepository(engine), budget=256).build(document_id)

    assert [unit.text for unit in units] == [
        "Guide\n\nIntro\nover two lines.",
        "Setup\n\n- one\n- two",  # its own unit: Guide has content of its own
        "| a |\r\n|---|\r\n| 1 |",  # the table, in place, as its stored source (D1, TABLE-DISCOVERABILITY §1.4)
        "Usage",  # the code block after the heading ends the unit
        "After the code.",
    ]
    assert units[1].section_ids == (guide.id, setup.id)
    assert [(unit.document_id, unit.position, unit.pages) for unit in units] == [(document_id, n, ()) for n in range(5)]


def test_units_of_a_docx_document_are_built_from_its_text(
    service: DocumentService, engine: Engine, tmp_path: Path
) -> None:
    source = tmp_path / "guide.docx"
    source.write_bytes(docx().getvalue())
    document_id = service.ingest(str(source), SourceType.FILE)
    service.parse(document_id)

    units = UnitService(service, UnitRepository(engine), budget=256).build(document_id)

    assert [unit.text for unit in units] == [
        "Report",
        "Intro\n\nSome text.\n\nitem\nitem",  # list items lose their markers (numbering is not resolved)
        "Detail",  # only an image, a chart and a table follow it
        "Chapter two\n\nContents",
        "x",  # an equation, after a contents block and an image that end the unit before
    ]
