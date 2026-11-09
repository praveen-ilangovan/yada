import gc
import re
import struct
import tracemalloc
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import yada.features.parser.formats.docx.parser as parser_module
import yada.features.parser.formats.docx.scanner as scanner_module
from yada.domain import Diagnostic, DocxSpan, LocalFileSource, SectionRecord
from yada.errors import YadaError
from yada.features.parser.errors import BufferLimitError, SourceIdentityError, SourceStructureError
from yada.features.parser.formats import docx
from yada.features.parser.formats.docx import DocxParser
from yada.features.parser.formats.docx.package import DocxPackageReader, PackageLimits, XmlEvent
from yada.features.parser.formats.docx.parser import MEDIA_TYPE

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
    + "</w:styles>"
)
ORPHAN_STYLES = STYLES.replace("</w:styles>", style("Orphan", based_on="Ghost", outline=2) + "</w:styles>")


def p(text: str = "", style_id: str | None = None, *, direct: int | str | None = None, runs: str | None = None,
      para_id: str | None = None, ppr_extra: str = "") -> str:
    ppr = (f'<w:pStyle w:val="{style_id}"/>' if style_id else "") + (f'<w:outlineLvl w:val="{direct}"/>' if direct is not None else "") + ppr_extra
    body = runs if runs is not None else (f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>' if text else "")
    return f"<w:p{f' w14:paraId={chr(34)}{para_id}{chr(34)}' if para_id else ''}>" + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + body + "</w:p>"


def text_box(content: str) -> str:
    return (
        '<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wps:txbx><w:txbxContent>'
        f"{content}</w:txbxContent></wps:txbx></w:drawing></mc:Choice><mc:Fallback><w:pict><v:textbox><w:txbxContent>"
        f"{content}</w:txbxContent></v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r>"
    )


def document(body: str) -> str:
    return f"<w:document {NS}><w:body>{body}</w:body></w:document>"


def build(tmp_path: Path, body: str | None = None, *, raw_document: str | None = None, styles: str | None = STYLES,
          document_part: str = "word/document.xml", name: str = "doc.docx") -> Path:
    path = tmp_path / name
    directory, filename = document_part.rsplit("/", 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/{document_part}" ContentType="{DOCX_MAIN}"/></Types>')
        archive.writestr("_rels/.rels", f'<Relationships xmlns="{REL_NS}"><Relationship Id="r1" Type="{OFFICE_DOCUMENT}" Target="{document_part}"/></Relationships>')
        archive.writestr(document_part, raw_document if raw_document is not None else document(body or ""))
        if styles is not None:
            archive.writestr(f"{directory}/_rels/{filename}.rels", f'<Relationships xmlns="{REL_NS}"><Relationship Id="s" Type="{STYLES_REL}" Target="styles.xml"/></Relationships>')
            archive.writestr(f"{directory}/styles.xml", styles)
    return path


def source_for(path: Path) -> LocalFileSource:
    return LocalFileSource.from_path(path, MEDIA_TYPE)


def parse(tmp_path: Path, body: str, **options: Any) -> list[SectionRecord | Diagnostic]:
    parser_options = {k: options.pop(k) for k in ("limits", "max_title_chars") if k in options}
    return list(DocxParser(**parser_options).parse(source_for(build(tmp_path, body, **options))))


def sections(records: list[Any]) -> list[tuple[str, str | None, int, int, str, int]]:
    return [(r.id, r.parent_id, r.level, r.depth, r.title, r.span.paragraph_index) for r in records if isinstance(r, SectionRecord)]


def diagnostics(records: list[Any]) -> list[tuple[str, int | None]]:
    return [(r.code, r.span.paragraph_index if r.span else None) for r in records if isinstance(r, Diagnostic)]


def first_record_raises(source: LocalFileSource, error: type[Exception], **options: Any) -> Any:
    """The very first attempt to obtain a record must fail: nothing is emitted first."""
    records = DocxParser(**options).parse(source)
    with pytest.raises(error) as caught:
        next(records)
    return caught.value


# --- API ----------------------------------------------------------------------------------------


def test_public_api() -> None:
    assert docx.__all__ == ["DocxParser"]
    assert MEDIA_TYPE == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def test_parse_is_lazy_and_returns_an_iterator(tmp_path: Path) -> None:
    source = source_for(build(tmp_path, p("Title", "Heading1")))
    source.path.unlink()

    records = DocxParser().parse(source)  # no work yet, so no error yet

    assert iter(records) is records
    with pytest.raises(FileNotFoundError):
        next(records)


def test_invalid_source_or_media_type_is_rejected_immediately(tmp_path: Path) -> None:
    path = build(tmp_path, p("x"))
    with pytest.raises(TypeError):
        DocxParser().parse(path)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="text/markdown"):
        DocxParser().parse(LocalFileSource.from_path(path, "text/markdown"))


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"max_title_chars": 0}, ValueError),
        ({"max_title_chars": -5}, ValueError),
        ({"max_title_chars": True}, ValueError),
        ({"max_title_chars": 1.5}, ValueError),
        ({"max_title_chars": "100"}, ValueError),
        ({"limits": {"max_entries": 5}}, TypeError),
    ],
    ids=["zero", "negative", "bool", "float", "string", "limits-not-packagelimits"],
)
def test_invalid_configuration_is_rejected_at_construction(options: dict[str, Any], error: type[Exception]) -> None:
    with pytest.raises(error):
        DocxParser(**options)


