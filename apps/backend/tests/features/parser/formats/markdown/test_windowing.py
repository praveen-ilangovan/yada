import gc
import io
import random
import tracemalloc
from collections.abc import Iterator
from typing import Any

import pytest
from markdown_it import MarkdownIt

from yada.features.parser.errors import BufferLimitError
from yada.features.parser.formats.markdown.windowing import (
    _BLOCK_PARSER,
    RawHeading,
    collect_reference_definitions,
    extract_headings,
)

Heading = tuple[int, str, int, int]  # level, raw content, start line, end line


def lines_of(text: str) -> list[str]:
    """Split like io.TextIOWrapper(newline=""): only \\n, \\r\\n and \\r end a line."""
    return list(io.StringIO(text, newline=""))


def windowed(text: str, **options: Any) -> list[Heading]:
    return [astuple(h) for h in extract_headings(lines_of(text), **options)]


def astuple(heading: RawHeading) -> Heading:
    return (heading.level, heading.content, heading.start_line, heading.end_line)


# --- reference implementation: whole-document parsing ------------------------------

_ORACLE = MarkdownIt("commonmark").disable("inline")


def oracle(text: str, front_matter_end_line: int = 0) -> tuple[list[Heading], dict[str, dict[str, str]]]:
    body = "".join(lines_of(text)[front_matter_end_line:])
    env: dict[str, Any] = {}
    tokens = _ORACLE.parse(body, env)
    headings = [
        (int(t.tag[1:]), tokens[i + 1].content, front_matter_end_line + t.map[0] + 1, front_matter_end_line + t.map[1])
        for i, t in enumerate(tokens)
        if t.type == "heading_open" and t.level == 0
    ]
    references = {k: {"href": v["href"], "title": v["title"]} for k, v in env.get("references", {}).items()}
    return headings, references


def assert_matches_oracle(text: str, window_chars: int, front_matter_end_line: int = 0) -> None:
    expected_headings, expected_refs = oracle(text, front_matter_end_line)
    options = {"window_chars": window_chars, "front_matter_end_line": front_matter_end_line}

    assert windowed(text, **options) == expected_headings
    assert collect_reference_definitions(lines_of(text), **options) == expected_refs


# --- deterministic fixtures ----------------------------------------------------------

FIXTURES = {
    "atx": "# One\n## Two\n### Three\n###### Six\n",
    "setext": "Heading One\n===========\n\nHeading Two\n-----------\n",
    "setext-multiline": "Line one\nline two\n===\n",
    "skipped-levels": "# Part One\n### Introduction\n## Background\n# Part Two\n",
    "repeated-and-empty": "# Introduction\n# Introduction\n#\n##\n",
    "code": "# Real\n\n```python\n# Not a heading\n```\n\n    # Also not\n\n~~~\n# tilde fence\n~~~\n",
    "unclosed-fence": "# Before\n\n```\n# inside\n\n# still inside\n",
    "nested-lists": "# Top\n\n- a\n  - b\n    # in list\n\n    more b\n- c\n\n# After list\n",
    "blockquote-lazy": "> # Quoted\n> lazy\ncontinuation\n# Ends quote\n> q\n\n## After\n",
    "html-blocks": "<div>\n# raw html line\n</div>\n\n# After div\n\n<!--\n\n# in comment\n\n-->\n# After comment\n",
    "reference-definitions": "# See [a][r1] and [b][r2]\n\n[r1]: /one\n[r2]: /two \"Two\"\n[r1]: /dup\n\n> [rq]: /quoted\n\n[multi]:\n  /multi\n  'title'\n# Next\n",
    "reference-in-list-item": "- item\n\n  [r]: /in-list\n  # heading inside the list\n\n# After\n",
    "blank-line-runs": "\n\n\n# One\n\n\n\n\n## Two\n\n\n",
    "crlf-and-cr": "# One\r\n\r\nSetext\r\n===\r\n# Two\r# Three\rText\r---\r",
    "unicode": "# Café 日本 😀\n\nÜber\n===\n\n# \u00a0nbsp\n\n# form\x0cfeed and \u2028 separator\n",
    "no-trailing-newline": "# One\n\nTwo\n---",
    "only-blank": "\n\n\n",
    "empty": "",
}


