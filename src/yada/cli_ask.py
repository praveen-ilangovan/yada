"""``yada ask`` on an interactive terminal: its progress, live on stderr, and the turn it ends with, on stdout.

Each stream is drawn for what it is, apart from the other (``interactive``). Where a stream is not an interactive
terminal (a file, a pipe, ``TERM=dumb``), the CLI writes the plain lines it always has (``yada.cli``): what scripts
read is unchanged. Here, the same facts the web app shows, told in its words:

- **Progress.** The steps are the session's activity as ``SessionService.progress`` tells it (the web app's, from the
  same log), each a permanent line once it completes, so the list stays readable however long it grows. Beneath them,
  live (redrawn in place, the only lines that are): what the run is doing now, as the harness says it (``phase_of``,
  the same signal a job records), with a spinner; then how many steps there have been and this run's elapsed time,
  ticking during long model calls. When the run ends, the live lines give way to one that says how it ended.
- **The turn.** The answer rendered from its Markdown; the analysis's Overview; its sources, by document and
  section, each section's whole path wrapped rather than cut (a terminal cannot reveal what it hides), with the
  citations' validation; then how to follow up or continue.

What happened is never interpreted here: the backend's projections tell it (``progress``, ``phase_of``, ``details``).
Only the phrasing is this module's, and it mirrors the web app's, word for word: ``@yada/core``'s ``phaseLabel``,
``analysisOutcome``, ``pauseLabel``, ``servedBy`` and ``sourcesByDocument`` (``packages/core/src/domain``), and the
app's ``AnalysisSources`` validation texts and ``analysisFormat`` (``clock``, ``duration``, ``pageRange``,
``counted``). Change one, change the other (``tests/test_cli_presentation.py`` pins these words).

Emphasis is typographic: bold, dim, blank lines, and a subtle rule beneath the turn's two headings; no boxes. Colour
is functional only, from the terminal's own palette: green for citations that all resolve, amber for warnings (some
do not, a pause), red for errors. ``NO_COLOR`` removes it (Rich honours it); ``TERM=dumb`` is never drawn on here.
Where the terminal's encoding has no ✓ or spinner, ASCII stands in.
"""

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

from rich import box
from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.constrain import Constrain
from rich.live import Live
from rich.markdown import CodeBlock, Heading, ListElement, Markdown, MarkdownElement, TableElement
from rich.padding import Padding
from rich.rule import Rule
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

from yada.agent.details import ModelUse, SourceDetail, TurnDetails
from yada.agent.events import Outcome, TurnFinished, TurnPaused, TurnStarted
from yada.agent.final import Validation
from yada.agent.harness import AgentNotice, Resuming
from yada.agent.history import TokenUsage, TurnState
from yada.ids import SessionId
from yada.llm import Usage
from yada.services.session_service import UNCHANGED, SessionService, SessionTurn, phase_of

THEME = Theme(
    {
        "muted": "dim",
        "strong": "bold",
        "rule": "dim",
        "success": "green",
        "warning": "yellow",
        "warning.strong": "bold yellow",
        "error": "red",
        "markdown.h1": "bold",
        "markdown.h2": "bold",
        "markdown.h3": "bold",
        "markdown.h4": "bold",
        "markdown.h5": "bold",
        "markdown.h6": "bold",
        "markdown.strong": "bold",
        "markdown.em": "italic",
        "markdown.emph": "italic",
        "markdown.code": "bold",
        "markdown.code_block": "none",
        "markdown.item.bullet": "dim",
        "markdown.item.number": "dim",
        "markdown.link": "underline",
        "markdown.link_url": "dim",
        "markdown.block_quote": "dim",
        "markdown.hr": "dim",
        "markdown.table.header": "bold",
        "markdown.table.border": "dim",
    }
)
"""Bold and dim; colour only where it means something (success, warning, error), from the terminal's palette."""


def console(*, stderr: bool) -> Console:
    """A console on stdout or stderr, drawn as this module draws."""
    return Console(stderr=stderr, theme=THEME, highlight=False, emoji=False)