def test_configuration_reaches_the_scanner_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[int] = []
    original = scanner_module.DocxHeadingScanner.__init__

    def spy(self: Any, *args: Any, **kwargs: Any) -> None:
        seen.append(kwargs["max_title_chars"])
        original(self, *args, **kwargs)

    monkeypatch.setattr(scanner_module.DocxHeadingScanner, "__init__", spy)

    parser = DocxParser(max_title_chars=123)
    assert seen == []  # no scanner is built just to validate configuration
    list(parser.parse(source_for(build(tmp_path, p("Title", "Heading1")))))

    assert seen == [123, 123]  # one fresh scanner per pass


# --- source identity ------------------------------------------------------------------------------


def test_identity_mismatch_and_missing_file(tmp_path: Path) -> None:
    real = source_for(build(tmp_path, p("Title", "Heading1")))
    assert len(list(DocxParser().parse(real))) == 1  # matching identity

    wrong = LocalFileSource(path=real.path, media_type=MEDIA_TYPE, document_id="sha256:" + "0" * 64)
    error = first_record_raises(wrong, SourceIdentityError)
    assert (error.expected, error.actual, error.path) == (wrong.document_id, real.document_id, real.path)

    real.path.unlink()
    first_record_raises(real, FileNotFoundError)


# --- end-to-end hierarchy ---------------------------------------------------------------------------


