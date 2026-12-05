"""GitHub Flavored Markdown with optional YAML front matter.

GFM is markdown-it's ``gfm-like`` preset (CommonMark, tables, strikethrough,
autolinks, raw HTML) plus task lists and footnotes. Front matter is a leading
``---``-fenced YAML mapping, loaded safely (plain data only, no Python objects) and
best-effort (ADR 0015): front matter that is not valid YAML, or not a mapping, is not
metadata (``{}``), and never makes parsing fail. Either way it is not content.
"""

from typing import Any, BinaryIO, ClassVar

import yaml
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin

from yada.models import BlockType
from yada.parsers import ParsedDocument, ParseError, library_versions
from yada.progress import Progress, no_progress
from yada.providers.parsers.markdown.blocks import extract_blocks

RULES_VERSION = "0.1"
"""The version of the rules this parser maps Markdown to blocks and locations by (``blocks``), recorded with every
document it parses (ADR 0016); bumped whenever what it writes changes."""

_LIBRARIES = ("markdown-it-py", "mdit-py-plugins", "PyYAML")


class MarkdownParser:
    """Parses UTF-8 GFM documents into blocks (see ``blocks`` for the mapping)."""

    retrievable: ClassVar[frozenset[BlockType]] = frozenset(
        {BlockType.SECTION, BlockType.BODY, BlockType.TABLE, BlockType.CODE, BlockType.CHART, BlockType.FURNITURE}
    )
    """Each is exactly its source lines (a section: its heading's). Not ``image``: the file holds
    only the image's reference, not the image."""

    def __init__(self) -> None:
        self._markdown = MarkdownIt("gfm-like").use(front_matter_plugin).use(tasklists_plugin).use(footnote_plugin)

    def parse(self, stream: BinaryIO, progress: Progress = no_progress) -> ParsedDocument:  # quick: no stages
        try:
            text = stream.read().decode("utf-8-sig")  # tolerate a byte-order mark
        except UnicodeDecodeError as error:
            raise ParseError(f"Markdown must be UTF-8: {error}") from error
        tokens = self._markdown.parse(text)
        metadata: dict[str, Any] = {}
        if tokens and tokens[0].type == "front_matter":
            metadata = _load_front_matter(tokens.pop(0).content)
        provenance = {"parser": "markdown", "rules": RULES_VERSION, "libraries": library_versions(*_LIBRARIES)}
        return ParsedDocument(
            metadata=metadata, blocks=extract_blocks(SyntaxTreeNode(tokens), text), provenance=provenance
        )


def _load_front_matter(source: str) -> dict[str, Any]:
    """The front matter's YAML mapping, its values as YAML loads them (a date is a ``date``), or ``{}`` if it is not
    one or cannot be loaded."""
    try:
        data = yaml.safe_load(source)
    except Exception:  # best-effort (ADR 0015): YAML errors, and e.g. RecursionError on very deep nesting
        return {}
    return data if isinstance(data, dict) else {}
