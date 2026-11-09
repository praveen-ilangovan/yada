"""Incremental extraction of top-level Markdown headings with markdown-it-py.

Approach (validated in research Steps 2.3b–2.3c)
------------------------------------------------
CommonMark settles block structure line by line, top to bottom. Once a new
top-level block has started, every earlier top-level block is closed and final.
So the scanner block-parses a window of lines, keeps the headings and reference
definitions that come before the *last* top-level block, drops those lines, and
re-parses from that block's first line with more input appended. If the buffer
holds only one block, the window grows instead; blocks are never split.

Reference definitions and blank lines produce no tokens. Top-level definitions
(found via ``env["references"]``) therefore also count as block starts, and a
buffer that contains only blank lines is dropped, so neither causes unbounded
buffering.

Input contract
--------------
``lines`` yields one source line per item, each with its line terminator
(``\\n``, ``\\r\\n`` or ``\\r``) except possibly the last, as produced by
``io.TextIOWrapper(..., newline="")``. Don't use ``str.splitlines``: it also
splits on form feeds and U+2028, which would shift line numbers.

Buffer limits (characters, not bytes or process memory)
-------------------------------------------------------
- ``window_chars``: how much new text to read before parsing again.
- ``max_buffer_chars``: the largest top-level block (its source lines, as
  reported by markdown-it's ``map``) and the longest single line allowed. A
  block of exactly this size is accepted. Exceeding it raises
  ``BufferLimitError``; nothing is truncated.
- Whole-buffer safety cap: the entire buffer may not exceed
  ``2 * max_buffer_chars``. It protects against pathological buffering that the
  per-block limit does not cover: lines that belong to no block's ``map`` but
  must stay buffered while a single unresolved block might still continue (for
  example, a long run of blank lines after a paragraph). It limits buffered input
  text, not process memory. Some unusual but otherwise valid documents can exceed
  it; they fail with an explicit ``BufferLimitError``, and nothing is silently
  truncated.

The outcome, success or the same ``BufferLimitError``, does not depend on
``window_chars``; only speed does.

Known limitations
-----------------
- One unresolved top-level block (an unclosed fence, a huge list or blockquote)
  must be buffered whole. Memory is bounded by the limits above, but
  tokenisation can allocate far more than the buffered text: in research
  measurements up to roughly 160 bytes per character for nested lists.
- Collected reference definitions grow with the number of definitions in the
  document; the buffer limits do not cover them.
- Correctness relies on CommonMark's block-boundary behaviour as implemented by
  markdown-it-py. It has been differentially tested against whole-document
  parsing but is not formally proven equivalent for every CommonMark input.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import accumulate
from typing import Any

from markdown_it import MarkdownIt

from yada.features.parser.errors import BufferLimitError

DEFAULT_WINDOW_CHARS = 65_536
DEFAULT_MAX_BUFFER_CHARS = 1_048_576

# Block-only parsing: inline parsing is done later, only for heading titles.
_BLOCK_PARSER = MarkdownIt("commonmark").disable("inline")

ReferenceDefinitions = dict[str, dict[str, str]]
"""markdown-it's normalised reference label -> ``{"href": ..., "title": ...}``.