def error(terminal: Console, message: str) -> None:
    """An error, a line apart, ``Error:`` in red (the words are ``_fail``'s, as on a plain stderr)."""
    terminal.print()
    terminal.print(Text.assemble(("Error:", "error"), f" {message}"))


def interactive(terminal: Console) -> bool:
    """Whether ``terminal`` is drawn on here: an interactive terminal that can be redrawn (not ``TERM=dumb``)."""
    return terminal.is_terminal and not terminal.is_dumb_terminal


# --- the web app's words ---------------------------------------------------------------------------------------------

DOING = {
    "search_passages": "Searching passages",
    "search_section_titles": "Searching section titles",
    "list_documents": "Listing documents",
    "look_up_document": "Looking up a document",
    "list_sections": "Listing sections",
    "look_through": "Looking through a document",
    "navigate": "Moving through a document",
    "read_section": "Reading a section",
    "read_document": "Reading a document",
    "read_page": "Reading a page",
    "create_note": "Making a note",
    "update_note": "Updating a note",
    "delete_note": "Deleting a note",
    "review_notes": "Reviewing its notes",
    "check_coverage": "Checking how much it has read",
    "review_analysis": "Looking back at its analysis",
}
"""What a tool call is doing, by its action (``@yada/core``'s ``DOING``)."""


def phase_label(kind: str | None, detail: dict[str, Any] | None) -> str | None:
    """What the run is doing, in words (``phaseLabel``); nothing between phases."""
    if kind is None:
        return None
    if kind == "model":
        return "Waiting for the analyser…"
    if kind == "curating":
        return "Curating the context…"
    detail = detail or {}
    action, query, page = detail.get("action"), detail.get("query"), detail.get("page")
    doing = DOING.get(action, "Running a tool") if action is not None else "Running a tool"
    if query is not None:
        return f"{doing} “{query}”…"
    if page is not None and action == "read_page":
        return f"Reading page {page}…"
    return f"{doing}…"


def analysis_outcome(state: TurnState, outcome: Outcome | None) -> str:
    """How a turn's analysis ended, in a word (``analysisOutcome``)."""
    if state is TurnState.FINISHED:
        return "Answered"
    if state is TurnState.INTERRUPTED:
        return "Interrupted"
    return "Stopped" if outcome is Outcome.STOPPED else "Paused"


PAUSE_LABELS = {
    Outcome.STEP_LIMIT: "Step limit reached",
    Outcome.CONTEXT_LIMIT: "Context limit reached",
    Outcome.TRUNCATED: "Output limit reached",
    Outcome.MODEL_FAILED: "Model responses unusable",
    Outcome.UNSUBMITTED: "Answer not submitted",
    Outcome.STOPPED: "Stopped on request",
}
"""Why an analysis paused (``PAUSE_LABELS``)."""


def pause_label(outcome: Outcome | None, reason: str | None) -> str | None:
    """Why an analysis paused, in a few words; an outcome without words of its own, by its reason (``pauseLabel``)."""
    return (PAUSE_LABELS.get(outcome) if outcome is not None else None) or reason


VALIDATION = {
    Validation.VALID: "All citations resolved",
    Validation.PARTIALLY_VALID: "Some citations do not refer to a passage that was presented.",
    Validation.UNVERIFIABLE: "No citation refers to a passage that was presented, or the answer cites none.",
}
"""How the citations check out (``AnalysisSources``)."""

VALIDATION_NOTE = (
    "Citation validation confirms that referenced evidence was presented to the model, not that the answer is correct."
)

PROTOCOL_NAMES = {
    "ollama": "Ollama API",
    "openai_responses": "OpenAI Responses API",
    "openai_compatible": "OpenAI-compatible API",
}
"""An integration protocol as people see it: the API YADA speaks to the model with (``protocolName``)."""


def served_by(protocol: str | None, provider_name: str | None) -> str | None:
    """What a model is said to be served by (``servedBy``): the provider its profile names; else only the protocol,
    named as an API; nothing when neither is recorded. Never read from the model's name or endpoint."""
    if provider_name:
        return provider_name
    return PROTOCOL_NAMES.get(protocol, protocol) if protocol is not None else None


