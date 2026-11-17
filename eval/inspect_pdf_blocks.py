"""Inspect PDF source extraction over the evaluation corpus (committed and local-only PDFs).

Runs ``PdfSourceExtractor`` on every PDF in ``eval/corpus/pdf`` and, when present,
``eval/corpus/pdf-local``, and writes:

- ``eval/reports/pdf-blocks-inspection.md``: a summary, the comparison with the
  ``yada_research`` extraction artefacts (when that repository is available), and
  observations about what the source layer contains;
- ``eval/reports/pdf-blocks/<document>.md``: every source block, page by page, with
  its id, native block number, bounding box, dominant size and style, and text.

Usage: ``uv run python eval/inspect_pdf_blocks.py``
"""

import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from yada.providers.parsers.pdf import PdfBlock, PdfSource, PdfSourceExtractor

EVAL = Path(__file__).resolve().parent
CORPORA = [EVAL / "corpus" / "pdf", EVAL / "corpus" / "pdf-local"]
REPORTS = EVAL / "reports"
TREES = REPORTS / "pdf-blocks"
RESEARCH = Path.home() / "playground/yada_research/scratch/native-mupdf/out_nm11"
EXAMPLES = 3
HYPHENATED = re.compile(r"[a-z]-$")
REPLACEMENT = re.compile("[�-]")  # replacement or private-use characters: unmapped glyphs
LIGATURES = re.compile("[ﬀ-ﬆ]")


@dataclass
class Finding:
    title: str
    impact: str
    counts: Counter[str] = field(default_factory=Counter)
    examples: list[str] = field(default_factory=list)

    def add(self, document: str, block: PdfBlock | None, note: str = "", amount: int = 1) -> None:
        self.counts[document] += amount
        if len(self.examples) < EXAMPLES:
            where = f"{document} p.{block.page + 1} #{block.block}" if block else document
            text = f" {excerpt(block.text)}" if block else ""
            self.examples.append(f"`{where}`{text}{f' ({note})' if note else ''}")


FINDINGS = {
    "no_text_pages": Finding(
        "Pages without text",
        "Pages with no text blocks: covers, figures, or scans without OCR. Their content is not in the source layer.",
    ),
    "images": Finding(
        "Image blocks",
        "Counted per page but not extracted: text painted inside images is absent from the source layer.",
    ),
    "invisible": Finding(
        "Invisible text (OCR layer)",
        "Characters rendered invisible, typically an OCR layer over a scan; font sizes there are unreliable.",
    ),
    "rotated": Finding(
        "Non-horizontal lines", "Lines whose direction is not left to right (rotated or vertical text)."
    ),
    "mixed_size": Finding(
        "Blocks mixing font sizes",
        "One native block holding text more than 25% apart in size, e.g. a heading and body text together.",
    ),
    "long": Finding("Very long blocks", "Native blocks over 400 words: several paragraphs or columns in one block."),
    "tiny": Finding("Tiny blocks", "Blocks of 3 characters or fewer: page numbers, list labels, stray glyphs."),
    "repeated": Finding(
        "Repeated text across pages",
        "Identical block text on at least a third of the pages: running headers, footers or page furniture.",
    ),
    "upward": Finding(
        "Reading order moving up the page",
        "A block starting well above the previous one on the same page: columns, sidebars, or content-stream order "
        "that differs from visual order. The order is kept as extracted.",
    ),
    "hyphenated": Finding(
        "Hyphenated line ends", "Lines ending in a letter and a hyphen; not repaired (no de-hyphenation)."
    ),
    "unmapped": Finding(
        "Unmapped glyphs",
        "Replacement or private-use characters: glyphs without a usable Unicode mapping; text is kept as extracted.",
    ),
    "ligatures": Finding(
        "Ligature characters", "Characters such as “ﬁ” kept as single code points (no normalisation)."
    ),
}


def excerpt(text: str, width: int = 70) -> str:
    text = " ".join(text.split()).replace("`", "'").replace("|", "\\|")
    return f"“{text[:width]}{'…' if len(text) > width else ''}”"


