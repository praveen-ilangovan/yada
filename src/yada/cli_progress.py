"""The CLI's progress display: ``ProgressEvent`` s drawn on a text stream (stderr).

On a terminal, a finished stage is a line with a checkmark, and the stage in progress is a live
block, redrawn in place as events arrive: a spinner, its counts and percentage when known, and
its elapsed time. Anywhere else (a log file, a pipe), only plain lines are written: each finished
stage, and a line at every quarter of a long stage. Progress is drawn as events arrive; nothing
runs in the background.
"""

import time
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TextIO

from yada.progress import ProgressEvent, Stage


@dataclass(frozen=True, slots=True)
class _Label:
    running: str
    done: str
    unit: str | None = None
    """What ``done`` and ``total`` count while running (e.g. "pages")."""
    finished_unit: str | None = None
    """What the finished count is shown as; nothing is shown when ``None``."""


LABELS: dict[Stage, _Label] = {
    Stage.STORE: _Label("Storing document", "Document stored"),
    Stage.LOAD_PARSER: _Label("Loading layout model", "Layout model loaded"),
    Stage.EXTRACT_TEXT: _Label("Extracting text", "Text extracted", "pages", "pages"),
    Stage.ANALYSE_LAYOUT: _Label("Analysing layout", "Layout analysed", "pages", "pages"),
    Stage.PARSE: _Label("Parsing document", "Document parsed", None, "blocks"),
    Stage.BUILD_UNITS: _Label("Building embedding units", "Embedding units", None, "FEUs"),
    Stage.EMBED: _Label("Generating embeddings", "Embeddings generated", "units", "vectors"),
    Stage.PERSIST: _Label("Saving embeddings", "Embeddings persisted"),
    Stage.REUSE: _Label("Reading stored embeddings", "Embeddings already stored", None, "vectors"),
}

_WIDTH = max(len(text) for label in LABELS.values() for text in (label.running, label.done)) + 2  # the label column
_SHOW_DURATION = 2.0  # seconds: a finished stage that took longer shows how long
_REDRAW = 0.1  # seconds: the live block is redrawn at most this often (and always when a stage changes)
_SPINNER, _ASCII_SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏", "|/-\\"


def elapsed(seconds: float) -> str:
    """``seconds`` as people read a duration: ``35s``, ``3m 41s``, ``1h 02m``."""
    whole = int(seconds)
    if whole < 60:
        return f"{whole}s"
    if whole < 3600:
        return f"{whole // 60}m {whole % 60:02d}s"
    return f"{whole // 3600}h {whole % 3600 // 60:02d}m"


