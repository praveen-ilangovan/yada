import gc
import hashlib
import tracemalloc
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import yada.features.parser.formats.markdown.parser as parser_module
from yada.domain import Diagnostic, LocalFileSource, MarkdownSpan, SectionRecord
from yada.errors import YadaError
from yada.features.parser.errors import (
    BufferLimitError,
    ParseError,
    SourceDecodingError,
    SourceIdentityError,
)
from yada.features.parser.formats import markdown
from yada.features.parser.formats.markdown import MarkdownParser

Row = tuple[str, str | None, int, int, str, int, int]  # id, parent, level, depth, title, start, end


def source_for(tmp_path: Path, content: str | bytes, name: str = "doc.md") -> LocalFileSource:
    path = tmp_path / name
    path.write_bytes(content.encode() if isinstance(content, str) else content)
    return LocalFileSource.from_path(path, "text/markdown")


def parse(tmp_path: Path, content: str | bytes, **options: Any) -> list[SectionRecord | Diagnostic]:
    return list(MarkdownParser(**options).parse(source_for(tmp_path, content)))


def rows(records: list[SectionRecord | Diagnostic]) -> list[Row]:
    return [
        (r.id, r.parent_id, r.level, r.depth, r.title, r.span.start_line, r.span.end_line)
        for r in records
        if isinstance(r, SectionRecord)
    ]


def titles(tmp_path: Path, content: str) -> list[str]:
    return [r.title for r in parse(tmp_path, content) if isinstance(r, SectionRecord)]


def records_before_failure(source: LocalFileSource, error: type[Exception], **options: Any) -> tuple[list[Any], Any]:
    emitted: list[Any] = []
    with pytest.raises(error) as caught:
        for record in MarkdownParser(**options).parse(source):
            emitted.append(record)
    return emitted, caught.value


# --- public API ------------------------------------------------------------------------


def test_only_markdown_parser_is_public() -> None:
    assert markdown.__all__ == ["MarkdownParser"]
    assert not hasattr(markdown, "extract_headings")


