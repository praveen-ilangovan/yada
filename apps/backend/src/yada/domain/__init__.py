"""Canonical domain models. Must not depend on parser or adapter implementations."""

from yada.domain.diagnostics import Diagnostic, DiagnosticCode
from yada.domain.document import ParseRecord, SectionId, SectionRecord
from yada.domain.provenance import DocxSpan, MarkdownSpan, SourceSpan
from yada.domain.source import DocumentId, LocalFileSource

__all__ = [
    "Diagnostic",
    "DiagnosticCode",
    "DocumentId",
    "DocxSpan",
    "LocalFileSource",
    "MarkdownSpan",
    "ParseRecord",
    "SectionId",
    "SectionRecord",
    "SourceSpan",
]