def dominant(block: PdfBlock) -> tuple[float, str]:
    sizes: Counter[float] = Counter()
    styles: Counter[str] = Counter()
    for line in block.lines:
        for span in line.spans:
            sizes[round(span.size, 1)] += span.chars
            flags = [name for name in ("bold", "italic", "mono") if getattr(span.style, name)]
            styles["+".join(flags) or "regular"] += span.chars
    return sizes.most_common(1)[0][0], styles.most_common(1)[0][0]


def research_comparison(name: str, source: PdfSource) -> str:
    reference = RESEARCH / name / "x1" / "blocks" / f"{name}-MuPDF-Merged-All.blocks.json"
    if not reference.exists():
        return "not available"
    blocks = json.loads(reference.read_text())["blocks"]
    same = len(blocks) == len(source.blocks) and all(
        (ours.page, ours.text, ours.lines_text, [round(v, 2) for v in ours.bbox])
        == (theirs["page"], theirs["text"], theirs["lines_text"], theirs["bbox"])
        for ours, theirs in zip(source.blocks, blocks, strict=False)
    )
    return "identical" if same else "DIFFERENT"


def inspect(name: str, title: str, local: bool, source: PdfSource, ms: float) -> str:
    blocks = source.blocks
    lines = [line for block in blocks for line in block.lines]
    spans = [span for line in lines for span in line.spans]
    chars = sum(span.chars for span in spans)

    for page in source.pages:
        if page.text_blocks == 0:
            FINDINGS["no_text_pages"].add(name, None, f"p.{page.number + 1}, {page.image_blocks} image block(s)")
        if page.image_blocks:
            FINDINGS["images"].counts[name] += page.image_blocks
    invisible = sum(span.chars for span in spans if span.style.render == "invisible")
    if invisible:
        FINDINGS["invisible"].add(name, None, f"{invisible:,} of {chars:,} characters", amount=invisible)
    texts: dict[str, set[int]] = defaultdict(set)
    previous: PdfBlock | None = None
    for block in blocks:
        sizes = {round(span.size, 1): None for line in block.lines for span in line.spans}
        if len(sizes) > 1 and max(sizes) / min(sizes) > 1.25:
            FINDINGS["mixed_size"].add(name, block, ", ".join(f"{size:g}" for size in sorted(sizes)))
        if len(block.text.split()) > 400:
            FINDINGS["long"].add(name, block, f"{len(block.text.split())} words")
        if len(block.text.strip()) <= 3:
            FINDINGS["tiny"].add(name, block)
        if any(line.direction != (1.0, 0.0) for line in block.lines):
            FINDINGS["rotated"].add(name, block)
        if previous is not None and previous.page == block.page and block.bbox[1] < previous.bbox[1] - 20:
            FINDINGS["upward"].add(name, block)
        hyphenated = sum(1 for line in block.lines if HYPHENATED.search(line.text))
        if hyphenated:
            FINDINGS["hyphenated"].add(name, block, f"{hyphenated} line(s)", amount=hyphenated)
        if REPLACEMENT.search(block.text):
            FINDINGS["unmapped"].add(name, block, amount=len(REPLACEMENT.findall(block.text)))
        if LIGATURES.search(block.text):
            FINDINGS["ligatures"].add(name, block, amount=len(LIGATURES.findall(block.text)))
        texts[" ".join(block.text.split())].add(block.page)
        previous = block
    pages = len(source.pages)
    repeated = {text: on for text, on in texts.items() if pages >= 6 and len(on) >= pages / 3 and text}
    for text, on in sorted(repeated.items(), key=lambda item: -len(item[1])):
        first = next(block for block in blocks if " ".join(block.text.split()) == text)
        FINDINGS["repeated"].add(name, first, f"on {len(on)} of {pages} pages")

    tree = [
        f"# {name}: PDF source blocks",
        "",
        f"*{title}*. SHA-256 `{source.sha256}`, PyMuPDF {source.pymupdf_version}.",
        "",
        "Each line: `#block (native block) [x0, y0, x1, y1] dominant size and style` and the block's text.",
        "Coordinates are PDF points from the top left of the page. Blocks are in extraction order.",
        "",
    ]
    by_page: dict[int, list[PdfBlock]] = defaultdict(list)
    for block in blocks:
        by_page[block.page].append(block)
    for page in source.pages:
        label = f", label {page.label!r}" if page.label else ""
        tree += [
            f"## Page {page.number + 1}{label}",
            "",
            f"{page.width:g} x {page.height:g} pt, rotation {page.rotation}, "
            f"{page.text_blocks} text block(s), {page.image_blocks} image block(s).",
            "",
        ]
        if by_page[page.number]:
            tree.append("```text")
            for block in by_page[page.number]:
                size, style = dominant(block)
                box = ", ".join(f"{value:.1f}" for value in block.bbox)
                tree.append(
                    f"#{block.block:<5} ({block.page_block:>3}) [{box}] {size:g} {style:<11} {excerpt(block.text, 90)}"
                )
            tree += ["```", ""]
    (TREES / f"{name}.md").write_text("\n".join(tree) + "\n", encoding="utf-8")

    outline = "absent" if source.outline is None else f"{len(source.outline)}"
    reference = source.catalogue[0] if source.catalogue else None
    body = f"{reference.style.size:g} pt {reference.family}" if reference else "—"
    no_text = sum(1 for page in source.pages if page.text_blocks == 0)
    images = sum(page.image_blocks for page in source.pages)
    labels = sum(1 for page in source.pages if page.label)
    return (
        f"| {name}{' (local)' if local else ''} | {title[:40]} | {pages} | {no_text} | {labels} | {len(blocks):,} | "
        f"{len(lines):,} | {len(spans):,} | {chars:,} | {images} | {outline} | {len(source.catalogue)} | {body} | "
        f"{'yes' if source.repaired else 'no'} | {len(source.warnings)} | "
        f"{research_comparison(name, source)} | {ms:,.0f} |"
    )


