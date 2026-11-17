"""Inspect DOCX block extraction over the evaluation corpus.

Runs ``DocxParser`` on every corpus document and writes:

- ``eval/reports/docx-blocks-inspection.md``: a summary, paragraph coverage, and
  the content YADA's block model cannot represent cleanly, with examples;
- ``eval/reports/docx-blocks/<document>.md``: each document's block tree, with the
  text of each block's first paragraph.

Paragraph text, styles and formatting come from a simple reader in this script
(not the parser), so the report can show excerpts and check the parser's output.

Usage: ``uv run python eval/inspect_docx_blocks.py``
"""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from yada.models import BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.docx import DocxParser
from yada.providers.parsers.docx.package import COMMENTS_REL, STYLES, DocxPackage, XmlEvent
from yada.providers.parsers.docx.styles import DocxStyles, W

EVAL = Path(__file__).resolve().parent
CORPUS = EVAL / "corpus" / "docx"
REPORTS = EVAL / "reports"
TREES = REPORTS / "docx-blocks"
EXAMPLES = 3

_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_PICTURES = {  # an embedded object (w:object) is counted through its preview image
    "{http://schemas.openxmlformats.org/drawingml/2006/picture}pic",
    "{urn:schemas-microsoft-com:vml}imagedata",
}
_MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"
_FALSE = {"0", "false", "off"}


@dataclass
class Paragraph:
    index: int
    style: str | None = None
    direct_level: int | None = None
    numbered: bool = False
    in_table: bool = False
    in_text_box: bool = False
    in_choice: bool = False
    text: str = ""
    deleted_text: str = ""
    pictures: int = 0
    text_box: bool = False
    math: bool = False
    runs: int = 0
    bold_runs: int = 0


def read_paragraphs(events: list[XmlEvent]) -> list[Paragraph]:
    """Every raw ``w:p`` of a part, in order, with what the report needs."""
    paragraphs: list[Paragraph] = []
    open_: list[Paragraph] = []
    stack: list[str] = []
    tables = boxes = choices = deleted = 0
    run_text: list[str] = []
    run_bold = False
    for event in events:
        if event.kind == "start":
            parent = stack[-1] if stack else None
            stack.append(event.name)
            name = event.name
            if name == f"{W}p":
                paragraph = Paragraph(
                    len(paragraphs), in_table=tables > 0, in_text_box=boxes > 0, in_choice=choices > 0
                )
                paragraphs.append(paragraph)
                open_.append(paragraph)
            elif name == f"{W}tbl":
                tables += 1
            elif name == f"{W}txbxContent":
                boxes += 1
                if open_:
                    open_[0].text_box = True
            elif name == f"{_MC}Choice":
                choices += 1
            elif name in (f"{W}del", f"{W}moveFrom") and parent != f"{W}rPr":
                deleted += 1
            elif not open_:
                continue
            elif name == f"{W}pStyle" and parent == f"{W}pPr":
                open_[-1].style = event.attributes.get(f"{W}val")
            elif name == f"{W}outlineLvl" and parent == f"{W}pPr":
                open_[-1].direct_level = int(event.attributes.get(f"{W}val", "9"))
            elif name == f"{W}numId":
                open_[-1].numbered = event.attributes.get(f"{W}val", "0") != "0"
            elif name == f"{W}r":
                run_text, run_bold = [], False
            elif name == f"{W}b" and parent == f"{W}rPr":
                run_bold = event.attributes.get(f"{W}val", "1").lower() not in _FALSE
            elif choices == 0 and name in _PICTURES:
                open_[-1].pictures += 1
            elif choices == 0 and name == _MATH:
                open_[-1].math = True
        elif event.kind == "end":
            name = stack.pop()
            if name == f"{W}p" and open_:
                open_.pop()
            elif name == f"{W}tbl":
                tables -= 1
            elif name == f"{W}txbxContent":
                boxes -= 1
            elif name == f"{_MC}Choice":
                choices -= 1
            elif name in (f"{W}del", f"{W}moveFrom") and (not stack or stack[-1] != f"{W}rPr"):
                deleted -= 1
            elif name == f"{W}r" and open_ and choices == 0 and deleted == 0 and "".join(run_text).strip():
                open_[-1].runs += 1
                open_[-1].bold_runs += run_bold
        elif event.kind == "text" and open_ and stack:
            if stack[-1] == f"{W}t" and choices == 0:
                if deleted:
                    open_[-1].deleted_text += event.text
                else:
                    open_[-1].text += event.text
                    run_text.append(event.text)
            elif stack[-1] == f"{W}delText":
                open_[-1].deleted_text += event.text
    return paragraphs


