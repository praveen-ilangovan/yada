"""Table representations (``yada.tables``) and table FEUs (``units.build_units`` with ``tables``)."""

import re
from collections.abc import Mapping, Sequence

import pytest

from yada.ids import BlockId, DocumentId
from yada.models import Block, BlockType
from yada.projection import PageRange
from yada.tables import (
    DOCX_HTML,
    MARKDOWN,
    TableGrid,
    TableRepresentation,
    TableRepresentationError,
    association_problem,
    docx_grid,
    docx_rows,
    docx_table,
    markdown_table,
    pdf_table,
)
from yada.units import EmbeddingUnit, UnitKind, build_units

MD = "| Code | Meaning |\n|---|---|\n| A1 | first \\| one |\n| B2 | second |\n"


def chars(text: str) -> int:
    return len(text)


def tr(*cells: str, rowspans: tuple[int, ...] = ()) -> str:
    spans = list(rowspans) + [1] * (len(cells) - len(rowspans))
    tds = "".join(
        f'<td rowspan="{s}">{c}</td>' if s > 1 else f"<td>{c}</td>" for c, s in zip(cells, spans, strict=True)
    )
    return f"<tr>{tds}</tr>"


def html(*rows: str) -> str:
    return "<table><tbody>" + "".join(rows) + "</tbody></table>"


def wtbl(rows: int, nested_in: int | None = None) -> str:
    """A stored ``w:tbl`` with ``rows`` top-level rows; a nested table (two rows) inside row ``nested_in``."""
    inner = "<w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl>"
    body = "".join(
        f"<w:tr><w:tc>{inner if i == nested_in else ''}<w:p><w:r><w:t>r{i}</w:t></w:r></w:p></w:tc></w:tr>"
        for i in range(rows)
    )
    return f'<w:tbl xmlns:w="w"><w:tblPr/>{body}</w:tbl>'


# --- representations ----------------------------------------------------------------------------------------------


def test_markdown_rows_are_lines_cells_unescaped_pipes_and_the_header_its_delimiter_one_group() -> None:
    table = markdown_table("\n" + MD)

    assert table.strategy == MARKDOWN and table.text == MD.strip()
    assert [table.text[r.start : r.end] for r in table.rows] == MD.strip().split("\n")
    assert [r.source for r in table.rows] == [(r.start + 1, r.end + 1) for r in table.rows]  # in the stored content
    assert table.groups == ((0, 1), (2, 2), (3, 3))
    escaped = table.rows[2]
    cells = [table.text[a:b] for a, b in zip((escaped.start, *escaped.cuts), (*escaped.cuts, escaped.end), strict=True)]
    assert cells == ["| A1 ", "| first \\| one |"]  # the escaped pipe is not a delimiter


def test_markdown_without_a_delimiter_row_is_not_a_table() -> None:
    with pytest.raises(TableRepresentationError):
        markdown_table("| a | b |\n| c | d |")


def test_docx_rows_are_the_top_level_rows_of_the_stored_table() -> None:
    xml = wtbl(3, nested_in=1)

    rows = docx_rows(xml)

    assert len(rows) == 3 and all(xml[a:b].startswith("<w:tr>") and xml[a:b].endswith("</w:tr>") for a, b in rows)
    assert "<w:tbl>" in xml[rows[1][0] : rows[1][1]]  # the nested table is inside its row


def test_docx_html_rows_map_to_the_stored_rows_and_rowspans_connect_rows_transitively() -> None:
    xml = wtbl(5)
    text = html(tr("a", "x", rowspans=(2,)), tr("y"), tr("b", "z", rowspans=(1, 2)), tr("w"), tr("c", "v"))

    table = docx_table(text + "\n", xml)

    assert table.strategy == DOCX_HTML and table.text == text
    assert table.text[table.rows[0].start : table.rows[0].end] == '<tr><td rowspan="2">a</td><td>x</td></tr>'
    assert [r.source for r in table.rows] == docx_rows(xml)
    assert table.groups == ((0, 1), (2, 3), (4, 4))
    assert [len(r.cuts) for r in table.rows] == [1, 0, 1, 0, 1]  # before each cell after the first


