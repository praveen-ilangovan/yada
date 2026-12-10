"""``yada ask`` on an interactive terminal (``yada.cli_ask``): its words, the web app's; its live progress; the turn
it renders; and that each stream is drawn for what it is. The plain output scripts read is ``test_cli_ask``'s."""

import io
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from rich.console import Console
from sqlalchemy import Engine
from test_agent import FakeToolbox, ScriptedLlm, answers, call, says
from test_cli_ask import Cli
from test_sessions import Library
from test_turn_details import FakeEvidence
from typer.testing import CliRunner, Result

from yada import cli_ask
from yada.agent.conversation import Activity, Source, Update
from yada.agent.details import ModelUse, SourceDetail, TurnDetails
from yada.agent.events import Outcome, ToolFinished, ToolStarted, TurnFinished, TurnPaused, TurnStarted
from yada.agent.final import Validation
from yada.agent.harness import AgentLimits, ModelCalling, Resuming
from yada.agent.history import TokenUsage, TurnState
from yada.agent.refs import Entity, RefChanges
from yada.agent.toolbox import PathSection
from yada.cli import app
from yada.ids import BlockId, DocumentId, SessionId
from yada.llm import ToolCall, Usage
from yada.services.session_service import SessionProgress, SessionTurn

ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()
ARROW, DASH = "\u203a", "\u2013"  # a section path's separator; a page range's


@pytest.fixture
def ask_cli(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Cli:
    monkeypatch.setenv("YADA_LLM_PROFILE", "gpt-oss-20b")  # a shipped profile; the scripted LLM stands in for it
    return Cli(Library(engine, tmp_path), monkeypatch)


def text(render: Callable[[Console], None], width: int = 100, *, terminal: bool = True) -> str:
    """What ``render`` draws on an interactive terminal ``width`` columns wide, as a terminal shows it: without its
    styles, and without the spaces that pad a line out to its column (a terminal trims those as they are copied)."""
    out = io.StringIO()
    render(Console(file=out, width=width, force_terminal=terminal, color_system=None, theme=cli_ask.THEME))
    plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out.getvalue())
    return "\n".join(line.rstrip() for line in plain.split("\n"))


# --- the web app's words ---------------------------------------------------------------------------------------------


def ts_map(path: str, name: str) -> dict[str, str]:
    """A ``Record<string, string>`` (or ``{ key: { text } }``) constant of the web app's, as written there."""
    source = (ROOT / path).read_text()
    body = re.search(rf"const {name}\b[^=]*= \{{(.*?)\n\}}", source, re.S)
    assert body is not None, f"{name} not found in {path}"
    pairs = re.findall(r"^\s+(\w+): (?:\{\s*text: )?'((?:[^'\\]|\\.)*)'", body.group(1), re.M)
    return {key: value.replace("\\'", "'") for key, value in pairs}


def test_the_words_are_the_web_apps() -> None:
    assert ts_map("packages/core/src/domain/analysis.ts", "DOING") == cli_ask.DOING
    assert {o.value: label for o, label in cli_ask.PAUSE_LABELS.items()} == ts_map(
        "packages/core/src/domain/analysis.ts", "PAUSE_LABELS"
    )
    assert ts_map("packages/core/src/domain/models.ts", "PROTOCOL_NAMES") == cli_ask.PROTOCOL_NAMES
    assert {v.value: words for v, words in cli_ask.VALIDATION.items()} == ts_map(
        "app/src/components/domain/AnalysisSources.tsx", "VALIDATION"
    )
    assert cli_ask.VALIDATION_NOTE in " ".join(
        (ROOT / "app/src/components/domain/AnalysisSources.tsx").read_text().split()
    )


def test_a_phase_in_words() -> None:
    assert cli_ask.phase_label("model", None) == "Waiting for the analyser…"
    assert cli_ask.phase_label("curating", None) == "Curating the context…"
    assert (
        cli_ask.phase_label("tool", {"action": "search_passages", "query": "Yareta"}) == "Searching passages “Yareta”…"
    )
    assert cli_ask.phase_label("tool", {"action": "read_page", "page": 4}) == "Reading page 4…"
    assert cli_ask.phase_label("tool", {"action": None}) == "Running a tool…"
    assert cli_ask.phase_label(None, None) is None