def clock(seconds: float) -> str:
    """A running time as a clock: ``01:24``, ``1:02:03`` (``clock``)."""
    whole = max(0, int(seconds))
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def duration(seconds: float) -> str:
    """A duration in words: ``42 s``, ``4 min 2 s``, ``1 h 5 min``, ``2 d 3 h`` (``duration``)."""
    s = round(seconds)
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min {s % 60} s"
    minutes = s // 60
    if minutes < 24 * 60:
        return f"{minutes // 60} h {minutes % 60} min"
    hours = minutes // 60
    return f"{hours // 24} d {hours % 24} h"


EN_DASH = "\u2013"
PATH_SEPARATOR = " \u203a "
"""Between the sections of a path, as the web app joins them: a single right-pointing angle quotation mark."""


def counted(value: int, one: str, many: str | None = None) -> str:
    """``value`` of ``one``: ``1 step``, ``1,204 steps`` (``counted``)."""
    return f"{value:,} {one if value == 1 else (many or one + 's')}"


def page_range(pages: Sequence[int]) -> str | None:
    """Pages (from 1) as a range: ``p. 4``, ``p. 7``, an en dash, ``9`` (``pageRange``)."""
    if not pages:
        return None
    first, last = pages[0], pages[-1]
    return f"p. {first}" if first == last else f"p. {first}{EN_DASH}{last}"


# --- progress, live on stderr ----------------------------------------------------------------------------------------


class LiveProgress:
    """An investigation's progress on an interactive stderr: an ``Observer``, given every notice of the run.

    ``start`` says which session it is; the question then heads the steps. Each step is printed once, as it completes
    (read from ``progress`` after each notice that ends a phase: the harness records an event before it tells of it).
    Beneath them, two live lines: the current phase (``phase_of``) with a spinner, and the step count with this run's
    elapsed time, redrawn about eight times a second by Rich's own thread, so they move while the model is called.
    ``close`` ends the live lines (always: on completion, a pause, an error, Ctrl-C) and says how the run ended.
    Showing progress never fails the run: a read that fails is skipped, and the next one catches up."""

    def __init__(
        self,
        terminal: Console,
        service: SessionService,
        session_id: SessionId,
        *,
        clock: Callable[[], float] = time.monotonic,
        refresh_per_second: float = 8,
    ) -> None:
        self._terminal, self._service, self._session_id = terminal, service, session_id
        self._clock = clock
        self._refresh = refresh_per_second
        self._cursor = 0
        self._earlier: tuple[tuple[str, bool], ...] = ()  # a resumed turn's steps from its earlier runs
        self._steps = 0
        self._phase: str | None = None
        self._started: float | None = None
        self._live: Live | None = None
        self._closed = False
        ascii_only = not terminal.encoding.lower().startswith("utf")
        self._spinner = Spinner("line" if ascii_only else "dots", style="muted")

    def start(self) -> None:
        """Name the session and its collection, and note where its log is, to follow it from there."""
        conversation = self._service.conversation(self._session_id)
        self._cursor = conversation.cursor
        last = conversation.turns[-1] if conversation.turns else None
        if last is not None and last.state is not TurnState.FINISHED:
            self._earlier = tuple((step.text, step.failed) for step in last.activity)
        summary = conversation.summary
        self._terminal.print()  # a line apart from the command
        self._terminal.print(
            Text.assemble(("Session ", "muted"), summary.session.id, (" · ", "muted"), summary.collection_name)
        )

    def __call__(self, notice: AgentNotice) -> None:
        if isinstance(notice, TurnStarted | Resuming):
            self._begin(notice.question, resumed=isinstance(notice, Resuming))
            return
        phase = phase_of(notice)
        if phase is UNCHANGED:
            return
        kind, detail = phase
        if kind is None:
            self._follow()
        self._phase = phase_label(kind, detail)
        if isinstance(notice, TurnFinished):
            self.close("Answered")
        elif isinstance(notice, TurnPaused):
            self.close("Stopped" if notice.outcome is Outcome.STOPPED else "Paused")

    def close(self, ending: str | None = None) -> None:
        """End the live lines, if they are drawn, and say how the run ended (``ending``: Answered, Paused, Stopped,
        Interrupted). Only once: later calls do nothing."""
        if self._started is None or self._closed:
            return
        self._closed = True
        if self._live is not None:
            self._live.stop()
            self._live = None
        if ending is not None:
            elapsed = clock(self._clock() - self._started)
            self._terminal.print()  # how it ended, a line apart from the steps
            self._terminal.print(Text(f"{ending} · {counted(self._steps, 'step')} · {elapsed}", style="muted"))

    # --- drawing ------------------------------------------------------------------------------------------------------

    def _begin(self, question: str, *, resumed: bool) -> None:
        print_ = self._terminal.print
        print_(Text(question, style="strong"))
        print_()
        print_(Text("Analysing" + (" · resumed" if resumed else ""), style="muted"))
        for text, failed in self._earlier if resumed else ():
            self._step(text, failed)
        self._started = self._clock()
        if not self._terminal.is_terminal:
            return  # no terminal to redraw: the steps alone, and how the run ended
        self._live = Live(
            _Now(self),
            console=self._terminal,
            refresh_per_second=self._refresh,
            transient=True,
            redirect_stdout=False,  # stdout is the answer's: never written to while the run goes on
            redirect_stderr=True,  # a warning meanwhile is printed above the live lines, not through them
        )
        self._live.start()

    def _follow(self) -> None:
        try:
            progress = self._service.progress(self._session_id, self._cursor, readable=True)
        except Exception:  # showing progress never fails the run: the next read catches up
            return
        self._cursor = progress.cursor
        for update in progress.updates:
            if update.kind == "activity" and update.activity is not None:
                self._step(update.activity.text, update.activity.failed)

    def _step(self, text: str, failed: bool) -> None:
        self._steps += 1
        line = Text(text)
        if failed:
            line.append(" (it failed)", style="error")
        self._terminal.print(_indent(line, (0, 0, 0, 2)))

    def _now_lines(self) -> RenderResult:
        now = self._clock()
        elapsed = clock(now - self._started) if self._started is not None else clock(0)
        if self._phase is not None:
            spinner = self._spinner.render(now)
            line = Text.assemble("  ", spinner if isinstance(spinner, Text) else "", " ", (self._phase, "muted"))
            line.no_wrap, line.overflow = True, "ellipsis"
            yield line
        tally = Text(f"  {counted(self._steps, 'step')} · {elapsed}", style="muted")
        tally.no_wrap, tally.overflow = True, "ellipsis"
        yield tally


