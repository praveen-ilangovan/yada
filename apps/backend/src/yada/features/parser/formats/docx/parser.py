"""DOCX adapter: ``LocalFileSource`` in, ``ParseRecord`` stream out.

The adapter composes existing components and owns only orchestration and the
diagnostic mapping:

1. ``verify_source_identity`` before the package is opened.
2. One ``DocxPackageReader`` for both passes; it validates the archive,
   content types and relationships on opening.
3. ``DocxStyleResolver`` built once from the styles part (or
   ``without_styles()``) and reused.
4. **Pass 1** runs ``DocxHeadingScanner`` over the whole main document and
   discards its output, so XML integrity, compressed-data integrity (the CRC is
   checked at the end of the entry), decompression limits, invalid direct
   outline levels and heading-title limits all fail before any record.
5. **Budget preflight:** the remaining ``max_total_bytes`` budget must cover a
   second read of the main document, measured with ``decompressed_bytes``;
   otherwise ``BufferLimitError`` is raised, still before any record.
6. **Pass 2** scans again with fresh state and yields, in scanner order,
   ``Diagnostic``\\ s for scan issues and ``SectionRecord``\\ s for headings.

The source is assumed to be a completed, saved document; changing it during
parsing is unsupported. Known content failures happen before the first record;
unexpected filesystem errors can still interrupt Pass 2.
"""

from collections.abc import Iterator

from yada.domain import Diagnostic, LocalFileSource, ParseRecord
from yada.features.parser.errors import BufferLimitError
from yada.features.parser.formats.docx.package import DocxPackageReader, PackageLimits
from yada.features.parser.formats.docx.scanner import (
    DEFAULT_MAX_TITLE_CHARS,
    DocxHeading,
    DocxHeadingScanner,
    ScanIssue,
)
from yada.features.parser.formats.docx.styles import DocxStyleResolver
from yada.features.parser.identity import verify_source_identity
from yada.features.parser.sections import HeadingObservation, SectionBuilder

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# Messages for each scanner issue code. ``{detail}`` is the scanner's detail,
# ``{styles_part}``/``{document_part}`` name the parts for spanless issues.
_MESSAGES = {
    "docx.heading.in_table": "Heading is inside a table; it is included in the section hierarchy.",
    "docx.heading.in_text_box": "A heading-level paragraph inside a text box was excluded from the section hierarchy.",
    "docx.heading.empty_title": "Heading has no visible text.",
    "docx.heading.numbering_not_resolved": "Heading uses generated numbering, which is not included in its title.",
    "docx.style.unknown": (
        "Paragraph style {detail!r} is not defined; the default paragraph style was used "
        "(reported for its first occurrence only)."
    ),
    "docx.style.missing_parent": "In {styles_part}: {detail}; the style was treated as having no parent.",
    "docx.field.no_result": "A field in this heading has no displayed result; only the surrounding text is in the title.",
    "docx.text.symbol_not_represented": "Heading contains a symbol that cannot be represented as text ({detail}); it was omitted from the title.",
    "docx.tracked.paragraph_mark_deleted": (
        "This heading's paragraph mark is a tracked deletion; accepting the change may merge it with adjacent content."
    ),
    "docx.compat.unexpected_branch_order": "Alternate content in {document_part}: {detail}.",
    "docx.compat.unresolved_prefix": "Alternate content in {document_part}: {detail}; that branch was not used.",
    "docx.compat.no_usable_branch": "Alternate content in {document_part}: {detail}.",
}


class DocxParser:
    """Parses a DOCX ``LocalFileSource`` into a stream of ``ParseRecord``\\ s.

    Treat a parse as complete only once the iterator is exhausted.
    """

    def __init__(self, *, limits: PackageLimits | None = None, max_title_chars: int = DEFAULT_MAX_TITLE_CHARS) -> None:
        if limits is not None and not isinstance(limits, PackageLimits):
            raise TypeError(f"limits must be PackageLimits, got {type(limits).__name__}")
        if type(max_title_chars) is not int or max_title_chars < 1:  # same rule as DocxHeadingScanner
            raise ValueError(f"max_title_chars must be a positive int, got {max_title_chars!r}")
        self._limits = limits or PackageLimits()
        self._max_title_chars = max_title_chars

    def parse(self, source: LocalFileSource) -> Iterator[ParseRecord]:
        if not isinstance(source, LocalFileSource):
            raise TypeError(f"expected LocalFileSource, got {type(source).__name__}")
        if source.media_type != MEDIA_TYPE:
            raise ValueError(f"DocxParser handles {MEDIA_TYPE!r}, not {source.media_type!r}")
        return self._records(source)

    def _records(self, source: LocalFileSource) -> Iterator[ParseRecord]:
        verify_source_identity(source)
        with DocxPackageReader(source.path, self._limits) as package:
            document_part = package.document_part
            if package.styles_part is None:
                resolver = DocxStyleResolver.without_styles()
            else:
                resolver = DocxStyleResolver.from_events(
                    package.iter_xml(package.styles_part, max_bytes=package.limits.max_small_part_bytes),
                    part=package.styles_part,
                    path=package.path,
                )

            # Pass 1: validate the whole document; emit nothing.
            before = package.decompressed_bytes
            for _ in self._scanner(resolver, package).scan(package.iter_xml(document_part)):
                pass
            document_bytes = package.decompressed_bytes - before
            required = package.decompressed_bytes + document_bytes
            if required > package.limits.max_total_bytes:  # predicted, not yet decompressed
                raise BufferLimitError(
                    package.limits.max_total_bytes, required, None, package.path, "byte", document_part,
                    already_decompressed=package.decompressed_bytes,
                )

            # Pass 2: same bytes, fresh state; yield as we go.
            builder = SectionBuilder(source.document_id)
            context = {"document_part": document_part, "styles_part": package.styles_part or "the styles part"}
            for item in self._scanner(resolver, package).scan(package.iter_xml(document_part)):
                if isinstance(item, DocxHeading):
                    yield builder.add_heading(HeadingObservation(level=item.level, title=item.title, span=item.span))
                else:
                    yield _diagnostic(source.document_id, item, context)

    def _scanner(self, resolver: DocxStyleResolver, package: DocxPackageReader) -> DocxHeadingScanner:
        return DocxHeadingScanner(resolver, package.document_part, path=package.path, max_title_chars=self._max_title_chars)


def _diagnostic(document_id: str, issue: ScanIssue, context: dict[str, str]) -> Diagnostic:
    template = _MESSAGES.get(issue.code)
    if template is None:  # a scanner code without a mapping: keep it, with whatever detail exists
        message = f"{issue.code}: {issue.detail}" if issue.detail else issue.code
    else:
        message = template.format(detail=issue.detail, **context)
    return Diagnostic(document_id=document_id, code=issue.code, message=message, span=issue.span)
