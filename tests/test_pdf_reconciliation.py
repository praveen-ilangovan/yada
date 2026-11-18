"""PDF reconciliation rules on hand-built pages: tagging (MERGE / SPLIT / KEEP) and composites."""

from yada.providers.parsers.pdf.layout import LayoutModelInfo, LayoutPage, LayoutRegion, PdfLayout
from yada.providers.parsers.pdf.models import Box, PdfBlock, PdfLine, PdfPage, PdfSource, PdfSpan, PdfStyle
from yada.providers.parsers.pdf.reconciliation import (
    CompositeBlock,
    Fragment,
    ReconciledLayout,
    TaggedBlock,
    reconcile,
    reconciliation_failures,
)

STYLE = PdfStyle("Body", 10.0, False, False, False, False, "#000000", "filled")


def span(text: str, x0: float, y0: float, x1: float, y1: float) -> PdfSpan:
    return PdfSpan(text, "Body", 10.0, 0, 16, "#000000", (x0, y0, x1, y1), (x0, y1), len(text.replace(" ", "")), STYLE)


def line(text: str, x0: float, y0: float, x1: float, y1: float) -> PdfLine:
    return PdfLine(text, (x0, y0, x1, y1), (1.0, 0.0), 0, (span(text, x0, y0, x1, y1),))


def block(number: int, *lines: PdfLine, page: int = 0) -> PdfBlock:
    box = (
        min(ln.bbox[0] for ln in lines),
        min(ln.bbox[1] for ln in lines),
        max(ln.bbox[2] for ln in lines),
        max(ln.bbox[3] for ln in lines),
    )
    return PdfBlock(number, page, None, number, box, lines)


def region(index: int, label: str, bbox: Box, page: int = 0) -> LayoutRegion:
    return LayoutRegion(page, index, label, 0, 0.9, None, bbox, bbox)


def reconciled(blocks: list[PdfBlock], *pages: list[LayoutRegion]) -> ReconciledLayout:
    source = PdfSource(
        "sha", "test", {}, tuple(PdfPage(n, None, 600, 800, 0, 0, 0) for n in range(len(pages))), tuple(blocks),
        None, (), False, (),
    )  # fmt: skip
    layout = PdfLayout(
        "sha",
        LayoutModelInfo("fixed", "r", {}, {}),
        2.0,
        "test",
        tuple(LayoutPage(n, 600, 800, 0, 1200, 1600, tuple(rs)) for n, rs in enumerate(pages)),
    )
    result = reconcile(source, layout)
    assert reconciliation_failures(source, result) == []
    return result


def test_block_spanning_two_regions_is_split_at_line_boundaries_and_merged_with_neighbours() -> None:
    title = region(0, "paragraph_title", (50, 50, 550, 70))
    body = region(1, "text", (50, 75, 550, 200))
    blocks = [
        block(0, line("Introduction", 60, 55, 200, 65), line("First line of text", 60, 80, 400, 90)),
        block(1, line("continues here.", 60, 95, 300, 105)),
    ]

    tagged = reconciled(blocks, [title, body]).tagged

    assert [(t.type, t.text) for t in tagged.blocks] == [
        ("paragraph_title", "Introduction"),
        ("text", "First line of text\ncontinues here."),  # merged with the next block, joined by "\n"
    ]
    (split,) = tagged.splits
    assert split.fragments == (Fragment((0, 0), "p1r0", (0, 12), " "), Fragment((1, 1), "p1r1", (13, 31), None))
    assert [(s.block, s.source_offsets, s.offsets) for s in tagged.blocks[1].sources] == [
        (0, (13, 31), (0, 18)),
        (1, None, (19, 34)),
    ]


def test_block_whose_line_spans_two_regions_is_kept_whole_in_the_larger_one() -> None:
    left = region(0, "text", (50, 50, 140, 70))  # covers less of the block
    right = region(1, "aside_text", (140, 50, 400, 70))
    spans = (span("one line ", 60, 55, 120, 65), span("across two regions", 120, 55, 380, 65))
    blocks = [block(0, PdfLine("one line across two regions", (60, 55, 380, 65), (1.0, 0.0), 0, spans))]

    (only,) = reconciled(blocks, [left, right]).tagged.blocks

    assert (only.type, only.text) == ("aside_text", "one line across two regions")
    (flag,) = only.flags
    assert flag.kind == "unsplittable_multi_region" and flag.details["assigned"] == "p1r1"


