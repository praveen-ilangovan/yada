"""YADA's command-line interface.

The CLI only parses arguments and reports results; it contains no application
logic. Results go to stdout; errors, and the progress of long commands (unless
``--quiet``), go to stderr. Exit codes: 0 success, 1 the command failed (or is not
implemented yet), 2 invalid usage.

Expected failures (``YadaException`` and invalid configuration) are reported as
one-line messages; anything else is a bug and shows a traceback.
"""

import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import ValidationError

from yada.cli_progress import ProgressDisplay
from yada.embeddings import DocumentEmbeddings
from yada.exceptions import YadaException
from yada.ids import CollectionId, DocumentId, SpecId
from yada.models import SourceType
from yada.progress import Progress, Stage, no_progress
from yada.services.collection_service import create_collection_service
from yada.services.document_service import create_document_service
from yada.services.embedding_service import create_embedding_service
from yada.services.retrieval_service import create_retrieval_service
from yada.settings import Settings

app = typer.Typer(
    help="YADA: analyse documents and collections.",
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


def _not_implemented() -> NoReturn:
    typer.echo("Not implemented yet.", err=True)
    raise typer.Exit(code=1)


Quiet = Annotated[bool, typer.Option("--quiet", "-q", help="Show no progress (errors are still shown).")]


@app.command()
def ingest(
    file_path: Annotated[Path, typer.Argument(help="Path of the document to ingest.", show_default=False)],
    quiet: Quiet = False,
) -> None:
    """Ingest a document: store it, parse it into blocks and embed it, then print its document ID.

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
            service.parse(document_id, progress)
        except YadaException as error:
            _fail(f"document {document_id} was stored but not parsed: {error}", display)
        try:
            embedded = create_embedding_service(settings).embed_document(document_id, progress)
        except YadaException as error:
            message = (
                f"document {document_id} was parsed but not embedded: {error}; then run `yada embed {document_id}`"
            )
            _fail(message, display)
    if not embedded.units:
        _fail(f"document {document_id} was parsed but has no text to embed, so it cannot be in a collection", display)
    if display is not None:
        display.ready("Document ready!", document_id, stdout_follows=sys.stdout.isatty())
    typer.echo(document_id)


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
    document_ids: DocumentIds,
) -> None:
    """Create a collection of ingested documents and print its collection ID."""
    service = create_collection_service(_load_settings())
    try:
        collection = service.create(name, [DocumentId(d) for d in document_ids])
    except YadaException as error:
        _fail(str(error))
    typer.echo(collection.id)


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
    """List the collections: ID, number of documents and name."""
    for summary in create_collection_service(_load_settings()).list_collections():
        typer.echo(f"{summary.collection.id}  {summary.document_count:>4} document(s)  {summary.collection.name}")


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
    limit: Annotated[int, typer.Option("--limit", "-n", help="How many results to show (1-100).")] = 5,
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
def analyse(
    question: Annotated[str, typer.Option("--question", "-q", help="The question to answer.", show_default=False)],
    document_id: Annotated[
        str | None, typer.Option("--document", "-d", help="ID of the document to analyse.", show_default=False)
    ] = None,
    collection_id: Annotated[
        str | None, typer.Option("--collection", "-c", help="ID of the collection to analyse.", show_default=False)
    ] = None,
) -> None:
    """Analyse a document (-d) or a collection (-c). Give exactly one."""
    if (document_id is None) == (collection_id is None):
        raise typer.BadParameter("give exactly one of --document/-d or --collection/-c.")
    _not_implemented()


def main() -> None:
    """Run the CLI. Used by the ``yada`` console script and ``python -m yada``."""
    app(prog_name="yada")
