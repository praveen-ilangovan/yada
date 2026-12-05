"""A DOCX's document properties (ADR 0015): core, extended and custom, as written, best-effort."""

import io

import pytest
from docx_samples import BODY, docx

from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.docx.package import PackageLimits

PACKAGE_RELS = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
OFFICE_RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

CORE = (
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
    ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"'
    ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    "<dc:title>Quarterly report</dc:title><dc:creator>A. Author</dc:creator><cp:keywords></cp:keywords>"
    '<cp:revision>3</cp:revision><dcterms:created xsi:type="dcterms:W3CDTF">2024-01-05T10:00:00Z</dcterms:created>'
    "</cp:coreProperties>"
)
EXTENDED = (
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"'
    ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    "<Application>Microsoft Office Word</Application><Pages>3</Pages><Company>Acme</Company>"
    '<HeadingPairs><vt:vector size="2" baseType="variant">'
    "<vt:variant><vt:lpstr>Title</vt:lpstr></vt:variant><vt:variant><vt:i4>1</vt:i4></vt:variant>"
    "</vt:vector></HeadingPairs>"
    '<TitlesOfParts><vt:vector size="1" baseType="lpstr"><vt:lpstr>Quarterly report</vt:lpstr></vt:vector>'
    "</TitlesOfParts></Properties>"
)
CUSTOM = (
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"'
    ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
    '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Client"><vt:lpwstr> Acme </vt:lpwstr>'
    "</property>"
    '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="3" name="Reviewed"><vt:bool>true</vt:bool>'
    "</property>"
    '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="4" name="Due">'
    "<vt:filetime>2024-02-01T00:00:00Z</vt:filetime></property>"
    "</Properties>"
)


def relationship(rel_id: str, kind: str, target: str) -> str:
    type_ = PACKAGE_RELS if kind == "core" else f"{OFFICE_RELS}/{kind}-properties"
    return f'<Relationship Id="{rel_id}" Type="{type_}" Target="{target}"/>'


def with_properties(
    core: str | None = CORE, extended: str | None = EXTENDED, custom: str | None = CUSTOM
) -> io.BytesIO:
    relationships, parts = "", {}
    for n, (kind, content) in enumerate((("core", core), ("extended", extended), ("custom", custom)), start=2):
        if content is not None:
            relationships += relationship(f"rId{n}", kind, f"docProps/{kind}.xml")
            parts[f"docProps/{kind}.xml"] = content
    return docx(package_relationships=relationships, parts=parts)


def test_core_extended_and_custom_properties_are_given_as_written() -> None:
    parsed = DocxParser().parse(with_properties())

    assert parsed.metadata == {
        "core": {
            "dc:title": "Quarterly report",
            "dc:creator": "A. Author",
            "cp:keywords": "",
            "cp:revision": "3",  # as written: text, not converted
            "dcterms:created": "2024-01-05T10:00:00Z",
        },
        "extended": {
            "Application": "Microsoft Office Word",
            "Pages": "3",
            "Company": "Acme",
            "HeadingPairs": {"vt:vector": [{"vt:variant": {"vt:lpstr": "Title"}}, {"vt:variant": {"vt:i4": "1"}}]},
            "TitlesOfParts": {"vt:vector": [{"vt:lpstr": "Quarterly report"}]},
        },
        "custom": {
            "Client": {"vt:lpwstr": " Acme "},  # verbatim, spaces too
            "Reviewed": {"vt:bool": "true"},
            "Due": {"vt:filetime": "2024-02-01T00:00:00Z"},
        },
    }


def test_names_use_the_specifications_prefixes_whatever_the_part_declares() -> None:
    core = (
        '<p:coreProperties xmlns:p="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
        ' xmlns:t="http://purl.org/dc/elements/1.1/" xmlns:x="urn:example">'
        "<t:title>Report</t:title><x:owner>Legal</x:owner></p:coreProperties>"
    )

    parsed = DocxParser().parse(with_properties(core=core, extended=None, custom=None))

    assert parsed.metadata == {"core": {"dc:title": "Report", "{urn:example}owner": "Legal"}}


def test_properties_are_found_by_relationship_not_by_part_name() -> None:
    package = docx(
        package_relationships=relationship("rId2", "core", "/meta/about.xml"), parts={"meta/about.xml": CORE}
    )

    assert DocxParser().parse(package).metadata["core"]["dc:title"] == "Quarterly report"


def test_a_document_without_properties_has_none() -> None:
    assert DocxParser().parse(docx()).metadata == {}
    assert DocxParser().parse(with_properties(core=None, custom=None)).metadata.keys() == {"extended"}


def test_ambiguous_properties_are_left_out_and_the_rest_kept() -> None:
    core = CORE.replace("<cp:revision>3</cp:revision>", "<cp:revision>3</cp:revision><cp:revision>4</cp:revision>")
    custom = CUSTOM.replace('name="Reviewed"', 'name="Client"').replace(
        'pid="4" name="Due"', 'pid="4"'
    )  # two named Client; one with no name

    parsed = DocxParser().parse(with_properties(core=core, custom=custom))

    assert "cp:revision" not in parsed.metadata["core"]
    assert parsed.metadata["core"]["dc:title"] == "Quarterly report"
    assert parsed.metadata["custom"] == {}


@pytest.mark.parametrize(
    "core",
    [
        "<!DOCTYPE x>" + CORE,  # unsafe XML
        CORE[:-10],  # malformed
        '<?xml version="1.0"?>',  # no root element
    ],
    ids=["doctype", "malformed", "no-root"],
)
def test_a_set_that_cannot_be_read_is_left_out_and_the_document_still_parses(core: str) -> None:
    parsed = DocxParser().parse(with_properties(core=core))

    assert parsed.metadata.keys() == {"extended", "custom"}
    assert len(parsed.blocks) == len(DocxParser().parse(docx(BODY)).blocks)


def test_a_set_related_twice_or_to_a_missing_part_is_left_out() -> None:
    twice = docx(
        package_relationships=relationship("rId2", "core", "docProps/core.xml")
        + relationship("rId3", "core", "docProps/core.xml"),
        parts={"docProps/core.xml": CORE},
    )
    missing = docx(package_relationships=relationship("rId2", "core", "docProps/core.xml"))

    assert DocxParser().parse(twice).metadata == {}
    assert DocxParser().parse(missing).metadata == {}


def test_a_set_beyond_the_small_part_limit_is_left_out() -> None:
    core = CORE.replace("A. Author", "A" * 8192)
    limits = PackageLimits(max_small_part_bytes=4096)  # relationship parts are within it; this core is not

    parsed = DocxParser(limits).parse(with_properties(core=core, extended=None, custom=None))

    assert parsed.metadata == {}
    assert parsed.blocks  # the document itself is read as before
