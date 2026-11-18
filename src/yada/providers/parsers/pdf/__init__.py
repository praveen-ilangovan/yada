"""PDF parsing: source extraction with PyMuPDF, layout, reconciliation, E+ sections, canonical blocks.

``PdfParser`` runs the whole pipeline; ``create_parser`` does not choose it yet.
"""

from yada.providers.parsers.pdf.document import PdfLimits
from yada.providers.parsers.pdf.extractor import PdfSourceExtractor
from yada.providers.parsers.pdf.models import PdfBlock, PdfLine, PdfPage, PdfSource, PdfSpan
from yada.providers.parsers.pdf.parser import PdfParser

__all__ = ["PdfBlock", "PdfLimits", "PdfLine", "PdfPage", "PdfParser", "PdfSource", "PdfSourceExtractor", "PdfSpan"]