class _Now:
    """The live lines, drawn afresh at each refresh (each one line at most, so they clear cleanly when resized)."""

    def __init__(self, progress: LiveProgress) -> None:
        self._progress = progress

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        yield from self._progress._now_lines()


# --- the turn, on stdout ---------------------------------------------------------------------------------------------


class _Heading(Heading):
    """A heading as text: bold, left-aligned, set apart as any block is (no centred title, no box)."""

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        self.text.justify = "left"
        yield self.text


class _Table(TableElement):
    """A table with a single rule beneath its header."""

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        for table in super().__rich_console__(console, options):
            if isinstance(table, Table):
                table.box, table.show_edge = box.SIMPLE_HEAD, False
            yield table


class _List(ListElement):
    """A list whose top-level items are a line apart, its nested lists compact."""

    top: bool = False

    @classmethod
    def create(cls, markdown: Markdown, token: Any) -> "_List":
        element = cls(token.type, int(token.attrs.get("start", 1)))
        element.top = token.level == 0  # a list inside an item, or a quote, is not at the top
        return element

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        number = 1 if self.list_start is None else self.list_start
        for index, item in enumerate(self.items):
            if index and self.top:
                yield Text("")
            if self.list_type == "bullet_list_open":
                yield from item.render_bullet(console, options)
            else:
                yield from item.render_number(console, options, number + index, number + len(self.items))


class _Code(CodeBlock):
    """A code block as it was written, indented, in the terminal's own colours (no highlighting, no background)."""

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        yield _indent(Text(str(self.text).rstrip(), style="markdown.code_block"), (0, 0, 0, 4))