@dataclass
class Finding:
    title: str
    impact: str
    counts: Counter[str] = field(default_factory=Counter)
    examples: list[str] = field(default_factory=list)

    def add(self, document: str, paragraph: Paragraph | None, note: str = "") -> None:
        self.counts[document] += 1
        if len(self.examples) < EXAMPLES:
            where = f"{document} ¶{paragraph.index}" if paragraph else document
            text = f" {excerpt(paragraph.text)}" if paragraph and paragraph.text.strip() else ""
            self.examples.append(f"`{where}`{text}{f' ({note})' if note else ''}")


def excerpt(text: str, width: int = 70) -> str:
    text = " ".join(text.split()).replace("`", "'").replace("|", "\\|")
    return f"“{text[:width]}{'…' if len(text) > width else ''}”"


def walk(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[int, ParsedBlock]]:
    out: list[tuple[int, ParsedBlock]] = []
    for block in blocks:
        out.append((depth, block))
        out.extend(walk(block.children, depth + 1))
    return out


FINDINGS = [
    (
        "titles",
        "Section titles have no field",
        "A section's heading text exists only in its heading paragraph; the model has no title or content.",
    ),
    (
        "doc_title",
        "Document titles are not sections",
        "The title is a `body` block (Title-like style, no outline level); there is no document title field.",
    ),
    (
        "visual_headings",
        "Possible visual-only headings",
        "Short, fully bold `body` paragraphs that look like headings but have no outline level, so "
        "they start no section. Heuristic: direct bold only, under 100 characters, no final full "
        "stop.",
    ),
    (
        "table_headings",
        "Headings inside tables",
        "The whole table is one `table` block, so these headings start no section.",
    ),
    (
        "box_headings",
        "Headings inside text boxes",
        "Text boxes belong to their anchor paragraph; headings in them start no section.",
    ),
    (
        "empty_headings",
        "Empty or picture-only headings",
        "Still sections, which own the content that follows; a picture in a heading is not an `image` block.",
    ),
    (
        "skipped_levels",
        "Skipped heading levels",
        "Nested directly under the nearest shallower section; the missing level is not represented.",
    ),
    (
        "numbered_headings",
        "Headings with generated numbering",
        "Word's numbers (e.g. “2.3”) come from numbering definitions; they are not in the document text.",
    ),
    (
        "inline_pictures",
        "Pictures inside text paragraphs",
        "The paragraph is a `body` block; the picture is not an `image` block.",
    ),
    (
        "multi_pictures",
        "Several pictures in one picture-only paragraph",
        "One `image` block for all of them.",
    ),
    (
        "table_pictures",
        "Pictures inside tables",
        "Part of the `table` block, not `image` blocks.",
    ),
    (
        "text_boxes",
        "Text boxes",
        "Their content belongs to the anchoring paragraph's block; the box is not a separate block.",
    ),
    (
        "equations",
        "Equations",
        "Typed `body`; there is no equation type.",
    ),
    (
        "style_lists",
        "Paragraphs in list styles without direct numbering",
        "Numbering defined by a style is not resolved, so these are separate `body` blocks rather than one list.",
    ),
    (
        "code",
        "Code",
        "No DOCX content maps to `code`: Word has no code semantics, and styles are not matched by "
        "name. Paragraphs in code-like styles are `body`.",
    ),
    (
        "toc",
        "Tables of contents",
        "Grouped as one `contents` block per TOC field or contents control.",
    ),
    (
        "footnotes",
        "Footnotes and endnotes",
        "One top-level `furniture` block each, after the content; the link from the reference is lost.",
    ),
    (
        "headers_footers",
        "Headers and footers",
        "One `furniture` block per non-empty part (first-page, even and per-section variants are "
        "separate parts), after the notes.",
    ),
    (
        "comments",
        "Comments",
        "Not extracted.",
    ),
    (
        "choice",
        "Paragraphs only in skipped `mc:Choice` branches",
        "`mc:Fallback` is used; content that exists only in a Choice is not extracted.",
    ),
    (
        "tracked",
        "Tracked deletions",
        "Read as accepted: deleted text is ignored.",
    ),
    (
        "charts",
        "Charts",
        "No chart drawings in the corpus, so the `chart` mapping is untested on real documents.",
    ),
    (
        "metadata",
        "Document metadata",
        "Core properties (title, author) are not extracted: `metadata` is empty.",
    ),
]


