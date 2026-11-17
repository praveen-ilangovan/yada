"""Parser selection and the Markdown parser's GFM and front matter support."""

import io

import pytest

from yada.models import FileType
from yada.parsers import ParseError, ParserNotAvailableError, create_parser
from yada.providers.parsers.markdown import MarkdownParser

GFM_WITH_FRONT_MATTER = b"""---
title: ACL paper
tags: [nlp, parsing]
---
# Results

| model | score |
|-------|-------|
| ours  | 0.91  |

~~Draft~~ published at https://example.com with a note[^1].

- [x] experiments

[^1]: A footnote.
"""


def test_markdown_parser_reads_front_matter_and_gfm() -> None:
    parsed = MarkdownParser().parse(io.BytesIO(GFM_WITH_FRONT_MATTER))

    assert parsed.metadata == {"title": "ACL paper", "tags": ["nlp", "parsing"]}
    nodes = list(parsed.tree.walk())
    types = {node.type for node in nodes}
    assert "front_matter" not in types
    assert {"heading", "table", "s", "link", "footnote_ref"} <= types  # GFM table, strikethrough, autolink, footnote
    assert any(node.type == "list_item" and node.attrs.get("class") == "task-list-item" for node in nodes)


def test_markdown_without_front_matter_has_empty_metadata() -> None:
    assert MarkdownParser().parse(io.BytesIO(b"# Just a heading\n")).metadata == {}


@pytest.mark.parametrize(
    "source",
    [b"---\ntitle: [unclosed\n---\nText\n", b"---\n- a\n- b\n---\nText\n", b"# Caf\xe9\n"],
    ids=["invalid-yaml", "front-matter-not-a-mapping", "not-utf8"],
)
def test_malformed_markdown_is_a_parse_error(source: bytes) -> None:
    with pytest.raises(ParseError):
        MarkdownParser().parse(io.BytesIO(source))


def test_parser_is_selected_by_file_type() -> None:
    assert isinstance(create_parser(FileType.MD), MarkdownParser)
    for file_type in (FileType.PDF, FileType.DOCX):
        with pytest.raises(ParserNotAvailableError, match="not implemented"):
            create_parser(file_type)