class Answer(Markdown):
    """An answer rendered from its Markdown, as written: headings, paragraphs, emphasis, lists, tables, code; links with
    their address in words (not only as a terminal hyperlink); citation markers as the answer gives them."""

    elements: ClassVar[dict[str, type[MarkdownElement]]] = {
        **Markdown.elements,
        "heading_open": _Heading,
        "table_open": _Table,
        "bullet_list_open": _List,
        "ordered_list_open": _List,
        "fence": _Code,
        "code_block": _Code,
    }

    def __init__(self, markup: str) -> None:
        super().__init__(markup, hyperlinks=False)


@dataclass(frozen=True, slots=True)
class _Section:
    headings: tuple[str, ...]
    sources: list[SourceDetail]


def sources_by_document(sources: Sequence[SourceDetail]) -> list[tuple[SourceDetail, list[_Section]]]:
    """The sources by document, each where it is first cited, and in each by section (by its structured path's
    sections), each section where it is first cited, its sources in citation order (``sourcesByDocument``, and
    ``AnalysisSources``'s ``bySection``). Those whose document is no longer stored are not grouped (``_sources`` lists
    them apart). A source recorded before paths were structured is under its section as recorded, whole."""
    documents: dict[str, tuple[SourceDetail, dict[tuple[str, ...], _Section]]] = {}
    for detail in sources:
        source = detail.source
        if not source.available or source.document_id is None:
            continue
        _, sections = documents.setdefault(source.document_id, (detail, {}))
        key: tuple[str, ...]
        if source.section_path is not None:
            key = tuple(str(section.block_id) for section in source.section_path)
            headings = tuple(section.heading or "Heading not known" for section in source.section_path)
        else:  # recorded before paths were structured: its section as recorded, whole
            key = headings = (source.section,) if source.section else ()
        sections.setdefault(key, _Section(headings, [])).sources.append(detail)
    return [(first, list(sections.values())) for first, sections in documents.values()]


_TRAILING = re.compile(r"(?:[ \t]|\x1b\[[0-9;]*m)+$")
_STYLE = re.compile(r"\x1b\[[0-9;]*m")


def trimmed(rendered: str) -> str:
    """``rendered`` without the spaces that pad its lines out to their column or the terminal's width: each line's
    trailing spaces go, the style codes among them stay (so no style is left open). Nothing else changes: indentation,
    blank lines and the spaces within a line are the text's."""
    return "\n".join(
        _TRAILING.sub(lambda tail: "".join(_STYLE.findall(tail.group())), line) for line in rendered.split("\n")
    )


def render_turn(terminal: Console, run: SessionTurn, details: TurnDetails, *, overview: bool) -> None:
    """The turn a run ended with, on an interactive stdout: the answer (or why it paused), the Overview (unless
    ``overview`` is false: ``--quiet``), its sources and validation, and how to follow up or continue. Drawn whole,
    then written without the padding Rich adds to the end of its lines (``trimmed``), so what is copied is the text."""
    with terminal.capture() as captured:
        _render_turn(terminal, run, details, overview=overview)
    terminal.file.write(trimmed(captured.get()))
    terminal.file.flush()


def _render_turn(terminal: Console, run: SessionTurn, details: TurnDetails, *, overview: bool) -> None:
    print_ = terminal.print
    finished = run.result.finished
    if finished:
        print_(Answer(run.result.answer or ""))
    else:
        why = pause_label(details.outcome, details.reason)
        outcome = analysis_outcome(details.state, details.outcome) + (f": {why}." if why else ".")
        print_(Text(outcome, style="warning.strong"))
    if overview:
        print_("\n")  # each part of the turn two lines apart from the one before
        print_(_overview(details, run.session_usage))
    if details.validation is not None or details.sources:
        print_("\n")
        print_(_sources(details, ascii_only=not terminal.encoding.lower().startswith("utf")))
    print_("\n")
    session = run.session_id
    print_(Text.assemble(("Session ", "muted"), session))
    command = f'yada ask -s {session} "..."' if finished else f"yada ask -s {session}"
    print_(Text.assemble(("Follow up: " if finished else "Continue: ", "muted"), command))


