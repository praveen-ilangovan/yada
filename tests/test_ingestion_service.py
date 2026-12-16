"""Ingestion: the steps run in order, every event is recorded and passed on, and a failed ingestion continues from
the stored data."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from docx_samples import docx
from sqlalchemy import Engine

from yada.agent.refs import RefKind
from yada.database import create_db_engine
from yada.embeddings import EmbeddingError, EmbeddingModel
from yada.ids import BlockId, DocumentId
from yada.ingestion_events import (
    IngestionFailed,
    IngestionProgressed,
    IngestionStarted,
    IngestionStep,
    IngestionSucceeded,
    TablesIndexed,
    from_json,
    to_json,
)
from yada.lexical import LexicalMode, create_lexical_search
from yada.models import BlockType, SourceType
from yada.processing_status import ProcessingStatus, ProcessingStatuses
from yada.progress import ProgressEvent, Stage
from yada.providers.tables.docling import ConvertedTable
from yada.services.document_service import create_document_service
from yada.services.ingestion_service import (
    IngestionError,
    IngestionService,
    NoTextToEmbedError,
    create_ingestion_service,
)
from yada.services.unit_service import create_unit_service
from yada.settings import Settings
from yada.tables import DOCX_HTML, MARKDOWN, TableGrid, TableOutcome
from yada.units import UnitConfig, UnitKind

MODEL = EmbeddingModel("fake", "fake-embedder", "0" * 64, 4, 2048)


class FakeEmbedder:
    def __init__(self) -> None:
        self.fail = False

    def model(self) -> EmbeddingModel:
        return MODEL

    def embed(self, texts: Sequence[str]) -> list[tuple[float, ...]]:
        if self.fail:
            raise EmbeddingError("the model crashed")
        return [(float(len(text)), 0.5, -0.25, 1.0) for text in texts]


@pytest.fixture
def embedder(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    fake = FakeEmbedder()
    monkeypatch.setattr("yada.services.embedding_service.create_embedder", lambda settings: fake)
    return fake


@pytest.fixture
def settings(engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, embedder: FakeEmbedder) -> Settings:
    monkeypatch.setenv("YADA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("YADA_STORAGE_URL", (tmp_path / "documents").as_uri())
    return Settings(_env_file=None)


@pytest.fixture
def service(settings: Settings) -> IngestionService:
    return create_ingestion_service(settings)


def stored(settings: Settings, tmp_path: Path, text: str = "# Notes\n\nSome text.\n") -> DocumentId:
    source = tmp_path / "notes.md"
    source.write_text(text)
    return DocumentId(create_document_service(settings).ingest(str(source), SourceType.FILE))


def test_every_step_runs_and_every_event_is_recorded_and_passed_on(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path)
    seen: list[ProgressEvent] = []

    embedded = service.ingest(document_id, seen.append)

    events = service.events(document_id)
    assert events[0] == IngestionStarted((IngestionStep.PARSE, IngestionStep.UNITS, IngestionStep.EMBED))
    assert [e.progress for e in events[1:-1] if isinstance(e, IngestionProgressed)] == seen
    assert len(events) == len(seen) + 2
    assert {event.stage for event in seen} >= {Stage.PARSE, Stage.BUILD_UNITS, Stage.EMBED, Stage.PERSIST}
    assert events[-1] == IngestionSucceeded(len(embedded.units))
    assert status(settings, document_id) is ProcessingStatus.READY
    assert service.last_events([document_id]) == {document_id: events[-1]}


def test_a_failed_step_is_recorded_and_a_retry_continues_from_the_stored_steps(
    service: IngestionService, settings: Settings, tmp_path: Path, embedder: FakeEmbedder
) -> None:
    document_id = stored(settings, tmp_path)
    embedder.fail = True

    with pytest.raises(IngestionError) as raised:
        service.ingest(document_id)

    assert raised.value.step is IngestionStep.EMBED and str(raised.value) == "embedding failed: the model crashed"
    assert service.events(document_id)[-1] == IngestionFailed(
        IngestionStep.EMBED, "EmbeddingError", "the model crashed"
    )
    assert create_document_service(settings).is_parsed(document_id)
    assert status(settings, document_id) is ProcessingStatus.FAILED  # parsed, not embedded

    embedder.fail = False
    service.ingest(document_id)

    events = service.events(document_id)
    retried = max(i for i, event in enumerate(events) if isinstance(event, IngestionStarted))
    assert events[retried] == IngestionStarted((IngestionStep.EMBED,))
    assert isinstance(events[-1], IngestionSucceeded) and status(settings, document_id) is ProcessingStatus.READY


def test_a_document_without_text_fails_at_embedding(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path, "```\ncode only\n```\n")

    with pytest.raises(IngestionError) as raised:
        service.ingest(document_id)

    assert isinstance(raised.value.cause, NoTextToEmbedError)
    assert isinstance(service.events(document_id)[-1], IngestionFailed)


def test_an_interrupted_run_is_recorded_as_failed(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path)

    def interrupt(event: ProgressEvent) -> None:
        if event.stage is Stage.BUILD_UNITS:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        service.ingest(document_id, interrupt)

    last = service.events(document_id)[-1]
    assert last == IngestionFailed(IngestionStep.UNITS, "KeyboardInterrupt", "interrupted")


def status(settings: Settings, document_id: DocumentId) -> ProcessingStatus:
    """The document's processing status: with no job (the service is called directly), its stored data decides."""
    return ProcessingStatuses(create_db_engine(settings)).of([document_id])[document_id]


