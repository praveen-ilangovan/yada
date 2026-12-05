"""Small synthetic DOCX packages for unit tests, built in memory.

``BODY`` exercises every DOCX block mapping; its paragraphs' raw indexes are noted inline.
"""

import io
import zipfile

NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
    'xmlns:v="urn:schemas-microsoft-com:vml"'
)
RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
STYLES = f"""<w:styles {NAMESPACES}>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:pPr><w:outlineLvl w:val="2"/></w:pPr></w:style>
  <w:style w:type="paragraph" w:styleId="Chapter"><w:basedOn w:val="Heading1"/></w:style>
  <w:style w:type="paragraph" w:styleId="TOCHeading">
    <w:basedOn w:val="Heading1"/><w:pPr><w:outlineLvl w:val="9"/></w:pPr>
  </w:style>
</w:styles>"""


def p(text: str = "", style: str | None = None, extra: str = "") -> str:
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    run = f"<w:r><w:t>{text}</w:t></w:r>" if text else ""
    return f"<w:p>{properties}{run}{extra}</w:p>"


def graphic(uri: str, content: str = "") -> str:
    return (
        f'<w:r><w:drawing><a:graphic><a:graphicData uri="{uri}">{content}</a:graphicData></a:graphic></w:drawing></w:r>'
    )


LIST_ITEM = '<w:p><w:pPr><w:numPr><w:numId w:val="3"/></w:numPr></w:pPr><w:r><w:t>item</w:t></w:r></w:p>'
BODY = "".join(
    [
        p("Report"),  # 0: body before any heading
        p("Intro", "Heading1"),  # 1: section, level 0
        p("Some text."),  # 2
        LIST_ITEM,  # 3 \ one body block
        LIST_ITEM,  # 4 /
        p(),  # 5: empty, skipped
        p("Detail", "Heading3"),  # 6: section, level 2, nested directly under Intro
        p(extra=graphic("http://schemas.openxmlformats.org/drawingml/2006/picture", "<pic:pic/>")),  # 7: image
        p(extra=graphic("http://schemas.openxmlformats.org/drawingml/2006/chart")),  # 8: chart
        f"<w:tbl><w:tr><w:tc>{p('In table', 'Heading1')}</w:tc><w:tc>{p('cell')}</w:tc></w:tr></w:tbl>",  # 9-10
        p("Chapter two", "Chapter"),  # 11: section through basedOn Heading1
        "<w:p><w:del><w:r><w:delText>gone</w:delText></w:r></w:del></w:p>",  # 12: deleted text only, skipped
        p("Contents", "TOCHeading"),  # 13: outline level 9 stops inheritance: body
        '<w:sdt><w:sdtPr><w:docPartObj><w:docPartGallery w:val="Table of Contents"/></w:docPartObj></w:sdtPr>'
        f"<w:sdtContent>{p('Intro 1')}{p('Detail 2')}</w:sdtContent></w:sdt>",  # 14-15: one contents block
        '<w:p><w:r><mc:AlternateContent><mc:Choice Requires="x"><w:t>new</w:t></mc:Choice>'
        "<mc:Fallback><w:pict><v:shape><v:imagedata/></v:shape></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>",  # 16: fallback picture, choice text ignored: image
        "<w:p><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></w:p>",  # 17: equation: body
    ]
)
FOOTNOTES = (
    f'<w:footnotes {NAMESPACES}><w:footnote w:type="separator" w:id="-1">{p()}</w:footnote>'
    f'<w:footnote w:type="continuationSeparator" w:id="0">{p()}</w:footnote>'
    f'<w:footnote w:id="1">{p("A note.")}</w:footnote></w:footnotes>'
)
HEADER = f"<w:hdr {NAMESPACES}>{p('Running head')}</w:hdr>"


def docx(
    body: str = BODY,
    *,
    document: str | None = None,
    root_target: str = "word/document.xml",
    package_relationships: str = "",
    parts: dict[str, str] | None = None,
) -> io.BytesIO:
    """A small DOCX package; ``package_relationships`` are added to ``_rels/.rels`` and ``parts`` to the package."""
    files = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{RELS}/officeDocument" Target="{root_target}"/>'
        f"{package_relationships}</Relationships>",
        "word/_rels/document.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{RELS}/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId2" Type="{RELS}/footnotes" Target="footnotes.xml"/>'
        f'<Relationship Id="rId3" Type="{RELS}/header" Target="header1.xml"/></Relationships>',
        "word/document.xml": document or f"<w:document {NAMESPACES}><w:body>{body}</w:body></w:document>",
        "word/styles.xml": STYLES,
        "word/footnotes.xml": FOOTNOTES,
        "word/header1.xml": HEADER,
        **(parts or {}),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        for name, content in files.items():
            package.writestr(name, content)
    buffer.seek(0)
    return buffer
