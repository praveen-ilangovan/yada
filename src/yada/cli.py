"""YADA's command-line interface.

The CLI only parses arguments and reports results; it contains no application
logic. Results go to stdout; errors, and the progress of long commands (unless
``--quiet``), go to stderr. Exit codes: 0 success, 1 the command failed, 2 invalid
usage, 130 interrupted (Ctrl-C).

Expected failures (``YadaException`` and invalid configuration) are reported as
one-line messages; anything else is a bug and shows a traceback.
"""

import logging
import signal
import sys
from collections.abc import Sequence
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import ValidationError
from rich.console import Console

from yada import cli_ask
from yada.agent.events import (
    Corrected,
    Curated,
    CurationFailed,
    Finalising,
    ModelFailed,
    ModelResponded,
    Outcome,
    Retrying,
    ToolFinished,
    ToolStarted,
    TurnStarted,
)
from yada.agent.harness import AgentNotice, Resuming, no_notices
from yada.agent.history import TokenUsage
from yada.cli_progress import ProgressDisplay
from yada.database import create_db_engine
from yada.embeddings import DocumentEmbeddings
from yada.exceptions import YadaException
from yada.executor import Executor
from yada.ids import CollectionId, DocumentId, SessionId, SpecId
from yada.ingestion_events import IngestionStep
from yada.jobs.queue import JobQueue
from yada.jobs.worker import Worker, WorkerAlreadyRunningError
from yada.lexical import LexicalMode, LexicalOrder
from yada.llm import StopReason, Usage
from yada.model_profile import configured_profile
from yada.models import SourceType
from yada.progress import Progress, Stage, no_progress
from yada.repositories.session_repository import SessionBusyError
from yada.services.collection_service import create_collection_service
from yada.services.document_service import create_document_service
from yada.services.embedding_service import create_embedding_service
from yada.services.ingestion_service import IngestionError, NoTextToEmbedError, create_ingestion_service
from yada.services.lexical_service import create_lexical_search_service
from yada.services.retrieval_service import create_retrieval_service
from yada.services.session_service import (
    InvalidQuestionError,
    NothingToResumeError,
    SessionHistory,
    SessionTurn,
    UnfinishedTurnError,
    create_session_service,
)
from yada.services.unit_service import create_unit_service
from yada.settings import Settings

app = typer.Typer(
    help="YADA: analyse documents and collections, and ask questions about them.",
    no_args_is_help=True,
    add_completion=False,
)
collection_app = typer.Typer(help="Manage collections of documents.", no_args_is_help=True)
app.add_typer(collection_app, name="collection")


def _fail(message: str, display: ProgressDisplay | None = None) -> NoReturn:
    if display is not None:
        display.fail()
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=1)


def _load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        _fail(f"invalid configuration: {error}")


Quiet = Annotated[bool, typer.Option("--quiet", "-q", help="Show no progress (errors are still shown).")]


@app.command()
def ingest(
    file_path: Annotated[Path, typer.Argument(help="Path of the document to ingest.", show_default=False)],
    quiet: Quiet = False,
) -> None:
    """Ingest a document: store it, parse it into blocks, generate and store its units (FEUs), and embed them;
    then print its document ID.

    Only a document that has been through every step can be in a collection; a failed step is
    reported with the document's ID and how to continue. Progress is shown on stderr.
    """
    settings = _load_settings()
    service = create_document_service(settings)
    # Only a PDF's parser takes long to load (its layout model).
    hidden = frozenset() if file_path.suffix.lower() == ".pdf" else frozenset({Stage.LOAD_PARSER})
    display = None if quiet else ProgressDisplay(sys.stderr, hidden=hidden)
    progress: Progress = display or no_progress
    with display.capturing_warnings() if display is not None else nullcontext():
        if display is not None:
            display.message(f"Ingesting {file_path.name}\n")
        try:
            document_id = service.ingest(str(file_path), SourceType.FILE, progress)
        except YadaException as error:
            _fail(str(error), display)
        try:
            create_ingestion_service(settings).ingest(DocumentId(document_id), progress)
        except IngestionError as error:
            _fail(_ingestion_failure(error), display)
        except YadaException as error:
            _fail(f"document {document_id} was stored but not ingested: {error}", display)
    if display is not None:
        display.ready("Document ready!", document_id, stdout_follows=sys.stdout.isatty())
    typer.echo(document_id)


