import time
import zipfile
from pathlib import Path

import pytest

from yada.features.parser.errors import SourceStructureError
from yada.features.parser.formats.docx.package import DocxPackageReader
from yada.features.parser.formats.docx.styles import DocxStyleResolver, MissingParent, OutlineResolution

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
STYLES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"


def style(style_id: str, *, based_on: str | None = None, outline: str | None = None, default: bool = False,
          kind: str = "paragraph", name: str | None = None, extra: str = "") -> str:
    attrs = f' w:type="{kind}" w:styleId="{style_id}"' + (' w:default="1"' if default else "")
    body = f'<w:name w:val="{name or style_id}"/>' + (f'<w:basedOn w:val="{based_on}"/>' if based_on else "")
    body += f'<w:pPr><w:outlineLvl w:val="{outline}"/></w:pPr>' if outline is not None else ""
    return f"<w:style{attrs}>{body}{extra}</w:style>"


def styles_xml(*styles: str, doc_default_outline: str | None = None) -> str:
    defaults = (
        f'<w:docDefaults><w:pPrDefault><w:pPr><w:outlineLvl w:val="{doc_default_outline}"/></w:pPr></w:pPrDefault></w:docDefaults>'
        if doc_default_outline is not None
        else ""
    )
    return f'<w:styles xmlns:w="{W}">{defaults}{"".join(styles)}</w:styles>'


# Hand-written to mirror the definitions observed in Word's default template during
# research (python-docx 1.2.0's styles.xml): per-type defaults, Heading1-9 with levels
# 0-8, Title without a level, and TOC Heading based on Heading1 but set to body text.
WORD_LIKE = styles_xml(
    style("Normal", name="Normal", default=True),
    *(style(f"Heading{n}", based_on="Normal", outline=str(n - 1), name=f"heading {n}") for n in range(1, 10)),
    style("Title", based_on="Normal", name="Title", extra='<w:rPr><w:sz w:val="52"/></w:rPr>'),
    style("TOCHeading", based_on="Heading1", outline="9", name="TOC Heading"),
    style("DefaultParagraphFont", kind="character", default=True),
    style("TableNormal", kind="table", default=True),
    style("NoList", kind="numbering", default=True),
    style("Heading1Char", kind="character", based_on="DefaultParagraphFont"),
)


def build(tmp_path: Path, styles: str | None, *, name: str = "styles.docx") -> Path:
    path = tmp_path / name
    overrides = f'<Override PartName="/word/document.xml" ContentType="{DOCX_MAIN}"/>'
    rels = f'<Relationship Id="rId1" Type="{STYLES}" Target="styles.xml"/>' if styles is not None else ""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{overrides}</Types>')
        archive.writestr("_rels/.rels", f'<Relationships xmlns="{REL_NS}"><Relationship Id="rId1" Type="{OFFICE_DOCUMENT}" Target="word/document.xml"/></Relationships>')
        archive.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body/></w:document>')
        archive.writestr("word/_rels/document.xml.rels", f'<Relationships xmlns="{REL_NS}">{rels}</Relationships>')
        if styles is not None:
            archive.writestr("word/styles.xml", styles)
    return path


def resolver_for(tmp_path: Path, styles: str | None) -> DocxStyleResolver:
    """The integration path: the package reader finds the styles part and streams its events."""
    with DocxPackageReader(build(tmp_path, styles)) as package:
        if package.styles_part is None:
            return DocxStyleResolver.without_styles()
        return DocxStyleResolver.from_events(
            package.iter_xml(package.styles_part, max_bytes=package.limits.max_small_part_bytes),
            part=package.styles_part,
            path=package.path,
        )


def level(resolver: DocxStyleResolver, style_id: str | None, direct: int | None = None) -> int | None:
    return resolver.resolve(style_id, direct).level


# --- basic resolution -------------------------------------------------------------------


@pytest.mark.parametrize("n", range(1, 10))
def test_heading_styles_resolve_to_ooxml_levels(tmp_path: Path, n: int) -> None:
    assert resolver_for(tmp_path, WORD_LIKE).resolve(f"Heading{n}") == OutlineResolution(n - 1)