def test_times_counts_pages_and_who_serves_a_model() -> None:
    assert [cli_ask.clock(s) for s in (0, 84, 3723)] == ["00:00", "01:24", "1:02:03"]
    assert [cli_ask.duration(s) for s in (42, 242, 3900, 90_000)] == ["42 s", "4 min 2 s", "1 h 5 min", "1 d 1 h"]
    assert [cli_ask.counted(n, "step") for n in (1, 1204)] == ["1 step", "1,204 steps"]
    assert [cli_ask.page_range(p) for p in ((), (4,), (7, 8, 9))] == [None, "p. 4", "p. 7\u20139"]
    assert cli_ask.served_by("ollama", "Ollama") == "Ollama"  # the provider its profile names
    assert cli_ask.served_by("ollama", None) == "Ollama API"  # else only the protocol, as an API
    assert cli_ask.served_by(None, None) is None  # nothing recorded: nothing inferred


# --- live progress ---------------------------------------------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def activity(position: int, words: str, failed: bool = False) -> Update:
    return Update(position, 1, "activity", activity=Activity(position, "tool", words, failed))


class Service:
    """The session service as live progress reads it: a conversation, and the log's updates as they are recorded."""

    def __init__(self, earlier: tuple[str, ...] = ()) -> None:
        self.recorded: list[Update] = []
        self.earlier = earlier
        self.failing = False

    def conversation(self, session_id: SessionId) -> object:
        from types import SimpleNamespace

        turns = (
            (SimpleNamespace(state=TurnState.INTERRUPTED, activity=[Activity(0, "tool", t) for t in self.earlier]),)
            if self.earlier
            else ()
        )
        summary = SimpleNamespace(session=SimpleNamespace(id=session_id), collection_name="JDs")
        return SimpleNamespace(cursor=0, turns=turns, summary=summary)

    def progress(self, session_id: SessionId, cursor: int, *, readable: bool = False) -> SessionProgress:
        if self.failing:
            raise OSError("the database went away")
        end = max((update.position + 1 for update in self.recorded), default=cursor)
        return SessionProgress(end, tuple(update for update in self.recorded if update.position >= cursor))


SEARCH = ToolCall("c1", "search_collection", {"query": "Yareta"})


def follow(service: Service, clock: Clock, *notices: object, ending: str | None = None) -> str:
    def render(terminal: Console) -> None:
        progress = cli_ask.LiveProgress(terminal, service, SessionId("s1"), clock=clock)  # type: ignore[arg-type]
        progress.start()
        for notice in notices:
            if isinstance(notice, Update):
                service.recorded.append(notice)
            elif isinstance(notice, float):
                clock.now += notice
            else:
                progress(notice)  # type: ignore[arg-type]
        progress.close(ending)

    return text(render, terminal=False)  # what stays once the live lines are gone


def test_steps_are_printed_once_each_as_they_complete_and_the_run_says_how_it_ended() -> None:
    finished = TurnFinished("Done.", ())
    shown = follow(
        Service(),
        Clock(),
        TurnStarted("Compare them.", "JDs", RefChanges()),
        ModelCalling(1, 0, 0),
        ToolStarted(SEARCH),
        activity(3, "Searched the collection for “Yareta”."),
        ToolFinished("c1", "nothing", False, RefChanges()),
        activity(5, "Read a section.", failed=True),
        ToolFinished("c2", "error", True, RefChanges()),
        84.0,
        finished,
    )

    assert shown.splitlines() == [
        "",  # a line apart from the command
        "Session s1 · JDs",
        "Compare them.",
        "",
        "Analysing",
        "  Searched the collection for “Yareta”.",
        "  Read a section. (it failed)",
        "",
        "Answered · 2 steps · 01:24",  # a line apart from the steps
    ]