def test_a_rowspan_reaching_past_a_later_rowspan_joins_them() -> None:
    text = html(tr("a", "b", rowspans=(3,)), tr("c", rowspans=(3,)), tr(), tr("d"), tr("e"))

    assert docx_table(text, wtbl(5)).groups[0] == (0, 3)


@pytest.mark.parametrize(
    ("text", "xml"),
    [
        (html(tr("a"), tr("b")), wtbl(3)),  # fewer rows than the stored table
        (html(tr("<table></table>")), wtbl(1)),  # nested
        ("<table><tr><td>a</td></tr></table>", wtbl(1)),  # not Docling's form
        (html("<td>a</td>"), wtbl(1)),  # a cell outside a row
    ],
)
def test_docx_html_that_does_not_match_its_stored_table_is_refused(text: str, xml: str) -> None:
    with pytest.raises(TableRepresentationError):
        docx_table(text, xml)


def test_pdf_tables_have_no_rows() -> None:
    table = pdf_table("  Name Value\nA 1\n")

    assert table.rows == () and table.text == "Name Value\nA 1" and table.source == (2, 16)


# --- table FEUs ---------------------------------------------------------------------------------------------------


class Doc:
    """One document's blocks in reading order, and the representations of its tables."""

    def __init__(self) -> None:
        self.blocks: list[tuple[Block, str | None]] = []
        self.tables: dict[BlockId, TableRepresentation] = {}
        self.stored: dict[BlockId, str] = {}

    def add(self, block_type: BlockType, text: str | None, parent: Block | None = None) -> Block:
        block = Block(
            document_id=DocumentId("d"),
            parent_id=parent.id if parent else None,
            type=block_type,
            position=len(self.blocks),
        )
        self.blocks.append((block, text))
        return block

    def table(self, stored: str, table: TableRepresentation | None, parent: Block | None = None) -> Block:
        block = self.add(BlockType.TABLE, None, parent)
        self.stored[block.id] = stored
        if table is not None:
            self.tables[block.id] = table
        return block

    def units(self, budget: int, pages: Mapping[BlockId, Sequence[PageRange]] | None = None) -> list[EmbeddingUnit]:
        units = build_units(self.blocks, budget, chars, pages or {}, self.tables)
        assert [u.position for u in units] == list(range(len(units)))
        assert len({u.id for u in units}) == len(units)
        for unit in units:
            assert unit.tokens == chars(unit.text) <= budget
            for span in unit.spans:
                if span.block_id in self.stored:  # a table's span is a range of its stored content
                    assert 0 <= span.start < span.end <= len(self.stored[span.block_id])
        return units


def table_units(units: list[EmbeddingUnit], block: Block) -> list[EmbeddingUnit]:
    return [u for u in units if u.block_ids == (block.id,)]


def test_a_table_that_fits_is_one_whole_feu_in_place_between_the_text_around_it() -> None:
    doc = Doc()
    section = doc.add(BlockType.SECTION, "Codes")
    doc.add(BlockType.BODY, "Before the table.", section)
    table = doc.table(MD, markdown_table(MD), section)
    doc.add(BlockType.BODY, "After the table.", section)

    units = doc.units(budget=200)

    assert [u.text for u in units] == ["Codes\n\nBefore the table.", MD.strip(), "After the table."]
    whole = units[1]
    assert whole.kind is UnitKind.BLOCK and whole.section_ids == (section.id,)
    assert [(s.block_id, s.start, s.end) for s in whole.spans] == [(table.id, 0, len(MD.strip()))]


