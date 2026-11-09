"""Markdown (CommonMark) adapter: ``LocalFileSource`` in, ``ParseRecord`` stream out.

Pass 1 validates the whole source before any record is emitted:

1. SHA-256 of the bytes must match ``source.document_id``.
2. Front matter is located (a delimiter scan; usually only line 1 is read).
3. Every line is decoded as strict UTF-8 (optional BOM), NUL characters are
   rejected, buffer limits are enforced, and reference definitions are collected.
4. Headings that front matter would hide if read as Markdown are found, and
   their titles rendered.

Pass 2 re-reads the file and yields records incrementally: an optional
front-matter diagnostic, then one ``SectionRecord`` per top-level heading.

Contract: the source is a completed, saved document that does not change while
it is parsed. Modifying it during parsing is unsupported and not detected.
Each pass opens the file afresh; nothing holds the whole document in memory.
"""

import codecs
import re
from collections.abc import Iterator
from contextlib import closing, contextmanager
from itertools import islice
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token

from yada.domain import Diagnostic, LocalFileSource, MarkdownSpan, ParseRecord
from yada.domain.source import DEFAULT_CHUNK_SIZE, sha256_document_id
from yada.features.parser.errors import (
    BufferLimitError,
    ParseError,
    SourceDecodingError,
    SourceIdentityError,
)
from yada.features.parser.formats.markdown.windowing import (
    DEFAULT_MAX_BUFFER_CHARS,
    DEFAULT_WINDOW_CHARS,
    RawHeading,
    ReferenceDefinitions,
    _check_options,
    collect_reference_definitions,
    extract_headings,
)
from yada.features.parser.sections import HeadingObservation, SectionBuilder

MEDIA_TYPE = "text/markdown"
SHADOWED_HEADINGS = "markdown.front_matter.shadowed_headings"
_SHADOWED_EXAMPLES = 3  # headings kept for the diagnostic; the rest are only counted

# Front matter: line 1 is exactly "---"; it closes at the first later line that is
# exactly "---" or "..." (YAML's document end). Trailing spaces/tabs are allowed.
_FRONT_MATTER_OPEN = re.compile(r"---[ \t]*(?:\r\n|\n|\r)?")
_FRONT_MATTER_CLOSE = re.compile(r"(?:---|\.\.\.)[ \t]*(?:\r\n|\n|\r)?")

_INLINE_PARSER = MarkdownIt("commonmark")
_MARKUP_ONLY = {"link_open", "link_close", "em_open", "em_close", "strong_open", "strong_close", "html_inline"}


