import gc
import tracemalloc
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from yada.domain import DocxSpan
from yada.features.parser.errors import BufferLimitError, SourceStructureError
from yada.features.parser.formats.docx.package import DocxPackageReader, PackageLimits, XmlEvent
from yada.features.parser.formats.docx.scanner import SUPPORTED_EXTENSION_NAMESPACES, DocxHeading, DocxHeadingScanner, ScanIssue
from yada.features.parser.formats.docx.styles import DocxStyleResolver

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = (
    f'xmlns:w="{W}" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:v="urn:schemas-microsoft-com:vml"'
)
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
STYLES_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"


def style(sid: str, *, based_on: str | None = None, outline: int | None = None, default: bool = False) -> str:
    return (
        f'<w:style w:type="paragraph" w:styleId="{sid}"' + (' w:default="1"' if default else "") + ">"
        + (f'<w:basedOn w:val="{based_on}"/>' if based_on else "")
        + (f'<w:pPr><w:outlineLvl w:val="{outline}"/></w:pPr>' if outline is not None else "")
        + "</w:style>"
    )


STYLES = (
    f'<w:styles xmlns:w="{W}">'
    + style("Normal", default=True)
    + "".join(style(f"Heading{n}", based_on="Normal", outline=n - 1) for n in range(1, 10))
    + style("TOCHeading", based_on="Heading1", outline=9)
    + style("MyChapter", based_on="Heading1")
    + style("berschrift2", based_on="Normal", outline=1)
    + style("FancyTitle", based_on="Normal")
    + "</w:styles>"
)