def _ingestion_failure(error: IngestionError) -> str:
    """What ``yada ingest`` says when a step fails: what is stored, and how to continue."""
    document_id, cause = error.document_id, error.cause
    if isinstance(cause, NoTextToEmbedError):
        return f"document {document_id} was parsed but has no text to embed, so it cannot be in a collection"
    match error.step:
        case IngestionStep.PARSE:
            return f"document {document_id} was stored but not parsed: {cause}"
        case IngestionStep.UNITS:
            message = f"document {document_id} was parsed but its units were not generated: {cause}; then run "
            return f"{message}`yada units {document_id}` and `yada embed {document_id}`"
        case IngestionStep.EMBED:
            return f"document {document_id} was parsed but not embedded: {cause}; then run `yada embed {document_id}`"


@app.command()
def worker(
    poll: Annotated[float, typer.Option(help="Seconds between looks at an empty queue.", min=0.1)] = 1.0,
) -> None:
    """Run background jobs (documents uploaded through the API) one at a time, until stopped (Ctrl-C).

    Only one worker can run: a second one exits at once. Jobs a previous worker left running are marked failed
    (they were interrupted); they can be retried from the app. Its log goes to stderr.
    """
    settings = _load_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s worker %(levelname)s %(message)s", stream=sys.stderr)

    def stop(signum: int, frame: object) -> None:
        raise KeyboardInterrupt  # so the running job is recorded as stopped

    signal.signal(signal.SIGTERM, stop)
    runner = Worker(JobQueue(create_db_engine(settings)), Executor(settings), settings.data_dir / "worker.lock", poll)
    try:
        runner.run()
    except WorkerAlreadyRunningError as error:
        _fail(str(error))
    except KeyboardInterrupt:
        typer.echo("worker stopped", err=True)
        raise typer.Exit(code=130) from None


@app.command()
def units(
    document_id: Annotated[
        str | None, typer.Argument(help="ID of a parsed document without units.", show_default=False)
    ] = None,
    all_documents: Annotated[
        bool,
        typer.Option("--all", help="Every parsed document without units."),
    ] = False,
) -> None:
    """Generate and store a parsed document's units (FEUs), as `yada ingest` does.

    For a document whose ingestion stopped before them. Where the document already has embeddings, the units must be
    exactly those its vectors were made of (same IDs and positions): FEU IDs are random, so they never are, and nothing
    is stored; the document is reported (ingest it again).
    """
    if (document_id is None) == (not all_documents):
        raise typer.BadParameter("give a document ID or --all, not both.")
    settings = _load_settings()
    service = create_unit_service(settings)
    embedding = create_embedding_service(settings)
    documents = create_document_service(settings)
    try:
        targets = [DocumentId(document_id)] if document_id else documents.document_ids_with_blocks()
    except YadaException as error:
        _fail(str(error))
    failed = 0
    for target in targets:
        if all_documents and service.exists(target):
            continue
        try:
            stored = service.generate(target, check=partial(embedding.check_units, target))
        except YadaException as error:
            failed += 1
            typer.echo(f"{target}: not stored: {error}", err=True)
            continue
        typer.echo(f"{target}: {len(stored.units)} unit(s) stored")
    if failed:
        raise typer.Exit(code=1)


@app.command()
def embed(
    document_id: Annotated[str, typer.Argument(help="ID of the document to embed.", show_default=False)],
    quiet: Quiet = False,
) -> None:
    """Embed a document's units with the configured model and store the vectors (stored ones are reused).

    Progress is shown on stderr.
    """
    settings = _load_settings()
    display = None if quiet else ProgressDisplay(sys.stderr)
    with display.capturing_warnings() if display is not None else nullcontext():
        if display is not None:
            display.message(f"Embedding document {document_id}\n")
        try:
            service = create_embedding_service(settings)
            embedded = service.embed_document(DocumentId(document_id), display or no_progress)
        except YadaException as error:
            _fail(str(error), display)
    if not embedded.units:
        _fail(f"document {document_id} has no text to embed, so it cannot be in a collection", display)
    if display is not None:
        display.message("\nEmbeddings ready!")
    _report(embedded)


