"""Where Markdown blocks are shown as evidence: the parser's lines for each block of the shared fixture
(tests/fixtures/markdown-evidence), which the app's renderer is checked against too, so the two agree on line
numbering (byte-order mark, front matter, CRLF) and on each block's boundaries."""

import json
from pathlib import Path

from yada.ids import DocumentId
from yada.models import Block
from yada.parsers import ParsedBlock
from yada.providers.parsers.markdown.blocks import evidence_lines
from yada.providers.parsers.markdown.parser import MarkdownParser

FIXTURE = Path(__file__).parent / "fixtures" / "markdown-evidence"


def _flat(blocks: list[ParsedBlock]) -> list[ParsedBlock]:
    return [found for block in blocks for found in (block, *_flat(block.children))]


def test_the_parser_shows_each_block_of_the_shared_fixture_by_the_lines_expected() -> None:
    expected = json.loads((FIXTURE / "expected.json").read_text())["blocks"]
    with (FIXTURE / "document.md").open("rb") as stream:
        parsed = _flat(MarkdownParser().parse(stream).blocks)

    shown = [
        {"type": b.type.value, "lines": list(lines)}
        for b in parsed
        if (
            lines := evidence_lines(
                Block(document_id=DocumentId("d"), type=b.type, position=0, source_location=b.source_location)
            )
        )
    ]
    assert shown == [{"type": block["type"], "lines": block["lines"]} for block in expected]


def test_the_fixture_has_what_line_numbering_must_survive() -> None:
    raw = (FIXTURE / "document.md").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf---\r\n")  # a byte-order mark, then front matter
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")  # CRLF line endings only
