"""The PDF document tree in YADA's canonical block types.

``build_document_tree(source, reconciled, sections)`` maps the reconciled layout and the E+
sections to sections and content blocks, leaving furniture out; ``tree_failures`` checks it.
How a block's location is stored is not designed yet: ``to_parsed_blocks`` gives each block a
provisional page range.
"""

from yada.providers.parsers.pdf.canonical.build import (
    BLOCK_TYPES,
    FURNITURE_LABELS,
    TITLE_LABELS,
    build_document_tree,
    content_type,
    to_parsed_blocks,
)
from yada.providers.parsers.pdf.canonical.models import (
    CanonicalNode,
    CanonicalPart,
    HeadingSplit,
    PdfDocumentTree,
    VisualPlacement,
)
from yada.providers.parsers.pdf.canonical.validation import tree_failures, walk

__all__ = [
    "BLOCK_TYPES",
    "FURNITURE_LABELS",
    "TITLE_LABELS",
    "CanonicalNode",
    "CanonicalPart",
    "HeadingSplit",
    "PdfDocumentTree",
    "VisualPlacement",
    "build_document_tree",
    "content_type",
    "to_parsed_blocks",
    "tree_failures",
    "walk",
]