def main() -> None:
    parser = DocxParser()
    manifest = {entry["id"]: entry for entry in json.loads((CORPUS / "manifest.json").read_text())}
    findings = {key: Finding(title, impact) for key, title, impact in FINDINGS}
    summary_rows, coverage_rows = [], []
    totals: Counter[str] = Counter()
    TREES.mkdir(parents=True, exist_ok=True)

    for path in sorted((CORPUS / "files").glob("*.docx")):
        name = path.stem
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[name]["sha256"], name
        parsed = parser.parse(path.open("rb"))
        flat = walk(parsed.blocks)
        types = Counter(block.type.value for _, block in flat)
        totals.update(types)

        with path.open("rb") as file, DocxPackage(file) as package:
            part = package.document_part
            paragraphs = read_paragraphs(list(package.iter_xml(part)))
            styles_part = package.related_part(STYLES)
            styles = DocxStyles.from_events(package.iter_xml(styles_part)) if styles_part else DocxStyles.none()
            comments_part = package.related_part(COMMENTS_REL)
            comments = (
                sum(1 for e in package.iter_xml(comments_part) if e.kind == "start" and e.name == f"{W}comment")
                if comments_part
                else 0
            )
            try:
                core = [e for e in package.iter_xml("docProps/core.xml")]
                core_title = "".join(
                    e.text for i, e in enumerate(core) if e.kind == "text" and i and core[i - 1].name.endswith("}title")
                )
            except Exception:
                core_title = ""

        # Coverage of the main document: every paragraph inside some block's range.
        covered: set[int] = set()
        for _, block in flat:
            loc = block.source_location
            if loc["part"] == part:
                end = loc["heading_paragraph"] if block.type is BlockType.SECTION else loc["end_paragraph"]
                covered.update(range(loc["start_paragraph"], end + 1))
        kinds: Counter[str] = Counter()
        unexplained: list[Paragraph] = []
        for paragraph in paragraphs:
            if paragraph.index in covered:
                continue
            if paragraph.in_choice:
                kinds["in a skipped mc:Choice"] += 1
            elif paragraph.text.strip() or paragraph.pictures or paragraph.math:
                kinds["has content (unexplained)"] += 1
                unexplained.append(paragraph)
            elif paragraph.deleted_text.strip():
                kinds["deleted text only"] += 1
            else:
                kinds["empty"] += 1
        coverage_rows.append(
            f"- **{name}**: {len(paragraphs) - len(covered & {p.index for p in paragraphs}):,} "
            f"of {len(paragraphs):,} paragraphs outside blocks: "
            + ", ".join(f"{kind} {count:,}" for kind, count in kinds.most_common())
            + "".join(f"; e.g. ¶{p.index} {excerpt(p.text)}" for p in unexplained[:2])
        )

        # Findings from the paragraphs.
        last_level = -1
        image_blocks = {b.source_location["start_paragraph"] for _, b in flat if b.type is BlockType.IMAGE}
        body_blocks = {
            b.source_location["start_paragraph"]
            for _, b in flat
            if b.type is BlockType.BODY
            and b.source_location["part"] == part
            and b.source_location["start_paragraph"] == b.source_location["end_paragraph"]
        }
        for paragraph in paragraphs:
            if paragraph.in_choice:
                if paragraph.text.strip():
                    findings["choice"].add(name, paragraph)
                continue
            heading = styles.outline_level(paragraph.style, paragraph.direct_level)
            label = styles.names.get(paragraph.style or "", paragraph.style or "")
            if paragraph.deleted_text.strip():
                findings["tracked"].add(name, paragraph)
            if heading is not None and paragraph.in_table:
                findings["table_headings"].add(name, paragraph, label)
            elif heading is not None and paragraph.in_text_box:
                findings["box_headings"].add(name, paragraph, label)
            elif heading is not None:
                findings["titles"].add(name, paragraph, label)
                if not paragraph.text.strip():
                    findings["empty_headings"].add(
                        name, paragraph, f"{paragraph.pictures} picture(s)" if paragraph.pictures else "empty"
                    )
                if last_level >= 0 and heading > last_level + 1:
                    findings["skipped_levels"].add(name, paragraph, f"level {last_level + 1} → {heading + 1}")
                if paragraph.numbered:
                    findings["numbered_headings"].add(name, paragraph)
                last_level = heading
            if paragraph.text_box:
                findings["text_boxes"].add(name, paragraph, "anchored in a table" if paragraph.in_table else "")
            if paragraph.in_table or paragraph.in_text_box:
                if paragraph.in_table and paragraph.pictures:
                    findings["table_pictures"].add(name, paragraph)
                continue
            if heading is None and re.search(r"title|^shortt", label, re.IGNORECASE):
                findings["doc_title"].add(name, paragraph, label)
            if heading is None and re.search(r"code|source|preformat|verbatim|console|macro", label, re.IGNORECASE):
                findings["code"].add(name, paragraph, label)
            if (
                heading is None
                and re.search(r"list", label, re.IGNORECASE)
                and not paragraph.numbered
                and paragraph.text.strip()
            ):
                findings["style_lists"].add(name, paragraph, label)
            if paragraph.pictures and paragraph.text.strip():
                findings["inline_pictures"].add(name, paragraph)
            if paragraph.pictures > 1 and paragraph.index in image_blocks:
                findings["multi_pictures"].add(name, paragraph, f"{paragraph.pictures} pictures")
            if paragraph.math:
                findings["equations"].add(name, paragraph)
            text = paragraph.text.strip()
            if (
                paragraph.index in body_blocks
                and paragraph.runs
                and paragraph.bold_runs == paragraph.runs
                and len(text) < 100
                and not text.endswith((".", ":", ";"))
            ):
                findings["visual_headings"].add(name, paragraph)

        for _, block in flat:
            loc = block.source_location
            if block.type is BlockType.CONTENTS:
                span = f"¶{loc['start_paragraph']}-{loc['end_paragraph']}"
                findings["toc"].add(name, paragraphs[loc["start_paragraph"]], span)
            elif block.type is BlockType.FURNITURE:
                if "note_id" in loc:
                    findings["footnotes"].add(name, None, f"{loc['part'].rsplit('/', 1)[-1]} note {loc['note_id']}")
                else:
                    findings["headers_footers"].add(name, None, loc["part"].rsplit("/", 1)[-1])
        for _ in range(comments):
            findings["comments"].add(name, None)
        findings["metadata"].add(name, None, f"core title {core_title!r}" if core_title else "no core title")
        if types.get("chart"):
            findings["charts"].add(name, None, f"{types['chart']} chart blocks")

        depth = max((d for d, _ in flat), default=-1) + 1
        summary_rows.append(
            f"| {name} | {manifest[name]['title'][:46]} | {len(paragraphs):,} | {len(flat):,} | "
            + " | ".join(f"{types.get(t.value, 0):,}" for t in BlockType)
            + f" | {depth} | {kinds['has content (unexplained)']} |"
        )

        texts = {p.index: p for p in paragraphs}
        tree = [
            f"# {name}: extracted blocks",
            "",
            f"*{manifest[name]['title']}* ({manifest[name]['publisher']}).",
            "",
            "Each line: `type [part ¶start-end]` and the text of the block's first paragraph",
            "(for sections, the heading). Positions are the order among siblings.",
            "",
            "```text",
        ]
        for depth_, block in flat:
            loc = block.source_location
            short = loc["part"].rsplit("/", 1)[-1]
            span = f"[{short} ¶{loc['start_paragraph']}-{loc['end_paragraph']}]"
            first = texts.get(loc["start_paragraph"]) if loc["part"] == part else None
            label = excerpt(first.text, 80) if first and first.text.strip() else ""
            if "note_id" in loc:
                label = f"note {loc['note_id']}"
            tree.append(f"{'  ' * depth_}{block.type.value:<9} {span:<28} {label}")
        tree.append("```")
        (TREES / f"{name}.md").write_text("\n".join(tree) + "\n", encoding="utf-8")

    header = " | ".join(t.value for t in BlockType)
    report = [
        "# DOCX block extraction: corpus inspection",
        "",
        "Generated by `eval/inspect_docx_blocks.py` from the 6 documents in `eval/corpus/docx`",
        "(each checked against its manifest SHA-256 first). Per-document block trees are in",
        "[`docx-blocks/`](docx-blocks/).",
        "",
        "## Summary",
        "",
        f"| Document | Title | Paragraphs | Blocks | {header} | Depth | Unexplained |",
        "|---|---|---:|---:|" + "---:|" * len(BlockType) + "---:|---:|",
        *summary_rows,
        f"| **Total** | | | **{sum(totals.values()):,}** | "
        + " | ".join(f"**{totals.get(t.value, 0):,}**" for t in BlockType)
        + " | | |",
        "",
        "*Paragraphs* counts every raw `w:p` in `word/document.xml`, including those in tables and text boxes.",
        "*Unexplained* counts paragraphs with content that no block covers; it should be 0.",
        "",
        "## Paragraph coverage",
        "",
        *coverage_rows,
        "",
        "## What the model cannot represent cleanly",
        "",
    ]
    for finding in findings.values():
        total = sum(finding.counts.values())
        if not total and finding.title not in ("Charts", "Code"):
            continue
        per_doc = ", ".join(f"{doc} {count:,}" for doc, count in sorted(finding.counts.items()))
        report += [
            f"### {finding.title}: {total:,}",
            "",
            finding.impact,
            "",
            *([f"Occurrences: {per_doc}.", ""] if per_doc else []),
            *[f"- {example}" for example in finding.examples],
            *([""] if finding.examples else []),
        ]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "docx-blocks-inspection.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / 'docx-blocks-inspection.md'} and {len(summary_rows)} trees in {TREES}")


if __name__ == "__main__":
    main()
