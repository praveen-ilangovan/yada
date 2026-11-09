"""Known, fatal document parsing failures.

Recoverable conditions are reported as ``Diagnostic`` records instead.

Each exception passes its structured fields to ``Exception.__init__`` in
constructor order and builds its message in ``__str__``. This keeps the
attributes available for programmatic handling and lets the exceptions survive
pickling (e.g. across process boundaries) without custom reduce logic.

When raising one of these for a lower-level failure, chain it explicitly
(``raise SourceDecodingError(...) from exc``) so the original cause is kept.
"""

from pathlib import Path

from yada.errors import YadaError


def _where(path: Path | None) -> str:
    return f" in {path}" if path is not None else ""


class ParseError(YadaError):
    """Base class for known document parsing failures."""


class SourceIdentityError(ParseError):
    """The source's actual content hash differs from its recorded identity."""

    def __init__(self, expected: str, actual: str, path: Path | None = None) -> None:
        super().__init__(expected, actual, path)
        self.expected = expected
        self.actual = actual
        self.path = path

    def __str__(self) -> str:
        return (
            f"Source content{_where(self.path)} has identity {self.actual}, "
            f"but {self.expected} was recorded"
        )


class SourceDecodingError(ParseError):
    """Source text cannot be decoded, or contains prohibited characters.

    Location fields are optional: report what can be determined, never guess.
    ``byte_offset`` is 0-based; ``line`` is 1-based.
    """

    def __init__(
        self,
        reason: str,
        path: Path | None = None,
        byte_offset: int | None = None,
        line: int | None = None,
    ) -> None:
        super().__init__(reason, path, byte_offset, line)
        self.reason = reason
        self.path = path
        self.byte_offset = byte_offset
        self.line = line

    def __str__(self) -> str:
        location = [f"line {self.line}"] if self.line is not None else []
        if self.byte_offset is not None:
            location.append(f"byte offset {self.byte_offset}")
        suffix = f" ({', '.join(location)})" if location else ""
        return f"Cannot decode source{_where(self.path)}: {self.reason}{suffix}"


class BufferLimitError(ParseError):
    """A single input block needs more buffered text than the configured limit.

    Sizes are in characters. ``start_line`` (1-based) is where the oversized
    block begins, when known.
    """

    def __init__(
        self,
        limit: int,
        size: int | None = None,
        start_line: int | None = None,
        path: Path | None = None,
    ) -> None:
        super().__init__(limit, size, start_line, path)
        self.limit = limit
        self.size = size
        self.start_line = start_line
        self.path = path

    def __str__(self) -> str:
        block = f"Block starting at line {self.start_line}" if self.start_line else "A block"
        size = f" ({self.size:,} characters buffered)" if self.size is not None else ""
        return f"{block}{_where(self.path)} exceeds the {self.limit:,}-character buffer limit{size}"