RULE_WIDTH = 72
"""How far a heading's rule reaches, at most: a subtle line beneath it, not across a wide terminal."""


def _heading(title: str, note: str | None = None) -> Group:
    """One of the turn's parts' headings: bold, with a note beside it (muted), and a subtle rule beneath."""
    text = Text(title, style="strong")
    if note:
        text.append(f" · {note}", style="muted")
    return Group(text, Constrain(Rule(characters="─", style="rule"), RULE_WIDTH))


def _indent(renderable: RenderableType, pad: tuple[int, int, int, int]) -> Padding:
    """``renderable`` indented, its lines never padded out to the terminal's width (nothing trailing to copy)."""
    return Padding(renderable, pad, expand=False)


def _terms(rows: Sequence[tuple[str, RenderableType]], indent: int = 0) -> Padding:
    """Terms and their values, side by side; a value too long for its line wraps beneath itself."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="muted", no_wrap=True)
    grid.add_column(overflow="fold")
    for term, value in rows:
        grid.add_row(term, value)
    return _indent(grid, (0, 0, 0, indent))


def _overview(details: TurnDetails, session_usage: TokenUsage) -> Group:
    """The Overview (``AnalysisOverview``): how it ended, its time, its model and tool calls, each model that served
    it with its revision and tokens, and the session's tokens so far."""
    analysing = [model for model in details.models if model.role == "analysing"]
    curations = sum(model.count for model in details.models if model.role == "curating")
    calls = Text("—" if not details.models else f"{sum(model.count for model in analysing):,}")
    for note in (
        not details.models and "not recorded",
        curations > 0 and counted(curations, "curation"),
        details.unusable_responses > 0 and counted(details.unusable_responses, "unusable response"),
    ):
        if note:
            calls.append(f" · {note}", style="muted")
    tools = Text(f"{details.tool_calls:,}")
    if details.failed_tool_calls:
        tools.append(f" · {details.failed_tool_calls:,} failed", style="muted")
    rows: list[tuple[str, RenderableType]] = [("Outcome", analysis_outcome(details.state, details.outcome))]
    why = pause_label(details.outcome, details.reason) if details.state is not TurnState.FINISHED else None
    if why:
        rows.append(("Why", why))
    rows += [("Elapsed", duration(details.elapsed.total_seconds())), ("Model calls", calls), ("Tool calls", tools)]
    if details.pauses:
        groups: dict[str, int] = {}
        for pause in details.pauses:
            label = pause_label(pause.outcome, pause.reason) or pause.outcome.value
            groups[label] = groups.get(label, 0) + 1
        rows.append(("Pauses", "\n".join(f"{label} · {n} times" if n > 1 else label for label, n in groups.items())))
    cited = len({d.source.document_id for d in details.sources if d.source.available})
    rows.append(("Documents", f"{len(details.presented):,} with content presented, {cited:,} cited"))
    parts: list[RenderableType] = [_heading("Overview"), _terms(rows)]
    for model in details.models:
        parts += [Text(""), _model(model)]
    if not details.models:
        parts += [Text(""), Text("No models recorded", style="muted")]
    parts += [Text(""), Text("Tokens for this session", style="strong")]
    session_rows: list[tuple[str, RenderableType]] = [("Analyser", _tokens(session_usage.investigator))]
    if _reported(session_usage.curator):
        session_rows.append(("Curator", _tokens(session_usage.curator)))
    parts.append(_terms(session_rows, indent=2))
    return Group(*parts)


def _model(model: ModelUse) -> Group:
    """A model as the web app names it, what serves it first (``ModelLabel``); then its role and what it did, its
    identifier where its name is a profile's, its whole revision (as recorded: never shortened, so it can be copied),
    and its tokens. What was not recorded is not shown, never inferred."""
    analysing = model.role == "analysing"
    served = served_by(model.provider, model.provider_name)
    name = Text.assemble(((served + " · ") if served else "", "muted"), (model.display_name or model.name, "strong"))
    did = counted(model.count, "model call") if analysing else counted(model.count, "curation")
    rows: list[tuple[str, RenderableType]] = [("Role", f"{'Analyser' if analysing else 'Curator'} · {did}")]
    if model.display_name is not None and model.display_name != model.name:
        rows.append(("Model", model.name))
    if model.revision:
        rows.append(("Revision", model.revision))
    rows.append(("Tokens", _tokens(model.usage)))
    return Group(name, _terms(rows, indent=2))