def test_fixture_expectations() -> None:
    """Spot-check a few fixtures against hand-written expectations, not only the oracle."""
    assert windowed(FIXTURES["skipped-levels"]) == [
        (1, "Part One", 1, 1),
        (3, "Introduction", 2, 2),
        (2, "Background", 3, 3),
        (1, "Part Two", 4, 4),
    ]
    assert windowed(FIXTURES["setext-multiline"]) == [(1, "Line one\nline two", 1, 3)]
    assert windowed(FIXTURES["repeated-and-empty"]) == [
        (1, "Introduction", 1, 1),
        (1, "Introduction", 2, 2),
        (1, "", 3, 3),
        (2, "", 4, 4),
    ]
    assert windowed(FIXTURES["code"]) == [(1, "Real", 1, 1)]
    assert windowed(FIXTURES["crlf-and-cr"]) == [
        (1, "One", 1, 1),
        (1, "Setext", 3, 4),
        (1, "Two", 5, 5),
        (1, "Three", 6, 6),
        (2, "Text", 7, 8),
    ]
    assert windowed(FIXTURES["unicode"])[-1] == (1, "form\x0cfeed and \u2028 separator", 8, 8)


@pytest.mark.parametrize("name", FIXTURES)
def test_fixture_matches_whole_document_parse_for_every_window_size(name: str) -> None:
    """Window sizes 1..len+1 place a window boundary at every possible position, so
    each setext underline, fence, list, definition, quote and following block gets split."""
    text = FIXTURES[name]
    for window_chars in range(1, len(text) + 2):
        assert_matches_oracle(text, window_chars)


# --- front matter --------------------------------------------------------------------


def test_front_matter_lines_are_skipped_but_counted() -> None:
    text = "---\ntitle: X\n# yaml comment\n---\n# Intro\n\n---\n\nSetext\n---\n"

    assert windowed(text, front_matter_end_line=4) == [(1, "Intro", 5, 5), (2, "Setext", 9, 10)]
    for window_chars in range(1, len(text) + 2):
        assert_matches_oracle(text, window_chars, front_matter_end_line=4)


def test_front_matter_beyond_input_is_rejected() -> None:
    with pytest.raises(ValueError, match="beyond the end"):
        list(extract_headings(lines_of("---\nx\n"), front_matter_end_line=3))


# --- differential testing ------------------------------------------------------------

FRAGMENTS = [
    "# ATX {n}\n", "## Sub {n}\n", "###### Six {n}\n", "#\n", "#notheading\n", "# Trailing ## \n",
    "Setext {n}\n===\n", "Para {n}\nline two\n---\n", "Lazy\npara {n}\n",
    "```\n# in fence {n}\n```\n", "````md\n```\n# nested fence {n}\n```\n````\n", "```\nunclosed? {n}\n",
    "    # indented code {n}\n", "> # quoted {n}\n> lazy\ncontinuation {n}\n", "> quote\n# heading ends quote {n}\n",
    "- item {n}\n  # in list\n\n  still item\n", "1. one\n\n   # in ordered {n}\n", "- a\n- b\n\n\n# after list {n}\n",
    "<div>\n# raw html {n}\n</div>\n", "<!--\n# in comment {n}\n-->\n", "<pre>\n\n# in pre {n}\n\n</pre>\n",
    "[r{n}]: https://e.com/{n}\n", "[d{n}]:\n  /multi-line\n  \"title\"\n", "[a{n}]: /a\n[b{n}]: /b\n[a{n}]: /dup\n",
    "> [q{n}]: /in-quote\n", "- li {n}\n\n  [l{n}]: /in-list\n  # in list item {n}\n", "[p{n}]: /x \"t\"\nnot a title\n", "# Ref [x][r{n}] {n}\n",
    "***\n", "---\n", "\n", "\n\n\n\n", "Text {n}\n\n", "  # indented 2 {n}\n", "\t# tab {n}\n",
    "# Café {n} 日本\n", "form\x0cfeed {n}\n===\n",
]


def random_document(rng: random.Random) -> str:
    text = "".join(rng.choice(FRAGMENTS).format(n=i) for i in range(rng.randint(1, 40)))
    ending = rng.choice(["\n", "\n", "\r\n", "\r"])
    return text.replace("\n", ending) if ending != "\n" else text


# Differential suites compare windowed extraction against whole-document parsing
# (heading level, raw content, start/end line, order, and reference definitions).
# Seeds and sizes are fixed so every run generates identical documents.
#   normal (make test / make check): 1 seed x 300 documents x 4 window sizes
#   extended (make fuzz):            4 seeds x 5,000 documents x 5 window sizes = 20,000 documents
CORPUS_SEED = 2026_11_09
CORPUS_DOCUMENTS = 300
CORPUS_WINDOW_SIZES = (1, 7, 64, 65_536)
FUZZ_SEEDS = (0, 1, 2, 3)
FUZZ_DOCUMENTS_PER_SEED = 5_000
FUZZ_WINDOW_SIZES = (1, 3, 17, 256, 65_536)


