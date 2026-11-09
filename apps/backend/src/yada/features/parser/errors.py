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
    """Input needs more buffering or decompression than a configured limit allows.

    ``unit`` is ``"character"`` (decoded text, the default) or ``"byte"``
    (decompressed bytes). ``start_line`` (1-based) is where an oversized text
    block begins, and ``part`` names a package part, when known.

    ``already_decompressed`` is set only for a *prediction*: ``size`` is then
    the estimated total that completing the work would need (of which
    ``already_decompressed`` bytes have been used), not bytes actually
    decompressed. Otherwise ``size`` is what was actually buffered or decompressed.
    """

    def __init__(
        self,
        limit: int,
        size: int | None = None,
        start_line: int | None = None,
        path: Path | None = None,
        unit: str = "character",
        part: str | None = None,
        already_decompressed: int | None = None,
    ) -> None:
        super().__init__(limit, size, start_line, path, unit, part, already_decompressed)
        self.limit = limit
        self.size = size
        self.start_line = start_line
        self.path = path
        self.unit = unit
        self.part = part
        self.already_decompressed = already_decompressed

    def __str__(self) -> str:
        if self.part is not None:
            subject = f"Part {self.part}"
        elif self.start_line:
            subject = f"Block starting at line {self.start_line}"
        else:
            subject = "A block"
        if self.already_decompressed is not None and self.size is not None:
            return (
                f"{subject}{_where(self.path)} would need an estimated {self.size:,} {self.unit}s in total, "
                f"exceeding the {self.limit:,}-{self.unit} decompression limit "
                f"({self.already_decompressed:,} already decompressed; "
                f"{self.size - self.already_decompressed:,} more required to finish)"
            )
        limit, verb = ("buffer", "buffered") if self.unit == "character" else ("decompression", "decompressed")
        size = f" ({self.size:,} {self.unit}s {verb})" if self.size is not None else ""
        return f"{subject}{_where(self.path)} exceeds the {self.limit:,}-{self.unit} {limit} limit{size}"


class SourceStructureError(ParseError):
    """The source's container or markup structure is invalid, unsafe or unsupported.

    Examples: a corrupt or unsafe ZIP package, missing or ambiguous required
    parts, invalid relationships, malformed XML, or Strict OOXML. ``part`` names
    the package part; ``line`` and ``column`` (both 1-based) locate an XML error.
    """

    def __init__(
        self,
        reason: str,
        path: Path | None = None,
        part: str | None = None,
        line: int | None = None,
        column: int | None = None,
    ) -> None:
        super().__init__(reason, path, part, line, column)
        self.reason = reason
        self.path = path
        self.part = part
        self.line = line
        self.column = column

    def __str__(self) -> str:
        location = f"line {self.line}, column {self.column}" if self.line is not None else ""
        where = " in ".join(x for x in (self.part, str(self.path) if self.path else None) if x)
        context = ", ".join(x for x in (where and f"in {where}", location) if x)
        return f"Invalid source structure: {self.reason}" + (f" ({context})" if context else "")
