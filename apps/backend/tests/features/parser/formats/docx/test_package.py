import gc
import pickle
import struct
import tracemalloc
import warnings
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from yada.errors import YadaError
from yada.features.parser.errors import BufferLimitError, SourceStructureError
from yada.features.parser.formats.docx.package import DocxPackageReader, PackageLimits, XmlEvent

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
STYLES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
STRICT_OFFICE_DOCUMENT = "http://purl.oclc.org/ooxml/officeDocument/relationships/officeDocument"

DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
MACRO_MAIN = "application/vnd.ms-word.document.macroEnabled.main+xml"


def content_types(defaults: dict[str, str] | None = None, overrides: dict[str, str] | None = None) -> str:
    items = "".join(f'<Default Extension="{e}" ContentType="{t}"/>' for e, t in (defaults or {}).items())
    items += "".join(f'<Override PartName="{p}" ContentType="{t}"/>' for p, t in (overrides or {}).items())
    return f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{items}</Types>'


CONTENT_TYPES = content_types(
    {"rels": "application/vnd.openxmlformats-package.relationships+xml", "xml": "application/xml"},
    {"/word/document.xml": DOCX_MAIN},
)
DOCUMENT = f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>'
STYLES_XML = f'<w:styles xmlns:w="{W}"/>'

Rel = tuple[str, str, str] | tuple[str, str, str, str]  # (id, type, target[, target mode])


def rels(*relationships: Rel) -> str:
    items = "".join(
        f'<Relationship Id="{r[0]}" Type="{r[1]}" Target="{r[2]}"' + (f' TargetMode="{r[3]}"' if len(r) > 3 else "") + "/>"
        for r in relationships
    )
    return f'<Relationships xmlns="{REL_NS}">{items}</Relationships>'


def default_parts() -> dict[str, str | bytes]:
    return {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "word/document.xml")),
        "word/document.xml": DOCUMENT,
        "word/_rels/document.xml.rels": rels(("rId1", STYLES, "styles.xml")),
        "word/styles.xml": STYLES_XML,
    }


def build(
    tmp_path: Path,
    overrides: dict[str, str | bytes | None] | None = None,
    *,
    compression: dict[str, int] | None = None,
    extra_entries: list[tuple[str, str | bytes]] = (),  # type: ignore[assignment]
    name: str = "test.docx",
) -> Path:
    """Write a DOCX from default parts; ``None`` in ``overrides`` removes a part."""
    parts: dict[str, str | bytes | None] = {**default_parts(), **(overrides or {})}
    path = tmp_path / name
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # duplicate-name warnings are intentional in some tests
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for entry, data in [*parts.items(), *extra_entries]:
                if data is not None:
                    method = (compression or {}).get(entry, zipfile.ZIP_DEFLATED)
                    archive.writestr(zipfile.ZipInfo(entry), data, compress_type=method)
    return path


def set_encrypted_flag(path: Path, entry: str) -> None:
    """zipfile can't write encrypted entries; set the flag in the central directory instead."""
    data = bytearray(path.read_bytes())
    signature = b"PK\x01\x02"
    position = 0
    while (position := data.find(signature, position)) != -1:
        name_length = struct.unpack_from("<H", data, position + 28)[0]
        if data[position + 46 : position + 46 + name_length] == entry.encode():
            flags = struct.unpack_from("<H", data, position + 8)[0]
            struct.pack_into("<H", data, position + 8, flags | 0x1)
            path.write_bytes(bytes(data))
            return
        position += 4
    raise AssertionError(f"entry {entry} not found")


