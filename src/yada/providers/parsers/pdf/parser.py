"""``PdfParser``: the whole PDF pipeline, from bytes to YADA's canonical blocks.

Source extraction, layout detection, reconciliation, E+ section discovery and the canonical
tree, each as validated; furniture is left out. Block locations are provisional page ranges
until their design is settled. ``create_parser`` gives it PP-DocLayoutV3.
"""

import hashlib
from dataclasses import asdict
from io import BytesIO
from typing import BinaryIO, ClassVar

from yada.models import BlockType
from yada.parsers import ParsedDocument
from yada.progress import Progress, ProgressEvent, Stage, no_progress
from yada.providers.parsers.pdf.canonical import build_document_tree, to_parsed_blocks
from yada.providers.parsers.pdf.document import PdfLimits, read_pdf
from yada.providers.parsers.pdf.extractor import PdfSourceExtractor
from yada.providers.parsers.pdf.layout import LayoutModel, PdfLayoutDetector
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import discover_sections

RULES_VERSION = "0.1"
"""The version of the rules this pipeline makes blocks and locations by (reconciliation, sections, the canonical
tree), recorded with every document it parses (ADR 0016); bumped whenever what it writes changes. The extraction's own
versions (PyMuPDF, MuPDF) are recorded beside it, and also on every block, as before."""


class PdfParser:
    """Parses PDFs with ``layout_model`` (PP-DocLayoutV3 in production)."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset(
        {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CONTENTS}
    )
    """Their text, read back from their fragments by ``content.PdfContentReader`` (a table's in reading
    order, not as rows and cells)."""

    def __init__(self, layout_model: LayoutModel, limits: PdfLimits | None = None) -> None:
        self._limits = limits or PdfLimits()
        self._detector = PdfLayoutDetector(layout_model, limits=self._limits)

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:
        """Reports ``EXTRACT_TEXT`` and ``ANALYSE_LAYOUT`` (page by page) to ``progress``."""
        data = read_pdf(stream, self._limits)
        progress(ProgressEvent(Stage.EXTRACT_TEXT))
        sha256 = hashlib.sha256(data).hexdigest()  # once: the extraction and the layout read these very bytes
        source = PdfSourceExtractor(self._limits).extract(BytesIO(data), sha256)
        pages = len(source.pages)
        progress(ProgressEvent(Stage.EXTRACT_TEXT, pages, pages, finished=True))
        layout = self._detector.detect(BytesIO(data), progress, sha256)
        reconciled = reconcile(source, layout)
        tree = build_document_tree(source, reconciled, discover_sections(source, reconciled))
        provenance = {
            "parser": "pdf",
            "rules": RULES_VERSION,
            "libraries": {
                "pymupdf": source.pymupdf_version,
                **({"mupdf": source.mupdf_version} if source.mupdf_version else {}),
            },
            "layout_model": asdict(layout.model),
        }
        # Its metadata: the document information as PyMuPDF reads it, as extracted (ADR 0015).
        return ParsedDocument(
            metadata=source.metadata, blocks=to_parsed_blocks(tree), pages=pages, provenance=provenance
        )