def p(text: str = "", style_id: str | None = None, *, direct: int | str | None = None, runs: str | None = None,
      para_id: str | None = None, ppr_extra: str = "") -> str:
    ppr = (f'<w:pStyle w:val="{style_id}"/>' if style_id else "") + (f'<w:outlineLvl w:val="{direct}"/>' if direct is not None else "") + ppr_extra
    body = runs if runs is not None else (f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>' if text else "")
    pid = f' w14:paraId="{para_id}"' if para_id else ""
    return f"<w:p{pid}>" + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + body + "</w:p>"


def build(tmp_path: Path, body: str, *, styles: str | None = STYLES, document_part: str = "word/document.xml") -> Path:
    path = tmp_path / "scan.docx"
    directory, name = document_part.rsplit("/", 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/{document_part}" ContentType="{DOCX_MAIN}"/></Types>')
        archive.writestr("_rels/.rels", f'<Relationships xmlns="{REL_NS}"><Relationship Id="r1" Type="{OFFICE_DOCUMENT}" Target="{document_part}"/></Relationships>')
        archive.writestr(document_part, f"<w:document {NS}><w:body>{body}</w:body></w:document>")
        if styles is not None:
            archive.writestr(f"{directory}/_rels/{name}.rels", f'<Relationships xmlns="{REL_NS}"><Relationship Id="s" Type="{STYLES_REL}" Target="styles.xml"/></Relationships>')
            archive.writestr(f"{directory}/styles.xml", styles)
    return path


def scan(
    tmp_path: Path, body: str, *, chunk_bytes: int = 64 * 1024, max_title_chars: int = 4_096,
    supported_namespaces: frozenset[str] = SUPPORTED_EXTENSION_NAMESPACES, **build_options: Any,
) -> list[DocxHeading | ScanIssue]:
    with DocxPackageReader(build(tmp_path, body, **build_options), PackageLimits(chunk_bytes=chunk_bytes)) as package:
        if package.styles_part is None:
            resolver = DocxStyleResolver.without_styles()
        else:
            resolver = DocxStyleResolver.from_events(package.iter_xml(package.styles_part), part=package.styles_part)
        scanner = DocxHeadingScanner(
            resolver, package.document_part, path=package.path, max_title_chars=max_title_chars, supported_namespaces=supported_namespaces
        )
        return list(scanner.scan(package.iter_xml(package.document_part)))


def headings(results: list[DocxHeading | ScanIssue]) -> list[tuple[int, str, int]]:
    return [(r.level, r.title, r.span.paragraph_index) for r in results if isinstance(r, DocxHeading)]


def issues(results: list[DocxHeading | ScanIssue]) -> list[tuple[str, int | None]]:
    return [(r.code, r.span.paragraph_index if r.span else None) for r in results if isinstance(r, ScanIssue)]


def titles(tmp_path: Path, runs: str) -> list[str]:
    return [r.title for r in scan(tmp_path, p(style_id="Heading1", runs=runs)) if isinstance(r, DocxHeading)]


# --- heading identification -----------------------------------------------------------------


def test_heading_levels_and_body_text(tmp_path: Path) -> None:
    body = "".join(
        [
            p("Body text"),                                  # 0  default style: body
            *(p(f"H{n}", f"Heading{n}") for n in range(1, 10)),  # 1-9
            p("Direct level 3", direct=2),                   # 10 Normal + direct 2 -> YADA 3
            p("Demoted heading", "Heading1", direct=9),      # 11 explicit body text
            p("Table of contents", "TOCHeading"),            # 12 inherits Heading1 but level 9
            p("Custom chapter", "MyChapter"),                # 13 inherits Heading1
            p("Lokalisiert", "berschrift2"),                 # 14 localised style ID
            p("Looks like a title", "FancyTitle"),           # 15 no outline level
            p("Repeated", "Heading2"),                       # 16
            p("Repeated", "Heading2"),                       # 17
            p("Skipped to four", "Heading4"),                # 18
        ]
    )

    assert headings(scan(tmp_path, body)) == [
        *((n, f"H{n}", n) for n in range(1, 10)),
        (3, "Direct level 3", 10),
        (1, "Custom chapter", 13),
        (2, "Lokalisiert", 14),
        (2, "Repeated", 16),
        (2, "Repeated", 17),
        (4, "Skipped to four", 18),
    ]


def test_old_properties_in_tracked_formatting_change_are_ignored(tmp_path: Path) -> None:
    """w:pPrChange holds the *previous* properties; the accepted view uses the current ones."""
    changed = p("Was a heading", ppr_extra=f'<w:pPrChange w:id="1" w:author="a"><w:pPr><w:pStyle w:val="Heading1"/></w:pPr></w:pPrChange>')
    became = p("Became a heading", "Heading2", ppr_extra=f'<w:pPrChange w:id="2" w:author="a"><w:pPr><w:pStyle w:val="Normal"/></w:pPr></w:pPrChange>')

    assert headings(scan(tmp_path, changed + became)) == [(2, "Became a heading", 1)]


def test_tab_stop_definitions_are_not_text(tmp_path: Path) -> None:
    """w:tab inside w:pPr/w:tabs defines a tab stop; only w:tab in a run is text."""
    heading = p(style_id="Heading1", ppr_extra='<w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs>', runs="<w:r><w:t>A</w:t><w:tab/><w:t>B</w:t></w:r>")

    assert headings(scan(tmp_path, heading)) == [(1, "A\tB", 0)]


@pytest.mark.parametrize("value", ["10", "-1", "x", None])
def test_invalid_direct_outline_level_is_fatal(tmp_path: Path, value: str | None) -> None:
    attribute = f' w:val="{value}"' if value is not None else ""
    with pytest.raises(SourceStructureError, match="invalid outline level"):
        scan(tmp_path, f"<w:p><w:pPr><w:outlineLvl{attribute}/></w:pPr></w:p>")


# --- raw paragraph indexing ---------------------------------------------------------------------


def text_box(content: str, *, fallback: str | None = None) -> str:
    """A run holding a text box in mc:Choice, duplicated in mc:Fallback (as Word writes them)."""
    fallback = content if fallback is None else fallback
    return (
        "<w:r><mc:AlternateContent>"
        f"<mc:Choice Requires=\"wps\"><w:drawing><wps:txbx><w:txbxContent>{content}</w:txbxContent></wps:txbx></w:drawing></mc:Choice>"
        f"<mc:Fallback><w:pict><v:textbox><w:txbxContent>{fallback}</w:txbxContent></v:textbox></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )


def test_paragraph_indices_count_every_raw_paragraph(tmp_path: Path) -> None:
    body = (
        p("Intro", "Heading1", para_id="1A2B3C4D")                                            # 0
        + "<w:tbl><w:tr><w:tc>" + p("cell") + p("Table heading", "Heading2") + "</w:tc></w:tr></w:tbl>"  # 1, 2
        + p(runs="<w:r><w:t>Body with box</w:t></w:r>" + text_box(p("Box heading", "Heading2") + p("box body")))  # 3; Choice 4,5; Fallback 6,7
        + p(runs='<w:del w:id="1" w:author="a"><w:r>' + "<w:t>deleted</w:t></w:r></w:del>")  # 8
        + p("After everything", "Heading1")                                                   # 9
    )

    results = scan(tmp_path, body)

    assert headings(results) == [(1, "Intro", 0), (2, "Table heading", 2), (1, "After everything", 9)]
    first = next(r for r in results if isinstance(r, DocxHeading))
    assert first.span == DocxSpan(part="word/document.xml", paragraph_index=0, paragraph_id="1A2B3C4D")
    assert next(r for r in results if isinstance(r, DocxHeading) and r.title == "After everything").span.paragraph_id is None


def test_nonstandard_document_part_path(tmp_path: Path) -> None:
    results = scan(tmp_path, p("Elsewhere", "Heading1"), document_part="content/main/body.xml")

    assert [r.span.part for r in results if isinstance(r, DocxHeading)] == ["content/main/body.xml"]


# --- visible text -----------------------------------------------------------------------------------

FIELD = '<w:r><w:fldChar w:fldCharType="{0}"/></w:r>'


@pytest.mark.parametrize(
    ("runs", "title"),
    [
        ("<w:r><w:t>Plain</w:t></w:r>", "Plain"),
        ('<w:r><w:t xml:space="preserve">Read the </w:t></w:r><w:hyperlink w:anchor="x"><w:r><w:t>guide</w:t></w:r></w:hyperlink>', "Read the guide"),
        ("<w:r><w:t>Split</w:t></w:r><w:r><w:t>Runs</w:t></w:r>", "SplitRuns"),
        ("<w:r><w:t>Tab</w:t><w:tab/><w:t>bed</w:t><w:ptab/></w:r>", "Tab\tbed\t"),
        ("<w:r><w:t>Line</w:t><w:br/><w:t>break</w:t><w:cr/></w:r>", "Line\nbreak\n"),
        ("<w:r><w:t>non</w:t><w:noBreakHyphen/><w:t>breaking</w:t></w:r>", "non‑breaking"),
        ("<w:r><w:t>soft</w:t><w:softHyphen/><w:t>hyphen</w:t></w:r>", "soft­hyphen"),
        ('<w:r><w:t>Arrow </w:t><w:sym w:font="Arial" w:char="2192"/></w:r>', "Arrow →"),
        ('<w:fldSimple w:instr=" PAGE "><w:r><w:t>7</w:t></w:r></w:fldSimple><w:r><w:t> pages</w:t></w:r>', "7 pages"),
        (
            '<w:r><w:t xml:space="preserve">See </w:t></w:r>' + FIELD.format("begin")
            + '<w:r><w:instrText xml:space="preserve"> REF _Ref1 \\h </w:instrText></w:r>' + FIELD.format("separate")
            + "<w:r><w:t>Figure 1</w:t></w:r>" + FIELD.format("end"),
            "See Figure 1",
        ),
        (
            FIELD.format("begin") + "<w:r><w:instrText> IF </w:instrText></w:r>" + FIELD.format("begin")
            + "<w:r><w:instrText> PAGE </w:instrText></w:r>" + FIELD.format("separate") + "<w:r><w:t>3</w:t></w:r>"
            + FIELD.format("end") + FIELD.format("separate") + "<w:r><w:t>Outer</w:t></w:r>" + FIELD.format("end"),
            "Outer",
        ),
        ("<w:r><w:t>Café 日本 😀 &amp; &#169;</w:t></w:r>", "Café 日本 😀 & ©"),
        ("<w:r><w:delText>never</w:delText><w:instrText>never</w:instrText><w:t>shown</w:t></w:r>", "shown"),
    ],
    ids=[
        "plain", "hyperlink", "nested-runs", "tabs", "breaks", "no-break-hyphen", "soft-hyphen", "symbol",
        "simple-field", "complex-field", "nested-fields", "unicode", "deltext-and-instrtext",
    ],
)
def test_visible_heading_text(tmp_path: Path, runs: str, title: str) -> None:
    assert titles(tmp_path, runs) == [title]


def test_titles_are_identical_for_any_chunk_size(tmp_path: Path) -> None:
    body = p(style_id="Heading1", runs="<w:r><w:t>Café 日本 😀 split across chunks</w:t><w:tab/></w:r><w:hyperlink><w:r><w:t>link</w:t></w:r></w:hyperlink>") + p("Body") + p("Second", "Heading2")

    assert scan(tmp_path, body, chunk_bytes=1) == scan(tmp_path, body)


def test_private_use_symbols_are_reported_not_invented(tmp_path: Path) -> None:
    results = scan(tmp_path, p(style_id="Heading1", runs='<w:r><w:t>Tick </w:t><w:sym w:font="Wingdings" w:char="F0FC"/></w:r>'))

    assert headings(results) == [(1, "Tick ", 0)]
    assert ("docx.text.symbol_not_represented", 0) in issues(results)


def test_field_without_displayed_result_is_reported(tmp_path: Path) -> None:
    runs = '<w:r><w:t xml:space="preserve">Ref: </w:t></w:r>' + FIELD.format("begin") + "<w:r><w:instrText> REF x </w:instrText></w:r>" + FIELD.format("end")
    results = scan(tmp_path, p(style_id="Heading1", runs=runs) + p(style_id="Heading2", runs='<w:fldSimple w:instr=" DATE "/>'))

    assert headings(results) == [(1, "Ref: ", 0), (2, "", 1)]
    assert ("docx.field.no_result", 0) in issues(results)
    assert ("docx.field.no_result", 1) in issues(results)


# --- tracked changes and compatibility ----------------------------------------------------------------


def test_tracked_changes_are_read_as_accepted(tmp_path: Path) -> None:
    runs = (
        "<w:r><w:t>Kept </w:t></w:r>"
        '<w:ins w:id="1" w:author="a"><w:r><w:t>inserted </w:t></w:r></w:ins>'
        '<w:del w:id="2" w:author="a"><w:r><w:delText>deleted </w:delText></w:r><w:r><w:t>also-deleted </w:t></w:r></w:del>'
        '<w:moveTo w:id="3" w:author="a"><w:r><w:t>moved-here </w:t></w:r></w:moveTo>'
        '<w:moveFrom w:id="4" w:author="a"><w:r><w:t>moved-away</w:t></w:r></w:moveFrom>'
    )

    assert titles(tmp_path, runs) == ["Kept inserted moved-here "]


def test_paragraph_mark_changes(tmp_path: Path) -> None:
    deleted_mark = '<w:rPr><w:del w:id="1" w:author="a"/></w:rPr>'
    body = (
        p(style_id="Heading1", ppr_extra=deleted_mark, runs='<w:del w:id="2" w:author="a"><w:r><w:delText>Gone</w:delText></w:r></w:del>')  # 0
        + p("Merging heading", "Heading2", ppr_extra=deleted_mark)                                                            # 1
        + p("Body with deleted mark", ppr_extra=deleted_mark)                                                                 # 2
        + p("Inserted heading", "Heading2", ppr_extra='<w:rPr><w:ins w:id="3" w:author="a"/></w:rPr>')                        # 3
        + p("Next heading", "Heading2")                                                                                       # 4
    )

    results = scan(tmp_path, body)

    # The heading is kept even when all its text is deleted: only its boundary is uncertain.
    assert headings(results) == [(1, "", 0), (2, "Merging heading", 1), (2, "Inserted heading", 3), (2, "Next heading", 4)]
    assert issues(results) == [
        ("docx.heading.empty_title", 0),
        ("docx.tracked.paragraph_mark_deleted", 0),
        ("docx.tracked.paragraph_mark_deleted", 1),  # nothing for the body paragraph (2)
    ]
    order = [(type(r).__name__, r.span.paragraph_index) for r in results]
    assert order[:4] == [("ScanIssue", 0), ("ScanIssue", 0), ("DocxHeading", 0), ("ScanIssue", 1)]  # issues precede their heading
    assert [r.in_tracked_change for r in results if isinstance(r, DocxHeading)] == [False, False, True, False]
    assert "may merge this paragraph with adjacent content" in next(r for r in results if isinstance(r, ScanIssue) and r.code.endswith("mark_deleted")).detail


def test_text_box_duplicated_in_choice_and_fallback_is_reported_once(tmp_path: Path) -> None:
    results = scan(tmp_path, p(runs=text_box(p("Box heading", "Heading2"))))  # 0; Choice 1; Fallback 2

    assert headings(results) == []
    assert issues(results) == [("docx.heading.in_text_box", 2)]  # the Fallback copy, once


def test_fallback_is_used_when_there_is_no_choice(tmp_path: Path) -> None:
    runs = '<w:r><mc:AlternateContent><mc:Fallback><w:t>From fallback</w:t></mc:Fallback></mc:AlternateContent></w:r>'

    assert titles(tmp_path, runs) == ["From fallback"]


def test_branches_in_unexpected_order_are_reported(tmp_path: Path) -> None:
    runs = '<w:r><mc:AlternateContent><mc:Fallback><w:t>First</w:t></mc:Fallback><mc:Choice Requires="x"><w:t>Second</w:t></mc:Choice></mc:AlternateContent></w:r>'
    results = scan(tmp_path, p(style_id="Heading1", runs=runs))

    assert headings(results) == [(1, "First", 0)]
    assert ("docx.compat.unexpected_branch_order", 0) in issues(results)


# --- mc:Choice selection by Requires -------------------------------------------------------------------

TEST_NS = "urn:yada:test-only-extension"  # claims no real extension; exercises the selection mechanism


def alternate(*branches: tuple[str, str | None]) -> str:
    """mc:AlternateContent from (branch text, Requires) pairs; Requires None means mc:Fallback."""
    parts = "".join(
        f"<mc:Fallback><w:t>{text}</w:t></mc:Fallback>" if requires is None
        else f'<mc:Choice Requires="{requires}"><w:t>{text}</w:t></mc:Choice>'
        for text, requires in branches
    )
    return f"<w:r><mc:AlternateContent xmlns:t=\"{TEST_NS}\">{parts}</mc:AlternateContent></w:r>"


def test_no_extension_namespace_is_supported_by_default() -> None:
    assert SUPPORTED_EXTENSION_NAMESPACES == frozenset()


@pytest.mark.parametrize(
    ("branches", "supported", "title", "issue_codes"),
    [
        ([("Choice", "t"), ("Fallback", None)], frozenset(), "Fallback", []),  # default policy: fallback only
        ([("Choice", "t"), ("Fallback", None)], frozenset({TEST_NS}), "Choice", []),  # supported Choice
        ([("Unsupported", "wps"), ("Fallback", None)], frozenset({TEST_NS}), "Fallback", []),
        ([("First", "wps"), ("Second", "t"), ("Fallback", None)], frozenset({TEST_NS}), "Second", []),  # later Choice qualifies
        ([("Both", "t wps"), ("Fallback", None)], frozenset({TEST_NS}), "Fallback", []),  # every prefix must be supported
        ([("Choice", "wps")], frozenset({TEST_NS}), "", ["docx.compat.no_usable_branch"]),  # nothing usable
        ([("Choice", "undeclared"), ("Fallback", None)], frozenset({TEST_NS}), "Fallback", ["docx.compat.unresolved_prefix"]),
        ([("Choice", ""), ("Fallback", None)], frozenset({TEST_NS}), "Fallback", []),  # no Requires: not usable
    ],
    ids=[
        "default-fallback-only", "supported-choice", "unsupported-choice", "later-choice-supported",
        "partly-supported", "no-usable-branch", "unresolved-prefix", "empty-requires",
    ],
)
def test_choice_selection_respects_requires(
    tmp_path: Path, branches: list[tuple[str, str | None]], supported: frozenset[str], title: str, issue_codes: list[str]
) -> None:
    results = scan(tmp_path, p(style_id="Heading1", runs=alternate(*branches)), supported_namespaces=supported)

    assert [r.title for r in results if isinstance(r, DocxHeading)] == [title]
    assert [code for code, _ in issues(results)] == [*issue_codes, *(["docx.heading.empty_title"] if not title else [])]


def test_requires_prefix_declared_on_the_choice_itself_resolves(tmp_path: Path) -> None:
    runs = f'<w:r><mc:AlternateContent><mc:Choice xmlns:local="{TEST_NS}" Requires="local"><w:t>Local</w:t></mc:Choice><mc:Fallback><w:t>Fallback</w:t></mc:Fallback></mc:AlternateContent></w:r>'

    assert [r.title for r in scan(tmp_path, p(style_id="Heading1", runs=runs), supported_namespaces=frozenset({TEST_NS})) if isinstance(r, DocxHeading)] == ["Local"]


def nested_document() -> str:
    """Nested AlternateContent with paragraphs in every branch, then a heading whose index must not move."""
    inner = (
        f'<mc:AlternateContent xmlns:t="{TEST_NS}"><mc:Choice Requires="t"><w:txbxContent>{p("inner choice")}</w:txbxContent></mc:Choice>'
        f'<mc:Fallback><w:txbxContent>{p("inner fallback")}</w:txbxContent></mc:Fallback></mc:AlternateContent>'
    )
    outer = (
        f'<w:r><mc:AlternateContent xmlns:t="{TEST_NS}">'
        f'<mc:Choice Requires="t"><w:drawing><w:txbxContent>{p("outer choice")}</w:txbxContent></w:drawing>{inner}</mc:Choice>'
        f'<mc:Fallback><w:pict><w:txbxContent>{p("outer fallback")}</w:txbxContent></w:pict>{inner}</mc:Fallback>'
        "</mc:AlternateContent></w:r>"
    )
    # 0 outer paragraph; Choice: 1 outer choice, 2 inner choice, 3 inner fallback; Fallback: 4, 5, 6; then 7.
    return p(runs=outer) + p("After", "Heading1")


@pytest.mark.parametrize("supported", [frozenset(), frozenset({TEST_NS})], ids=["fallback-only", "choice-supported"])
@pytest.mark.parametrize("chunk_bytes", [1, 64 * 1024], ids=["1-byte-chunks", "64-KiB-chunks"])
def test_nested_alternate_content_keeps_raw_indices_stable(tmp_path: Path, supported: frozenset[str], chunk_bytes: int) -> None:
    results = scan(tmp_path, nested_document(), supported_namespaces=supported, chunk_bytes=chunk_bytes)

    assert headings(results) == [(1, "After", 7)]  # same index whichever branches are used
    assert issues(results) == []


def test_compatibility_output_is_identical_across_chunk_sizes(tmp_path: Path) -> None:
    body = nested_document() + p(style_id="Heading2", runs=alternate(("Choice", "t"), ("Fallback", None))) + p(runs=text_box(p("Box", "Heading2")))
    supported = frozenset({TEST_NS})

    assert scan(tmp_path, body, chunk_bytes=1, supported_namespaces=supported) == scan(tmp_path, body, supported_namespaces=supported)


# --- context and ambiguities ----------------------------------------------------------------------------


def test_context_issues(tmp_path: Path) -> None:
    body = (
        "<w:tbl><w:tr><w:tc>" + p("In a table", "Heading2") + "</w:tc></w:tr></w:tbl>"  # 0
        + p(runs=text_box(p("In a text box", "Heading1")))                              # 1; Choice 2; Fallback 3
        + p("", "Heading3")                                                              # 4 empty
        + p("1.2 Numbered", "Heading2", ppr_extra='<w:numPr><w:ilvl w:val="1"/><w:numId w:val="4"/></w:numPr>')  # 5
        + p("Not numbered", "Heading2", ppr_extra='<w:numPr><w:numId w:val="0"/></w:numPr>')  # 6 numId 0 = none
    )

    results = scan(tmp_path, body)

    assert headings(results) == [(2, "In a table", 0), (3, "", 4), (2, "1.2 Numbered", 5), (2, "Not numbered", 6)]
    assert issues(results) == [
        ("docx.heading.in_table", 0),
        ("docx.heading.in_text_box", 3),  # the Fallback copy
        ("docx.heading.empty_title", 4),
        ("docx.heading.numbering_not_resolved", 5),
    ]
    table_heading = next(r for r in results if isinstance(r, DocxHeading))
    assert table_heading.in_table and not table_heading.in_alternate_content


def test_unknown_styles_and_missing_parents_are_reported(tmp_path: Path) -> None:
    body = p("Unknown", "NoSuchStyle") + p("Unknown again", "NoSuchStyle") + p("Orphaned", "Orphan")

    results = scan(tmp_path, body, styles=STYLES.replace("</w:styles>", style("Orphan", based_on="Ghost", outline=2) + "</w:styles>"))

    assert headings(results) == [(3, "Orphaned", 2)]  # the orphan keeps its own level
    assert issues(results) == [("docx.style.missing_parent", None), ("docx.style.unknown", 0)]  # first occurrence only
    assert next(r for r in results if isinstance(r, ScanIssue) and r.code == "docx.style.unknown").detail == "NoSuchStyle"


def test_without_a_styles_part_only_direct_levels_apply(tmp_path: Path) -> None:
    results = scan(tmp_path, p("Styled", "Heading1") + p("Direct", direct=0), styles=None)

    assert headings(results) == [(1, "Direct", 1)]
    assert issues(results) == [("docx.style.unknown", 0)]


# --- limits, incrementality and memory ---------------------------------------------------------------------


def test_heading_title_limit_is_enforced_but_body_text_is_not_collected(tmp_path: Path) -> None:
    long_body = p("x" * 10_000)
    assert headings(scan(tmp_path, long_body + p("Short", "Heading1"), max_title_chars=100)) == [(1, "Short", 1)]

    with pytest.raises(BufferLimitError) as caught:
        scan(tmp_path, p("y" * 101, "Heading1"), max_title_chars=100)
    assert (caught.value.limit, caught.value.size, caught.value.unit, caught.value.part) == (100, 101, "character", "word/document.xml")


def test_invalid_title_limit_is_rejected() -> None:
    with pytest.raises(ValueError):
        DocxHeadingScanner(DocxStyleResolver.without_styles(), "word/document.xml", max_title_chars=0)


def large_body(paragraphs: int) -> str:
    return "".join(p(f"Section {i}", "Heading2") if i % 100 == 0 else p(f"Body paragraph {i} with some ordinary text.") for i in range(paragraphs))


def test_first_heading_is_yielded_before_the_stream_is_consumed(tmp_path: Path) -> None:
    with DocxPackageReader(build(tmp_path, large_body(20_000))) as package:
        resolver = DocxStyleResolver.from_events(package.iter_xml(package.styles_part))
        consumed = 0

        def counting(events: Iterator[XmlEvent]) -> Iterator[XmlEvent]:
            nonlocal consumed
            for event in events:
                consumed += 1
                yield event

        first = next(DocxHeadingScanner(resolver, package.document_part).scan(counting(package.iter_xml(package.document_part))))

    assert isinstance(first, DocxHeading) and first.title == "Section 0"
    assert consumed < 20_000  # the document has well over 100,000 events


def test_memory_does_not_grow_with_paragraph_count(tmp_path: Path) -> None:
    """``tracemalloc`` (Python allocations, not RSS): peak for 4x the paragraphs stays flat."""

    def peak(paragraphs: int) -> int:
        directory = tmp_path / str(paragraphs)
        directory.mkdir()
        path = build(directory, large_body(paragraphs))
        with DocxPackageReader(path) as package:
            resolver = DocxStyleResolver.from_events(package.iter_xml(package.styles_part))
            gc.collect()
            tracemalloc.start()
            try:
                count = sum(1 for r in DocxHeadingScanner(resolver, package.document_part).scan(package.iter_xml(package.document_part)) if isinstance(r, DocxHeading))
                _, result = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
        assert count == paragraphs // 100
        return result

    small, large = peak(5_000), peak(20_000)

    assert large < small * 1.5  # a per-paragraph leak would roughly quadruple it