@pytest.mark.parametrize(
    ("style_id", "direct", "expected"),
    [
        ("Normal", 1, 1),  # direct level on body text
        (None, 4, 4),  # direct level, no style
        ("Heading1", 9, None),  # direct body text suppresses the inherited heading
        ("Heading1", 3, 3),  # direct level beats the style's level
        ("Normal", None, None),  # no applicable level anywhere
    ],
    ids=["direct-on-normal", "direct-without-style", "direct-body-text-override", "direct-beats-style", "no-level"],
)
def test_direct_paragraph_outline_level_takes_precedence(
    tmp_path: Path, style_id: str | None, direct: int | None, expected: int | None
) -> None:
    assert level(resolver_for(tmp_path, WORD_LIKE), style_id, direct) == expected


def test_inheritance_takes_the_nearest_explicit_level(tmp_path: Path) -> None:
    resolver = resolver_for(
        tmp_path,
        styles_xml(
            # Defined out of order: children before their parents.
            style("D", based_on="C"),
            style("C", based_on="B", outline="9"),
            style("B", based_on="A"),
            style("A", outline="2"),
            style("Deep3", based_on="Deep2"),
            style("Deep2", based_on="Deep1"),
            style("Deep1", based_on="A"),
        ),
    )

    assert {s: level(resolver, s) for s in ("A", "B", "C", "D", "Deep1", "Deep2", "Deep3")} == {
        "A": 2,
        "B": 2,  # inherited
        "C": None,  # explicit body text
        "D": None,  # inherits body text: inheritance stopped at C, never reaching A
        "Deep1": 2,
        "Deep2": 2,
        "Deep3": 2,  # three levels of inheritance
    }


def test_default_paragraph_style_applies_without_pstyle(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, styles_xml(style("BodyHeading", outline="3", default=True), style("Other")))

    assert resolver.default_style == "BodyHeading"
    assert level(resolver, None) == 3
    assert level(resolver, "Other") is None  # an explicit style doesn't fall back to the default


def test_no_default_paragraph_style(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, styles_xml(style("Heading1", outline="0")))

    assert resolver.default_style is None
    assert level(resolver, None) is None


def test_doc_defaults_are_the_base_of_every_chain(tmp_path: Path) -> None:
    resolver = resolver_for(
        tmp_path,
        styles_xml(style("Normal", default=True), style("H", based_on="Normal", outline="0"),
                   style("Body", based_on="Normal", outline="9"), doc_default_outline="2"),
    )

    assert (level(resolver, None), level(resolver, "Normal"), level(resolver, "H"), level(resolver, "Body")) == (2, 2, 0, None)


# --- real-world edge cases ----------------------------------------------------------------------


def test_word_like_styles(tmp_path: Path) -> None:
    resolver = resolver_for(
        tmp_path,
        WORD_LIKE.replace(
            "</w:styles>",
            style("MyChapter", based_on="Heading1", name="My Chapter")
            + style("FancyHeading", based_on="Normal", name="Fancy Heading", extra='<w:rPr><w:b/><w:sz w:val="56"/></w:rPr>')
            + style("berschrift2", based_on="Normal", outline="1", name="heading 2")
            + style("Heading2Demoted", based_on="Heading2", outline="9")
            + "</w:styles>",
        ),
    )

    assert level(resolver, "TOCHeading") is None  # based on Heading1, but explicitly body text
    assert level(resolver, "MyChapter") == 0  # custom style inherits Heading1's level
    assert level(resolver, "berschrift2") == 1  # localised ID: the level, not the name, matters
    assert level(resolver, "FancyHeading") is None  # large and bold, but no outline level
    assert level(resolver, "Title") is None
    assert level(resolver, "Heading2Demoted") is None
    assert level(resolver, "Heading1Char") is None  # character styles are not paragraph styles
    assert resolver.resolve("Heading1Char").unknown_style == "Heading1Char"


def test_per_type_defaults_do_not_conflict(tmp_path: Path) -> None:
    """Word marks a default for every style type; only paragraph defaults can conflict."""
    assert resolver_for(tmp_path, WORD_LIKE).default_style == "Normal"


# --- missing references -------------------------------------------------------------------------


def test_unknown_paragraph_style_falls_back_to_the_default_and_is_reported(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, styles_xml(style("BodyHeading", outline="5", default=True)))

    assert resolver.resolve("NoSuchStyle") == OutlineResolution(5, unknown_style="NoSuchStyle")
    assert resolver.resolve("NoSuchStyle", 9) == OutlineResolution(None)  # a direct level needs no style


def test_missing_parent_is_reported_and_treated_as_no_parent(tmp_path: Path) -> None:
    resolver = resolver_for(
        tmp_path,
        styles_xml(style("Orphan", based_on="Ghost"), style("Child", based_on="Orphan"), style("Rooted", based_on="Ghost", outline="1")),
    )

    assert resolver.missing_parents == (MissingParent("Orphan", "Ghost"), MissingParent("Rooted", "Ghost"))
    assert (level(resolver, "Orphan"), level(resolver, "Child"), level(resolver, "Rooted")) == (None, None, 1)


