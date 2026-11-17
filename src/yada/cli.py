"""YADA's command-line interface.

The CLI only parses arguments and reports results; it contains no application
logic. Exit codes: 0 success, 1 the command failed (or is not implemented yet),
2 invalid usage.
"""

from pathlib import Path
from typing import Annotated, NoReturn

import typer

app = typer.Typer(
    help="YADA: analyse documents and collections.",
    no_args_is_help=True,
    add_completion=False,
)
collection_app = typer.Typer(help="Manage collections of documents.", no_args_is_help=True)
app.add_typer(collection_app, name="collection")


def _not_implemented() -> NoReturn:
    typer.echo("Not implemented yet.", err=True)
    raise typer.Exit(code=1)


@app.command()
def ingest(
    file_path: Annotated[Path, typer.Argument(help="Path of the document to ingest.", show_default=False)],
) -> None:
    """Ingest a document and print its document ID."""
    _not_implemented()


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