def test_text_feus_are_unchanged_by_indexing_tables_apart_from_ids() -> None:
    doc = Doc()
    section = doc.add(BlockType.SECTION, "Codes")
    doc.add(BlockType.BODY, "Before the table. " * 5, section)
    doc.table(MD, markdown_table(MD), section)
    doc.add(BlockType.BODY, "After the table.", section)
    with_tables = doc.units(budget=40)
    doc.tables.clear()

    without = doc.units(budget=40)

    text_only = [u for u in with_tables if not set(u.block_ids) & set(doc.stored)]
    assert [(u.text, u.spans, u.kind, u.section_ids) for u in text_only] == [
        (u.text, u.spans, u.kind, u.section_ids) for u in without
    ]


def test_a_table_without_a_representation_is_a_barrier_as_before() -> None:
    doc = Doc()
    doc.add(BlockType.BODY, "One.")
    doc.table(MD, None)
    doc.add(BlockType.BODY, "Two.")

    assert [u.text for u in doc.units(budget=100)] == ["One.", "Two."]


def test_markdown_rows_are_packed_and_the_header_stays_with_its_delimiter() -> None:
    rows = "".join(f"| r{i} | value {i} |\n" for i in range(6))
    content = "| Code | Meaning |\n|------|---------|\n" + rows
    doc = Doc()
    table = doc.table(content, markdown_table(content))

    units = doc.units(budget=60)
    lines = content.strip().split("\n")

    assert all(u.kind is UnitKind.SPLIT for u in units)
    assert units[0].text.split("\n")[:2] == lines[:2]
    assert "\n".join(u.text for u in units) == content.strip()  # every row once, in order, whole
    for unit in units:
        (span,) = unit.spans
        assert content[span.start : span.end] == unit.text  # the rows' range in the stored content
    assert table_units(units, table) == units


def test_a_rowspan_group_is_kept_together_and_split_into_rows_only_when_too_large() -> None:
    text = html(tr("a", "x" * 10, rowspans=(2,)), tr("y" * 10), tr("b", "z"))
    xml = wtbl(3)
    doc = Doc()
    doc.table(xml, docx_table(text, xml))

    together = doc.units(budget=130)
    apart = doc.units(budget=90)

    group = '<tr><td rowspan="2">a</td><td>xxxxxxxxxx</td></tr><tr><td>yyyyyyyyyy</td></tr>'
    assert [u.text for u in together] == [f"<table><tbody>{group}</tbody></table>", html(tr("b", "z"))]
    span = together[0].spans[0]
    assert (span.start, span.end) == (docx_rows(xml)[0][0], docx_rows(xml)[1][1])  # first to last row
    first_row = '<tr><td rowspan="2">a</td><td>xxxxxxxxxx</td></tr>'
    assert [u.text for u in apart] == [  # the group in rows; its last row packs with the next
        f"<table><tbody>{first_row}</tbody></table>",
        html(tr("y" * 10), tr("b", "z")),
    ]


def test_a_row_too_large_is_cut_between_cells_and_every_piece_spans_the_row() -> None:
    cells = [f"cell {i} " + "w" * 20 for i in range(4)]
    text = html(tr(*cells), tr("small"))
    xml = wtbl(2)
    doc = Doc()
    doc.table(xml, docx_table(text, xml))

    units = doc.units(budget=80)
    first_row = docx_rows(xml)[0]

    pieces = [u for u in units if (u.spans[0].start, u.spans[0].end) == first_row]
    assert len(pieces) > 1 and all(u.kind is UnitKind.SPLIT for u in pieces)  # several FEUs, one canonical row
    assert "".join(u.text for u in pieces) == tr(*cells)  # cut only between cells: nothing lost
    assert all(re.fullmatch(r"(<tr>)?(<td>[^<]*</td>)+(</tr>)?", u.text) for u in pieces)