class MarkdownParser:
    """Parses a Markdown ``LocalFileSource`` into a stream of ``ParseRecord``\\ s.

    Records are only yielded after the whole source has been validated, so known
    content failures (``SourceIdentityError``, ``SourceDecodingError``,
    ``BufferLimitError``) are raised before the first record. Treat a parse as
    complete only once the iterator is exhausted.
    """

    def __init__(
        self,
        *,
        window_chars: int = DEFAULT_WINDOW_CHARS,
        max_buffer_chars: int = DEFAULT_MAX_BUFFER_CHARS,
    ) -> None:
        _check_options(window_chars, max_buffer_chars, 0)
        self._window_chars = window_chars
        self._max_buffer_chars = max_buffer_chars

    def parse(self, source: LocalFileSource) -> Iterator[ParseRecord]:
        if not isinstance(source, LocalFileSource):
            raise TypeError(f"expected LocalFileSource, got {type(source).__name__}")
        if source.media_type != MEDIA_TYPE:
            raise ValueError(f"MarkdownParser handles {MEDIA_TYPE!r}, not {source.media_type!r}")
        return self._records(source)

    # --- passes -------------------------------------------------------------------

    def _records(self, source: LocalFileSource) -> Iterator[ParseRecord]:
        path = source.path
        with _path_context(path):
            front_matter_end, definitions, shadowed_count, examples = self._validate(source)
        if shadowed_count:
            yield _shadowed_headings_diagnostic(source.document_id, front_matter_end, shadowed_count, examples)

        builder = SectionBuilder(source.document_id)
        with closing(_lines(path, self._max_buffer_chars)) as lines:
            for heading in extract_headings(lines, front_matter_end_line=front_matter_end, **self._limits):
                yield builder.add_heading(_observation(heading, definitions))

    def _validate(
        self, source: LocalFileSource
    ) -> tuple[int, ReferenceDefinitions, int, list[tuple[RawHeading, str]]]:
        path = source.path
        with path.open("rb") as stream:
            actual = sha256_document_id(stream, DEFAULT_CHUNK_SIZE)
        if actual != source.document_id:
            raise SourceIdentityError(source.document_id, actual, path)

        with closing(_lines(path, self._max_buffer_chars)) as lines:
            front_matter_end = _front_matter_end(lines)
        with closing(_lines(path, self._max_buffer_chars)) as lines:
            definitions = collect_reference_definitions(
                lines, front_matter_end_line=front_matter_end, **self._limits
            )

        # Read the body between the delimiters as Markdown. Count every heading it
        # would contain, but keep only a few examples so memory stays bounded.
        shadowed_count = 0
        examples: list[tuple[RawHeading, str]] = []
        if front_matter_end > 2:
            with closing(_lines(path, self._max_buffer_chars)) as lines:
                body = islice(lines, front_matter_end - 1)  # stop before the closing delimiter
                for heading in extract_headings(body, front_matter_end_line=1, **self._limits):
                    shadowed_count += 1
                    if len(examples) < _SHADOWED_EXAMPLES:
                        examples.append((heading, _visible_title(heading, definitions)))
        return front_matter_end, definitions, shadowed_count, examples

    @property
    def _limits(self) -> dict[str, int]:
        return {"window_chars": self._window_chars, "max_buffer_chars": self._max_buffer_chars}


# --- reading and validation ----------------------------------------------------------


def _lines(path: Path, max_line_chars: int) -> Iterator[str]:
    """Strictly decoded lines with terminators, like ``TextIOWrapper(newline="")``.

    Raises ``SourceDecodingError`` for invalid UTF-8 or NUL characters and
    ``BufferLimitError`` for a line longer than ``max_line_chars``, without ever
    reading more than ``max_line_chars + 1`` characters of one line.
    """
    with path.open(encoding="utf-8-sig", errors="strict", newline="") as text:
        number = 0
        while True:
            try:
                line = text.readline(max_line_chars + 1)
            except UnicodeDecodeError as exc:
                offset = _first_invalid_utf8_offset(path)
                raise SourceDecodingError(exc.reason, path, offset, _line_at(path, offset)) from exc
            if not line:
                return
            number += 1
            if len(line) > max_line_chars:
                raise BufferLimitError(max_line_chars, None, number, path)
            if "\x00" in line:
                offset = _first_nul_offset(path)
                raise SourceDecodingError("contains a NUL character (U+0000)", path, offset, number)
            yield line


def _first_invalid_utf8_offset(path: Path) -> int | None:
    """Exact byte offset of the first invalid UTF-8 sequence (error path only).

    Plain ``utf-8`` on purpose: a BOM is valid UTF-8, and the ``utf-8-sig``
    decoder reports positions relative to the text after the BOM.
    """
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
    consumed = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(DEFAULT_CHUNK_SIZE)
            pending = len(decoder.getstate()[0])
            try:
                decoder.decode(chunk, final=not chunk)
            except UnicodeDecodeError as exc:
                return consumed - pending + exc.start
            if not chunk:
                return None
            consumed += len(chunk)


def _first_nul_offset(path: Path) -> int | None:
    """Byte offset of the first NUL; in UTF-8, byte 0x00 only ever encodes U+0000."""
    consumed = 0
    with path.open("rb") as stream:
        while chunk := stream.read(DEFAULT_CHUNK_SIZE):
            if (index := chunk.find(b"\x00")) != -1:
                return consumed + index
            consumed += len(chunk)
    return None


