"""Progress: the events parsing and embedding report, and how the CLI's display draws them."""

import io
import re
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import BinaryIO, ClassVar

import pymupdf
import pytest
from sqlalchemy import Engine

from yada.cli_progress import ProgressDisplay, elapsed
from yada.embeddings import EmbeddingModel
from yada.models import BlockType, SourceType
from yada.parsers import ParsedDocument
from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.providers.parsers.pdf import PdfParser
from yada.providers.parsers.pdf.layout import DetectedRegion, LayoutModelInfo
from yada.providers.parsers.pdf.layout.detector import Image
from yada.providers.storage.local import LocalDocumentStorage
from yada.repositories.block_repository import BlockRepository
from yada.repositories.document_repository import DocumentRepository
from yada.repositories.embedding_repository import EmbeddingRepository
from yada.repositories.unit_repository import UnitRepository
from yada.services.document_service import DocumentService
from yada.services.embedding_service import EmbeddingService
from yada.services.unit_service import UnitService

E = ProgressEvent


class Recorder:
    def __init__(self) -> None:
        self.events: list[ProgressEvent] = []

    def __call__(self, event: ProgressEvent) -> None:
        self.events.append(event)


# --- what parsing and embedding report -------------------------------------------------------


class NoRegions:
    @property
    def info(self) -> LayoutModelInfo:
        return LayoutModelInfo(name="stand-in", revision="r1", settings={}, runtime={})

    def detect(self, image: Image) -> list[DetectedRegion]:
        return []


def pdf(pages: int) -> bytes:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=600, height=800).insert_text((72, 100), "Text")
    data: bytes = document.tobytes()
    return data


def test_pdf_parsing_reports_text_extraction_and_layout_page_by_page() -> None:
    recorder = Recorder()

    PdfParser(NoRegions()).parse(io.BytesIO(pdf(3)), recorder)

    assert recorder.events == [
        E(Stage.EXTRACT_TEXT),
        E(Stage.EXTRACT_TEXT, 3, 3, finished=True),
        E(Stage.ANALYSE_LAYOUT, 0, 3),
        E(Stage.ANALYSE_LAYOUT, 1, 3),
        E(Stage.ANALYSE_LAYOUT, 2, 3),
        E(Stage.ANALYSE_LAYOUT, 3, 3),
        E(Stage.ANALYSE_LAYOUT, 3, 3, finished=True),
    ]


class Embedder:
    def model(self) -> EmbeddingModel:
        return EmbeddingModel("fake", "fake-embedder", "0" * 64, 2, 2048)

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        return [(1.0, 0.0) for _ in texts]


def test_ingesting_parsing_and_embedding_report_their_stages(engine: Engine, tmp_path: Path) -> None:
    documents = DocumentService(
        DocumentRepository(engine), BlockRepository(engine), LocalDocumentStorage(tmp_path / "docs")
    )
    units = UnitService(documents, UnitRepository(engine))
    embedding = EmbeddingService(units, Embedder(), EmbeddingRepository(engine), batch_size=2)
    source = tmp_path / "doc.md"
    source.write_text("".join(f"# Part {n}\n\nText {n}.\n\n" for n in range(5)))  # 5 sections: 5 units
    recorder = Recorder()

    document_id = documents.ingest(str(source), SourceType.FILE, recorder)
    blocks = documents.parse(document_id, recorder)
    units.generate(document_id, recorder)  # as ingesting does: the units are generated and stored once
    embedding.embed_document(document_id, recorder)
    embedding.embed_document(document_id, recorder)  # again: the stored vectors are used

    assert recorder.events == [
        E(Stage.STORE, finished=True),
        E(Stage.LOAD_PARSER),
        E(Stage.LOAD_PARSER, finished=True),
        E(Stage.PARSE),
        E(Stage.PARSE, len(blocks), finished=True),
        E(Stage.BUILD_UNITS),
        E(Stage.BUILD_UNITS, 5, finished=True),
        E(Stage.EMBED, 0, 5),
        E(Stage.EMBED, 2, 5),  # a batch at a time
        E(Stage.EMBED, 4, 5),
        E(Stage.EMBED, 5, 5),
        E(Stage.EMBED, 5, 5, finished=True),
        E(Stage.PERSIST),
        E(Stage.PERSIST, 5, finished=True),
        E(Stage.REUSE, 5, finished=True),
    ]


def test_parsing_with_a_parser_that_reports_nothing_still_reports_the_services_stages(
    engine: Engine, tmp_path: Path
) -> None:
    class Silent:
        retrievable: ClassVar[frozenset[BlockType]] = frozenset()

        def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
            return ParsedDocument({}, [])

    documents = DocumentService(
        DocumentRepository(engine), BlockRepository(engine), LocalDocumentStorage(tmp_path / "docs"), lambda _: Silent()
    )
    source = tmp_path / "empty.md"
    source.write_text("")
    recorder = Recorder()

    documents.parse(documents.ingest(str(source), SourceType.FILE), recorder)

    assert [event.stage for event in recorder.events] == [Stage.LOAD_PARSER] * 2 + [Stage.PARSE] * 2


# --- the CLI's display -------------------------------------------------------------------------


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Terminal(io.StringIO):
    """A stream that says it is a terminal, and can show what it would display."""

    def isatty(self) -> bool:
        return True

    def screen(self) -> list[str]:
        """The visible lines, applying the carriage returns, line clears and cursor-ups written."""
        lines, row = [""], 0
        for token in re.findall(r"\x1b\[2K|\x1b\[1A|\r|\n|[^\x1b\r\n]+", self.getvalue()):
            if token == "\n":
                row += 1
                if row == len(lines):
                    lines.append("")
            elif token == "\x1b[2K":
                lines[row] = ""
            elif token == "\x1b[1A":
                row -= 1
            elif token != "\r":
                lines[row] += token
        visible = [line for line in lines if line] if lines[-1] == "" else lines
        return [re.sub(r"^[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]", "*", line) for line in visible]  # whichever spinner frame