TABLED = "# Codes\n\nThe codes follow.\n\n| Code | Meaning |\n|---|---|\n| QX7 | quarantine exception |\n\nAfter.\n"


def test_tables_are_indexed_in_place_and_their_outcomes_recorded(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    document_id = stored(settings, tmp_path, TABLED)

    service.ingest(document_id)

    units = create_unit_service(settings).get(document_id)
    (table,) = [b for b in create_document_service(settings).walk(document_id) if b.type is BlockType.TABLE]
    assert [u.text for u in units.units] == [
        "Codes\n\nThe codes follow.",
        "| Code | Meaning |\n|---|---|\n| QX7 | quarantine exception |",
        "After.",
    ]
    assert units.units[1].block_ids == (table.id,) and units.units[1].kind is UnitKind.BLOCK
    assert units.config.table_strategy == MARKDOWN
    (indexed,) = [e for e in service.events(document_id) if isinstance(e, TablesIndexed)]
    assert indexed == TablesIndexed((TableOutcome(table.id, MARKDOWN, 1),))
    engine = create_db_engine(settings)
    found = create_lexical_search(settings, engine).search(["QX7"], LexicalMode.ANY, [document_id], 5)
    assert [m.unit_id for m in found.matches] == [units.units[1].id]  # a lexical hit on the table's FEU


def test_a_table_without_a_representation_is_reported_and_the_document_still_ingests(
    service: IngestionService, settings: Settings, tmp_path: Path
) -> None:
    source = tmp_path / "report.docx"
    source.write_bytes(docx().getvalue())
    document_id = DocumentId(create_document_service(settings).ingest(str(source), SourceType.FILE))

    service.ingest(document_id)

    (indexed,) = [e for e in service.events(document_id) if isinstance(e, TablesIndexed)]
    ((units, reason),) = [(t.units, t.reason) for t in indexed.tables]
    assert units == 0 and reason is not None and reason.startswith("conversion failed: Docling")  # a minimal package
    assert status(settings, document_id) is ProcessingStatus.READY


ROWS = (("Code", "Meaning"), ("QX7", "quarantine exception"))


def tabled_docx(tmp_path: Path, settings: Settings) -> DocumentId:
    rows = "".join(
        "<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row) + "</w:tr>"
        for row in ROWS
    )
    body = (
        "<w:p><w:r><w:t>Before.</w:t></w:r></w:p>"
        f"<w:tbl><w:tblGrid><w:gridCol/><w:gridCol/></w:tblGrid>{rows}</w:tbl>"
        "<w:p><w:r><w:t>After.</w:t></w:r></w:p>"
    )
    source = tmp_path / "codes.docx"
    source.write_bytes(docx(body).getvalue())
    return DocumentId(create_document_service(settings).ingest(str(source), SourceType.FILE))


HTML = (
    "<table><tbody>"
    + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in ROWS)
    + "</tbody></table>"
)


def converted(cells: tuple[tuple[str, str], ...] = ROWS, tables: int = 1) -> list[ConvertedTable]:
    grid = TableGrid(2, 2, {(r, c): text for r, row in enumerate(cells) for c, text in enumerate(row)})
    return [ConvertedTable(HTML, grid)] * tables