@app.command()
def embeddings(
    document_id: Annotated[str, typer.Argument(help="ID of the document.", show_default=False)],
    spec: Annotated[
        str | None, typer.Option("--spec", "-s", help="ID of the embedding spec, if there are several.")
    ] = None,
) -> None:
    """Show a document's stored embeddings, without contacting the embedding provider."""
    settings = _load_settings()
    service = create_embedding_service(settings)
    try:
        stored = service.get_embeddings(DocumentId(document_id), SpecId(spec) if spec else None)
    except YadaException as error:
        _fail(str(error))
    _report(stored)


def _report(embedded: DocumentEmbeddings) -> None:
    model = embedded.spec.model
    typer.echo(f"document {embedded.document_id}: {len(embedded.units)} unit vectors under spec {embedded.spec.id}")
    typer.echo(f"model: {model.provider} {model.name} @ {model.revision[:12]}, {model.dimensions} dimensions")
    for unit in embedded.units[:3]:
        values = ", ".join(f"{x:.4f}" for x in unit.vector[:4])
        typer.echo(f"  unit {unit.position} {unit.unit_id}: [{values}, ...]")


DocumentIds = Annotated[list[str], typer.Argument(help="IDs of the documents.", show_default=False)]
CollectionIdArgument = Annotated[str, typer.Argument(help="ID of the collection.", show_default=False)]


@collection_app.command()
def create(
    name: Annotated[str, typer.Argument(help="Name of the collection.", show_default=False)],
    document_ids: Annotated[
        list[str] | None, typer.Argument(help="IDs of the documents (none: an empty collection).", show_default=False)
    ] = None,
) -> None:
    """Create a collection of ingested documents (or an empty one) and print its collection ID."""
    service = create_collection_service(_load_settings())
    try:
        collection = service.create(name, [DocumentId(d) for d in document_ids or []])
    except YadaException as error:
        _fail(str(error))
    typer.echo(collection.id)


@collection_app.command()
def rename(
    collection_id: CollectionIdArgument,
    name: Annotated[str, typer.Argument(help="The collection's new name.", show_default=False)],
) -> None:
    """Rename a collection (its ID, documents and sessions are unchanged)."""
    try:
        collection = create_collection_service(_load_settings()).rename(CollectionId(collection_id), name)
    except YadaException as error:
        _fail(str(error))
    typer.echo(f"renamed collection {collection.id} to {collection.name}")


@collection_app.command()
def add(collection_id: CollectionIdArgument, document_ids: DocumentIds) -> None:
    """Add ingested documents to a collection."""
    service = create_collection_service(_load_settings())
    try:
        added = service.add_documents(CollectionId(collection_id), [DocumentId(d) for d in document_ids])
    except YadaException as error:
        _fail(str(error))
    already = [d for d in dict.fromkeys(document_ids) if d not in added]
    typer.echo(f"added {len(added)} document(s)" + (f"; already in it: {', '.join(already)}" if already else ""))


@collection_app.command()
def remove(collection_id: CollectionIdArgument, document_ids: DocumentIds) -> None:
    """Remove documents from a collection (the documents themselves are kept)."""
    service = create_collection_service(_load_settings())
    try:
        service.remove_documents(CollectionId(collection_id), [DocumentId(d) for d in document_ids])
    except YadaException as error:
        _fail(str(error))
    typer.echo(f"removed {len(set(document_ids))} document(s)")


@collection_app.command("list")
def list_collections() -> None:
    """List the collections: ID, number of documents and name, the default collection first (marked)."""
    for summary in create_collection_service(_load_settings()).list_collections():
        default = "  (default)" if summary.collection.is_default else ""
        typer.echo(
            f"{summary.collection.id}  {summary.document_count:>4} document(s)  {summary.collection.name}{default}"
        )