def test_absent_styles_part(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, None)

    assert not resolver.styles_part_present
    assert resolver.resolve("Heading1") == OutlineResolution(None, unknown_style="Heading1")
    assert resolver.resolve("Heading1", 0) == OutlineResolution(0)


def test_chain_without_any_explicit_level_is_body_text(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, styles_xml(style("A"), style("B", based_on="A")))

    assert resolver.resolve("B") == OutlineResolution(None)  # body text, and nothing to report


# --- invalid structures ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("styles", "message"),
    [
        (styles_xml(style("A", based_on="A")), "basedOn cycle: A -> A"),
        (styles_xml(style("A", based_on="B"), style("B", based_on="C"), style("C", based_on="A")), "basedOn cycle: A -> B -> C -> A"),
        (styles_xml(style("A", based_on="B", outline="0"), style("B", based_on="A")), "basedOn cycle: A -> B -> A"),
        (styles_xml(style("A"), style("A", outline="1")), "duplicate paragraph style ID 'A'"),
        (styles_xml(style("A", default=True), style("B", default=True)), "conflicting default paragraph styles: A, B"),
        (styles_xml(style("A", outline="10")), "invalid outline level '10' in 'A'"),
        (styles_xml(style("A", outline="-1")), "invalid outline level '-1' in 'A'"),
        (styles_xml(style("A", outline="one")), "invalid outline level 'one' in 'A'"),
        (styles_xml(style("A", extra=f'<w:pPr><w:outlineLvl/></w:pPr>')), "invalid outline level None in 'A'"),
        (styles_xml(style("A"), doc_default_outline="12"), "invalid outline level '12' in 'docDefaults'"),
        (f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph"><w:name w:val="x"/></w:style></w:styles>', "paragraph style without w:styleId"),
    ],
    ids=[
        "self-cycle", "multi-style-cycle", "cycle-with-explicit-level", "duplicate-ids", "conflicting-defaults",
        "level-too-high", "negative-level", "non-numeric-level", "missing-level-value", "invalid-doc-default", "missing-style-id",
    ],
)
def test_invalid_styles_are_fatal(tmp_path: Path, styles: str, message: str) -> None:
    with pytest.raises(SourceStructureError) as caught:
        resolver_for(tmp_path, styles)

    assert message in caught.value.reason
    assert caught.value.part == "word/styles.xml"


@pytest.mark.parametrize(
    "styles",
    [
        f'<w:styles xmlns:w="{W}"><w:style w:styleId="A"></w:styles>',
        f'<!DOCTYPE s [<!ENTITY h "Heading1">]><w:styles xmlns:w="{W}">{style("&h;")}</w:styles>',
        f'<!DOCTYPE s SYSTEM "file:///etc/passwd"><w:styles xmlns:w="{W}"/>',
    ],
    ids=["malformed", "entity-declaration", "external-dtd"],
)
def test_unsafe_or_malformed_styles_xml_is_rejected_by_the_secure_reader(tmp_path: Path, styles: str) -> None:
    with pytest.raises(SourceStructureError) as caught:
        resolver_for(tmp_path, styles)

    assert caught.value.part == "word/styles.xml"
    assert caught.value.line is not None


def test_invalid_direct_outline_level_is_a_caller_error(tmp_path: Path) -> None:
    resolver = resolver_for(tmp_path, WORD_LIKE)

    for bad in (10, -1, True, "1"):
        with pytest.raises(ValueError):
            resolver.resolve("Normal", bad)  # type: ignore[arg-type]


# --- performance ----------------------------------------------------------------------------------


def test_long_inheritance_chains_resolve_once_without_recursion(tmp_path: Path) -> None:
    """A 20,000-deep basedOn chain would overflow a recursive resolver."""
    depth = 20_000
    chain = [style("S0", outline="4")] + [style(f"S{i}", based_on=f"S{i - 1}") for i in range(1, depth)]
    resolver = resolver_for(tmp_path, styles_xml(*reversed(chain)))

    started = time.perf_counter()
    levels = {level(resolver, f"S{i}") for i in range(depth)}
    elapsed = time.perf_counter() - started

    assert levels == {4}
    assert elapsed < 1.0  # lookups are cached; generous bound, not a benchmark
