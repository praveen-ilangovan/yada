"""PDF source extraction with PyMuPDF.

Not yet a ``DocumentParser``: it produces PDF source blocks, not canonical YADA blocks.
"""

from yada.providers.parsers.pdf.extractor import PdfLimits, PdfSourceExtractor
from yada.providers.parsers.pdf.models import PdfBlock, PdfLine, PdfPage, PdfSource, PdfSpan

__all__ = ["PdfBlock", "PdfLimits", "PdfLine", "PdfPage", "PdfSource", "PdfSourceExtractor", "PdfSpan"]