@pytest.mark.parametrize(
    "options", [{"window_chars": 0}, {"max_buffer_chars": -1}, {"window_chars": 10, "max_buffer_chars": 5}]
)
def test_invalid_configuration_is_rejected_at_construction(options: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        MarkdownParser(**options)


def test_wrong_media_type_or_source_type_is_rejected_immediately(tmp_path: Path) -> None:
    path = tmp_path / "doc.txt"
    path.write_text("# Title\n")

    with pytest.raises(ValueError, match="text/plain"):
        MarkdownParser().parse(LocalFileSource.from_path(path, "text/plain"))
    with pytest.raises(TypeError):
        MarkdownParser().parse(path)  # type: ignore[arg-type]


# --- basic extraction ------------------------------------------------------------------


def test_section_hierarchy_end_to_end(tmp_path: Path) -> None:
    content = (
        "Intro paragraph.\n"          # 1
        "\n"                          # 2
        "# Part One\n"                # 3
        "\n"                          # 4
        "### Introduction\n"          # 5  skipped level
        "\n"                          # 6
        "Background\n"                # 7  setext h2
        "----------\n"                # 8
        "\n"                          # 9
        "## Notes\n"                  # 10
        "## Notes\n"                  # 11 repeated title
        "#\n"                         # 12 empty heading
        "# Part Two\n"                # 13
    )

    assert rows(parse(tmp_path, content)) == [
        ("s1", None, 1, 1, "Part One", 3, 3),
        ("s1.1", "s1", 3, 2, "Introduction", 5, 5),
        ("s1.2", "s1", 2, 2, "Background", 7, 8),
        ("s1.3", "s1", 2, 2, "Notes", 10, 10),
        ("s1.4", "s1", 2, 2, "Notes", 11, 11),
        ("s2", None, 1, 1, "", 12, 12),
        ("s3", None, 1, 1, "Part Two", 13, 13),
    ]


def test_records_carry_the_source_identity(tmp_path: Path) -> None:
    source = source_for(tmp_path, "# A\n## B\n")

    assert {r.document_id for r in MarkdownParser().parse(source)} == {source.document_id}


@pytest.mark.parametrize("content", ["", "Just a paragraph.\n\n- a list\n", "```\n# in code\n```\n> # quoted\n"])
def test_documents_without_top_level_headings_yield_nothing(tmp_path: Path, content: str) -> None:
    assert parse(tmp_path, content) == []


# --- title rendering -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("markdown_text", "title"),
    [
        ("# The **Rise** of *Artificial Intelligence*", "The Rise of Artificial Intelligence"),
        ("# Using `Python` for `` `ticks` ``", "Using Python for `ticks`"),
        ("# Read the [documentation](https://example.com)", "Read the documentation"),
        ("# Autolink <https://example.com>", "Autolink https://example.com"),
        ("# See [the guide][guide]\n\nBody.\n\n[guide]: https://example.com/guide", "See the guide"),
        ("# Undefined [label][missing]", "Undefined [label][missing]"),
        ("# Escaped \\*not emphasis\\* and \\#", "Escaped *not emphasis* and #"),
        ("# Research &amp; Development &copy; &#169;", "Research & Development © ©"),
        ("# Hello <em>World</em>", "Hello World"),
        ("# ![Project **Logo**](logo.png) Overview", "Project Logo Overview"),
        ("Soft\nbreak\n===", "Soft break"),
        ("Hard  \nbreak\n===", "Hard\nbreak"),
        ("Backslash\\\nbreak\n===", "Backslash\nbreak"),
        ("#", ""),
        ("# Café 日本 😀", "Café 日本 😀"),
    ],
    ids=[
        "emphasis", "inline-code", "link", "autolink", "reference-defined-later", "undefined-reference",
        "escapes", "entities", "inline-html", "image-alt", "soft-break", "hard-break-spaces",
        "hard-break-backslash", "empty", "unicode",
    ],
)
def test_visible_titles(tmp_path: Path, markdown_text: str, title: str) -> None:
    assert titles(tmp_path, markdown_text + "\n") == [title]


def test_unsupported_inline_token_fails_loudly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """If the inline parser ever emits a token type we don't handle, don't drop text silently."""
    from markdown_it import MarkdownIt

    monkeypatch.setattr(parser_module, "_INLINE_PARSER", MarkdownIt("commonmark").enable("strikethrough"))

    with pytest.raises(ParseError, match=r"line 1 .*'s_open'"):
        parse(tmp_path, "# ~~struck~~\n")


# --- provenance ------------------------------------------------------------------------

SIMPLE = "# One\n\nTwo\n===\n\n## Three\n"
SIMPLE_ROWS = [("s1", None, 1, 1, "One", 1, 1), ("s2", None, 1, 1, "Two", 3, 4), ("s2.1", "s2", 2, 2, "Three", 6, 6)]


@pytest.mark.parametrize(
    "content",
    [SIMPLE, SIMPLE.replace("\n", "\r\n"), SIMPLE.replace("\n", "\r"), "﻿" + SIMPLE, "﻿" + SIMPLE.replace("\n", "\r\n")],
    ids=["lf", "crlf", "cr", "bom", "bom-crlf"],
)
def test_line_ranges_are_independent_of_line_endings_and_bom(tmp_path: Path, content: str) -> None:
    assert rows(parse(tmp_path, content)) == SIMPLE_ROWS


def test_multi_line_setext_span(tmp_path: Path) -> None:
    assert rows(parse(tmp_path, "Para\n\nFirst line\nsecond line\nthird\n---\n")) == [
        ("s1", None, 2, 1, "First line second line third", 3, 6)
    ]


# --- input validation ---------------------------------------------------------------------