@collection_app.command()
def show(collection_id: CollectionIdArgument) -> None:
    """Show a collection and its documents."""
    service = create_collection_service(_load_settings())
    try:
        collection = service.get(CollectionId(collection_id))
        documents = service.documents(collection.id)
    except YadaException as error:
        _fail(str(error))
    typer.echo(f"{collection.id}  {collection.name}  ({len(documents)} document(s))")
    for document in documents:
        typer.echo(f"  {document.id}  {document.file_type.value:<4}  {document.location}")


@collection_app.command("delete")
def delete_collection(collection_id: CollectionIdArgument) -> None:
    """Delete a collection (its documents are kept)."""
    try:
        create_collection_service(_load_settings()).delete(CollectionId(collection_id))
    except YadaException as error:
        _fail(str(error))
    typer.echo(f"deleted collection {collection_id}")


@app.command()
def search(
    collection_id: Annotated[str, typer.Argument(help="ID of the collection to search.", show_default=False)],
    query: Annotated[str, typer.Argument(help="What to look for, in natural language.", show_default=False)],
    limit: Annotated[int, typer.Option("--limit", "-n", help="How many results to show (at least 1).")] = 5,
) -> None:
    """Find the passages (embedding units) of a collection's documents most similar to a query."""
    settings = _load_settings()
    try:
        found = create_retrieval_service(settings).search(CollectionId(collection_id), query, limit)
    except YadaException as error:
        _fail(str(error))
    for document_id, reason in found.unsearched.items():
        typer.echo(f"warning: document {document_id} was not searched: {reason}", err=True)
    model = found.spec.model
    typer.echo(
        f"{len(found.results)} result(s) from {len(found.searched)} document(s) of collection "
        f"{found.collection.id} ({found.collection.name}); spec {found.spec.id}: {model.name} @ {model.revision[:12]}"
    )
    for result in found.results:
        unit = result.unit
        pages = f", pages {', '.join(str(page + 1) for page in unit.pages)}" if unit.pages else ""
        where = f"{Path(result.document.location).name} ({result.document.id}), unit {unit.position}{pages}"
        text = " ".join(unit.text.split())
        typer.echo(f"\n{result.rank}. {result.score:.4f}  {where}")
        typer.echo(f"   {text[:300]}{'…' if len(text) > 300 else ''}")


@app.command()
def find(
    collection_id: Annotated[str, typer.Argument(help="ID of the collection to search.", show_default=False)],
    query: Annotated[str, typer.Argument(help="The words to look for.", show_default=False)],
    phrase: Annotated[bool, typer.Option("--phrase", help="The words in order, next to each other.")] = False,
    any_word: Annotated[bool, typer.Option("--any", help="Any of the words (by default: all of them).")] = False,
    document_id: Annotated[
        str | None, typer.Option("--document", "-d", help="Only this document of the collection.", show_default=False)
    ] = None,
    limit: Annotated[int, typer.Option("--limit", "-n", help="How many units to show (at least 1).")] = 10,
    offset: Annotated[int, typer.Option("--offset", help="How many matching units to skip.")] = 0,
    in_order: Annotated[bool, typer.Option("--in-order", help="In document order, not by relevance.")] = False,
    stemmed: Annotated[bool, typer.Option("--stem", help="Match grammatical variants (by Porter stem).")] = False,
    fuzzy: Annotated[bool, typer.Option("--fuzzy", help="Match spelling variants and typos too.")] = False,
) -> None:
    """Find the passages (units) of a collection's documents that contain words: all of them, any, or a phrase.

    Words match exactly unless --stem or --fuzzy. Every matching unit is counted; a page of them is shown at a time
    (see --offset).
    """
    if phrase and any_word:
        raise typer.BadParameter("give --phrase or --any, not both.")
    mode = LexicalMode.PHRASE if phrase else LexicalMode.ANY if any_word else LexicalMode.WORDS
    order = LexicalOrder.DOCUMENT if in_order else LexicalOrder.RELEVANCE
    settings = _load_settings()
    try:
        found = create_lexical_search_service(settings).search(
            CollectionId(collection_id),
            query,
            mode,
            limit,
            offset,
            [DocumentId(document_id)] if document_id else None,
            order=order,
            stemmed=stemmed,
            fuzzy=fuzzy,
        )
    except YadaException as error:
        _fail(str(error))
    for unindexed in found.unindexed:
        typer.echo(f"warning: document {unindexed} was not searched: it has no stored units", err=True)
    shown = f"{found.offset + 1}-{found.offset + len(found.results)}" if found.results else "none"
    typer.echo(
        f"{found.total} unit(s) of collection {found.collection.id} ({found.collection.name}) contain "
        f"{mode.value} {' '.join(found.words)!r}; showing {shown}"
    )
    if stemmed or fuzzy:
        matched = "; ".join(f"{word}: {', '.join(terms)}" for word, terms in zip(found.words, found.terms, strict=True))
        typer.echo(f"matching terms: {matched}")
    for hit in found.results:
        unit = hit.unit
        pages = f", pages {', '.join(str(page + 1) for page in unit.pages)}" if unit.pages else ""
        where = f"{Path(hit.document.location).name} ({hit.document.id}), unit {unit.position}{pages}"
        text = " ".join(unit.text.split())
        typer.echo(f"\n{hit.rank}. {hit.score:.2f}  {hit.occurrences}x  {where}")
        typer.echo(f"   {text[:300]}{'…' if len(text) > 300 else ''}")
    if found.more:
        typer.echo(f"\n(more: --offset {found.offset + len(found.results)})")


