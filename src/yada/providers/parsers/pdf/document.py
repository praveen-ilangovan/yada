"""Reading and opening untrusted PDFs with PyMuPDF, shared by every PDF stage.

The PDF's size and page count are limited before any page is read; PyMuPDF's failures
become ``ParseError``\\ s; MuPDF's warnings and errors are captured as data rather than
printed (by default MuPDF prints "MuPDF error: ..." to stdout). PyMuPDF's warning
settings are process-wide: run one PDF stage at a time per process.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import BinaryIO

import pymupdf

from yada.parsers import ParseError

_MiB = 1024 * 1024


@dataclass(frozen=True, slots=True)
class PdfLimits:
    """Limits on untrusted PDFs, checked before any page is read.

    Defaults are generous for real documents (the largest corpus PDF is 6 MB and 492 pages).
    """

    max_bytes: int = 512 * _MiB
    max_pages: int = 20_000
    chunk_bytes: int = _MiB


def read_pdf(stream: BinaryIO, limits: PdfLimits) -> bytes:
    """The whole PDF (PyMuPDF needs it in memory), read in chunks against ``limits.max_bytes``."""
    chunks: list[bytes] = []
    size = 0
    while chunk := stream.read(limits.chunk_bytes):
        size += len(chunk)
        if size > limits.max_bytes:
            raise ParseError(f"the PDF exceeds {limits.max_bytes:,} bytes")
        chunks.append(chunk)
    return b"".join(chunks)


@contextmanager
def open_pdf(data: bytes, limits: PdfLimits) -> Iterator[tuple[pymupdf.Document, list[str]]]:
    """The opened document and the list MuPDF's warnings are collected into (complete on exit).

    PyMuPDF errors raised inside the block become ``ParseError``.
    """
    with _captured_warnings() as warnings:
        try:
            document = pymupdf.open(stream=data, filetype="pdf")
        except (RuntimeError, ValueError) as error:  # PyMuPDF's FileDataError is a RuntimeError
            raise ParseError(f"not a readable PDF: {error}") from error
        with document:
            if document.needs_pass:
                raise ParseError("the PDF is encrypted and needs a password")
            if document.page_count > limits.max_pages:
                raise ParseError(f"the PDF has {document.page_count:,} pages; the limit is {limits.max_pages:,}")
            try:
                yield document, warnings
            except (RuntimeError, ValueError) as error:
                raise ParseError(f"the PDF could not be read: {error}") from error


@contextmanager
def _captured_warnings() -> Iterator[list[str]]:
    """Collect MuPDF's warnings and errors instead of printing them, restoring the previous settings."""
    tools = pymupdf.TOOLS
    show_errors, show_warnings = tools.mupdf_display_errors(), tools.mupdf_display_warnings()
    tools.mupdf_display_errors(False)
    tools.mupdf_display_warnings(False)
    tools.reset_mupdf_warnings()
    collected: list[str] = []
    try:
        yield collected
    finally:
        collected.extend(line for line in tools.mupdf_warnings().splitlines() if line)
        tools.reset_mupdf_warnings()
        tools.mupdf_display_errors(show_errors)
        tools.mupdf_display_warnings(show_warnings)
