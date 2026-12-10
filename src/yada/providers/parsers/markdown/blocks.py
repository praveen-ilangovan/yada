"""Turning a Markdown syntax tree into YADA's canonical blocks.

Mapping:

- A heading starts a ``section`` that contains everything up to the next heading
  of the same or a higher level; deeper headings nest inside it. Skipped levels
  (``#`` then ``###``) nest directly. Content before the first heading is top-level.
- Each paragraph is a ``body`` block, except a paragraph made only of images
  (optionally linked), which is an ``image`` block.
- Each complete list (with its nested lists) and each blockquote is one ``body`` block.
- A GFM table is a ``table`` block.
- A fenced or indented code block is a ``code`` block, unless its language marks it
  as a chart (Vega, Vega-Lite, Chart.js, or a Mermaid pie / XY / quadrant chart).
- Raw HTML is a ``body`` block, except an HTML comment, which is not content.
- Thematic breaks are not content. Footnote definitions are ``furniture``: top-level
  blocks after the document's other blocks (where markdown-it places them), in the
  order they are written.

Source locations are 1-based, inclusive line ranges in the original file
(front matter included), without trailing blank lines: ``{"start_line": 3, "end_line": 5}``.
A section also records ``heading_end_line``; its range ends with its last block.
"""

import re
from typing import Any

from markdown_it.tree import SyntaxTreeNode

from yada.models import Block, BlockType
from yada.parsers import ParsedBlock

_CHART_LANGUAGES = {"vega", "vega-lite", "chart", "chartjs"}
_MERMAID_CHARTS = {"pie", "xychart-beta", "xychart", "quadrantchart"}
_HTML_COMMENT = re.compile(r"\s*<!--.*?-->\s*", re.DOTALL)
_LINE_BREAKS = {"softbreak", "hardbreak"}
_LINE_ENDING = re.compile(r"\r\n|\r|\n")


def extract_blocks(root: SyntaxTreeNode, text: str) -> list[ParsedBlock]:
    """The blocks of a parsed Markdown document (its ``root`` node and source ``text``), in document order."""
    source = _LINE_ENDING.split(text)  # the line endings markdown-it recognises, unlike str.splitlines

    def lines(token_map: tuple[int, int] | None) -> dict[str, Any]:
        return _lines(token_map, source)

    blocks: list[ParsedBlock] = []
    footnotes: list[ParsedBlock] = []
    open_sections: list[tuple[int, ParsedBlock]] = []  # (heading level, section), outermost first

    for node in root.children:
        if node.type == "heading":
            level = int(node.tag[1])
            while open_sections and open_sections[-1][0] >= level:
                open_sections.pop()
            location = lines(node.map)
            section = ParsedBlock(BlockType.SECTION, {**location, "heading_end_line": location.get("end_line")})
            (open_sections[-1][1].children if open_sections else blocks).append(section)
            open_sections.append((level, section))
        elif node.type == "footnote_block":
            footnotes.extend(ParsedBlock(BlockType.FURNITURE, _span(footnote, source)) for footnote in node.children)
        elif (block_type := _block_type(node)) is not None:
            block = ParsedBlock(block_type, lines(node.map))
            (open_sections[-1][1].children if open_sections else blocks).append(block)

    # markdown-it lists footnotes in reference order; keep the order they are written in.
    blocks.extend(sorted(footnotes, key=lambda block: block.source_location.get("start_line", 0)))
    for block in blocks:
        _extend_sections(block)
    return blocks


def _block_type(node: SyntaxTreeNode) -> BlockType | None:
    match node.type:
        case "paragraph":
            return BlockType.IMAGE if _only_images(node) else BlockType.BODY
        case "bullet_list" | "ordered_list" | "blockquote":
            return BlockType.BODY
        case "table":
            return BlockType.TABLE
        case "fence":
            return BlockType.CHART if _is_chart(node.info, node.content) else BlockType.CODE
        case "code_block":
            return BlockType.CODE
        case "html_block":
            return None if _HTML_COMMENT.fullmatch(node.content) else BlockType.BODY
        case "hr":
            return None
        case _:
            return BlockType.BODY


def _only_images(paragraph: SyntaxTreeNode) -> bool:
    """Whether the paragraph holds only images (possibly linked), separated by whitespace."""
    found = False
    for node in paragraph.children[0].children:  # the paragraph's inline content
        if _is_image(node):
            found = True
        elif not (node.type in _LINE_BREAKS or (node.type == "text" and not node.content.strip())):
            return False
    return found


def _is_image(node: SyntaxTreeNode) -> bool:
    """An image, or a link wrapping only images (e.g. a badge)."""
    if node.type == "link":
        return bool(node.children) and all(child.type == "image" for child in node.children)
    return node.type == "image"


def _is_chart(info: str, content: str) -> bool:
    language = info.split()[0].lower() if info.strip() else ""
    if language in _CHART_LANGUAGES:
        return True
    if language == "mermaid":
        first_word = content.split(maxsplit=1)[0].lower() if content.strip() else ""
        return first_word in _MERMAID_CHARTS
    return False


def _lines(token_map: tuple[int, int] | None, source: list[str]) -> dict[str, Any]:
    """markdown-it's 0-based, end-exclusive line map as a 1-based, inclusive range.

    markdown-it includes a list's trailing blank line; ranges here end at the last non-blank line.
    """
    if token_map is None:
        return {}
    start, end = token_map
    while end > start + 1 and not source[end - 1].strip():
        end -= 1
    return {"start_line": start + 1, "end_line": end}


def _span(node: SyntaxTreeNode, source: list[str]) -> dict[str, Any]:
    """The line range covered by a node's descendants (for nodes, like footnotes, that have none of their own)."""
    ranges = [_lines(child.map, source) for child in node.walk() if child.map is not None]
    if not ranges:
        return {}
    return {"start_line": min(r["start_line"] for r in ranges), "end_line": max(r["end_line"] for r in ranges)}


def _extend_sections(block: ParsedBlock) -> None:
    """Make each section's range end with its last descendant."""
    for child in block.children:
        _extend_sections(child)
    if block.type is BlockType.SECTION and block.children:
        ends = [child.source_location.get("end_line", 0) for child in block.children]
        block.source_location["end_line"] = max([block.source_location.get("end_line", 0), *ends])


def evidence_lines(block: Block) -> tuple[int, int] | None:
    """The source lines that show ``block`` as evidence (1-based, inclusive): a section's heading alone (its range runs
    on to its last block), any other block's whole range; ``None`` when its location has no lines."""
    location = block.source_location
    first = location.get("start_line")
    last = location.get("heading_end_line" if block.type is BlockType.SECTION else "end_line")
    return (first, last) if isinstance(first, int) and isinstance(last, int) else None