Pass it to inline parsing as ``env={"references": definitions}``. First
definition of a label wins, as in CommonMark.
"""


@dataclass(frozen=True, slots=True)
class RawHeading:
    """A top-level heading before inline processing."""

    level: int
    """Declared heading level (1–6)."""
    content: str
    """Raw inline Markdown of the title (multi-line for setext headings)."""
    start_line: int
    """First source line, 1-based."""
    end_line: int
    """Last source line, 1-based and inclusive (includes a setext underline)."""


def extract_headings(
    lines: Iterable[str],
    *,
    window_chars: int = DEFAULT_WINDOW_CHARS,
    max_buffer_chars: int = DEFAULT_MAX_BUFFER_CHARS,
    front_matter_end_line: int = 0,
) -> Iterator[RawHeading]:
    """Yield top-level headings in document order, reading ``lines`` incrementally.

    ``front_matter_end_line`` is the last line (1-based) of front matter already
    identified at the start of the document; those lines are skipped but still
    counted. ``0`` means there is no front matter.
    """
    _check_options(window_chars, max_buffer_chars, front_matter_end_line)
    return _scan(lines, window_chars, max_buffer_chars, front_matter_end_line, None)


def collect_reference_definitions(
    lines: Iterable[str],
    *,
    window_chars: int = DEFAULT_WINDOW_CHARS,
    max_buffer_chars: int = DEFAULT_MAX_BUFFER_CHARS,
    front_matter_end_line: int = 0,
) -> ReferenceDefinitions:
    """Read all of ``lines`` and return every reference definition in the document.

    Uses the same windowing and limits as :func:`extract_headings`, so a
    document that would exceed the limits fails here too.
    """
    _check_options(window_chars, max_buffer_chars, front_matter_end_line)
    definitions: ReferenceDefinitions = {}
    for _ in _scan(lines, window_chars, max_buffer_chars, front_matter_end_line, definitions):
        pass
    return definitions


def _check_options(window_chars: int, max_buffer_chars: int, front_matter_end_line: int) -> None:
    for name, value in (("window_chars", window_chars), ("max_buffer_chars", max_buffer_chars)):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive int, got {value!r}")
    if window_chars > max_buffer_chars:
        raise ValueError("window_chars must not exceed max_buffer_chars")
    if type(front_matter_end_line) is not int or front_matter_end_line < 0:
        raise ValueError(f"front_matter_end_line must be a non-negative int, got {front_matter_end_line!r}")


class _LineReader:
    """Validates the one-line-per-item contract and rejects oversized lines."""

    def __init__(self, lines: Iterable[str], max_line_chars: int) -> None:
        self._lines = iter(lines)
        self._max_line_chars = max_line_chars
        self.line_count = 0
        self.eof = False
        self._previous_unterminated = False
        self._previous_ended_with_cr = False

    def read(self) -> str | None:
        if self.eof:
            return None
        line = next(self._lines, None)
        if line is None:
            self.eof = True
            return None
        self.line_count += 1
        self._validate(line)
        if len(line) > self._max_line_chars:
            raise BufferLimitError(self._max_line_chars, len(line), self.line_count)
        return line

    def _validate(self, line: str) -> None:
        number = self.line_count
        if not isinstance(line, str):
            raise TypeError(f"line {number}: expected str, got {type(line).__name__}")
        if self._previous_unterminated:
            raise ValueError(f"line {number - 1} has no line terminator but is not the last line")
        if not line:
            raise ValueError(f"line {number} is empty; every line must include its terminator")
        if self._previous_ended_with_cr and line.startswith("\n"):
            raise ValueError(f"lines {number - 1}-{number} split a CRLF terminator")
        if line.endswith("\r\n"):
            body = line[:-2]
        elif line.endswith(("\n", "\r")):
            body = line[:-1]
        else:
            body = line
        if "\n" in body or "\r" in body:
            raise ValueError(f"line {number} contains more than one line")
        self._previous_unterminated = body is line
        self._previous_ended_with_cr = line.endswith("\r")


def _top_level_blocks(tokens: list[Any], references: dict[str, Any]) -> list[tuple[int, int]]:
    """``[start, end)`` line ranges of top-level blocks, including reference definitions."""
    blocks = [tuple(t.map) for t in tokens if t.level == 0 and t.nesting >= 0 and t.map]
    for ref in references.values():
        start, end = ref["map"]
        if not any(a <= start < b for a, b in blocks):  # skip definitions inside containers
            blocks.append((start, end))
    return sorted(blocks)


def _scan(
    lines: Iterable[str],
    window_chars: int,
    max_buffer_chars: int,
    front_matter_end_line: int,
    definitions: ReferenceDefinitions | None,
) -> Iterator[RawHeading]:
    reader = _LineReader(lines, max_buffer_chars)
    for _ in range(front_matter_end_line):
        if reader.read() is None:
            raise ValueError(f"front_matter_end_line {front_matter_end_line} is beyond the end of the input")

    hard_cap = 2 * max_buffer_chars
    buffer: list[str] = []
    buffer_chars = 0
    base = front_matter_end_line  # number of source lines before buffer[0]
    target = window_chars

    while True:
        while buffer_chars < target and (line := reader.read()) is not None:
            buffer.append(line)
            buffer_chars += len(line)

        env: dict[str, Any] = {}
        tokens = _BLOCK_PARSER.parse("".join(buffer), env)
        references = env.get("references", {})
        blocks = _top_level_blocks(tokens, references)

        offsets = list(accumulate(map(len, buffer), initial=0))
        for start, end in blocks:
            size = offsets[end] - offsets[start]
            if size > max_buffer_chars:
                raise BufferLimitError(max_buffer_chars, size, base + start + 1)

        if reader.eof or not blocks:
            boundary = len(buffer)  # everything is final (or only blank lines)
        elif blocks[-1][0] > 0:
            boundary = blocks[-1][0]  # keep the last block: it may continue
        else:
            # A single, unresolved block fills the buffer: read more, never split it.
            if buffer_chars > hard_cap:
                raise BufferLimitError(max_buffer_chars, buffer_chars, base + 1)
            target = min(buffer_chars + max(buffer_chars, window_chars), hard_cap + 1)
            continue

        for i, token in enumerate(tokens):
            if token.type == "heading_open" and token.level == 0 and token.map[0] < boundary:
                yield RawHeading(
                    level=int(token.tag[1:]),
                    content=tokens[i + 1].content,
                    start_line=base + token.map[0] + 1,
                    end_line=base + token.map[1],
                )
        if definitions is not None:
            for label, ref in references.items():
                if ref["map"][1] <= boundary:
                    definitions.setdefault(label, {"href": ref["href"], "title": ref["title"]})

        if reader.eof:
            return
        del buffer[:boundary]
        base += boundary
        buffer_chars = offsets[-1] - offsets[boundary]
        target = min(buffer_chars + window_chars, hard_cap + 1)
