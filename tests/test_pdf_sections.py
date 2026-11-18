"""E+ section discovery on hand-built pages: title blocks (Rules 1 and 2), outline recovery, hierarchy."""

from yada.providers.parsers.pdf.layout import LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.models import (
    Box,
    PdfBlock,
    PdfCatalogueStyle,
    PdfLine,
    PdfOutlineEntry,
    PdfPage,
    PdfSource,
    PdfSpan,
    PdfStyle,
)
from yada.providers.parsers.pdf.reconciliation import reconcile
from yada.providers.parsers.pdf.sections import PdfSections, discover_sections, hierarchy_failures, normalise


def style(size: float, font: str = "Serif") -> PdfStyle:
    return PdfStyle(font, size, False, False, False, False, "#000000", "filled")


def line(y: float, *runs: tuple[str, float]) -> PdfLine:
    """One line at height ``y``: ``(text, size)`` runs set side by side."""
    spans, x = [], 60.0
    for text, size in runs:
        width = 6.0 * len(text)
        bbox = (x, y, x + width, y + 10)
        spans.append(
            PdfSpan(text, "Serif", size, 0, 16, "#000000", bbox, (x, y + 10), len(text.replace(" ", "")), style(size))
        )
        x += width
    text = "".join(text for text, _ in runs)
    return PdfLine(text, (60.0, y, x, y + 10), (1.0, 0.0), 0, tuple(spans))


def block(number: int, *lines: PdfLine, page: int = 0) -> PdfBlock:
    box = (min(ln.bbox[0] for ln in lines), min(ln.bbox[1] for ln in lines),
           max(ln.bbox[2] for ln in lines), max(ln.bbox[3] for ln in lines))  # fmt: skip
    return PdfBlock(number, page, None, number, box, lines)


def region(index: int, label: str, y0: float, y1: float, page: int = 0) -> LayoutRegion:
    bbox: Box = (50.0, y0, 590.0, y1)
    return LayoutRegion(page, index, label, 0, 0.9, None, bbox, bbox)


def sections(
    blocks: list[PdfBlock], pages: list[list[LayoutRegion]], outline: list[tuple[str, int]] | None = None
) -> PdfSections:
    styles = {span.style for b in blocks for ln in b.lines for span in ln.spans}
    catalogue = tuple(
        PdfCatalogueStyle(f"st{i:02d}", s, s.font, 1, 1, 1) for i, s in enumerate(sorted(styles, key=str))
    )
    entries = tuple(PdfOutlineEntry(1, title, page, None, None) for title, page in outline) if outline else None
    source = PdfSource(
        "sha", "test", {}, tuple(PdfPage(n, None, 640, 800, 0, 0, 0) for n in range(len(pages))), tuple(blocks),
        entries, catalogue, False, (),
    )  # fmt: skip
    layout = PdfLayout(
        "sha", LayoutModelInfo("fixed", "r", {}, {}), 2.0, "test",
        tuple(LayoutPage(n, 640, 800, 0, 1280, 1600, tuple(rs)) for n, rs in enumerate(pages)),
    )  # fmt: skip
    result = discover_sections(source, reconcile(source, layout))
    assert hierarchy_failures(result.sections) == []
    return result


def test_title_blocks_split_where_source_block_sizes_differ_and_take_their_largest_size() -> None:
    blocks = [
        block(0, line(50, ("Division 2", 14.0))),
        block(1, line(70, ("Subdivision A", 13.0))),  # same title region, smaller: a second heading
        block(2, line(100, ("Part 1 ", 12.0), ("—Preliminary", 11.0))),  # one source block, two sizes
        block(3, line(120, ("wrapped over", 12.0))),  # same size as block 2: the same heading
    ]
    result = sections(blocks, [[region(0, "paragraph_title", 45, 85), region(1, "paragraph_title", 95, 135)]])

    assert [(s.heading.text, s.heading.size, s.structural_id) for s in result.sections] == [
        ("Division 2", 14.0, "1"),
        ("Subdivision A", 13.0, "1.1"),
        ("Part 1 —Preliminary wrapped over", 12.0, "1.1.1"),
    ]
    assert [t.parts for t in result.splits] == [2] and [t.parts for t in result.kept_together] == [1]
    assert [(m.sizes, m.size) for m in result.mixed_sizes] == [((11.0, 12.0), 12.0)]


def test_hierarchy_nests_by_size_alone() -> None:
    sizes = [18.0, 14.0, 14.0, 12.0, 16.0, 20.0]
    blocks = [block(i, line(40 + 40 * i, (f"Heading {i}", size))) for i, size in enumerate(sizes)]
    regions = [region(i, "paragraph_title", 35 + 40 * i, 55 + 40 * i) for i in range(len(sizes))]

    result = sections(blocks, [regions])

    # smaller: child; equal: sibling; larger: closes sections
    assert [(s.structural_id, s.parent) for s in result.sections] == [
        ("1", None), ("1.1", "1"), ("1.2", "1"), ("1.2.1", "1.2"), ("1.3", "1"), ("2", None),
    ]  # fmt: skip


def test_outline_entries_recover_whole_line_runs_in_text_blocks_on_their_page() -> None:
    blocks = [
        block(0, line(50, ("Scope", 11.0)), line(62, ("This Act applies to everyone.", 10.0))),
        block(1, line(100, ("Notes", 10.0)), line(112, ("Notes", 10.0))),  # twice on its page
        block(2, line(50, ("Definitions", 11.0)), page=1),
        block(3, line(150, ("Mixed ", 11.0), ("sizes", 10.0))),  # one line, two sizes: never a run
    ]
    text = [region(0, "text", 45, 125), region(1, "text", 145, 165)]
    outline = [("Scope", 0), ("Notes", 0), ("Definitions", 0), ("Mixed sizes", 0), ("Absent", 0)]

    result = sections(blocks, [text, [region(0, "text", 45, 65, page=1)]], outline)

    assert [d.status for d in result.recovery] == [
        "recovered", "ambiguous_on_page", "off_page_only", "unmatched", "unmatched",
    ]  # fmt: skip
    (recovered,) = result.sections
    assert (recovered.heading.text, recovered.heading.start, recovered.heading.end) == ("Scope", 0, 5)
    assert (recovered.heading.bookmark, recovered.source) == ("bm0", "bookmark")


def test_normalisation_collapses_only_listed_whitespace() -> None:
    assert normalise("  Part\u00a01 \t\n Preliminary ") == "Part 1 Preliminary"
    assert normalise("Part\u20031") == "Part\u20031"  # other Unicode spaces are kept
    assert normalise("PART") != normalise("Part")  # no case folding
