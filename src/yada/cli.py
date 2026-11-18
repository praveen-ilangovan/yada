"""YADA's command-line interface.

The CLI only parses arguments and reports results; it contains no application
logic. Results go to stdout and errors to stderr. Exit codes: 0 success, 1 the
command failed (or is not implemented yet), 2 invalid usage.

Expected failures (``YadaException`` and invalid configuration) are reported as
one-line messages; anything else is a bug and shows a traceback.
"""

from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import ValidationError

from yada.exceptions import YadaException
from yada.models import SourceType
from yada.services.document_service import create_document_service
from yada.settings import Settings

app = typer.Typer(
    help="YADA: analyse documents and collections.",
    no_args_is_help=True,
    add_completion=False,
)
collection_app = typer.Typer(help="Manage collections of documents.", no_args_is_help=True)
app.add_typer(collection_app, name="collection")


def _fail(message: str) -> NoReturn:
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


@app.command()
def ingest(
    file_path: Annotated[Path, typer.Argument(help="Path of the document to ingest.", show_default=False)],
) -> None:
    """Ingest a document, parse it into blocks, and print its document ID."""
    settings = _load_settings()
    service = create_document_service(settings)
    try:
        document_id = service.ingest(str(file_path), SourceType.FILE)
    except YadaException as error:
        _fail(str(error))
    try:
        service.parse(document_id)
    except YadaException as error:
        _fail(f"document {document_id} was stored but not parsed: {error}")
    typer.echo(document_id)


@collection_app.command()
def create(
    name: Annotated[str, typer.Argument(help="Name of the collection.", show_default=False)],
    document_ids: Annotated[list[str], typer.Argument(help="IDs of the documents to include.", show_default=False)],
) -> None:
    """Create a collection of documents and print its collection ID."""
    _not_implemented()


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