def run_differential(seed: int, documents: int, window_sizes: tuple[int, ...]) -> tuple[int, list[str]]:
    """Return (comparisons made, failure reports). Each report names the seed and
    document index, and includes the generated input, so it can be reproduced."""
    rng = random.Random(seed)
    comparisons = 0
    failures = []
    for index in range(documents):
        text = random_document(rng)
        for window_chars in window_sizes:
            comparisons += 1
            try:
                assert_matches_oracle(text, window_chars)
            except AssertionError as exc:
                failures.append(f"seed={seed} document={index} window_chars={window_chars}\ninput={text!r}\n{exc}")
                break
    return comparisons, failures


def test_reference_parser_uses_the_extractor_configuration() -> None:
    """The differential tests are only meaningful if both parsers are configured identically."""
    assert _ORACLE.options == _BLOCK_PARSER.options
    assert _ORACLE.get_active_rules() == _BLOCK_PARSER.get_active_rules()


def test_differential_corpus() -> None:
    comparisons, failures = run_differential(CORPUS_SEED, CORPUS_DOCUMENTS, CORPUS_WINDOW_SIZES)

    assert not failures, "\n\n".join(failures[:3])
    assert comparisons == CORPUS_DOCUMENTS * len(CORPUS_WINDOW_SIZES)


@pytest.mark.fuzz
@pytest.mark.parametrize("seed", FUZZ_SEEDS)
def test_differential_fuzz(seed: int) -> None:
    comparisons, failures = run_differential(seed, FUZZ_DOCUMENTS_PER_SEED, FUZZ_WINDOW_SIZES)

    assert not failures, "\n\n".join(failures[:3])
    assert comparisons == FUZZ_DOCUMENTS_PER_SEED * len(FUZZ_WINDOW_SIZES)


# --- regressions from research ----------------------------------------------------------

def test_long_reference_definition_run_does_not_accumulate_buffer() -> None:
    """Definitions produce no tokens; they must still count as block boundaries."""
    count = 20_000
    text = "".join(f"[r{i}]: /u{i}\n" for i in range(count)) + "# After [x][r0]\n"

    # Without the fix, the whole run (~280k characters) would stay buffered and
    # exceed this limit.
    options = {"window_chars": 200, "max_buffer_chars": 2_000}
    assert windowed(text, **options) == [(1, "After [x][r0]", count + 1, count + 1)]
    assert len(collect_reference_definitions(lines_of(text), **options)) == count


def test_long_blank_line_run_does_not_accumulate_buffer() -> None:
    text = "\n" * 100_000 + "# After\n"

    assert windowed(text, window_chars=200, max_buffer_chars=2_000) == [(1, "After", 100_001, 100_001)]


# --- buffer limits ---------------------------------------------------------------------


