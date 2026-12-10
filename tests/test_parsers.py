"""Parser selection and Markdown block extraction."""

import importlib.metadata
import io
import pyexpat
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from docx_samples import docx

from yada.models import BlockType, FileType
from yada.parsers import ParsedBlock, ParseError, create_parser, library_versions, retrievable_block_types
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.markdown import MarkdownParser
from yada.providers.parsers.pdf import PdfParser
from yada.providers.parsers.pdf.layout import LayoutUnavailableError
from yada.settings import Settings

GUIDE = b"""---
title: Guide
---
Intro paragraph.

# Install

Run this:

```sh
pip install yada
```

- one
  - nested
- two

> quoted
> text

### Skipped level

| a | b |
|---|---|
| 1 | 2 |

## Charts

```mermaid
pie
  "a": 1
```

[![logo](logo.png)](https://example.com)

<!-- not content -->

***

# Usage

Text with ![inline](i.png) image, a note[^2] and another[^1].

[^1]: The first note written.

[^2]: The second.
"""


def outline(blocks: list[ParsedBlock]) -> list[tuple[Any, ...]]:
    """Blocks as (type, start line, end line, children), for comparison."""
    return [
        (
            block.type.value,
            block.source_location["start_line"],
            block.source_location["end_line"],
            outline(block.children),
        )
        for block in blocks
    ]


def test_markdown_is_extracted_into_ordered_nested_blocks() -> None:
    parsed = MarkdownParser().parse(io.BytesIO(GUIDE))

    assert parsed.metadata == {"title": "Guide"}
    assert outline(parsed.blocks) == [
        ("body", 4, 4, []),  # before the first heading: top level
        (
            "section",
            6,
            34,
            [
                ("body", 8, 8, []),
                ("code", 10, 12, []),
                ("body", 14, 16, []),  # the whole list, nested list included
                ("body", 18, 19, []),  # the whole blockquote
                ("section", 21, 25, [("table", 23, 25, [])]),  # h3 directly under h1
                ("section", 27, 34, [("chart", 29, 32, []), ("image", 34, 34, [])]),  # comment and rule skipped
            ],
        ),
        ("section", 40, 42, [("body", 42, 42, [])]),  # inline image stays in its paragraph
        ("furniture", 44, 44, []),  # footnote definitions: after everything else, in written order
        ("furniture", 46, 46, []),
    ]
    assert parsed.blocks[1].source_location["heading_end_line"] == 6


def test_markdown_without_front_matter_has_empty_metadata() -> None:
    assert MarkdownParser().parse(io.BytesIO(b"# Just a heading\n")).metadata == {}


def test_markdown_front_matter_is_given_as_yaml_loads_it() -> None:
    parsed = MarkdownParser().parse(io.BytesIO(b"---\ntitle: Notes\ndate: 2024-01-05\ntags: [a, b]\n---\nText\n"))

    assert parsed.metadata == {"title": "Notes", "date": date(2024, 1, 5), "tags": ["a", "b"]}  # kept as JSON later


@pytest.mark.parametrize(
    "source",
    [
        b"---\ntitle: [unclosed\n---\nText\n",
        b"---\n- a\n- b\n---\nText\n",
        b"---\n" + b"[" * 5000 + b"]" * 5000 + b"\n---\nText\n",
    ],
    ids=["invalid-yaml", "front-matter-not-a-mapping", "nested-too-deep"],
)
def test_front_matter_that_is_not_metadata_is_left_out_and_the_document_still_parses(source: bytes) -> None:
    parsed = MarkdownParser().parse(io.BytesIO(source))

    assert parsed.metadata == {}
    text_line = source.split(b"\n").index(b"Text") + 1  # the front matter is not content, whatever it holds
    assert [(block.type, block.source_location["start_line"]) for block in parsed.blocks] == [
        (BlockType.BODY, text_line)
    ]


def test_markdown_that_is_not_utf8_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        MarkdownParser().parse(io.BytesIO(b"# Caf\xe9\n"))


def test_parser_is_selected_by_file_type(tmp_path: Path) -> None:
    assert isinstance(create_parser(FileType.MD), MarkdownParser)
    assert isinstance(create_parser(FileType.DOCX), DocxParser)
    with pytest.raises(LayoutUnavailableError, match="is not in"):  # PDF: the layout model is loaded first
        create_parser(FileType.PDF, Settings(_env_file=None, models_dir=tmp_path))


@pytest.mark.parametrize(
    ("file_type", "parser", "expected"),
    [
        (
            FileType.MD,
            MarkdownParser,
            {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CODE, BlockType.CHART, BlockType.FURNITURE},
        ),
        (
            FileType.DOCX,
            DocxParser,
            {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CONTENTS, BlockType.FURNITURE},
        ),
        (FileType.PDF, PdfParser, {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CONTENTS}),
    ],
    ids=["markdown", "docx", "pdf"],
)
def test_each_parser_declares_its_retrievable_block_types(
    file_type: FileType, parser: type, expected: set[BlockType], monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_instances(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the lookup must not build a parser")

    monkeypatch.setattr(parser, "__init__", no_instances)  # e.g. a PDF parser needs the layout model

    assert retrievable_block_types(file_type) == expected


def test_each_parser_records_what_produced_its_result() -> None:
    markdown = MarkdownParser().parse(io.BytesIO(b"# Notes\n"))
    document = DocxParser().parse(docx())

    assert markdown.provenance == {
        "parser": "markdown",
        "rules": "0.1",
        "libraries": {
            name: importlib.metadata.version(name) for name in ("markdown-it-py", "mdit-py-plugins", "PyYAML")
        },
    }
    assert document.provenance == {"parser": "docx", "rules": "0.1", "libraries": {"expat": pyexpat.EXPAT_VERSION}}


def test_a_library_version_that_cannot_be_looked_up_is_left_out() -> None:
    assert library_versions("PyYAML", "no-such-distribution") == {"PyYAML": importlib.metadata.version("PyYAML")}
