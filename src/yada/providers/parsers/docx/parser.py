"""DOCX documents as blocks: the main document, then notes, headers and footers as furniture."""

import re
from pyexpat import EXPAT_VERSION
from typing import IO, BinaryIO, ClassVar

from yada.models import BlockType
from yada.parsers import ParsedBlock, ParsedDocument
from yada.progress import Progress, no_progress
from yada.providers.parsers.docx.blocks import extract_document_blocks, extract_note_blocks, extract_part_block
from yada.providers.parsers.docx.package import (
    ENDNOTES,
    FOOTER,
    FOOTNOTES,
    HEADER,
    STYLES,
    DocxPackage,
    PackageLimits,
    seekable,
)
from yada.providers.parsers.docx.properties import document_properties
from yada.providers.parsers.docx.styles import DocxStyles

RULES_VERSION = "0.1"
"""The version of the rules this parser maps a package to blocks and locations by (its paragraph counting included),
recorded with every document it parses (ADR 0016); bumped whenever what it writes changes."""


class DocxParser:
    """Parses DOCX (Office Open XML, Transitional) documents into blocks (see ``blocks`` for the mapping)."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset(
        {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CONTENTS, BlockType.FURNITURE}
    )
    """Their original WordprocessingML, cut from the stored document by ``content.DocxContentReader``."""

    def __init__(self, limits: PackageLimits | None = None) -> None:
        self._limits = limits or PackageLimits()

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:  # quick: no stages
        with seekable(stream) as file:
            return self._parse(file)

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
            metadata = document_properties(package)  # last: best-effort, never an error (ADR 0015)
        provenance = {"parser": "docx", "rules": RULES_VERSION, "libraries": {"expat": EXPAT_VERSION}}
        return ParsedDocument(metadata=metadata, blocks=blocks, provenance=provenance)


def _natural(part: str) -> list[str | int]:
    """Sort key putting ``header2.xml`` before ``header10.xml``."""
    return [int(piece) if piece.isdigit() else piece for piece in re.split(r"(\d+)", part)]