def test_a_resumed_turn_shows_its_earlier_steps_and_a_pause_says_so() -> None:
    shown = follow(
        Service(earlier=("Listed the collection's documents.",)),
        Clock(),
        Resuming("Compare them.", 1),
        TurnPaused(Outcome.STEP_LIMIT),
    )

    assert shown.splitlines()[4:] == [
        "Analysing · resumed",
        "  Listed the collection's documents.",
        "",
        "Paused · 1 step · 00:00",
    ]


def test_showing_progress_never_fails_the_run() -> None:
    service = Service()
    service.failing = True

    shown = follow(
        service,
        Clock(),
        TurnStarted("Q?", "JDs", RefChanges()),
        ToolFinished("c1", "x", False, RefChanges()),
        ending="Interrupted",
    )

    assert shown.splitlines()[-1] == "Interrupted · 0 steps · 00:00"


def test_the_live_lines_are_a_line_each_however_narrow_the_terminal() -> None:
    clock = Clock()
    progress = cli_ask.LiveProgress(Console(file=io.StringIO()), Service(), SessionId("s1"), clock=clock)  # type: ignore[arg-type]
    progress._started, progress._steps = clock.now - 84, 3
    progress._phase = cli_ask.phase_label("tool", {"action": "search_passages", "query": "a long query " * 5})

    for width in (100, 24):
        shown = text(lambda terminal: terminal.print(cli_ask._Now(progress)), width).splitlines()
        assert len(shown) == 2 and all(len(line) <= width for line in shown)
        assert shown[1] == "  3 steps · 01:24"
    assert text(lambda terminal: terminal.print(cli_ask._Now(progress)), 24).splitlines()[0].endswith("…")


def test_close_ends_the_live_lines_once() -> None:
    def render(terminal: Console) -> None:
        progress = cli_ask.LiveProgress(terminal, Service(), SessionId("s1"), clock=Clock())  # type: ignore[arg-type]
        progress.close("Interrupted")  # nothing drawn yet: nothing to say
        progress.start()
        progress(TurnStarted("Q?", "JDs", RefChanges()))
        progress.close("Interrupted")
        progress.close("Answered")

    assert text(render, terminal=False).splitlines()[-1] == "Interrupted · 0 steps · 00:00"


# --- the turn --------------------------------------------------------------------------------------------------------

ANSWER = """Only **Brahma AI** is *covered* [S1].

## Responsibilities

- Delivery:
  - code review [S1]
- People

| Area | Brahma AI |
|---|---|
| Delivery | Yes |

```
plan := ship()
```

See [the guide](https://example.com/guide).
"""

PATH = (
    PathSection(BlockId("b-root"), "Lead Engineer for Agentic AI"),
    PathSection(BlockId("b-key"), "Key Responsibilities"),
    PathSection(BlockId("b-4"), "4. Vendor, Cost & Operational Governance"),
)


def source(
    key: str, document: str | None, path: tuple[PathSection, ...] | None, pages: tuple[int, ...]
) -> SourceDetail:
    return SourceDetail(
        Source(
            key,
            Entity.BLOCK,
            f"id-{key}",
            document is not None,
            DocumentId(document) if document else None,
            f"{document}.pdf" if document else None,
            pages=pages,
            document_file_type="pdf" if document else None,
            section_path=path,
        ),
        key != "S3",  # S3 was presented for an earlier question
    )