def test_a_cell_too_large_is_split_as_text() -> None:
    long = "Sentence one is here. Sentence two is here. Sentence three is here."
    content = f"| k | v |\n|---|---|\n| a | {long} |\n"
    doc = Doc()
    doc.table(content, markdown_table(content))

    units = doc.units(budget=30)

    row = markdown_table(content).rows[2]
    pieces = [u for u in units if (u.spans[0].start, u.spans[0].end) == row.source]
    assert len(pieces) > 2 and all(chars(u.text) <= 30 for u in pieces)
    assert "".join(u.text for u in pieces).replace(" ", "") == content.strip().split("\n")[2].replace(" ", "")


def test_a_pdf_table_too_large_is_split_as_text_with_each_piece_its_own_span_and_pages() -> None:
    content = "Name Value\n" + "".join(f"Item {i} amount {i * 10}\n" for i in range(12))
    doc = Doc()
    table = doc.table(content, pdf_table(content))
    pages = {table.id: (PageRange(0, 60, 3), PageRange(60, len(content), 4))}

    units = doc.units(budget=50, pages=pages)

    assert len(units) > 1 and all(u.kind is UnitKind.SPLIT for u in units)
    for unit in units:
        (span,) = unit.spans
        assert content[span.start : span.end] == unit.text
        ranges = ((3, 0, 60), (4, 60, len(content)))
        assert span.pages == tuple(p for p, a, b in ranges if a < span.end and b > span.start)


# --- DOCX association ---------------------------------------------------------------------------------------------

W = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def tc(text: str, props: str = "") -> str:
    return f"<w:tc>{f'<w:tcPr>{props}</w:tcPr>' if props else ''}<w:p><w:r>{text}</w:r></w:p></w:tc>"


def test_a_stored_table_s_grid_has_its_rows_columns_and_each_cell_s_text_where_it_starts() -> None:
    wide = tc("<w:t>Wide</w:t>", '<w:gridSpan w:val="2"/>')
    tall = tc("<w:t>Tall</w:t>", '<w:vMerge w:val="restart"/>')
    hyphen = tc("<w:t>Data</w:t><w:noBreakHyphen/><w:t>matching</w:t>")
    nested = tc("<w:tbl><w:tr>" + tc("<w:t>in</w:t>") + "</w:tr></w:tbl>")
    xml = (
        "<w:tbl><w:tblGrid><w:gridCol/><w:gridCol/><w:gridCol/></w:tblGrid>"
        f"<w:tr>{wide}{tall}</w:tr>"
        f'<w:tr><w:trPr><w:gridBefore w:val="1"/></w:trPr>{hyphen}{tc("", "<w:vMerge/>")}</w:tr>'
        f"<w:tr>{tc('<w:t>a</w:t><w:tab/><w:t>b</w:t>')}{tc('<w:t>c</w:t>')}{nested}</w:tr>"
        "</w:tbl>"
    )

    grid = docx_grid(xml.encode(), W, None)

    assert (grid.rows, grid.cols) == (3, 3)
    assert grid.cells == {
        (0, 0): "Wide",
        (0, 2): "Tall",
        (1, 1): "Data-matching",
        (2, 0): "a b",
        (2, 1): "c",
        (2, 2): "",
    }


def test_association_is_verified_by_size_and_every_cell_s_text_at_its_position() -> None:
    stored = TableGrid(2, 2, {(0, 0): "Column 1 Agency", (0, 1): "x", (1, 0): "1", (1, 1): "(a) the­"})
    same = TableGrid(2, 2, {(0, 0): "Column 1\nAgency", (0, 1): "x", (1, 0): "1", (1, 1): "(a)the"})

    assert association_problem(same, stored) is None  # whitespace and soft hyphens aside
    assert association_problem(TableGrid(2, 3, same.cells), stored) == "2x3 converted, but 2x2 in the stored table"
    moved = TableGrid(2, 2, {**same.cells, (1, 1): "", (1, 0): "(a)the"})
    assert association_problem(moved, stored) == "2 cell(s) differ from the stored table, first at row 2, column 1"