@app.command()
def reindex() -> None:
    """Rebuild the lexical (word) index from the stored units, without reading documents or embedding again."""
    try:
        count = create_lexical_search_service(_load_settings()).rebuild()
    except YadaException as error:
        _fail(str(error))
    typer.echo(f"lexical index rebuilt: {count} unit(s)")


@app.command()
def ask(
    question: Annotated[
        str | None, typer.Argument(help="The question (omit with -s to resume an unfinished one).", show_default=False)
    ] = None,
    collection_id: Annotated[
        str | None,
        typer.Option("--collection", "-c", help="Start a new session analysing this collection.", show_default=False),
    ] = None,
    session_id: Annotated[
        str | None, typer.Option("--session", "-s", help="Continue this session.", show_default=False)
    ] = None,
    quiet: Quiet = False,
) -> None:
    """Ask the agent a question about a collection, in a session that keeps the conversation.

    \b
    yada ask -c <collection> "question"   start a new session
    yada ask -s <session> "question"      ask a follow-up in a session
    yada ask -s <session>                 resume the session's unfinished analysis

    Progress goes to stderr; the answer, its sources and its citations' validation to stdout. A stopped
    analysis resumes.
    """
    if (collection_id is None) == (session_id is None):
        raise typer.BadParameter("give exactly one of --collection/-c or --session/-s.")
    if collection_id is not None and (question is None or not question.strip()):
        raise typer.BadParameter("a new session needs a question.")
    settings = _load_settings()
    try:
        configured_profile(settings)  # before anything is created: there is no default model
    except YadaException as error:
        _fail(str(error))
    # Each stream is drawn for what it is: live and rendered on an interactive terminal (cli_ask), else the plain
    # lines scripts read, unchanged.
    errors, answers = cli_ask.console(stderr=True), cli_ask.console(stderr=False)
    live = not quiet and cli_ask.interactive(errors)
    fail = partial(_fail_on, errors) if cli_ask.interactive(errors) else _fail
    progress: _AskProgress | cli_ask.LiveProgress | None = None
    started = False  # whether an investigation began: an error after that leaves it to resume
    try:
        try:
            service = create_session_service(settings)
            if collection_id is not None:
                session_id = service.create(CollectionId(collection_id)).id
            assert session_id is not None
            if live:
                progress = cli_ask.LiveProgress(errors, service, SessionId(session_id))
                progress.start()
            elif not quiet:
                progress = _AskProgress()
                progress.start(service.history(SessionId(session_id)))
            observer = progress if progress is not None else no_notices
            started = True
            if question is None:
                run = service.resume(SessionId(session_id), observer)
            else:
                run = service.ask(SessionId(session_id), question, observer)
        except KeyboardInterrupt:
            _close(progress, "Interrupted")
            typer.echo(f"\nInterrupted. Resume with: yada ask -s {session_id}", err=True)
            raise typer.Exit(code=130) from None
        except (UnfinishedTurnError, NothingToResumeError) as error:
            hint = (
                f"yada ask -s {session_id}"
                if isinstance(error, UnfinishedTurnError)
                else f'yada ask -s {session_id} "..."'
            )
            fail(f"{error} ({hint})")
        except YadaException as error:
            resumable = started and not isinstance(error, SessionBusyError | InvalidQuestionError)
            _close(progress, "Interrupted" if resumable else None)
            fail(f"{error}" + (f"; resume the analysis with: yada ask -s {session_id}" if resumable else ""))
    finally:
        _close(progress)  # whatever happened, the live lines are never left drawn
    details = None
    if cli_ask.interactive(answers):
        try:
            details = service.details(SessionId(run.session_id), run.turn)
        except YadaException:
            details = None  # told plainly instead
    if details is None:
        if live:
            errors.print()  # the live progress, then a line apart, what follows
        _show_turn(run, usage=not quiet)
        return
    # The turn two lines apart from the progress, or one from the command when there was none.
    (errors if live else answers).print("\n" if live else "")
    cli_ask.render_turn(answers, run, details, overview=not quiet)
    if not quiet and not live:
        _show_usage(run)  # a plain stderr keeps its lines: the tokens of the question and of the session