def _reported(usage: Usage) -> bool:
    return any(value is not None for value in (usage.input_tokens, usage.output_tokens, usage.cached_input_tokens))


def _tokens(usage: Usage) -> Text:
    """Tokens as the provider reported them, each figure apart (``Tokens``); a figure not reported, said so."""
    if not _reported(usage):
        return Text("Not reported", style="muted")
    figures = (
        ("input", usage.input_tokens),
        ("output", usage.output_tokens),
        ("cached input", usage.cached_input_tokens),
    )
    return Text(
        " · ".join(f"{value:,} {term}" if value is not None else f"{term} not reported" for term, value in figures)
    )


def _sources(details: TurnDetails, *, ascii_only: bool) -> Group:
    """Sources and validation (``AnalysisSources``): how the citations check out (in colour: green, amber or red), with
    the warnings; then the sources by document, and in each by section, a line apart: the section's heading first,
    its whole path beneath it, muted and wrapped where it is long; then its citations, each by key and pages, and
    whether it was presented for an earlier question. Then any whose documents are no longer stored."""
    parts: list[RenderableType] = [_heading("Sources and validation", counted(len(details.sources), "source"))]
    tick, warn, none = ("+", "!", "-") if ascii_only else ("✓", "⚠", "⊖")
    if details.validation is not None:
        mark, style = {
            Validation.VALID: (tick, "success"),
            Validation.PARTIALLY_VALID: (warn, "warning"),
            Validation.UNVERIFIABLE: (none, "error"),
        }[details.validation]
        parts.append(_hanging(f"{mark} ", Text(VALIDATION[details.validation]), style=style))
        for warning in details.warnings:
            parts.append(_hanging(f"{warn} ", Text(warning), style="warning"))
        parts.append(Text(VALIDATION_NOTE, style="muted"))
    else:
        parts.append(Text("There is no answer, so no citations to check.", style="muted"))
    for first, sections in sources_by_document(details.sources):
        source = first.source
        badge = f"{source.document_file_type.upper()}  " if source.document_file_type else ""
        parts += [Text(""), Text.assemble((badge, "muted"), (source.document_name or "", "strong"))]
        for section in sections:
            *ancestors, heading = section.headings or ("",)
            lines: list[RenderableType] = [Text(heading) if section.headings else Text("No section", style="muted")]
            if ancestors:
                lines.append(Text(PATH_SEPARATOR.join(ancestors), style="muted"))
            lines.append(_citations(section.sources))
            parts += [Text(""), _indent(Group(*lines), (0, 0, 0, 2))]
    unavailable = [d.source.key for d in details.sources if not d.source.available or d.source.document_id is None]
    if unavailable:
        parts += [
            Text(""),
            Text("No longer stored", style="strong"),
            _indent(
                Group(
                    Text("Resolved when the answer was given; their documents have since been deleted.", style="muted"),
                    Text(CITATION_GAP.join(unavailable)),
                ),
                (0, 0, 0, 2),
            ),
        ]
    return Group(*parts)


CITATION_GAP = "    "
"""Between a section's citations."""


def _citations(sources: Sequence[SourceDetail]) -> Text:
    line = Text()
    for index, detail in enumerate(sources):
        if index:
            line.append(CITATION_GAP)
        line.append(detail.source.key)
        pages = page_range(detail.source.pages)
        if pages:
            line.append(f" · {pages}", style="muted")
        if detail.presented_in_turn is False:
            line.append(" · from an earlier question", style="muted")
    return line


def _hanging(mark: str, text: Text, *, style: str) -> Table:
    """``mark`` then ``text``, both in ``style`` (a functional colour), the text wrapped beneath itself."""
    grid = Table.grid(padding=(0, 0))
    grid.add_column(no_wrap=True, style=style)
    grid.add_column(overflow="fold", style=style)
    grid.add_row(mark, text)
    return grid
