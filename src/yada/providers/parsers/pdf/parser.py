"""``PdfParser``: the whole PDF pipeline, from bytes to YADA's canonical blocks.

Source extraction, layout detection, reconciliation, E+ section discovery and the canonical
tree, each as validated; furniture is left out. Block locations are provisional page ranges
until their design is settled. ``create_parser`` gives it PP-DocLayoutV3.
"""

from io import BytesIO
from typing import BinaryIO, ClassVar

from yada.models import BlockType
from yada.parsers import ParsedDocument
from yada.providers.parsers.pdf.canonical import build_document_tree, to_parsed_blocks
from yada.providers.parsers.pdf.document import PdfLimits, read_pdf
from yada.providers.parsers.pdf.extractor import PdfSourceExtractor
from yada.providers.parsers.pdf.layout import LayoutModel, PdfLayoutDetector
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import discover_sections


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

    def parse(self, stream: BinaryIO) -> ParsedDocument:
        data = read_pdf(stream, self._limits)
        source = PdfSourceExtractor(self._limits).extract(BytesIO(data))
        reconciled = reconcile(source, self._detector.detect(BytesIO(data)))
        tree = build_document_tree(source, reconciled, discover_sections(source, reconciled))
        return ParsedDocument(metadata={}, blocks=to_parsed_blocks(tree))
