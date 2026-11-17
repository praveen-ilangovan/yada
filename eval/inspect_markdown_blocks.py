"""Inspect Markdown block extraction over the evaluation corpus.

Runs ``MarkdownParser`` on every corpus document and writes:

- ``eval/reports/markdown-blocks-inspection.md``: a summary, line coverage, and the
  constructs YADA's block model cannot represent cleanly, with examples;
- ``eval/reports/markdown-blocks/<document>.md``: each document's block tree.

Usage: ``uv run python eval/inspect_markdown_blocks.py``
"""

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from markdown_it.tree import SyntaxTreeNode

from yada.models import BlockType
from yada.parsers import ParsedBlock
from yada.providers.parsers.markdown import MarkdownParser

EVAL = Path(__file__).resolve().parent
CORPUS = EVAL / "corpus" / "markdown"
REPORTS = EVAL / "reports"
TREES = REPORTS / "markdown-blocks"
EXAMPLES = 3


@dataclass
class Finding:
    title: str
    impact: str
    counts: Counter[str] = field(default_factory=Counter)
    examples: list[str] = field(default_factory=list)

    def add(self, document: str, line: int | None, source: list[str], note: str = "") -> None:
        self.counts[document] += 1
        if len(self.examples) < EXAMPLES:
            where = f"{document}:{line}" if line else document
            text = excerpt(source, line) if line else ""
            self.examples.append(f"`{where}` {text}{f' ({note})' if note else ''}")


def excerpt(source: list[str], line: int | None, width: int = 70) -> str:
    if not line or line > len(source):
        return ""
    text = source[line - 1].strip().replace("`", "'").replace("|", "\\|")
    return f"“{text[:width]}{'…' if len(text) > width else ''}”"


def walk(blocks: list[ParsedBlock], depth: int = 0) -> list[tuple[int, ParsedBlock]]:
    out: list[tuple[int, ParsedBlock]] = []
    for block in blocks:
        out.append((depth, block))
        out.extend(walk(block.children, depth + 1))
    return out


def start(node: SyntaxTreeNode) -> int | None:
    return node.map[0] + 1 if node.map else None