def test_end_to_end_hierarchy(tmp_path: Path) -> None:
    body = (
        p("Body text")                                                                  # 0
        + p("Part One", "Heading1", para_id="00000001")                                  # 1
        + p("Deep", "Heading9")                                                          # 2  skipped levels
        + p("Chapter", "MyChapter")                                                      # 3  inherits level 1
        + p("Direct three", direct=2)                                                    # 4  direct override
        + p("Notes", "Heading2") + p("Notes", "Heading2")                                # 5, 6 repeated
        + p("", "Heading2")                                                              # 7  empty
        + p("Contents", "TOCHeading")                                                    # 8  body text
        + "<w:tbl><w:tr><w:tc>" + p("In table", "Heading3") + "</w:tc></w:tr></w:tbl>"  # 9
        + p(runs=text_box(p("In box", "Heading2")))                                      # 10; Choice 11; Fallback 12
        + p(style_id="Heading2", runs='<w:r><w:t>Kept </w:t></w:r><w:del w:id="1" w:author="a"><w:r><w:delText>gone</w:delText></w:r></w:del><w:ins w:id="2" w:author="a"><w:r><w:t>added</w:t></w:r></w:ins>')  # 13
        + p(style_id="Heading1", runs='<w:r><mc:AlternateContent><mc:Choice Requires="w14"><w:t>Choice</w:t></mc:Choice><mc:Fallback><w:t>Fallback</w:t></mc:Fallback></mc:AlternateContent></w:r>')  # 14
    )

    records = parse(tmp_path, body)

    assert sections(records) == [
        ("s1", None, 1, 1, "Part One", 1),
        ("s1.1", "s1", 9, 2, "Deep", 2),
        ("s2", None, 1, 1, "Chapter", 3),
        ("s2.1", "s2", 3, 2, "Direct three", 4),
        ("s2.2", "s2", 2, 2, "Notes", 5),
        ("s2.3", "s2", 2, 2, "Notes", 6),
        ("s2.4", "s2", 2, 2, "", 7),
        ("s2.4.1", "s2.4", 3, 3, "In table", 9),
        ("s2.5", "s2", 2, 2, "Kept added", 13),
        ("s3", None, 1, 1, "Fallback", 14),
    ]
    first = next(r for r in records if isinstance(r, SectionRecord))
    assert first.span == DocxSpan(part="word/document.xml", paragraph_index=1, paragraph_id="00000001")
    indices = [r.span.paragraph_index for r in records if isinstance(r, SectionRecord)]
    assert indices == sorted(indices) and len(set(indices)) == len(indices)
    assert {r.document_id for r in records} == {source_for(tmp_path / "doc.docx").document_id}


def test_nonstandard_document_path(tmp_path: Path) -> None:
    records = parse(tmp_path, p("Elsewhere", "Heading1"), document_part="content/main/body.xml")

    assert [r.span.part for r in records] == ["content/main/body.xml"]


def test_missing_styles_part_uses_direct_levels_only(tmp_path: Path) -> None:
    records = parse(tmp_path, p("Styled", "Heading1") + p("Direct", direct=0), styles=None)

    assert sections(records) == [("s1", None, 1, 1, "Direct", 1)]
    assert diagnostics(records) == [("docx.style.unknown", 0)]


def test_parsing_twice_is_identical(tmp_path: Path) -> None:
    source = source_for(build(tmp_path, p("A", "Heading1") + p("", "Heading3") + p("B", "NoSuchStyle") + p("C", "Heading2")))

    assert list(DocxParser().parse(source)) == list(DocxParser().parse(source))


# --- diagnostics --------------------------------------------------------------------------------------


def test_every_scanner_issue_code_has_a_message() -> None:
    emitted = set(re.findall(r'"(docx\.[a-z_]+\.[a-z_]+)"', Path(scanner_module.__file__).read_text()))

    assert emitted == set(parser_module._MESSAGES)