class ProgressDisplay:
    """A ``Progress`` callback that draws on ``stream``; ``hidden`` stages are not shown."""

    def __init__(
        self,
        stream: TextIO,
        *,
        interactive: bool | None = None,
        hidden: frozenset[Stage] = frozenset(),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._stream = stream
        self._interactive = stream.isatty() if interactive is None else interactive
        self._hidden = hidden
        self._clock = clock
        unicode = _can_encode(stream, "✓✗" + _SPINNER)
        self._tick, self._cross = ("✓", "✗") if unicode else ("+", "x")
        self._spinner = _SPINNER if unicode else _ASCII_SPINNER
        self._frame = 0
        self._open: list[tuple[Stage, float, ProgressEvent]] = []  # unfinished stages, innermost last
        self._live = 0  # lines of the live block on screen
        self._drawn = 0.0  # when the live block was last drawn
        self._quarters: dict[Stage, int] = {}  # plain mode: the last quarter reported

    @property
    def interactive(self) -> bool:
        return self._interactive

    def __call__(self, event: ProgressEvent) -> None:
        if event.stage in self._hidden:
            return
        now = self._clock()
        index = next((i for i, (stage, _, _) in enumerate(self._open) if stage is event.stage), None)
        started = self._open[index][1] if index is not None else now
        if index is not None:
            del self._open[index]
        if event.finished:
            self._clear()
            self._write(self._finished_line(event, now - started) + "\n")
            self._draw(now, force=True)
            return
        changed = index is None
        self._open.append((event.stage, started, event))
        if self._interactive:
            self._draw(now, force=changed)
        else:
            self._plain_progress(event, now - started)

    def message(self, text: str) -> None:
        """A line of text (e.g. a heading), above the live block."""
        self._clear()
        self._write(text + "\n")
        self._draw(self._clock(), force=True)

    @contextmanager
    def capturing_warnings(self) -> Iterator[None]:
        """Show Python warnings raised meanwhile (e.g. by a model's runtime as it loads) as lines above
        the live block, instead of letting them break into it. Output that bypasses Python (written
        straight to the stream's file descriptor) cannot be caught."""
        shown = warnings.showwarning

        def show(
            message: Warning | str,
            category: type[Warning],
            filename: str,
            lineno: int,
            file: TextIO | None = None,
            line: str | None = None,
        ) -> None:
            self.message(f"warning: {category.__name__}: {message}")

        warnings.showwarning = show
        try:
            yield
        finally:
            warnings.showwarning = shown

    def fail(self) -> None:
        """Mark the stage in progress, if any, as failed (before the error is reported)."""
        self._clear()
        if self._open:
            stage = self._open[-1][0]
            self._write(f"{self._cross} {LABELS[stage].running}\n")
        self._open.clear()

    def ready(self, title: str, document_id: str, *, stdout_follows: bool) -> None:
        """The closing lines: ``title``, then the document's ID. When ``stdout_follows`` (stdout and
        this stream are the same terminal) the ID itself is left to stdout, after ``ID: ``."""
        self._clear()
        self._open.clear()
        self._write(f"\n{title}\n")
        self._write("ID: " if stdout_follows and self._interactive else f"ID: {document_id}\n")

    # --- drawing ---------------------------------------------------------------------------

    def _finished_line(self, event: ProgressEvent, seconds: float) -> str:
        label = LABELS[event.stage]
        line = f"{self._tick} {label.done:<{_WIDTH}}"
        if label.finished_unit is not None:
            line += f"{event.done:,} {label.finished_unit}"
        if seconds >= _SHOW_DURATION:
            line += f"  ({elapsed(seconds)})"
        return line.rstrip()

    def _running_line(self, event: ProgressEvent, spinner: str) -> str:
        label = LABELS[event.stage]
        line = f"{spinner} {label.running:<{_WIDTH}}"
        if event.total is not None and label.unit is not None:
            line += f"{event.done:,} / {event.total:,} {label.unit}"
            if event.total > 0:
                line += f"   {event.done * 100 // event.total}%"
        return line.rstrip()

    def _draw(self, now: float, *, force: bool) -> None:
        if not self._interactive or not self._open:
            return
        if not force and now - self._drawn < _REDRAW:
            return
        _, started, event = self._open[-1]
        self._clear()
        self._frame = (self._frame + 1) % len(self._spinner)
        self._write(f"{self._running_line(event, self._spinner[self._frame])}\n  Elapsed: {elapsed(now - started)}")
        self._live, self._drawn = 2, now

    def _clear(self) -> None:
        if self._live:
            self._write("\r\x1b[2K" + "\x1b[1A\r\x1b[2K" * (self._live - 1))
            self._live = 0

    def _plain_progress(self, event: ProgressEvent, seconds: float) -> None:
        if not event.total or LABELS[event.stage].unit is None:
            return
        quarter = event.done * 4 // event.total
        if 0 < quarter < 4 and quarter > self._quarters.get(event.stage, 0):
            self._quarters[event.stage] = quarter
            self._write(f"  {self._running_line(event, '').strip()}  ({elapsed(seconds)})\n")

    def _write(self, text: str) -> None:
        self._stream.write(text)
        self._stream.flush()


def _can_encode(stream: TextIO, text: str) -> bool:
    try:
        text.encode(getattr(stream, "encoding", None) or "utf-8")
    except (UnicodeEncodeError, LookupError):
        return False
    return True
