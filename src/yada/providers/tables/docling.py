"""Docling's DOCX tables: the original file converted once, each top-level body table as its HTML and its grid.

The approved DOCX table representation (``TABLE-DISCOVERABILITY.md`` §1, §1.4): ``TableItem.export_to_html`` from
``docling-slim[format-docx]``, with ``docling-core`` pinned so the HTML is byte for byte the evaluated representation.
Upgrades are deliberate and validated against the research table corpus (journal J-042, J-043).
"""

from dataclasses import dataclass
from functools import cache
from importlib.metadata import version
from pathlib import Path
from typing import Any

from yada.exceptions import YadaException
from yada.tables import TableGrid


class TableConversionError(YadaException):
    """The converter could not convert the document."""


@dataclass(frozen=True, slots=True)
class ConvertedTable:
    html: str
    grid: TableGrid


def converter_version() -> str:
    """The converter and the libraries the representation depends on, with their versions."""
    return f"docling-slim {version('docling-slim')}; docling-core {version('docling-core')}"


@cache
def _converter() -> Any:
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter

    return DocumentConverter(allowed_formats=[InputFormat.DOCX])


def convert_docx(path: Path) -> list[ConvertedTable]:
    """The tables of the DOCX file at ``path``, in document order. Raises ``TableConversionError``."""
    from docling_core.types.doc.items.table.table import TableItem

    try:
        document = _converter().convert(path).document
    except Exception as error:  # the converter's own failure, whatever it is: reported, not raised further
        raise TableConversionError(
            f"Docling could not convert the document: {type(error).__name__}: {error}"
        ) from error
    tables = [item for item, _ in document.iterate_items() if isinstance(item, TableItem)]
    return [
        ConvertedTable(
            table.export_to_html(doc=document),
            TableGrid(
                table.data.num_rows,
                table.data.num_cols,
                {(c.start_row_offset_idx, c.start_col_offset_idx): c.text for c in table.data.table_cells},
            ),
        )
        for table in tables
    ]