def test_correct_hash_is_accepted_and_empty_file_yields_nothing(tmp_path: Path) -> None:
    source = source_for(tmp_path, b"")

    assert source.document_id == f"sha256:{hashlib.sha256(b'').hexdigest()}"
    assert list(MarkdownParser().parse(source)) == []


def test_identity_mismatch_fails_before_any_record(tmp_path: Path) -> None:
    real = source_for(tmp_path, "# Title\n")
    wrong = LocalFileSource(path=real.path, media_type="text/markdown", document_id="sha256:" + "0" * 64)

    emitted, error = records_before_failure(wrong, SourceIdentityError)

    assert emitted == []
    assert (error.expected, error.actual, error.path) == (wrong.document_id, real.document_id, real.path)


@pytest.mark.parametrize(
    ("content", "reason", "byte_offset", "line"),
    [
        (b"# Ok\n## Caf\xe9 bad\n", "invalid continuation byte", 11, 2),
        (b"\xef\xbb\xbf# Ok\n## Caf\xe9 bad\n", "invalid continuation byte", 14, 2),
        (b"# Ok\r\n\r\n## \xff\n", "invalid start byte", 11, 3),
        (b"# Ok\n# ends mid-char \xe6\x97", "unexpected end of data", 21, 2),
        (b"# Ok\n#\x00b\n", "NUL", 6, 2),
    ],
    ids=["invalid-byte", "invalid-byte-after-bom", "invalid-start-crlf", "truncated-at-eof", "nul"],
)
def test_decoding_failures_report_location_before_any_record(
    tmp_path: Path, content: bytes, reason: str, byte_offset: int, line: int
) -> None:
    emitted, error = records_before_failure(source_for(tmp_path, content), SourceDecodingError)

    assert emitted == []
    assert reason in error.reason
    assert (error.byte_offset, error.line, error.path) == (byte_offset, line, tmp_path / "doc.md")


@pytest.mark.parametrize("chunk_size", [1, 2, 3, 5])
@pytest.mark.parametrize(
    ("content", "error_offset", "line"),
    [
        (b"\xef\xbb\xbf# a\r\n\r\nb\r\n## \xff\n", 16, 4),
        (b"# a\r\r\n\n## \xc3(\n", 10, 4),
        (b"\xef\xbb\xbf# a\r\n#\x00\n", 9, 2),
    ],
    ids=["invalid-after-bom-crlf", "mixed-endings", "nul-after-bom"],
)
def test_error_location_is_exact_across_rescan_chunk_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chunk_size: int, content: bytes, error_offset: int, line: int
) -> None:
    """The error-path rescans read in chunks; tiny chunks split BOMs, multi-byte
    sequences and CRLF pairs across boundaries."""
    monkeypatch.setattr(parser_module, "DEFAULT_CHUNK_SIZE", chunk_size)

    emitted, error = records_before_failure(source_for(tmp_path, content), SourceDecodingError)

    assert emitted == []
    assert (error.byte_offset, error.line) == (error_offset, line)


def test_late_decoding_failure_still_precedes_all_records(tmp_path: Path) -> None:
    content = "".join(f"# Heading {i}\n\nText.\n\n" for i in range(3_000)).encode() + b"# Bad \xc3(\n"

    emitted, error = records_before_failure(source_for(tmp_path, content), SourceDecodingError)

    assert emitted == []
    assert error.line == 12_001


def test_missing_file_raises_os_error(tmp_path: Path) -> None:
    source = source_for(tmp_path, "# Title\n")
    source.path.unlink()

    emitted, _ = records_before_failure(source, FileNotFoundError)
    assert emitted == []


@pytest.mark.parametrize(
    ("content", "start_line"),
    [("# Title\n\n```\n" + "code line\n" * 200, 3), ("# Title\n\n" + "x" * 2_000 + "\n", 3)],
    ids=["unclosed-fence", "oversized-line"],
)
def test_buffer_limit_fails_before_any_record_with_path(tmp_path: Path, content: str, start_line: int) -> None:
    emitted, error = records_before_failure(
        source_for(tmp_path, content), BufferLimitError, window_chars=100, max_buffer_chars=1_000
    )

    assert emitted == []
    assert (error.start_line, error.path, error.limit) == (start_line, tmp_path / "doc.md", 1_000)
    assert isinstance(error, YadaError)