def test_nothing_is_reordered_and_unmatched_text_stays_unclassified() -> None:
    a, b = region(0, "text", (50, 50, 550, 100)), region(1, "footnote", (50, 700, 550, 750))
    blocks = [
        block(0, line("Paragraph starts", 60, 55, 300, 65)),
        block(1, line("A footnote", 60, 710, 300, 720)),
        block(2, line("and ends.", 60, 80, 300, 90)),
        block(3, line("Outside every region", 60, 400, 300, 410)),
        block(4, line("Also outside", 60, 420, 300, 430)),
    ]

    tagged = reconciled(blocks, [a, b]).tagged.blocks

    assert [t.type for t in tagged] == ["text", "footnote", "text", "unclassified", "unclassified"]
    assert [[f.kind for f in t.flags] for t in tagged] == [
        ["region_noncontiguous"], [], ["region_noncontiguous"], ["unclassified"], ["unclassified"],
    ]  # fmt: skip


def test_regions_without_text_become_visual_blocks_or_evidence() -> None:
    picture = region(0, "image", (50, 300, 550, 600))
    empty_text = region(1, "text", (50, 650, 550, 700))
    page_two = region(0, "text", (50, 50, 550, 100), page=1)
    blocks = [block(0, line("Page one", 60, 55, 300, 65)), block(1, line("Page two", 60, 55, 300, 65), page=1)]

    tagged = reconciled(blocks, [region(2, "text", (50, 50, 550, 100)), picture, empty_text], [page_two]).tagged

    assert [(t.type, t.text, t.page, t.reading_order) for t in tagged.blocks] == [
        ("text", "Page one", 0, (0, 0)),
        ("image", "", 0, None),  # at the end of its page, with no reading order position
        ("text", "Page two", 1, (1, 1)),
    ]
    assert tagged.unmatched_regions == (empty_text,)


def test_table_with_its_caption_and_label_becomes_one_composite() -> None:
    table = region(0, "table", (50, 100, 550, 300))
    caption = region(1, "figure_title", (50, 310, 550, 330))
    label = region(2, "figure_title", (50, 70, 550, 90))  # unnumbered: a label
    blocks = [
        block(0, line("Source: survey", 60, 75, 300, 85)),
        block(1, line("Year Value", 60, 110, 300, 120)),
        block(2, line("2020 12", 60, 130, 300, 140)),
        block(3, line("Table 1: Values by year", 60, 315, 400, 325)),
    ]

    result = reconciled(blocks, [table, caption, label])

    (composite,) = result.blocks
    assert isinstance(composite, CompositeBlock)
    assert (composite.id, composite.type, composite.caption_region) == ("ta0001", "table", "p1r1")
    assert composite.text == "Source: survey\nYear Value\n2020 12\nTable 1: Values by year"
    assert [m.role for m in composite.members] == ["label", "table", "caption"]


def test_composites_never_mix_types_and_ambiguous_captions_stay_unresolved() -> None:
    image = region(0, "image", (50, 50, 550, 200))
    table = region(1, "table", (50, 210, 550, 300))  # adjacent to the image: the link is refused
    caption = region(2, "figure_title", (50, 310, 550, 325))
    table_below = region(3, "table", (50, 335, 550, 400))  # a table body on each side of the caption
    blocks = [
        block(0, line("Plot text", 60, 60, 300, 70)),
        block(1, line("A B", 60, 220, 300, 230)),
        block(2, line("Table 2: Results", 60, 312, 300, 322)),
        block(3, line("C D", 60, 340, 300, 350)),
    ]

    result = reconciled(blocks, [image, table, caption, table_below])

    assert [b.type for b in result.blocks] == ["image", "table", "figure_title", "table"]
    assert all(isinstance(b, TaggedBlock) for b in result.blocks)  # nothing grouped
    (refused,) = result.unresolved["refused_links"]
    assert (refused["a"], refused["b"]) == ("p1r0", "p1r1")
    (unresolved,) = result.unresolved["unresolved_captions"]
    assert unresolved["unresolved"] == "candidates on both sides and no document convention"