class AsciiTerminal(Terminal):
    @property
    def encoding(self) -> str:  # type: ignore[override]  # a real stream's may be ASCII
        return "ascii"


def test_on_a_terminal_the_stage_in_progress_is_redrawn_in_place_with_counts_and_elapsed_time() -> None:
    terminal, clock = Terminal(), Clock()
    display = ProgressDisplay(terminal, clock=clock)

    display(E(Stage.STORE, finished=True))
    display(E(Stage.ANALYSE_LAYOUT, 0, 492))
    clock.now = 221.0
    display(E(Stage.ANALYSE_LAYOUT, 212, 492))

    assert terminal.screen() == [
        "✓ Document stored",
        "* Analysing layout           212 / 492 pages   43%",
        "  Elapsed: 3m 41s",
    ]

    clock.now = 482.0
    display(E(Stage.ANALYSE_LAYOUT, 492, 492, finished=True))

    assert terminal.screen() == ["✓ Document stored", "✓ Layout analysed            492 pages  (8m 02s)"]


def test_redrawing_is_limited_but_a_new_stage_is_always_drawn() -> None:
    terminal, clock = Terminal(), Clock()
    display = ProgressDisplay(terminal, clock=clock)

    display(E(Stage.EMBED, 0, 100))
    clock.now = 0.05
    display(E(Stage.EMBED, 32, 100))  # too soon: not redrawn
    assert terminal.screen()[0].endswith("0 / 100 units   0%")
    clock.now = 0.2
    display(E(Stage.EMBED, 64, 100))
    assert terminal.screen()[0].endswith("64 / 100 units   64%")


def test_an_inner_stage_returns_to_its_outer_stage_when_it_finishes() -> None:
    terminal, clock = Terminal(), Clock()
    display = ProgressDisplay(terminal, clock=clock)

    display(E(Stage.PARSE))
    display(E(Stage.EXTRACT_TEXT))
    clock.now = 1.0
    display(E(Stage.EXTRACT_TEXT, 3, 3, finished=True))

    assert terminal.screen() == ["✓ Text extracted             3 pages", "* Parsing document", "  Elapsed: 1s"]


def test_a_failure_marks_the_stage_in_progress() -> None:
    terminal = Terminal()
    display = ProgressDisplay(terminal, clock=Clock())

    display(E(Stage.EMBED, 0, 10))
    display.fail()

    assert terminal.screen() == ["✗ Generating embeddings"]


def test_the_closing_lines_leave_the_id_to_stdout_when_it_shares_the_terminal() -> None:
    shared, separate = Terminal(), Terminal()

    ProgressDisplay(shared).ready("Document ready!", "abc123", stdout_follows=True)
    ProgressDisplay(separate).ready("Document ready!", "abc123", stdout_follows=False)

    assert shared.getvalue() == "\nDocument ready!\nID: "  # stdout writes "abc123\n" next
    assert separate.getvalue() == "\nDocument ready!\nID: abc123\n"


def test_elsewhere_only_plain_lines_are_written_finished_stages_and_each_quarter() -> None:
    log, clock = io.StringIO(), Clock()
    display = ProgressDisplay(log, clock=clock)

    display(E(Stage.EMBED, 0, 100))
    for done in range(10, 101, 10):
        clock.now += 1
        display(E(Stage.EMBED, done, 100))
    display(E(Stage.EMBED, 100, 100, finished=True))
    display.ready("Document ready!", "abc123", stdout_follows=True)  # not a terminal: the ID is written

    assert log.getvalue().splitlines() == [
        "  Generating embeddings      30 / 100 units   30%  (3s)",
        "  Generating embeddings      50 / 100 units   50%  (5s)",
        "  Generating embeddings      80 / 100 units   80%  (8s)",
        "✓ Embeddings generated       100 vectors  (10s)",
        "",
        "Document ready!",
        "ID: abc123",
    ]
    assert "\x1b" not in log.getvalue() and "\r" not in log.getvalue()


def test_hidden_stages_are_not_shown_and_ascii_is_used_where_unicode_cannot_be() -> None:
    ascii_terminal = AsciiTerminal()
    display = ProgressDisplay(ascii_terminal, hidden=frozenset({Stage.LOAD_PARSER}), clock=Clock())

    display(E(Stage.LOAD_PARSER))
    display(E(Stage.LOAD_PARSER, finished=True))
    display(E(Stage.STORE, finished=True))

    assert ascii_terminal.screen() == ["+ Document stored"]


@pytest.mark.parametrize(
    ("seconds", "text"), [(0.4, "0s"), (35, "35s"), (60, "1m 00s"), (221, "3m 41s"), (3725, "1h 02m")]
)
def test_elapsed_time_reads_naturally(seconds: float, text: str) -> None:
    assert elapsed(seconds) == text


def test_python_warnings_are_shown_above_the_live_block_not_inside_it() -> None:
    terminal = Terminal()
    display = ProgressDisplay(terminal, clock=Clock())

    display(E(Stage.LOAD_PARSER))
    with display.capturing_warnings():
        warnings.warn("No ccache found", UserWarning, stacklevel=1)

    assert terminal.screen() == ["warning: UserWarning: No ccache found", "* Loading layout model", "  Elapsed: 0s"]
    assert warnings.showwarning is not None  # restored afterwards