@pytest.mark.parametrize(
    ("given", "reason"),
    [
        (converted(), None),
        (converted((("Code", "Meaning"), ("QX8", "quarantine exception"))), "unverified: 1 cell(s) differ"),
        (converted(tables=2), "unverified: 2 converted table(s), but 1 stored"),
    ],
)
def test_a_docx_table_is_indexed_by_its_converted_html_only_when_verified_as_the_stored_table(
    service: IngestionService,
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    given: list[ConvertedTable],
    reason: str | None,
) -> None:
    monkeypatch.setattr("yada.services.unit_service.convert_docx", lambda path: given)
    document_id = tabled_docx(tmp_path, settings)

    create_ingestion_service(settings).ingest(document_id)

    (indexed,) = [e for e in service.events(document_id) if isinstance(e, TablesIndexed)]
    ((outcome),) = indexed.tables
    texts = [u.text for u in create_unit_service(settings).get(document_id).units]
    if reason is None:
        assert (outcome.strategy, outcome.units, outcome.reason) == (DOCX_HTML, 1, None)
        assert texts == ["Before.", HTML, "After."]
    else:
        assert outcome.units == 0 and outcome.reason is not None and outcome.reason.startswith(reason)
        assert texts == ["Before.", "After."]  # not indexed through an unverified representation
    config = create_unit_service(settings).get(document_id).config
    assert config.table_strategy == DOCX_HTML and config.table_converter is not None
    assert status(settings, document_id) is ProcessingStatus.READY


def test_tables_indexed_reads_back_from_its_json() -> None:
    event = TablesIndexed((TableOutcome(BlockId("b1"), MARKDOWN, 2), TableOutcome(BlockId("b2"), None, 0, "why")))

    assert from_json(to_json(event)) == event


def test_a_unit_config_from_before_table_representations_reads_back() -> None:
    old = {"rules": "0.1", "token_budget": 512, "token_counter": "approximate_tokens"}

    assert UnitConfig.from_dict(old) == UnitConfig("0.1", 512, "approximate_tokens", None, None)


def test_reading_from_a_docx_tables_later_feu_enters_the_stored_table_at_that_feus_first_row(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A DOCX table's FEU spans count the decoded Word XML's characters; reads return its stored bytes. Non-ASCII text
    before the FEU makes the two differ: the read must still enter at the FEU's first row."""
    from yada.agent import toolboxes
    from yada.agent.refs import References
    from yada.agent.retrieved import TurnRetrieval
    from yada.investigation import create_investigation_memory
    from yada.llm import ToolCall
    from yada.models import Collection
    from yada.repositories.collection_repository import CollectionRepository

    cells = tuple((f"Café — № {n}", f"Ölçüm {n} µg/L, über alles") for n in range(1, 25))
    rows = "".join(
        "<w:tr>" + "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row) + "</w:tr>"
        for row in cells
    )
    source = tmp_path / "café.docx"
    source.write_bytes(docx(f"<w:tbl><w:tblGrid><w:gridCol/><w:gridCol/></w:tblGrid>{rows}</w:tbl>").getvalue())
    html = "<table><tbody>" + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in cells) + "</tbody></table>"
    grid = TableGrid(len(cells), 2, {(r, c): text for r, row in enumerate(cells) for c, text in enumerate(row)})
    monkeypatch.setattr("yada.services.unit_service.convert_docx", lambda path: [ConvertedTable(html, grid)])
    small = settings.model_copy(update={"unit_token_budget": 80})
    document_id = DocumentId(create_document_service(small).ingest(str(source), SourceType.FILE))
    create_ingestion_service(small).ingest(document_id)
    units = create_unit_service(small).get(document_id).units
    later = units[1]
    assert len(units) > 2 and later.spans[0].start > 0  # a later FEU of the one table
    collection = CollectionRepository(create_db_engine(small)).create(Collection(name="Codes"), [document_id])
    box = toolboxes(small)(collection.id)
    refs, notes, retrieved = References(), create_investigation_memory(small), TurnRetrieval()
    box.run(ToolCall("c0", "list_documents", {}), refs, notes, retrieved)
    box.run(ToolCall("c1", "list_feus", {"scope": "D1", "limit": 20}), refs, notes, retrieved)
    key = refs.key_of(RefKind.PASSAGE, later.id)

    read = box.run(ToolCall("c2", "read_document", {"start": key, "chars": 200}), refs, notes, retrieved).content

    first_row = later.text.split("</td>")[0].split("<td>")[-1]  # the FEU's first cell
    lines = read.splitlines()
    table = next(i for i, line in enumerate(lines) if " table (part: characters " in line)
    assert lines[table + 1].startswith("<w:tr>") and first_row in lines[table + 1]
