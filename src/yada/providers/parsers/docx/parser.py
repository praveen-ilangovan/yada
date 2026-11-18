"""DOCX documents as blocks: the main document, then notes, headers and footers as furniture."""

import re
import shutil
import tempfile
from typing import IO, BinaryIO, ClassVar

from yada.models import BlockType
from yada.parsers import ParsedBlock, ParsedDocument
from yada.providers.parsers.docx.blocks import extract_document_blocks, extract_note_blocks, extract_part_block
from yada.providers.parsers.docx.package import (
    ENDNOTES,
    FOOTER,
    FOOTNOTES,
    HEADER,
    STYLES,
    DocxPackage,
    PackageLimits,
)
from yada.providers.parsers.docx.styles import DocxStyles

_SPOOL_IN_MEMORY_BYTES = 16 * 1024 * 1024


class DocxParser:
    """Parses DOCX (Office Open XML, Transitional) documents into blocks (see ``blocks`` for the mapping)."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset()
    """None yet: nothing reads a paragraph range's text back."""

    def __init__(self, limits: PackageLimits | None = None) -> None:
        self._limits = limits or PackageLimits()

    def parse(self, stream: BinaryIO) -> ParsedDocument:
        if stream.seekable():
            return self._parse(stream)
        # A ZIP package needs random access: copy a streamed source (e.g. from object storage) first.
        with tempfile.SpooledTemporaryFile(max_size=_SPOOL_IN_MEMORY_BYTES) as copy:
            shutil.copyfileobj(stream, copy)
            copy.seek(0)
            return self._parse(copy)

    def _parse(self, file: IO[bytes]) -> ParsedDocument:
        with DocxPackage(file, self._limits) as package:
            styles_part = package.related_part(STYLES)
            styles = DocxStyles.from_events(package.iter_xml(styles_part)) if styles_part else DocxStyles.none()
            blocks = extract_document_blocks(package.iter_xml(package.document_part), package.document_part, styles)
            for notes_type in (FOOTNOTES, ENDNOTES):
                if (notes_part := package.related_part(notes_type)) is not None:
                    blocks.extend(extract_note_blocks(package.iter_xml(notes_part), notes_part))
            for part_type in (HEADER, FOOTER):
                for part in sorted(set(package.related_parts(part_type)), key=_natural):
                    block: ParsedBlock | None = extract_part_block(package.iter_xml(part), part)
                    if block is not None:
                        blocks.append(block)
        return ParsedDocument(metadata={}, blocks=blocks)


def _natural(part: str) -> list[str | int]:
    """Sort key putting ``header2.xml`` before ``header10.xml``."""
    return [int(piece) if piece.isdigit() else piece for piece in re.split(r"(\d+)", part)]