def _fail_on(terminal: Console, message: str) -> NoReturn:
    """``_fail`` on an interactive stderr: the error a line apart, marked in red."""
    cli_ask.error(terminal, message)
    raise typer.Exit(code=1)


def _close(progress: "_AskProgress | cli_ask.LiveProgress | None", ending: str | None = None) -> None:
    """End live progress, if it is drawn, saying how the run ended."""
    if isinstance(progress, cli_ask.LiveProgress):
        progress.close(ending)


class _AskProgress:
    """Shows an investigation's progress on stderr, one line per step worth seeing."""

    def __init__(self) -> None:
        self._tools: dict[str, str] = {}
        self._turn = 0

    def start(self, history: SessionHistory) -> None:
        typer.echo(f"Session {history.session.id} (collection {history.session.collection_id})", err=True)
        self._turn = history.unfinished.number if history.unfinished is not None else len(history.turns) + 1

    def __call__(self, notice: AgentNotice) -> None:
        # Said as the run goes: a refused question or a session in use never gets here.
        if isinstance(notice, TurnStarted):
            typer.echo(f"Analysing: {notice.question}", err=True)
        elif isinstance(notice, Resuming):
            kept = f"{notice.tool_results} tool result(s) kept"
            typer.echo(f"Resuming turn {self._turn}: {notice.question} ({kept})", err=True)
        elif isinstance(notice, ToolStarted):
            self._tools[notice.call.id] = notice.call.name
        elif isinstance(notice, ToolFinished):
            if notice.failed:
                name = self._tools.get(notice.call_id, "tool")
                lines = notice.content.removeprefix("error: ").removeprefix(f"{name}: ").splitlines()
                reasons = [line.removeprefix("- ") for line in lines if line.startswith("- ")]
                typer.echo(f"  ✗ {name}: {lines[0]}{' ' + '; '.join(reasons) if reasons else ''}", err=True)
            elif notice.read is not None:
                read = notice.read
                typer.echo(f"  ✓ read_event [{read.event}]: characters {read.start}-{read.end}", err=True)
            else:
                typer.echo(f"  ✓ {(notice.content.splitlines() or [''])[0]}", err=True)
        elif isinstance(notice, ModelResponded):
            message = notice.message
            if not message.tool_calls and not message.content.strip() and notice.stop is not StopReason.LENGTH:
                typer.echo("  Replied with neither text nor a tool call", err=True)
        elif isinstance(notice, Finalising):
            typer.echo("  Replied without a tool: asked to submit its answer (only submit_answer offered)", err=True)
        elif isinstance(notice, Corrected):
            typer.echo("  Replied without a tool: asked to submit its answer or go on", err=True)
        elif isinstance(notice, ModelFailed):
            typer.echo(f"  The model's response could not be used ({notice.error})", err=True)
        elif isinstance(notice, Retrying):
            typer.echo("  A response was cut off at the output limit (its calls not run): asked once more", err=True)
        elif isinstance(notice, Curated):
            how = f"condensed {notice.condensed}x" if notice.condensed else "unchanged"
            if notice.assembled:
                how = f"assembled, {len(notice.references) - len(notice.omitted)} shown, {len(notice.omitted)} listed"
            typer.echo(
                f"  Curated the history ({notice.model}, {notice.selection_steps} step(s)): "
                f"{len(notice.references)} of {notice.entries} log entries selected, {notice.selected_tokens} tokens, "
                f"{how}: {notice.history_tokens} of a {notice.budget}-token budget; "
                f"{notice.select_seconds + notice.condense_seconds:.0f}s",
                err=True,
            )
        elif isinstance(notice, CurationFailed):
            typer.echo(f"  Curation failed ({notice.reason}): compacted instead", err=True)