def details(**changes: object) -> TurnDetails:
    at = datetime(2026, 12, 10, 21, 27, tzinfo=UTC)
    base = TurnDetails(
        number=1,
        question="Compare them.",
        state=TurnState.FINISHED,
        outcome=Outcome.ANSWERED,
        reason=None,
        started_at=at,
        last_activity_at=at + timedelta(seconds=242),
        elapsed=timedelta(seconds=242),
        pauses=(),
        models=(
            ModelUse(
                "analysing",
                "ollama",
                "gemma4:31b",
                "17ba34c06c80" + "1" * 52,
                6,
                Usage(52_512, 2_145, 39_577),
                "gemma4-31b",
                "Ollama",
            ),
        ),
        unusable_responses=0,
        tool_calls=5,
        failed_tool_calls=1,
        activity=(),
        presented=(),
        sources=(
            source("S1", "brahma", PATH, (2,)),
            source("S2", "brahma", PATH[:2], (1, 2)),
            source("S3", "brahma", PATH, (3,)),
            source("S4", None, None, ()),
        ),
        validation=Validation.VALID,
        warnings=(),
    )
    from dataclasses import replace

    return replace(base, **changes)  # type: ignore[arg-type]


def turn(finished: bool = True) -> SessionTurn:
    from yada.agent.harness import TurnResult

    result = TurnResult(
        Outcome.ANSWERED if finished else Outcome.STEP_LIMIT,
        ANSWER if finished else None,
        (),
        (),
        Validation.VALID if finished else None,
        (),
        0,
        0,
        Usage(None, None),
        TokenUsage(),
        None,
    )
    return SessionTurn(SessionId("s1"), 1, result, TokenUsage(Usage(60_000, 3_000, 40_000)))


def test_the_answer_is_rendered_from_its_markdown_as_written() -> None:
    shown = text(lambda terminal: cli_ask.render_turn(terminal, turn(), details(), overview=False))

    assert "Only Brahma AI is covered [S1]." in shown  # emphasis as type, citations as given
    assert "\nResponsibilities\n" in shown  # a heading at the left, no box
    assert " • Delivery:\n    • code review [S1]\n\n • People" in shown  # top-level items apart, nested ones compact
    assert re.search(r"Area\s+Brahma AI\n─+\nDelivery\s+Yes", shown)  # a rule beneath the header, no box
    assert "\n    plan := ship()\n" in shown  # code as written, indented
    assert "the guide (https://example.com/guide)" in shown  # a link's address in words
    assert "Overview" not in shown  # --quiet


def test_the_overview_names_models_as_the_web_app_does_and_infers_nothing() -> None:
    shown = text(lambda terminal: cli_ask.render_turn(terminal, turn(), details(), overview=True))
    overview = shown[shown.index("Overview") : shown.index("Sources and validation")]

    assert overview.splitlines()[:2] == ["Overview", "─" * cli_ask.RULE_WIDTH]  # a subtle rule beneath
    for line in (
        "Outcome      Answered",
        "Elapsed      4 min 2 s",
        "Model calls  6",
        "Tool calls   5 · 1 failed",
        "Ollama · gemma4-31b",  # provider first, then the profile's display name
        "  Role      Analyser · 6 model calls",
        "  Model     gemma4:31b",  # the identifier, apart from the display name
        "  Revision  17ba34c06c80" + "1" * 52,  # whole: it can be copied
        "  Tokens    52,512 input · 2,145 output · 39,577 cached input",
        "Tokens for this session",
        "  Analyser  60,000 input · 3,000 output · 40,000 cached input",
    ):
        assert line in overview.splitlines(), line
    assert "(https://example.com/guide).\n\n\nOverview" in shown  # two lines apart from the answer

    bare = ModelUse("analysing", None, "gemma4:31b", None, 1, Usage(None, None))
    shown = text(lambda terminal: terminal.print(cli_ask._model(bare)))
    assert shown.splitlines() == ["gemma4:31b", "  Role    Analyser · 1 model call", "  Tokens  Not reported"]
    protocol = ModelUse("curating", "ollama", "gemma4:31b", None, 2, Usage(None, None), "gemma4:31b")
    assert text(lambda terminal: terminal.print(cli_ask._model(protocol))).splitlines()[:2] == [
        "Ollama API · gemma4:31b",
        "  Role    Curator · 2 curations",
    ]


