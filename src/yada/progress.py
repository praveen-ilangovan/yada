"""Progress reporting: what long operations tell their caller as they go, independent of any display.

An operation that can take a while (parsing, embedding) takes an optional ``Progress`` callback and
calls it with a ``ProgressEvent`` when a stage starts, as it advances, and when it finishes. The
callback decides what to show, if anything (the CLI draws it on stderr); the default does nothing.
A stage that fails simply never finishes: the caller sees the error.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class Stage(StrEnum):
    """The stages of making a document ready: ingesting, parsing and embedding it."""

    STORE = "store"
    """The original is stored (finished only)."""
    LOAD_PARSER = "load_parser"
    """The parser for the document's format is made (for PDF, the layout model is loaded)."""
    EXTRACT_TEXT = "extract_text"
    """PDF: the pages' text is extracted; ``done`` and ``total`` are pages."""
    ANALYSE_LAYOUT = "analyse_layout"
    """PDF: each page's layout is detected; ``done`` and ``total`` are pages."""
    PARSE = "parse"
    """The document is parsed and its blocks stored; finished with ``done`` the number of blocks."""
    BUILD_UNITS = "build_units"
    """The document's units (FEUs) are generated and stored; finished with ``done`` the number of units."""
    EMBED = "embed"
    """The units are embedded; ``done`` and ``total`` are units."""
    PERSIST = "persist"
    """The vectors are stored."""
    REUSE = "reuse"
    """Vectors already stored under the spec are used instead (finished only, ``done`` the number of vectors)."""


@dataclass(frozen=True, slots=True)
class ProgressEvent:
    """A stage started (``done`` 0, not ``finished``), advanced, or finished."""

    stage: Stage
    done: int = 0
    total: int | None = None
    """How much there is to do, when it is known."""
    finished: bool = False


Progress = Callable[[ProgressEvent], None]


def no_progress(event: ProgressEvent) -> None:
    """The default ``Progress``: reports nothing."""
