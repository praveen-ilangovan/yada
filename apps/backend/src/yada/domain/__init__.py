"""Canonical domain models. Must not depend on parser or adapter implementations."""

from yada.domain.document import SectionId, SectionRecord
from yada.domain.provenance import MarkdownSpan, SourceSpan
from yada.domain.source import DocumentId, LocalFileSource

__all__ = [
    "DocumentId",
    "LocalFileSource",
    "MarkdownSpan",
    "SectionId",
    "SectionRecord",
    "SourceSpan",
]
