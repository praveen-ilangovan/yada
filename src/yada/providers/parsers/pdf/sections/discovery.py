"""E+ heading discovery: layout title blocks, then outline-guided recovery (frozen architecture, §4.4).

Research: ``typography-enrichment/layout_direct.py`` in ``Eplus`` mode.

1. **Candidates:** every final ``doc_title`` or ``paragraph_title`` block, its source parts
   without text dropped.
2. **Rule 1, source-block separation:** consecutive source parts stay one heading while their
   size (largest span size) is equal; a new heading starts where it changes.
3. **Rule 2, size:** a heading's size is its largest span size. Sizes are the typography
   catalogue's (0.01 pt), rounded to 0.1 pt.
4. **Outline-guided recovery,** for each PDF outline entry that no title heading on the
   entry's destination page already has (equal normalised text): a run of complete
   consecutive lines inside one final block's part of a source block, whose spans share one font
   family and one size, and whose normalised text equals the entry's normalised title. Only
   runs in final ``text`` blocks count, and one is promoted only when it is the single one on
   the destination page.

Text is compared after ``normalise`` only: runs of space, tab, line feed, carriage return and
no-break space become one space, and the ends are trimmed. Nothing else (no case folding).
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from yada.providers.parsers.pdf.models import Box, PdfSource, PdfSpan, PdfStyle
from yada.providers.parsers.pdf.reconciliation import FinalBlock, ReconciledLayout, SourcePart
from yada.providers.parsers.pdf.sections.models import (
    OUTLINE_RECOVERY,
    TITLE_BLOCK,
    Heading,
    HeadingUnit,
    MixedSize,
    OutlineRecovery,
    TextOccurrence,
    TitleSplit,
)

TITLE_TYPES = ("doc_title", "paragraph_title")
RECOVERY_TYPE = "text"
_WHITESPACE = " \t\n\r\u00a0"  # space, tab, line feed, carriage return, no-break space
_RUN = re.compile(f"[{_WHITESPACE}]+")


def normalise(text: str) -> str:
    """Runs of space, tab, line feed, carriage return and no-break space become one space; ends trimmed."""
    return _RUN.sub(" ", text).strip(_WHITESPACE)


def size_of(span: PdfSpan) -> float:
    """A span's size for headings: the catalogue's 0.01 pt size, rounded to 0.1 pt."""
    return round(span.style.size + 1e-9, 1)


@dataclass(frozen=True, slots=True)
class _Part:
    """A final block's part of one source block, with its lines and spans."""

    part: SourcePart
    start: int
    end: int
    lines: tuple[int, int]
    spans: tuple[tuple[int, PdfSpan], ...]  # (line, span), in order


@dataclass(frozen=True, slots=True)
class TitleHeadings:
    headings: list[Heading]
    title_blocks: int
    without_text: int
    splits: list[TitleSplit]
    kept_together: list[TitleSplit]
    mixed_sizes: list[MixedSize]


class _Context:
    def __init__(self, source: PdfSource) -> None:
        self.source = source
        self.family: dict[PdfStyle, str] = {style.style: style.family for style in source.catalogue}

    def part(self, part: SourcePart) -> _Part:
        block = self.source.blocks[part.block]
        start, end = part.source_offsets or (0, len(block.text))
        first, last = part.lines or (0, len(block.lines) - 1)
        spans = tuple((i, span) for i in range(first, last + 1) for span in block.lines[i].spans)
        return _Part(part, start, end, (first, last), spans)

    def heading(
        self,
        units: list[HeadingUnit],
        size: float,
        family: str | None,
        rule: str,
        final: FinalBlock,
        final_type: str,
        unit_id: str,
        **evidence: object,
    ) -> Heading:
        texts = [self.source.blocks[u.block].text[u.start : u.end] for u in units]
        first = self.source.blocks[units[0].block]
        whole = len(units) == 1 and units[0].start == 0 and units[0].end == len(first.text)
        return Heading(
            units=tuple(units),
            text=" ".join(texts),
            normalised_text=" ".join(normalise(t) for t in texts),
            size=size,
            family=family,
            page=first.page,
            page_label=first.page_label,
            rule=rule,
            final_block=final.id,
            final_type=final_type,
            whole_block=whole,
            unit_id=f"b{first.block}" if whole else unit_id,
            **evidence,  # type: ignore[arg-type]
        )


