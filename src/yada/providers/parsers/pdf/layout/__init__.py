"""PDF layout detection: regions a layout model sees on rendered pages, separate from source extraction.

The Paddle runtime is optional (the ``layout`` extra); importing this package does not need it.
"""

from yada.providers.parsers.pdf.layout.detector import DetectedRegion, LayoutModel, PdfLayoutDetector
from yada.providers.parsers.pdf.layout.models import LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.layout.paddle import (
    LayoutUnavailableError,
    PPDocLayoutV3,
    download_model,
    model_directory,
)

__all__ = [
    "DetectedRegion",
    "LayoutModel",
    "LayoutModelInfo",
    "LayoutPage",
    "LayoutRegion",
    "LayoutUnavailableError",
    "PPDocLayoutV3",
    "PdfLayout",
    "PdfLayoutDetector",
    "download_model",
    "model_directory",
]