def _show_turn(run: SessionTurn, usage: bool = True) -> None:
    result = run.result
    if not result.finished:
        reasons = {
            Outcome.STEP_LIMIT: "it reached the step limit (agent_max_steps)",
            Outcome.CONTEXT_LIMIT: "what it must see no longer fits the model's context",
            Outcome.TRUNCATED: "a response reached the output limit (the model profile's max_output_tokens)",
            Outcome.UNSUBMITTED: "asked to submit its answer, the model did not",
            Outcome.MODEL_FAILED: "the model's response could not be used, also when asked once more",
            Outcome.STOPPED: "it was stopped on request",
        }
        typer.echo(f"The analysis paused: {reasons[result.outcome]}.")
        if usage:
            _show_usage(run)
        typer.echo(f"\nSession {run.session_id}  (continue: yada ask -s {run.session_id})")
        return
    typer.echo(result.answer)
    if result.sources:
        typer.echo("\nSources")
        for ref in result.sources:
            typer.echo(f"  [{ref.key}] {ref.label}{_pages(ref.pages)}")
    if result.validation is not None:
        typer.echo(f"\nCitations: {result.validation.value.replace('_', ' ')}")
        for warning in result.warnings:
            typer.echo(f"  - {warning}")
    if usage:
        _show_usage(run)
    typer.echo(f'\nSession {run.session_id}  (follow up: yada ask -s {run.session_id} "...")')


def _show_usage(run: SessionTurn) -> None:
    """The tokens the question (every run of it) and the session have used so far, as the providers reported them."""
    typer.echo(f"Tokens for this question (all runs): {_usage(run.result.turn_usage)}", err=True)
    typer.echo(f"Tokens for this session: {_usage(run.session_usage)}", err=True)


def _usage(usage: TokenUsage) -> str:
    def counts(used: Usage) -> str:
        cached = f" ({used.cached_input_tokens:,} cached)" if used.cached_input_tokens else ""
        known = used.input_tokens is not None or used.output_tokens is not None
        return f"{used.input_tokens or 0:,} in{cached}, {used.output_tokens or 0:,} out" if known else "not reported"

    curator = usage.curator
    curated = curator.input_tokens is not None or curator.output_tokens is not None
    return f"model {counts(usage.investigator)}" + (f"; curator {counts(curator)}" if curated else "")


def _pages(pages: Sequence[int]) -> str:
    if not pages:
        return ""
    first, last = min(pages) + 1, max(pages) + 1
    return f" · p.{first}" if first == last else f" · p.{first}-{last}"


def main() -> None:
    """Run the CLI. Used by the ``yada`` console script and ``python -m yada``."""
    app(prog_name="yada")