def test_every_issue_becomes_a_diagnostic_in_scanner_order(tmp_path: Path) -> None:
    field = '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> REF x </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
    body = (
        "<w:tbl><w:tr><w:tc>" + p("Table", "Heading2") + "</w:tc></w:tr></w:tbl>"                      # 0
        + p(runs=text_box(p("Box", "Heading2")))                                                           # 1; Choice 2; Fallback 3
        + p("", "Heading3")                                                                                # 4
        + p("Numbered", "Heading2", ppr_extra='<w:numPr><w:numId w:val="3"/></w:numPr>')                  # 5
        + p("Unknown", "NoSuchStyle") + p("Unknown again", "NoSuchStyle")                                  # 6, 7
        + p(style_id="Heading2", runs='<w:r><w:t>Ref </w:t></w:r>' + field)                                # 8
        + p(style_id="Heading2", runs='<w:r><w:t>Tick</w:t><w:sym w:font="Wingdings" w:char="F0FC"/></w:r>')  # 9
        + p("Merging", "Heading2", ppr_extra='<w:rPr><w:del w:id="1" w:author="a"/></w:rPr>')              # 10
        + p(style_id="Heading2", runs='<w:r><mc:AlternateContent><mc:Fallback><w:t>F</w:t></mc:Fallback><mc:Choice Requires="w14"><w:t>C</w:t></mc:Choice></mc:AlternateContent></w:r>')  # 11
        + p(style_id="Heading2", runs='<w:r><mc:AlternateContent><mc:Choice Requires="nope"><w:t>C</w:t></mc:Choice><mc:Fallback><w:t>F2</w:t></mc:Fallback></mc:AlternateContent></w:r>')  # 12
        + p(style_id="Heading2", runs='<w:r><w:t>Only choice</w:t><mc:AlternateContent><mc:Choice Requires="w14"><w:t>C</w:t></mc:Choice></mc:AlternateContent></w:r>')  # 13
        + p("Orphaned", "Orphan")                                                                          # 14
    )

    records = parse(tmp_path, body, styles=ORPHAN_STYLES)

    assert diagnostics(records) == [
        ("docx.style.missing_parent", None),
        ("docx.heading.in_table", 0),
        ("docx.heading.in_text_box", 3),
        ("docx.heading.empty_title", 4),
        ("docx.heading.numbering_not_resolved", 5),
        ("docx.style.unknown", 6),  # once, though used twice
        ("docx.field.no_result", 8),
        ("docx.text.symbol_not_represented", 9),
        ("docx.tracked.paragraph_mark_deleted", 10),
        ("docx.compat.unexpected_branch_order", 11),
        ("docx.compat.unresolved_prefix", 12),
        ("docx.compat.no_usable_branch", 13),
    ]
    by_code = {r.code: r for r in records if isinstance(r, Diagnostic)}
    assert by_code["docx.style.missing_parent"].message == (
        "In word/styles.xml: Orphan is based on missing style Ghost; the style was treated as having no parent."
    )
    assert "'NoSuchStyle' is not defined" in by_code["docx.style.unknown"].message
    assert "Wingdings" in by_code["docx.text.symbol_not_represented"].message
    assert "may merge it with adjacent content" in by_code["docx.tracked.paragraph_mark_deleted"].message
    assert "Alternate content in word/document.xml" in by_code["docx.compat.unresolved_prefix"].message
    assert "'nope'" in by_code["docx.compat.unresolved_prefix"].message
    assert all(r.related == () for r in by_code.values())
    # Each diagnostic tied to a heading comes immediately before that heading's section.
    kinds = [(type(r).__name__, r.span.paragraph_index if r.span else None) for r in records]
    for code in ("docx.heading.in_table", "docx.heading.empty_title", "docx.tracked.paragraph_mark_deleted"):
        position = kinds.index(("Diagnostic", by_code[code].span.paragraph_index))
        assert kinds[position + 1] == ("SectionRecord", by_code[code].span.paragraph_index)


# --- validation before emission -----------------------------------------------------------------------

MANY = "".join(p(f"Section {i}", "Heading2") + p(f"Body {i} with ordinary text.") for i in range(1_500))