def test_sources_are_grouped_by_document_and_section_with_whole_paths_wrapped() -> None:
    shown = text(lambda terminal: cli_ask.render_turn(terminal, turn(), details(), overview=False), width=60)
    sources = shown[shown.index("Sources and validation") :].splitlines()

    assert sources[:5] == [
        "Sources and validation · 4 sources",
        "─" * 60,  # the rule, at most the terminal's width
        "✓ All citations resolved",
        "Citation validation confirms that referenced evidence was",
        "presented to the model, not that the answer is correct.",
    ]
    assert sources[5:17] == [
        "",
        "PDF  brahma.pdf",
        "",
        "  4. Vendor, Cost & Operational Governance",  # the section's heading first
        f"  Lead Engineer for Agentic AI {ARROW} Key Responsibilities",  # its whole path beneath it
        "  S1 · p. 2    S3 · p. 3 · from an earlier question",  # its citations together, in citation order
        "",
        "  Key Responsibilities",
        "  Lead Engineer for Agentic AI",
        f"  S2 · p. 1{DASH}2",
        "",
        "No longer stored",
    ]
    assert sources[17:20] == [
        "  Resolved when the answer was given; their documents have",
        "  since been deleted.",
        "  S4",
    ]
    assert sources[-4:] == ["", "", "Session s1", 'Follow up: yada ask -s s1 "..."']
    assert "…" not in shown


def test_the_rendered_turn_has_no_trailing_padding_and_keeps_its_styles_closed() -> None:
    out = io.StringIO()
    terminal = Console(file=out, width=100, force_terminal=True, color_system="standard", theme=cli_ask.THEME)

    cli_ask.render_turn(terminal, turn(), details(), overview=True)

    lines = out.getvalue().split("\n")
    assert all(not re.sub(r"\x1b\[[0-9;]*m", "", line).endswith((" ", "\t")) for line in lines)
    assert "\n    plan := ship()\n" in re.sub(r"\x1b\[[0-9;]*m", "", out.getvalue())  # indentation is the text's
    assert out.getvalue().count("\x1b[0m") >= out.getvalue().count("\x1b[1m")  # every style it opens, it closes
    assert cli_ask.trimmed("  a  b   \x1b[2m   \x1b[0m\n\n    c ") == "  a  b\x1b[2m\x1b[0m\n\n    c"


def test_colour_only_where_it_means_something_and_never_with_no_color(monkeypatch: pytest.MonkeyPatch) -> None:
    def coloured(validation: Validation, warnings: tuple[str, ...] = ()) -> str:
        out = io.StringIO()
        terminal = Console(file=out, width=100, force_terminal=True, color_system="standard", theme=cli_ask.THEME)
        cli_ask.render_turn(terminal, turn(), details(validation=validation, warnings=warnings), overview=True)
        return out.getvalue()

    green, amber, red = "\x1b[32m", "\x1b[33m", "\x1b[31m"
    valid = coloured(Validation.VALID)
    assert green + "✓" in valid and not re.search(r"\x1b\[(3[013-9]|9\d)m", valid)  # green, and no other colour
    partial = coloured(Validation.PARTIALLY_VALID, ("S9 was never shown in this session",))
    assert partial.count(amber + "⚠") == 2 and green not in partial
    assert red + "⊖" in coloured(Validation.UNVERIFIABLE)

    monkeypatch.setenv("NO_COLOR", "1")
    out = io.StringIO()
    terminal = Console(file=out, width=100, force_terminal=True, theme=cli_ask.THEME)
    cli_ask.render_turn(terminal, turn(), details(validation=Validation.UNVERIFIABLE), overview=True)
    assert not re.search(r"\x1b\[(3\d|9\d)m", out.getvalue())  # NO_COLOR: no colour at all, emphasis kept
    assert "\x1b[1m" in out.getvalue()