def corrupt_entry_data(path: Path, entry: str) -> None:
    """Flip bytes in the middle of an entry's compressed data."""
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(entry)
    data = bytearray(path.read_bytes())
    name_length, extra_length = struct.unpack_from("<HH", data, info.header_offset + 26)
    start = info.header_offset + 30 + name_length + extra_length
    for i in range(start + info.compress_size // 3, start + info.compress_size // 3 + 8):
        data[i] ^= 0xFF
    path.write_bytes(bytes(data))


def structure_error(path: Path, **limits: int) -> SourceStructureError:
    with pytest.raises(SourceStructureError) as caught:
        with DocxPackageReader(path, PackageLimits(**limits) if limits else None) as package:
            for _ in package.iter_xml(package.document_part):
                pass
    return caught.value


# --- valid packages -----------------------------------------------------------------------


def test_standard_package(tmp_path: Path) -> None:
    with DocxPackageReader(build(tmp_path)) as package:
        assert (package.document_part, package.styles_part) == ("word/document.xml", "word/styles.xml")
        texts = [e.text for e in package.iter_xml(package.document_part) if e.kind == "text"]
        assert texts == ["Hello"]
        assert package.read_part(package.styles_part) == STYLES_XML.encode()


def test_nonstandard_paths_and_relative_targets(tmp_path: Path) -> None:
    path = build(
        tmp_path,
        {
            "_rels/.rels": rels(("rIdX", OFFICE_DOCUMENT, "/content/./main/body.xml")),
            "word/document.xml": None,
            "word/_rels/document.xml.rels": None,
            "word/styles.xml": None,
            "[Content_Types].xml": content_types({"xml": "application/xml"}, {"/Content/Main/Body.XML": DOCX_MAIN}),
            "content/main/body.xml": DOCUMENT,
            "content/main/_rels/body.xml.rels": rels(("s", STYLES, "../shared/look%20and%20feel.xml")),
            "content/shared/look and feel.xml": STYLES_XML,
        },
    )

    with DocxPackageReader(path) as package:
        assert package.document_part == "content/main/body.xml"
        assert package.styles_part == "content/shared/look and feel.xml"


def test_part_names_match_case_insensitively_and_keep_archive_spelling(tmp_path: Path) -> None:
    path = build(tmp_path, {"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "WORD/Document.XML"))})

    with DocxPackageReader(path) as package:
        assert package.document_part == "word/document.xml"


@pytest.mark.parametrize(
    "overrides",
    [
        {"word/_rels/document.xml.rels": None, "word/styles.xml": None},
        {"word/_rels/document.xml.rels": rels(), "word/styles.xml": None},
    ],
    ids=["no-document-relationships-part", "no-styles-relationship"],
)
def test_missing_styles_relationship_means_no_styles_part(tmp_path: Path, overrides: dict[str, Any]) -> None:
    with DocxPackageReader(build(tmp_path, overrides)) as package:
        assert package.styles_part is None


def test_broken_styles_relationship_is_distinguished_from_absence(tmp_path: Path) -> None:
    error = structure_error(build(tmp_path, {"word/styles.xml": None}))

    assert "styles relationship 'rId1' targets missing part 'word/styles.xml'" in error.reason
    assert error.part == "word/_rels/document.xml.rels"


def test_context_manager_closes_the_archive(tmp_path: Path) -> None:
    with DocxPackageReader(build(tmp_path)) as package:
        assert not package.closed
    assert package.closed


def test_large_part_streams_in_bounded_chunks(tmp_path: Path) -> None:
    paragraphs = "".join(f"<w:p><w:r><w:t>Paragraph {i}</w:t></w:r></w:p>" for i in range(20_000))
    document = f'<w:document xmlns:w="{W}"><w:body>{paragraphs}</w:body></w:document>'
    path = build(tmp_path, {"word/document.xml": document})

    with DocxPackageReader(path, PackageLimits(chunk_bytes=4096)) as package:
        chunks = list(package.iter_part(package.document_part))
        paragraph_count = sum(1 for e in package.iter_xml(package.document_part) if e.kind == "start" and e.name == f"{{{W}}}p")

    assert b"".join(chunks) == document.encode()
    assert max(len(c) for c in chunks) <= 4096
    assert paragraph_count == 20_000


# --- XML streaming correctness ---------------------------------------------------------------


def test_split_tokens_and_utf8_sequences_parse_identically(tmp_path: Path) -> None:
    document = (
        f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{W}"><w:body>'
        '<w:p w:rsidR="00AB"><w:r><w:t xml:space="preserve">Café 日本 😀 &amp; &#169;</w:t></w:r></w:p>'
        "</w:body></w:document>"
    )
    path = build(tmp_path, {"word/document.xml": document})

    def events(chunk_bytes: int) -> list[XmlEvent]:
        with DocxPackageReader(path, PackageLimits(chunk_bytes=chunk_bytes)) as package:
            return list(package.iter_xml(package.document_part))

    def merged_text(evts: list[XmlEvent]) -> str:
        return "".join(e.text for e in evts if e.kind == "text")

    whole = events(64 * 1024)
    one_byte = events(1)  # splits every tag, attribute, entity and multi-byte character

    assert [e for e in one_byte if e.kind != "text"] == [e for e in whole if e.kind != "text"]
    assert merged_text(one_byte) == merged_text(whole) == "Café 日本 😀 & ©"
    starts = [e for e in whole if e.kind == "start"]
    assert starts[2].attributes == {f"{{{W}}}rsidR": "00AB"}
    assert starts[4].attributes == {"{http://www.w3.org/XML/1998/namespace}space": "preserve"}


def test_namespace_declarations_are_reported_in_scope(tmp_path: Path) -> None:
    """Prefixes used in attribute values (e.g. mc:Choice/@Requires) need the declarations."""
    document = f'<w:document xmlns:w="{W}" xmlns="urn:default"><w:body><x xmlns:e="urn:e"/></w:body></w:document>'
    path = build(tmp_path, {"word/document.xml": document})

    def namespace_events(chunk_bytes: int) -> list[tuple[str, str, str]]:
        with DocxPackageReader(path, PackageLimits(chunk_bytes=chunk_bytes)) as package:
            return [
                (e.kind, e.name, e.text if e.kind == "start_namespace" else "")
                if "namespace" in e.kind else (e.kind, e.name.rsplit("}", 1)[-1], "")
                for e in package.iter_xml(package.document_part)
                if e.kind != "text"
            ]

    expected = [
        ("start_namespace", "w", W), ("start_namespace", "", "urn:default"), ("start", "document", ""),
        ("start", "body", ""), ("start_namespace", "e", "urn:e"), ("start", "x", ""), ("end", "x", ""),
        ("end_namespace", "e", ""), ("end", "body", ""), ("end", "document", ""),
        ("end_namespace", "", ""), ("end_namespace", "w", ""),
    ]
    assert namespace_events(64 * 1024) == expected
    assert namespace_events(1) == expected


# --- ZIP safety -----------------------------------------------------------------------------------


def test_invalid_zip_input(tmp_path: Path) -> None:
    path = tmp_path / "not-a.docx"
    path.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + bytes(512))  # an OLE container, e.g. encrypted DOCX

    with pytest.raises(SourceStructureError, match="not a valid ZIP archive"):
        DocxPackageReader(path)


def test_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        DocxPackageReader(tmp_path / "missing.docx")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"_rels/.rels": None}, "package relationships part '_rels/.rels' is missing"),
        ({"[Content_Types].xml": None}, "content types part '[Content_Types].xml' is missing"),
        ({"word/document.xml": None}, "main document part 'word/document.xml' is missing"),
        ({"_rels/.rels": rels()}, "no officeDocument relationship"),
        (
            {"_rels/.rels": rels(("a", OFFICE_DOCUMENT, "word/document.xml"), ("b", OFFICE_DOCUMENT, "word/other.xml"))},
            "ambiguous: several officeDocument relationships (a, b)",
        ),
        (
            {"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "word/document.xml"), ("rId1", STYLES, "word/styles.xml"))},
            "duplicate relationship Id 'rId1'",
        ),
        ({"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "../../etc/passwd"))}, "escapes the package root"),
        ({"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "/word/../../outside.xml"))}, "escapes the package root"),
        (
            {"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "https://example.com/document.xml", "External"))},
            "must be internal, not external",
        ),
        ({"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "https://example.com/document.xml"))}, "is not a package part"),
        ({"_rels/.rels": rels(("rId1", OFFICE_DOCUMENT, "word/document.xml#frag"))}, "is not a package part"),
        (
            {"word/_rels/document.xml.rels": rels(("s", STYLES, "https://example.com/styles.xml", "External"))},
            "must be internal, not external",
        ),
        (
            {"_rels/.rels": f'<Relationships xmlns="{REL_NS}"><Relationship Id="rId1" Target="x.xml"/></Relationships>'},
            "missing Id, Type or Target",
        ),
        ({"_rels/.rels": rels(("rId1", STRICT_OFFICE_DOCUMENT, "word/document.xml"))}, "Strict OOXML packages are not supported"),
    ],
    ids=[
        "missing-root-relationships", "missing-content-types", "missing-document-part", "no-office-document",
        "conflicting-office-documents", "duplicate-relationship-ids", "relative-traversal", "absolute-traversal",
        "external-document", "uri-target", "fragment-target", "external-styles", "incomplete-relationship",
        "strict-ooxml",
    ],
)
def test_invalid_package_structure(tmp_path: Path, overrides: dict[str, Any], message: str) -> None:
    error = structure_error(build(tmp_path, overrides))

    assert message in error.reason
    assert error.path == tmp_path / "test.docx"


@pytest.mark.parametrize(
    "entry",
    ["../evil.xml", "/absolute.xml", "word\\document.xml", "C:/windows.xml", "word//double.xml", "word/./dot.xml"],
)
def test_unsafe_entry_names_are_rejected(tmp_path: Path, entry: str) -> None:
    error = structure_error(build(tmp_path, extra_entries=[(entry, "<x/>")]))

    assert "unsafe entry name" in error.reason


@pytest.mark.parametrize(
    "duplicate", ["word/document.xml", "WORD/Document.xml"], ids=["exact", "case-insensitive"]
)
def test_duplicate_entry_names_are_rejected(tmp_path: Path, duplicate: str) -> None:
    error = structure_error(build(tmp_path, extra_entries=[(duplicate, DOCUMENT)]))

    assert "duplicate entry name" in error.reason


def test_encrypted_entries_are_rejected(tmp_path: Path) -> None:
    path = build(tmp_path)
    set_encrypted_flag(path, "word/document.xml")

    assert "is encrypted" in structure_error(path).reason


@pytest.mark.parametrize("method", [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA], ids=["bzip2", "lzma"])
def test_unsupported_compression_is_rejected(tmp_path: Path, method: int) -> None:
    path = build(tmp_path, compression={"word/document.xml": method})

    assert f"unsupported compression method {method}" in structure_error(path).reason


def test_corrupt_compressed_data_is_reported(tmp_path: Path) -> None:
    paragraphs = "".join(f"<w:p><w:r><w:t>Paragraph {i} text</w:t></w:r></w:p>" for i in range(2_000))
    path = build(tmp_path, {"word/document.xml": f'<w:document xmlns:w="{W}"><w:body>{paragraphs}</w:body></w:document>'})
    corrupt_entry_data(path, "word/document.xml")

    with DocxPackageReader(path) as package:
        with pytest.raises(SourceStructureError) as raw:
            for _ in package.iter_part(package.document_part):
                pass
        # Parsing may reject the decompressed garbage before the CRC check at the end of the entry.
        with pytest.raises(SourceStructureError) as parsed:
            for _ in package.iter_xml(package.document_part):
                pass

    assert "corrupt compressed data" in raw.value.reason
    assert raw.value.part == parsed.value.part == "word/document.xml"


# --- main document content type ------------------------------------------------------------------


@pytest.mark.parametrize(
    "declarations",
    [
        content_types(overrides={"/word/document.xml": DOCX_MAIN}),
        content_types(defaults={"xml": DOCX_MAIN}),
        content_types(defaults={"XML": DOCX_MAIN}),
        content_types(defaults={"xml": "application/xml"}, overrides={"/word/document.xml": DOCX_MAIN}),
        content_types(overrides={"/WORD/Document.xml": DOCX_MAIN.upper()}),
    ],
    ids=["override", "default", "default-extension-case", "override-beats-wrong-default", "case-insensitive"],
)
def test_supported_main_content_type_is_accepted(tmp_path: Path, declarations: str) -> None:
    with DocxPackageReader(build(tmp_path, {"[Content_Types].xml": declarations})) as package:
        assert package.document_part == "word/document.xml"


@pytest.mark.parametrize(
    ("declarations", "message"),
    [
        (content_types(defaults={"rels": "application/xml"}), "has no declared content type"),
        (content_types(overrides={"/word/document.xml": "application/xml"}), "unsupported content type 'application/xml'"),
        (content_types(defaults={"xml": DOCX_MAIN}, overrides={"/word/document.xml": "application/xml"}), "unsupported content type 'application/xml'"),
        (content_types(overrides={"/word/document.xml": MACRO_MAIN}), f"unsupported content type {MACRO_MAIN!r}"),
        (
            content_types(overrides={"/word/document.xml": "application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml"}),
            "unsupported content type",
        ),
        (
            content_types().replace("</Types>", f'<Override PartName="/word/document.xml" ContentType="{DOCX_MAIN}"/><Override PartName="/Word/Document.xml" ContentType="application/xml"/></Types>'),
            "ambiguous: duplicate Override for part 'word/document.xml'",
        ),
        (
            content_types().replace("</Types>", f'<Default Extension="xml" ContentType="{DOCX_MAIN}"/><Default Extension="XML" ContentType="{DOCX_MAIN}"/></Types>'),
            "ambiguous: duplicate Default for extension 'xml'",
        ),
        (content_types().replace("</Types>", f'<Override ContentType="{DOCX_MAIN}"/></Types>'), "missing PartName or ContentType"),
    ],
    ids=[
        "missing", "incorrect", "override-beats-correct-default", "macro-enabled", "template",
        "conflicting-overrides", "duplicate-defaults", "malformed-declaration",
    ],
)
def test_unsupported_or_invalid_main_content_type_is_rejected(tmp_path: Path, declarations: str, message: str) -> None:
    error = structure_error(build(tmp_path, {"[Content_Types].xml": declarations}))

    assert message in error.reason
    assert error.part == "[Content_Types].xml"


# --- limits ---------------------------------------------------------------------------------------


def test_entry_count_limit(tmp_path: Path) -> None:
    error = structure_error(build(tmp_path, extra_entries=[("word/extra.xml", "<x/>")]), max_entries=5)

    assert "package has 6 entries; the limit is 5" in error.reason


def test_single_part_decompression_limit_counts_actual_bytes(tmp_path: Path) -> None:
    filler = " " * 50_000  # compresses to almost nothing
    path = build(tmp_path, {"word/document.xml": f'<w:document xmlns:w="{W}"><w:body>{filler}</w:body></w:document>'})

    with pytest.raises(BufferLimitError) as caught:
        with DocxPackageReader(path, PackageLimits(max_small_part_bytes=1_000, max_part_bytes=10_000, chunk_bytes=1_024)) as package:
            for _ in package.iter_part(package.document_part):
                pass

    error = caught.value
    assert (error.limit, error.unit, error.part) == (10_000, "byte", "word/document.xml")
    assert 10_000 < error.size <= 10_000 + 1_024  # stopped within one chunk of the limit
    assert "decompression limit" in str(error)


def test_total_decompression_limit_spans_all_reads(tmp_path: Path) -> None:
    path = build(tmp_path)
    document_size = len(DOCUMENT.encode())
    limits = PackageLimits(max_small_part_bytes=1_000, max_part_bytes=1_000, max_total_bytes=1_000)

    with pytest.raises(BufferLimitError) as caught:
        with DocxPackageReader(path, limits) as package:
            for _ in range(1_000 // document_size + 2):  # each re-read counts again
                for _ in package.iter_part(package.document_part):
                    pass

    assert caught.value.limit == 1_000


def test_reading_a_part_twice_consumes_the_budget_twice(tmp_path: Path) -> None:
    """max_total_bytes is a reader-lifetime budget: repeated reads of one part all count."""
    path = build(tmp_path)
    opened = sum(len(default_parts()[p].encode()) for p in ("[Content_Types].xml", "_rels/.rels", "word/_rels/document.xml.rels"))
    document = len(DOCUMENT.encode())
    limits = PackageLimits(max_small_part_bytes=1_000, max_part_bytes=1_000, max_total_bytes=opened + 2 * document)

    with DocxPackageReader(path, limits) as package:
        for _ in range(2):  # exactly fills the budget
            assert b"".join(package.iter_part(package.document_part)) == DOCUMENT.encode()
        with pytest.raises(BufferLimitError) as caught:
            for _ in package.iter_part(package.document_part):
                pass

    assert caught.value.limit == opened + 2 * document
    assert caught.value.size == opened + 3 * document


# --- decompressed_bytes ---------------------------------------------------------------------------

OPENING_PARTS = ("[Content_Types].xml", "_rels/.rels", "word/_rels/document.xml.rels")


def size_of(part: str) -> int:
    return len(default_parts()[part].encode())


def test_opening_counts_exactly_the_parts_read_from_zero(tmp_path: Path) -> None:
    """Opening reads content types and both relationship parts once; the counter starts at
    zero, so after opening it equals exactly their sizes (styles are not read on open)."""
    with DocxPackageReader(build(tmp_path)) as package:
        assert package.decompressed_bytes == sum(size_of(p) for p in OPENING_PARTS)


@pytest.mark.parametrize("chunk_bytes", [1, 7, 64 * 1024], ids=["1-byte", "7-byte", "64-KiB"])
def test_reads_count_actual_bytes_and_repeats_count_again(tmp_path: Path, chunk_bytes: int) -> None:
    with DocxPackageReader(build(tmp_path), PackageLimits(chunk_bytes=chunk_bytes)) as package:
        opened = package.decompressed_bytes
        for _ in package.iter_xml(package.document_part):
            pass
        after_first = package.decompressed_bytes
        package.read_part(package.styles_part)
        after_styles = package.decompressed_bytes
        for _ in package.iter_part(package.document_part):
            pass
        after_second = package.decompressed_bytes

    document = size_of("word/document.xml")
    assert after_first - opened == document
    assert after_styles - after_first == size_of("word/styles.xml")
    assert after_second - after_styles == document  # the same part again counts again
    assert opened < after_first < after_styles < after_second  # monotonic


def test_failed_read_counts_bytes_decompressed_before_the_failure(tmp_path: Path) -> None:
    filler = " " * 50_000
    path = build(tmp_path, {"word/document.xml": f'<w:document xmlns:w="{W}"><w:body>{filler}</w:body></w:document>'})
    limits = PackageLimits(max_small_part_bytes=1_000, max_part_bytes=10_000, chunk_bytes=1_024)

    with DocxPackageReader(path, limits) as package:
        before = package.decompressed_bytes
        with pytest.raises(BufferLimitError) as caught:
            for _ in package.iter_part(package.document_part):
                pass
        assert package.decompressed_bytes - before == caught.value.size  # every byte read, including the last chunk


def test_counter_survives_close_and_is_read_only(tmp_path: Path) -> None:
    with DocxPackageReader(build(tmp_path)) as package:
        for _ in package.iter_part(package.document_part):
            pass
        final = package.decompressed_bytes

    assert package.closed
    assert package.decompressed_bytes == final
    with pytest.raises(AttributeError):
        package.decompressed_bytes = 0  # type: ignore[misc]


def test_small_part_size_limit(tmp_path: Path) -> None:
    padded = rels(("rId1", OFFICE_DOCUMENT, "word/document.xml")).replace("<Relationship ", " " * 5_000 + "<Relationship ")

    with pytest.raises(BufferLimitError) as caught:
        DocxPackageReader(build(tmp_path, {"_rels/.rels": padded}), PackageLimits(max_small_part_bytes=1_000))

    assert (caught.value.part, caught.value.limit) == ("_rels/.rels", 1_000)


@pytest.mark.parametrize(
    "limits",
    [
        {"max_entries": 0},
        {"chunk_bytes": -1},
        {"max_part_bytes": True},
        {"max_small_part_bytes": 10, "max_part_bytes": 5, "max_total_bytes": 20},
        {"max_part_bytes": 10, "max_total_bytes": 5, "max_small_part_bytes": 1},
    ],
)
def test_invalid_limits_are_rejected(limits: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        PackageLimits(**limits)


# --- XML safety --------------------------------------------------------------------------------------

BILLION_LAUGHS = (
    '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;">]>'
    f'<w:document xmlns:w="{W}"><w:body>&lol2;</w:body></w:document>'
)


MISMATCHED = f'<w:document xmlns:w="{W}">\n  <w:body><w:p></w:body>\n</w:document>'
EXTERNAL_DTD = f'<!DOCTYPE d SYSTEM "file:///etc/passwd"><w:document xmlns:w="{W}"/>'
UNDEFINED_ENTITY = f'<w:document xmlns:w="{W}">&external;</w:document>'


@pytest.mark.parametrize(
    ("document", "message", "line", "column"),
    [
        # Expat points at the mismatched closing tag's name.
        (MISMATCHED, "malformed XML: mismatched tag", 2, MISMATCHED.split("\n")[1].index("</w:body>") + 3),
        ("", "malformed XML: no element found", 1, 1),
        # The DOCTYPE handler fires where the internal subset opens.
        (BILLION_LAUGHS, "DOCTYPE declarations are not allowed", 1, BILLION_LAUGHS.index("[") + 1),
        (EXTERNAL_DTD, "DOCTYPE declarations are not allowed", 1, EXTERNAL_DTD.index(">") + 1),
        (UNDEFINED_ENTITY, "malformed XML: undefined entity", 1, UNDEFINED_ENTITY.index("&") + 1),
    ],
    ids=["mismatched-tag", "empty-part", "entity-declarations", "external-dtd", "undeclared-external-entity"],
)
def test_unsafe_or_malformed_xml_reports_part_and_location(
    tmp_path: Path, document: str, message: str, line: int, column: int
) -> None:
    """Lines and columns are 1-based."""
    error = structure_error(build(tmp_path, {"word/document.xml": document}))

    assert message in error.reason
    assert (error.part, error.line, error.column) == ("word/document.xml", line, column)


def test_entity_declarations_in_small_parts_are_rejected_on_open(tmp_path: Path) -> None:
    hostile = '<!DOCTYPE r [<!ENTITY x "y">]>' + rels(("rId1", OFFICE_DOCUMENT, "word/document.xml"))

    with pytest.raises(SourceStructureError, match="DOCTYPE declarations are not allowed") as caught:
        DocxPackageReader(build(tmp_path, {"_rels/.rels": hostile}))

    assert caught.value.part == "_rels/.rels"


def test_structure_errors_are_yada_errors_and_pickle(tmp_path: Path) -> None:
    error = structure_error(build(tmp_path, {"word/document.xml": "<broken"}))

    assert isinstance(error, YadaError)
    restored = pickle.loads(pickle.dumps(error))
    assert (str(restored), vars(restored)) == (str(error), vars(error))


# --- memory ----------------------------------------------------------------------------------------------


def test_streaming_does_not_retain_the_decompressed_part(tmp_path: Path) -> None:
    """``tracemalloc`` (Python allocations) on a 16 MiB part: peak must stay far below its size."""
    size = 16 * 1024 * 1024
    path = tmp_path / "big.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in default_parts().items():
            if name != "word/document.xml":
                archive.writestr(name, data)
        with archive.open("word/document.xml", "w") as stream:
            stream.write(f'<w:document xmlns:w="{W}"><w:body>'.encode())
            block = b"<w:p><w:r><w:t>" + b"x" * 1000 + b"</w:t></w:r></w:p>"
            for _ in range(size // len(block)):
                stream.write(block)
            stream.write(b"</w:body></w:document>")

    def consume(events: Iterator[XmlEvent]) -> int:
        return sum(1 for _ in events)

    with DocxPackageReader(path) as package:
        gc.collect()
        tracemalloc.start()
        try:
            count = consume(package.iter_xml(package.document_part))
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()

    assert count > 50_000
    assert peak < size // 16  # retaining the part would need at least its full size