def _line_at(path: Path, offset: int | None) -> int | None:
    """1-based line containing ``offset``; ``\\n``, ``\\r\\n`` and ``\\r`` end lines.

    Counts in chunks (error path only), so it never holds the file in memory.
    """
    if offset is None:
        return None
    terminators = 0
    previous_ended_with_cr = False
    remaining = offset
    with path.open("rb") as stream:
        while remaining and (chunk := stream.read(min(DEFAULT_CHUNK_SIZE, remaining))):
            remaining -= len(chunk)
            terminators += chunk.count(b"\n") + chunk.count(b"\r") - chunk.count(b"\r\n")
            if previous_ended_with_cr and chunk.startswith(b"\n"):
                terminators -= 1  # a CRLF split across chunks is one terminator
            previous_ended_with_cr = chunk.endswith(b"\r")
    return terminators + 1


@contextmanager
def _path_context(path: Path) -> Iterator[None]:
    """Add the source path to buffer-limit errors raised by the path-agnostic windowing."""
    try:
        yield
    except BufferLimitError as exc:
        if exc.path is not None:
            raise
        raise BufferLimitError(exc.limit, exc.size, exc.start_line, path) from exc


# --- front matter ----------------------------------------------------------------------


def _front_matter_end(lines: Iterator[str]) -> int:
    """Last line (1-based) of front matter at the start of the document, or 0."""
    first = next(lines, None)
    if first is None or not _FRONT_MATTER_OPEN.fullmatch(first):
        return 0
    for number, line in enumerate(lines, start=2):
        if _FRONT_MATTER_CLOSE.fullmatch(line):
            return number
    return 0  # no closing delimiter: not front matter


def _shadowed_headings_diagnostic(
    document_id: str, front_matter_end: int, count: int, examples: list[tuple[RawHeading, str]]
) -> Diagnostic:
    listed = ", ".join(f'"{title}" (line {heading.start_line})' for heading, title in examples)
    if count == 1:
        found = f"1 line that would be interpreted as a Markdown heading: {listed}."
    elif count <= len(examples):
        found = f"{count} lines that would be interpreted as Markdown headings: {listed}."
    else:
        found = (
            f"{count} lines that would be interpreted as Markdown headings. "
            f"First {len(examples)} examples: {listed}."
        )
    return Diagnostic(
        document_id=document_id,
        code=SHADOWED_HEADINGS,
        message=(
            f"Front matter (lines 1-{front_matter_end}) contains {found} "
            "These may be intentional YAML comments or content; the interpretation is ambiguous. "
            "The block was excluded from section discovery."
        ),
        span=MarkdownSpan(start_line=1, end_line=front_matter_end),
        related=tuple(MarkdownSpan(start_line=h.start_line, end_line=h.end_line) for h, _ in examples),
    )


# --- headings -----------------------------------------------------------------------


def _observation(heading: RawHeading, definitions: ReferenceDefinitions) -> HeadingObservation:
    return HeadingObservation(
        level=heading.level,
        title=_visible_title(heading, definitions),
        span=MarkdownSpan(start_line=heading.start_line, end_line=heading.end_line),
    )


def _visible_title(heading: RawHeading, definitions: ReferenceDefinitions) -> str:
    env: dict[str, Any] = {"references": definitions}
    tokens = _INLINE_PARSER.parseInline(heading.content, env)
    try:
        return _visible_text(tokens[0].children or [])
    except _UnsupportedToken as exc:
        raise ParseError(
            f"Heading at line {heading.start_line} contains unsupported inline Markdown ({exc.args[0]!r}); "
            "refusing to drop its text"
        ) from None


class _UnsupportedToken(Exception):
    pass


def _visible_text(tokens: list[Token]) -> str:
    """Visible text of inline tokens: markup is dropped, text kept; soft breaks
    become spaces, hard breaks newlines, images contribute their alt text."""
    parts: list[str] = []
    for token in tokens:
        if token.type in ("text", "text_special", "code_inline"):
            parts.append(token.content)
        elif token.type == "softbreak":
            parts.append(" ")
        elif token.type == "hardbreak":
            parts.append("\n")
        elif token.type == "image":
            parts.append(_visible_text(token.children or []))
        elif token.type not in _MARKUP_ONLY:
            raise _UnsupportedToken(token.type)
    return "".join(parts)