# --- front matter ---------------------------------------------------------------------------


def test_normal_front_matter_is_excluded_with_offsets_preserved(tmp_path: Path) -> None:
    content = "---\ntitle: Example\nauthor: Someone\n---\n\n# Introduction\n\nText\n---\n"

    records = parse(tmp_path, content)

    assert rows(records) == [("s1", None, 1, 1, "Introduction", 6, 6), ("s1.1", "s1", 2, 2, "Text", 8, 9)]
    assert not [r for r in records if isinstance(r, Diagnostic)]


def test_multiline_values_and_dot_terminator(tmp_path: Path) -> None:
    content = "---\nabstract: |\n  First paragraph.\n\n  Second paragraph.\ntags:\n  - a\n...\n# Body\n"

    assert rows(parse(tmp_path, content)) == [("s1", None, 1, 1, "Body", 9, 9)]


def test_headings_in_front_matter_produce_a_diagnostic_first(tmp_path: Path) -> None:
    content = (
        "---\n"                      # 1
        "# yaml comment\n"           # 2
        "title: Example\n"           # 3
        "## another *comment*\n"     # 4
        "---\n"                      # 5
        "# Real Heading\n"           # 6
    )

    records = parse(tmp_path, content)

    diagnostic, *sections = records
    assert isinstance(diagnostic, Diagnostic)
    assert diagnostic.code == "markdown.front_matter.shadowed_headings"
    assert diagnostic.span == MarkdownSpan(start_line=1, end_line=5)
    assert diagnostic.related == (MarkdownSpan(start_line=2, end_line=2), MarkdownSpan(start_line=4, end_line=4))
    assert '"yaml comment" (line 2)' in diagnostic.message and '"another comment" (line 4)' in diagnostic.message
    assert "malformed" not in diagnostic.message
    # The diagnostic does not shift section IDs or order.
    assert rows(sections) == [("s1", None, 1, 1, "Real Heading", 6, 6)]


def front_matter_with_headings(count: int) -> str:
    """Front matter whose body has ``count`` heading-like lines at lines 3, 5, 7, ..."""
    body = "".join(f"key{i}: value\n# comment {i}\n" for i in range(count))
    return f"---\n{body}---\n# Real\n## Child\n"


@pytest.mark.parametrize("count", [0, 1, 3, 4, 1_000])
def test_shadowed_heading_diagnostic_keeps_three_examples_and_the_total(tmp_path: Path, count: int) -> None:
    content = front_matter_with_headings(count)
    closing_line = 2 * count + 2

    records = parse(tmp_path, content)

    diagnostics = [r for r in records if isinstance(r, Diagnostic)]
    sections = [r for r in records if isinstance(r, SectionRecord)]
    # Sections are unaffected, whatever the diagnostic says.
    assert rows(sections) == [
        ("s1", None, 1, 1, "Real", closing_line + 1, closing_line + 1),
        ("s1.1", "s1", 2, 2, "Child", closing_line + 2, closing_line + 2),
    ]
    if count == 0:
        assert diagnostics == []
        return
    (diagnostic,) = diagnostics
    assert records[0] is diagnostic
    assert diagnostic.span == MarkdownSpan(start_line=1, end_line=closing_line)
    examples = min(count, 3)
    assert diagnostic.related == tuple(MarkdownSpan(start_line=3 + 2 * i, end_line=3 + 2 * i) for i in range(examples))
    assert f"contains {count} line" in diagnostic.message
    assert ("First 3 examples" in diagnostic.message) is (count > 3)
    assert '"comment 0" (line 3)' in diagnostic.message
    assert "comment 3" not in diagnostic.message  # only the first three are listed
    assert "ambiguous" in diagnostic.message and "malformed" not in diagnostic.message