def main() -> None:
    TREES.mkdir(parents=True, exist_ok=True)
    rows = []
    for corpus in CORPORA:
        manifest_path = corpus / "manifest.json"
        if not manifest_path.exists():
            continue
        for entry in json.loads(manifest_path.read_text()):
            path = corpus / "files" / entry["filename"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], path
            name = entry.get("research_filename", entry["filename"]).removesuffix(".pdf")
            started = time.perf_counter()
            with path.open("rb") as file:
                source = PdfSourceExtractor().extract(file)
            elapsed = 1000 * (time.perf_counter() - started)
            rows.append(inspect(name, entry["title"], corpus.name == "pdf-local", source, elapsed))

    report = [
        "# PDF source extraction: corpus inspection",
        "",
        "Generated by `eval/inspect_pdf_blocks.py` from `eval/corpus/pdf` and the local-only `eval/corpus/pdf-local`",
        "(each file checked against its manifest SHA-256). Per-document block listings are in",
        "[`pdf-blocks/`](pdf-blocks/). These are PyMuPDF source blocks, not canonical YADA blocks.",
        "",
        "## Summary",
        "",
        "| Document | Title | Pages | No text | Labelled | Blocks | Lines | Spans | Characters | Images | Outline "
        "| Styles | Body style | Repaired | Warnings | Research | ms |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---:|",
        *rows,
        "",
        "*Characters* are non-whitespace characters in spans. *Labelled* counts pages with a page label.",
        "*Body style* is the catalogue's most frequent style. *Repaired* and *Warnings* come from MuPDF.",
        "*Research* compares every block's page, text, lines",
        "and box (rounded to 0.01 pt) with the `yada_research` extraction artefacts (`out_nm11/<doc>/x1`).",
        "",
        "## Observations",
        "",
    ]
    for finding in FINDINGS.values():
        total = sum(finding.counts.values())
        if not total:
            continue
        per_doc = ", ".join(f"{doc} {count:,}" for doc, count in sorted(finding.counts.items()))
        report += [
            f"### {finding.title}: {total:,}",
            "",
            finding.impact,
            "",
            f"Occurrences: {per_doc}.",
            "",
            *[f"- {example}" for example in finding.examples],
            *([""] if finding.examples else []),
        ]
    (REPORTS / "pdf-blocks-inspection.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / 'pdf-blocks-inspection.md'} and {len(rows)} block listings in {TREES}")


if __name__ == "__main__":
    main()