def corrupt_entry_data(path: Path, entry: str) -> None:
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(entry)
    data = bytearray(path.read_bytes())
    name_length, extra_length = struct.unpack_from("<HH", data, info.header_offset + 26)
    start = info.header_offset + 30 + name_length + extra_length
    for i in range(start + info.compress_size * 3 // 4, start + info.compress_size * 3 // 4 + 8):
        data[i] ^= 0xFF
    path.write_bytes(bytes(data))


@pytest.mark.parametrize(
    ("make", "error", "options"),
    [
        (lambda t: build(t, raw_document=document(MANY).replace("</w:body>", "<w:p></w:body>")), SourceStructureError, {}),
        (lambda t: build(t, MANY + p("Late", direct=12)), SourceStructureError, {}),
        (lambda t: build(t, MANY + p("x" * 200, "Heading1")), BufferLimitError, {"max_title_chars": 100}),
    ],
    ids=["malformed-xml-near-eof", "invalid-direct-outline-level", "heading-title-limit"],
)
def test_late_failures_happen_before_the_first_record(tmp_path: Path, make: Any, error: type[Exception], options: dict[str, Any]) -> None:
    raised = first_record_raises(source_for(make(tmp_path)), error, **options)

    assert isinstance(raised, YadaError)


def test_corrupt_compressed_data_fails_before_the_first_record(tmp_path: Path) -> None:
    path = build(tmp_path, MANY)
    corrupt_entry_data(path, "word/document.xml")

    first_record_raises(source_for(path), SourceStructureError)


def required_budget(path: Path) -> tuple[int, int]:
    """Actual decompressed bytes: (everything Pass 1 reads, the document part alone)."""
    with DocxPackageReader(path) as package:
        for _ in package.iter_xml(package.styles_part, max_bytes=package.limits.max_small_part_bytes):
            pass
        before = package.decompressed_bytes
        for _ in package.iter_part(package.document_part):
            pass
        return package.decompressed_bytes, package.decompressed_bytes - before


@pytest.mark.parametrize("slack", [0, -1, 1_000_000], ids=["exact", "one-byte-short", "plenty"])
def test_two_pass_budget_boundaries(tmp_path: Path, slack: int) -> None:
    path = build(tmp_path, MANY)
    pass_one, document_bytes = required_budget(path)
    total = pass_one + document_bytes + slack
    limits = PackageLimits(max_small_part_bytes=64 * 1024, max_part_bytes=document_bytes, max_total_bytes=total)
    source = source_for(path)

    if slack < 0:
        error = first_record_raises(source, BufferLimitError, limits=limits)
        assert (error.limit, error.size, error.unit, error.part) == (total, pass_one + document_bytes, "byte", "word/document.xml")
        assert error.already_decompressed == pass_one
        message = str(error)
        assert f"would need an estimated {pass_one + document_bytes:,} bytes in total" in message
        assert f"{pass_one:,} already decompressed; {document_bytes:,} more required to finish" in message
        assert "bytes decompressed)" not in message  # it must not claim the total was already decompressed
    else:
        assert len(list(DocxParser(limits=limits).parse(source))) == 1_500


# --- incremental output and memory ---------------------------------------------------------------------


def test_first_record_arrives_in_pass_two_after_a_complete_pass_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = source_for(build(tmp_path, MANY))
    with DocxPackageReader(source.path) as package:
        total_events = sum(1 for _ in package.iter_xml(package.document_part))
    consumed: list[int] = []
    original = DocxPackageReader.iter_xml

    def counting(self: DocxPackageReader, part: str, **kwargs: Any) -> Iterator[XmlEvent]:
        consumed.append(0)
        index = len(consumed) - 1
        for event in original(self, part, **kwargs):
            consumed[index] += 1
            yield event

    monkeypatch.setattr(DocxPackageReader, "iter_xml", counting)

    first = next(DocxParser().parse(source))

    _styles, pass_one, pass_two = consumed
    assert isinstance(first, SectionRecord) and first.title == "Section 0"
    assert pass_one == total_events  # Pass 1 consumed the whole document
    assert pass_two < total_events // 100  # Pass 2 had barely started when the first record arrived


def test_memory_does_not_grow_with_document_size(tmp_path: Path) -> None:
    """``tracemalloc`` (Python allocations, not RSS); records are consumed, not kept."""

    def peak(sections_count: int) -> int:
        directory = tmp_path / str(sections_count)
        directory.mkdir()
        body = "".join(p(f"Section {i}", "Heading2") + p(f"Body {i} with ordinary text.") for i in range(sections_count))
        source = source_for(build(directory, body))
        gc.collect()
        tracemalloc.start()
        try:
            count = sum(1 for record in DocxParser().parse(source) if isinstance(record, SectionRecord))
            _, result = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert count == sections_count
        return result

    small, large = peak(2_000), peak(8_000)

    assert large < small * 1.5  # keeping every record would roughly quadruple the peak