def test_ambiguous_front_matter_swallowing_markdown_is_reported(tmp_path: Path) -> None:
    """An opening '---' matched by a later thematic break: we exclude the block,
    but report the headings it hides rather than discarding them silently."""
    content = "---\ntitle: X\n\n# Intro\n\nBody text.\n---\n\n# Next\n"

    diagnostic, *sections = parse(tmp_path, content)

    assert isinstance(diagnostic, Diagnostic)
    assert diagnostic.related == (MarkdownSpan(start_line=4, end_line=4),)
    assert rows(sections) == [("s1", None, 1, 1, "Next", 9, 9)]


@pytest.mark.parametrize(
    ("content", "expected_titles"),
    [
        ("---\ntitle: X\n\n# Intro\n", ["Intro"]),  # no closing delimiter: plain Markdown
        ("\n---\ntitle: X\n---\n# Intro\n", ["title: X", "Intro"]),  # not on line 1
        ("--- \ntitle: X\n---\t\n# Intro\n", ["Intro"]),  # trailing whitespace allowed
        ("----\ntitle: X\n----\n# Intro\n", ["title: X", "Intro"]),  # only exactly three dashes
    ],
    ids=["unclosed", "not-at-start", "trailing-whitespace", "four-dashes"],
)
def test_front_matter_delimiter_rules(tmp_path: Path, content: str, expected_titles: list[str]) -> None:
    assert titles(tmp_path, content) == expected_titles


# --- determinism and incremental output ---------------------------------------------------


def test_parsing_twice_is_identical(tmp_path: Path) -> None:
    source = source_for(tmp_path, "---\n# c\n---\n# A\n### B\n## C\n# A\n")

    assert list(MarkdownParser().parse(source)) == list(MarkdownParser().parse(source))


def many_sections(count: int) -> str:
    return "".join(f"## Section {i}\n\nSome *text* with a [link][r] in section {i}.\n\n" for i in range(count)) + "[r]: /x\n"


def test_records_are_yielded_incrementally_in_pass_two(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = source_for(tmp_path, many_sections(5_000))  # 20,001 lines
    lines_read: list[int] = []
    original = parser_module._lines

    def counting(path: Path, max_line_chars: int) -> Iterator[str]:
        lines_read.append(0)
        for line in original(path, max_line_chars):
            lines_read[-1] += 1
            yield line

    monkeypatch.setattr(parser_module, "_lines", counting)

    first = next(MarkdownParser(window_chars=1_024).parse(source))

    assert isinstance(first, SectionRecord) and first.title == "Section 0"
    *validation_passes, output_pass = lines_read
    assert max(validation_passes) == 20_001  # pass 1 read the whole document...
    assert output_pass < 200  # ...pass 2 had read only a small window when the first record arrived


def test_peak_memory_does_not_grow_with_document_size(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``tracemalloc`` measures Python allocations only, not total process memory.

    Hashing reads fixed 1 MiB chunks, a constant cost that would mask the comparison
    on small files, so the test uses 64 KiB chunks.
    """
    monkeypatch.setattr(parser_module, "DEFAULT_CHUNK_SIZE", 64 * 1024)

    def peak_for(sections: int) -> tuple[int, int]:
        content = many_sections(sections)
        source = source_for(tmp_path, content, name=f"doc-{sections}.md")
        gc.collect()
        tracemalloc.start()
        try:
            count = sum(1 for _ in MarkdownParser(window_chars=4_096).parse(source))
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert count == sections
        return len(content), peak

    small_size, small_peak = peak_for(1_000)
    large_size, large_peak = peak_for(4_000)

    # Holding the document (or its tokens) would add several times the extra source size.
    assert large_peak - small_peak < (large_size - small_size) // 10