def title_headings(source: PdfSource, reconciled: ReconciledLayout) -> TitleHeadings:
    """Steps 1-3: headings from title blocks."""
    context = _Context(source)
    headings: list[Heading] = []
    splits: list[TitleSplit] = []
    kept: list[TitleSplit] = []
    mixed: list[MixedSize] = []
    title_blocks = without_text = 0
    for final in reconciled.blocks:
        if final.type not in TITLE_TYPES:
            continue
        title_blocks += 1
        parts = [context.part(s) for s in final.sources]
        parts = [p for p in parts if source.blocks[p.part.block].text[p.start : p.end].strip()]
        if not parts:
            without_text += 1
            continue
        groups: list[list[_Part]] = []
        for part in parts:  # Rule 1
            if groups and _largest(part) == _largest(groups[-1][-1]):
                groups[-1].append(part)
            else:
                groups.append([part])
        if len(parts) > 1:
            record = TitleSplit(
                final.id,
                final.page,
                tuple(p.part.block for p in parts),
                tuple(_largest(p) for p in parts),
                len(groups),
                final.text[:140],
            )
            (splits if len(groups) > 1 else kept).append(record)
        for index, group in enumerate(groups):
            units = [HeadingUnit(p.part.block, p.start, p.end, p.part.bbox) for p in group]
            spans = [span for p in group for _, span in p.spans]
            sizes = sorted({size_of(span) for span in spans})
            size = max(sizes)  # Rule 2
            if len(sizes) > 1:
                text = " ".join(source.blocks[u.block].text[u.start : u.end] for u in units)
                mixed.append(MixedSize(final.id, final.page, tuple(sizes), size, text[:120]))
            headings.append(
                context.heading(
                    units,
                    size,
                    context.family.get(spans[0].style),
                    TITLE_BLOCK,
                    final,
                    final.type,
                    f"b{units[0].block}:t{final.id}:{index}",
                    part=index if len(groups) > 1 else None,
                )
            )
    return TitleHeadings(headings, title_blocks, without_text, splits, kept, mixed)


def _largest(part: _Part) -> float:
    return max(size_of(span) for _, span in part.spans)


@dataclass(frozen=True, slots=True)
class _Occurrence:
    final: FinalBlock
    block: int
    start: int
    end: int
    page: int
    family: str | None
    size: float
    bbox: Box
    lines: tuple[int, int]


def recover_from_outline(
    source: PdfSource, reconciled: ReconciledLayout, headings: list[Heading]
) -> list[OutlineRecovery]:
    """Step 4: adds recovered headings to ``headings`` and returns a decision per outline entry."""
    if not source.outline:
        return []
    context = _Context(source)
    covered = {(h.normalised_text, h.page) for h in headings}
    by_block: dict[int, list[tuple[FinalBlock, SourcePart]]] = defaultdict(list)
    for final in reconciled.blocks:
        for source_part in final.sources:
            by_block[source_part.block].append((final, source_part))
    runs: dict[str, list[_Occurrence]] = defaultdict(list)
    for block in source.blocks:
        line_offsets, position = [], 0
        for text in block.lines_text:
            line_offsets.append((position, position + len(text)))
            position += len(text) + 1
        for final, source_part in by_block[block.block]:
            part = context.part(source_part)
            styles: dict[int, set[tuple[str | None, float]]] = defaultdict(set)
            for line, span in part.spans:
                styles[line].add((context.family.get(span.style), size_of(span)))
            first, last = part.lines
            for i in range(first, last + 1):
                for j in range(i, last + 1):
                    shared = set().union(*(styles[k] for k in range(i, j + 1)))
                    if len(shared) != 1:
                        break
                    family, size = next(iter(shared))
                    start, end = line_offsets[i][0], line_offsets[j][1]
                    runs[normalise(block.text[start:end])].append(
                        _Occurrence(final, block.block, start, end, block.page, family, size, source_part.bbox, (i, j))
                    )

    decisions = []
    for index, entry in enumerate(source.outline):
        bookmark, title = f"bm{index}", normalise(entry.title)
        if (title, entry.page) in covered:
            decisions.append(OutlineRecovery(bookmark, title, entry.page, entry.level, "already_a_title_block"))
            continue
        found = runs.get(title, [])
        in_text = [o for o in found if o.final.type == RECOVERY_TYPE]
        on_page = [o for o in in_text if o.page == entry.page]
        if len(on_page) == 1:
            status = "recovered"
        elif on_page:
            status = "ambiguous_on_page"
        else:
            status = "off_page_only" if in_text else "unmatched"
        if status == "recovered":
            o = on_page[0]
            if any(h.block == o.block and h.start < o.end and o.start < h.end for h in headings):
                status = "overlaps_existing_candidate"
            else:
                headings.append(
                    context.heading(
                        [HeadingUnit(o.block, o.start, o.end, o.bbox)],
                        o.size,
                        o.family,
                        OUTLINE_RECOVERY,
                        o.final,
                        RECOVERY_TYPE,
                        f"b{o.block}:r{o.start}",
                        bookmark=bookmark,
                        lines=o.lines,
                    )
                )
        decisions.append(
            OutlineRecovery(
                bookmark,
                title,
                entry.page,
                entry.level,
                status,
                tuple(TextOccurrence(o.page, o.block, o.final.id, o.size) for o in in_text),
                tuple(sorted({o.final.type for o in found if o.final.type != RECOVERY_TYPE})),
            )
        )
    return decisions


def status_counts(decisions: list[OutlineRecovery]) -> dict[str, int]:
    return dict(Counter(d.status for d in decisions))