def block_of(chars: int) -> str:
    """A single paragraph block of exactly ``chars`` characters (10-char lines)."""
    assert chars % 10 == 0
    return "aaaaaaaaa\n" * (chars // 10)


@pytest.mark.parametrize("window_chars", [1, 10, 37, 1_000])
@pytest.mark.parametrize("followed_by", ["", "\n# Next\n", "# Next\n"], ids=["at-eof", "blank-then-block", "block"])
def test_block_exactly_at_limit_is_accepted(window_chars: int, followed_by: str) -> None:
    text = "# Start\n\n" + block_of(1_000) + followed_by

    assert windowed(text, window_chars=window_chars, max_buffer_chars=1_000) == oracle(text)[0]


@pytest.mark.parametrize("window_chars", [1, 10, 37, 1_000])
@pytest.mark.parametrize(
    ("block", "start_line"),
    [
        ("```\n" + "code line\n" * 100 + "# not heading\n", 3),  # unclosed fence
        ("- item\n" * 145, 3),  # one large list
        ("- a\n  - nested item\n" * 50, 3),  # nested list
        ("> quoted line\n" * 80, 3),  # blockquote
        (block_of(1_010), 3),  # paragraph one line too long
    ],
    ids=["unclosed-fence", "list", "nested-list", "blockquote", "paragraph"],
)
def test_block_over_limit_fails_the_same_way_for_every_window(window_chars: int, block: str, start_line: int) -> None:
    text = "# Start\n\n" + block + "\n# After\n"

    with pytest.raises(BufferLimitError) as caught:
        list(extract_headings(lines_of(text), window_chars=window_chars, max_buffer_chars=1_000))

    assert caught.value.limit == 1_000
    assert caught.value.start_line == start_line
    assert caught.value.size is not None and caught.value.size > 1_000


def test_oversized_single_line_is_rejected_before_buffering() -> None:
    text = "# Start\n\n" + "x" * 1_001 + "\n"

    with pytest.raises(BufferLimitError) as caught:
        list(extract_headings(lines_of(text), window_chars=10, max_buffer_chars=1_000))

    assert (caught.value.start_line, caught.value.size) == (3, 1_002)


def test_reference_collection_enforces_the_same_limits() -> None:
    text = "```\n" + "code line\n" * 200

    with pytest.raises(BufferLimitError):
        collect_reference_definitions(lines_of(text), window_chars=10, max_buffer_chars=1_000)


def test_list_block_size_includes_its_trailing_blank_lines() -> None:
    """markdown-it's map for a list runs through following blank lines (they may
    still continue the list), so they count towards the list's block size."""
    text = "- item\n" + "\n" * 1_500 + "# After\n"

    with pytest.raises(BufferLimitError) as caught:
        list(extract_headings(lines_of(text), window_chars=100, max_buffer_chars=1_000))
    assert caught.value.start_line == 1


def test_blank_lines_after_an_unresolved_paragraph_are_capped_at_twice_the_limit() -> None:
    """A paragraph's map excludes following blank lines, so they are buffered outside
    any block until the next block starts; the whole buffer is capped at 2x the limit."""
    within_cap = "Para\n" + "\n" * 1_500 + "# After\n"
    over_cap = "Para\n" + "\n" * 2_500 + "# After\n"

    assert windowed(within_cap, window_chars=100, max_buffer_chars=1_000) == [(1, "After", 1_502, 1_502)]
    with pytest.raises(BufferLimitError) as caught:
        list(extract_headings(lines_of(over_cap), window_chars=100, max_buffer_chars=1_000))
    assert caught.value.start_line == 1


@pytest.mark.parametrize(
    "options",
    [
        {"window_chars": 0},
        {"window_chars": -1},
        {"window_chars": True},
        {"window_chars": 1.5},
        {"max_buffer_chars": 0},
        {"window_chars": 2_000, "max_buffer_chars": 1_000},
        {"front_matter_end_line": -1},
        {"front_matter_end_line": "3"},
    ],
)
def test_invalid_options_are_rejected_immediately(options: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        extract_headings([], **options)  # no iteration needed
    with pytest.raises(ValueError):
        collect_reference_definitions([], **options)


# --- line contract ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lines", "error"),
    [
        (["# One", "# Two\n"], ValueError),  # unterminated line that isn't last
        (["# One\n# Two\n"], ValueError),  # two lines in one item
        (["# One\r", "\n"], ValueError),  # CRLF split across items
        (["# One\n", ""], ValueError),  # empty item
        ([b"# One\n"], TypeError),
    ],
    ids=["unterminated", "multiple-lines", "split-crlf", "empty-item", "bytes"],
)
def test_line_contract_violations_are_rejected(lines: list[Any], error: type[Exception]) -> None:
    with pytest.raises(error):
        list(extract_headings(lines))


# --- incremental behaviour and memory --------------------------------------------------


def many_small_sections(count: int) -> Iterator[str]:
    for i in range(count):
        yield f"## Section {i}\n"
        yield "\n"
        yield f"Some paragraph text with *emphasis* and a [link][r{i % 10}] for section {i}.\n"
        yield "\n"


def test_headings_are_yielded_before_the_input_is_exhausted() -> None:
    consumed = 0

    def counting() -> Iterator[str]:
        nonlocal consumed
        for line in many_small_sections(10_000):
            consumed += 1
            yield line

    first = next(extract_headings(counting(), window_chars=1_000))

    assert first.content == "Section 0"
    assert consumed < 1_000  # nowhere near the 40,000 lines available


def test_memory_stays_bounded_for_many_small_blocks() -> None:
    """``tracemalloc`` measures Python allocations only, not total process memory."""
    sections = 20_000  # about 1.6 MB of source text
    source_chars = sum(len(line) for line in many_small_sections(sections))

    gc.collect()
    tracemalloc.start()
    try:
        count = sum(1 for _ in extract_headings(many_small_sections(sections), window_chars=4_096))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert count == sections
    # Retaining the document (or its tokens) would cost many times the source size.
    assert peak < source_chars // 4