def main() -> None:
    parser = MarkdownParser()
    markdown = parser._markdown  # same configuration as the parser, for scanning the syntax tree
    manifest = {entry["id"]: entry for entry in json.loads((CORPUS / "manifest.json").read_text())}

    findings = {
        key: Finding(title, impact)
        for key, title, impact in [
            (
                "titles",
                "Section titles have no field",
                "A section's heading text exists only as source lines "
                "(`start_line`..`heading_end_line`); the model has no title or content.",
            ),
            (
                "inline_images",
                "Images inside text paragraphs",
                "The paragraph is a `body` block; the image is not an `image` block, so it is invisible as an image.",
            ),
            (
                "multi_images",
                "Several images in one image-only paragraph",
                "Becomes one `image` block (e.g. a row of badges); individual images are not separate blocks.",
            ),
            (
                "html_images",
                "HTML `<img>` blocks",
                "Raw HTML is `body`, so these images are not `image` blocks.",
            ),
            (
                "html_headings",
                "HTML headings (`<h1>`-`<h6>`)",
                "Raw HTML, so they do not start sections; the hierarchy misses them.",
            ),
            (
                "html_comments",
                "HTML comments",
                "Skipped as non-content. Some carry metadata (e.g. Node.js `<!-- YAML -->` history blocks).",
            ),
            (
                "html_other",
                "Other raw HTML blocks",
                "Kept as `body`; markup, `<details>`, `<p align>` wrappers etc. are not interpreted.",
            ),
            (
                "rules",
                "Thematic breaks (`---`, `***`)",
                "Skipped; a visual divider has no block type.",
            ),
            (
                "flattened",
                "Lists, blockquotes or tables containing code, tables, images or headings",
                "The whole list/blockquote is one `body` block, so the code/table/image inside is not typed.",
            ),
            (
                "footnotes",
                "Footnote definitions",
                "Become top-level `furniture` blocks at the end; the link from the reference to the note is lost.",
            ),
            (
                "indented_code",
                "Indented code blocks",
                "Typed `code`; in MkDocs documents indented text is often an admonition body, not code.",
            ),
            (
                "admonitions",
                "MkDocs / PyMdown admonitions (`!!!`, `???`, `/// note`)",
                "Not Markdown: markers like `/// note` become `body` text and the admonition is not one unit "
                "(with `!!!`, the indented content becomes `code`).",
            ),
            (
                "toml_front_matter",
                "TOML front matter (`+++`)",
                "Not recognised as metadata: it becomes `body` blocks, and `metadata` is empty.",
            ),
            (
                "directives",
                "Template / preprocessor directives (`{% … %}`, `{{#…}}`)",
                "Kept as literal text in `body`/`code`; their expansion is unknown.",
            ),
            (
                "heading_attributes",
                "Heading attribute lists (`{ #id }`)",
                "Kept as part of the heading line, so they would appear in a title.",
            ),
            (
                "skipped_levels",
                "Skipped heading levels (e.g. `###` under `#`)",
                "Nested directly under the nearest shallower section; the missing level is not represented.",
            ),
            (
                "charts",
                "Charts",
                "Chart detection (Vega, Chart.js, Mermaid pie/XY) found none: the corpus has no "
                "chart fences, so the `chart` mapping is untested on real documents.",
            ),
            (
                "diagrams",
                "Mermaid diagrams that are not charts",
                "Typed `code`; there is no diagram block type.",
            ),
        ]
    }

    summary_rows = []
    totals: Counter[str] = Counter()
    uncovered_report: dict[str, dict[str, list[int]]] = {}
    TREES.mkdir(parents=True, exist_ok=True)

    for path in sorted((CORPUS / "files").glob("*.md")):
        name = path.stem
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
        source = re.split(r"\r\n|\r|\n", text)
        parsed = parser.parse(path.open("rb"))
        flat = walk(parsed.blocks)
        types = Counter(block.type.value for _, block in flat)
        totals.update(types)
        depth = max((d for d, _ in flat), default=-1) + 1

        # Coverage: every non-blank line should fall inside a non-section block or a heading.
        covered: set[int] = set()
        for _, block in flat:
            loc = block.source_location
            if not loc:
                continue
            end = loc["heading_end_line"] if block.type is BlockType.SECTION else loc["end_line"]
            covered.update(range(loc["start_line"], end + 1))
        tokens = markdown.parse(text)
        if tokens and tokens[0].type == "front_matter" and tokens[0].map:
            covered.update(range(1, tokens[0].map[1] + 1))
        uncovered = [n for n, line in enumerate(source, 1) if line.strip() and n not in covered]

        root = SyntaxTreeNode(tokens)
        skipped: dict[int, str] = {}  # line -> why no block covers it
        for node in root.children:
            if node.map and node.type in ("html_block", "hr"):
                kind = "thematic break" if node.type == "hr" else "HTML comment"
                skipped.update(dict.fromkeys(range(node.map[0] + 1, node.map[1] + 1), kind))
        kinds: dict[str, list[int]] = defaultdict(list)
        for n in uncovered:
            if n in skipped:
                kinds[skipped[n]].append(n)
            elif re.match(r"\s{0,3}\[[^\]]+\]:\s*\S", source[n - 1]):
                kinds["link reference definition"].append(n)
            else:
                kinds["unexplained"].append(n)
        uncovered_report[name] = kinds

        last_level = 0
        for node in root.children:
            line = start(node)
            if node.type == "heading":
                findings["titles"].add(name, line, source)
                level = int(node.tag[1])
                if last_level and level > last_level + 1:
                    findings["skipped_levels"].add(name, line, source, f"h{last_level} → h{level}")
                last_level = level
                if re.search(r"\{\s*[#.][^}]*\}\s*$", node.children[0].content):
                    findings["heading_attributes"].add(name, line, source)
            elif node.type == "paragraph":
                inline = node.children[0]
                images = [n for n in inline.walk() if n.type == "image"]
                image_block = any(
                    b.type is BlockType.IMAGE and b.source_location.get("start_line") == line for _, b in flat
                )
                if images and not image_block:
                    findings["inline_images"].add(name, line, source)
                elif len(images) > 1:
                    findings["multi_images"].add(name, line, source, f"{len(images)} images")
                content = inline.content
                if content.lstrip().startswith(("!!!", "???", "/// ")):
                    findings["admonitions"].add(name, line, source)
                if re.search(r"\{%.*?%\}|\{\{#", content):
                    findings["directives"].add(name, line, source)
            elif node.type == "html_block":
                content = node.content
                if re.fullmatch(r"\s*<!--.*?-->\s*", content, re.DOTALL):
                    findings["html_comments"].add(name, line, source)
                elif re.search(r"<h[1-6][\s>]", content, re.IGNORECASE):
                    findings["html_headings"].add(name, line, source)
                elif re.search(r"<img\b", content, re.IGNORECASE):
                    findings["html_images"].add(name, line, source)
                else:
                    findings["html_other"].add(name, line, source)
            elif node.type == "hr":
                findings["rules"].add(name, line, source)
            elif node.type in ("bullet_list", "ordered_list", "blockquote", "table"):
                inner = {n.type for n in node.walk() if n is not node} & {
                    "fence",
                    "code_block",
                    "table",
                    "image",
                    "heading",
                }
                if inner:
                    findings["flattened"].add(name, line, source, ", ".join(sorted(inner)))
            elif node.type == "footnote_block":
                for footnote in node.children:
                    first = next((n for n in footnote.walk() if n.map), None)
                    findings["footnotes"].add(name, start(first) if first else None, source)
            elif node.type == "code_block":
                findings["indented_code"].add(name, line, source)
            elif node.type == "fence" and node.info.split()[:1] == ["mermaid"]:
                is_chart = any(
                    b.type is BlockType.CHART and b.source_location.get("start_line") == line for _, b in flat
                )
                if not is_chart:
                    findings["diagrams"].add(name, line, source)
            if node.type == "fence" and re.search(r"\{\{#|\{%", node.content):
                findings["directives"].add(name, line, source, "inside code")
        if source and source[0].strip() == "+++":
            findings["toml_front_matter"].add(name, 1, source)
        if types.get("chart"):
            findings["charts"].add(name, None, source, f"{types['chart']} chart blocks")

        summary_rows.append(
            f"| {name} | {manifest[name]['notes'].split(':')[0].split('(')[0].strip()[:48]} | {len(source):,} | "
            f"{len(flat):,} | "
            + " | ".join(str(types.get(t.value, 0)) for t in BlockType)
            + f" | {depth} | {len(uncovered)} |"
        )

        tree_lines = [
            f"# {name}: extracted blocks",
            "",
            f"Source: `{manifest[name]['original_path']}` from {manifest[name]['repository']}.  ",
            f"Metadata: `{json.dumps(parsed.metadata, default=str)[:300]}`",
            "",
            "Each line: `type [start-end]` and the first source line. Positions are the order among siblings.",
            "",
            "```text",
        ]
        for depth_, block in flat:
            loc = block.source_location
            span = f"[{loc.get('start_line', '?')}-{loc.get('end_line', '?')}]"
            first = excerpt(source, loc.get("start_line"), 80)
            tree_lines.append(f"{'  ' * depth_}{block.type.value:<7} {span:<13} {first}")
        tree_lines.append("```")
        (TREES / f"{name}.md").write_text("\n".join(tree_lines) + "\n", encoding="utf-8")

    report = [
        "# Markdown block extraction: corpus inspection",
        "",
        "Generated by `eval/inspect_markdown_blocks.py` from the 8 documents in `eval/corpus/markdown`.",
        "Per-document block trees are in [`markdown-blocks/`](markdown-blocks/).",
        "",
        "## Summary",
        "",
        "| Document | Kind | Lines | Blocks | "
        + " | ".join(t.value for t in BlockType)
        + " | Depth | Uncovered lines |",
        "|---|---|---:|---:|" + "---:|" * len(BlockType) + "---:|---:|",
        *summary_rows,
        f"| **Total** | | | **{sum(totals.values()):,}** | "
        + " | ".join(f"**{totals.get(t.value, 0):,}**" for t in BlockType)
        + " | | |",
        "",
        "*Depth* is the deepest nesting of blocks. *Uncovered lines* are non-blank source lines inside no block",
        "(and not a heading or front matter): content the blocks do not account for.",
        "",
        "## Uncovered lines",
        "",
    ]
    for name, kinds in uncovered_report.items():
        if not kinds:
            continue
        source = re.split(r"\r\n|\r|\n", (CORPUS / "files" / f"{name}.md").read_bytes().decode("utf-8-sig"))
        parts = [
            f"{kind}: {len(numbers)} (e.g. line {numbers[0]} {excerpt(source, numbers[0], 50)})"
            for kind, numbers in kinds.items()
        ]
        report.append(f"- **{name}**: {sum(map(len, kinds.values()))} lines. " + "; ".join(parts))
    report += ["", "## What the model cannot represent cleanly", ""]
    for finding in findings.values():
        total = sum(finding.counts.values())
        if not total and finding.title != "Charts":
            continue
        per_doc = ", ".join(f"{doc} {count}" for doc, count in sorted(finding.counts.items()))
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
    (REPORTS / "markdown-blocks-inspection.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS / 'markdown-blocks-inspection.md'} and {len(uncovered_report)} trees in {TREES}")


if __name__ == "__main__":
    main()