def test_a_paused_turn_says_why_and_how_to_continue() -> None:
    paused = details(
        state=TurnState.PAUSED,
        outcome=Outcome.STEP_LIMIT,
        reason="it reached the step limit",
        sources=(),
        validation=None,
    )

    shown = text(lambda terminal: cli_ask.render_turn(terminal, turn(finished=False), paused, overview=True))

    assert shown.splitlines()[0] == "Paused: Step limit reached."
    out = io.StringIO()
    terminal = Console(file=out, width=100, force_terminal=True, color_system="standard", theme=cli_ask.THEME)
    cli_ask.render_turn(terminal, turn(finished=False), paused, overview=False)
    assert out.getvalue().startswith("\x1b[1;33mPaused: Step limit reached.")  # amber: a warning
    assert "Why          Step limit reached" in shown.splitlines()
    assert "Sources and validation" not in shown
    assert shown.splitlines()[-2:] == ["Session s1", "Continue: yada ask -s s1"]


# --- each stream drawn for what it is --------------------------------------------------------------------------------


def ask_interactively(cli: Cli, monkeypatch: pytest.MonkeyPatch, *, stdout: bool, stderr: bool) -> Result:
    """``yada ask`` with stdout and stderr each taken as an interactive terminal, or not."""
    monkeypatch.setattr(cli_ask, "interactive", lambda terminal: stderr if terminal.stderr else stdout)
    llm = ScriptedLlm(says("", call("c1", "a")), answers("The act protects privacy [S1]."))
    service = cli.library.service(llm, FakeToolbox(), AgentLimits(), evidence=FakeEvidence())
    monkeypatch.setattr("yada.cli.create_session_service", lambda settings: service)
    return runner.invoke(app, ["ask", "-c", cli.library.collection, "What does the act protect?"])


def test_on_an_interactive_terminal_the_progress_is_live_and_the_turn_rendered(
    ask_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = ask_interactively(ask_cli, monkeypatch, stdout=True, stderr=True)

    assert result.exit_code == 0, result.stderr
    assert result.stderr.splitlines()[2:5] == ["What does the act protect?", "", "Analysing"]
    assert re.match(r"Answered · 1 step · \d\d:\d\d", result.stderr.splitlines()[-3])
    assert result.stderr.endswith("\n\n\n")  # the turn two lines apart from the progress
    assert "Tokens for this question" not in result.stderr  # in the Overview instead
    assert "Overview" in result.stdout and "Follow up: yada ask -s" in result.stdout


def test_a_redirected_stream_keeps_its_plain_lines_whatever_the_other_is(
    ask_cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    to_file = ask_interactively(ask_cli, monkeypatch, stdout=False, stderr=True)
    assert to_file.stdout.splitlines()[:4] == [
        "The act protects privacy [S1].",
        "",
        "Sources",
        "  [S1] paper.pdf > Results · p.4",
    ]
    assert to_file.stderr.splitlines()[-2].startswith("Tokens for this question")

    to_log = ask_interactively(ask_cli, monkeypatch, stdout=True, stderr=False)
    assert to_log.stderr.splitlines()[1:3] == ["Analysing: What does the act protect?", "  ✓ lookup a: [S1] Some text."]
    assert to_log.stderr.splitlines()[-1].startswith("Tokens for this session")
    assert "Overview" in to_log.stdout


def test_the_live_lines_never_outlive_the_run(ask_cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_ask, "interactive", lambda terminal: True)
    endings: list[str | None] = []
    close = cli_ask.LiveProgress.close

    def closing(self: cli_ask.LiveProgress, ending: str | None = None) -> None:
        endings.append(ending)
        close(self, ending)

    monkeypatch.setattr(cli_ask.LiveProgress, "close", closing)
    llm = ScriptedLlm(says("", call("c1", "a")), KeyboardInterrupt())  # Ctrl-C during the second model call
    service = ask_cli.library.service(llm, FakeToolbox(), evidence=FakeEvidence())
    monkeypatch.setattr("yada.cli.create_session_service", lambda settings: service)

    result = runner.invoke(app, ["ask", "-c", ask_cli.library.collection, "Q?"])

    assert result.exit_code == 130
    assert endings[0] == "Interrupted"
    assert "Interrupted · 1 step · " in result.stderr
    assert result.stderr.splitlines()[-1].startswith("Interrupted. Resume with: yada ask -s")
