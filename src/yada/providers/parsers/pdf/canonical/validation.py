"""The canonical tree's guarantees, checked against the reconciled layout and the E+ sections."""

from collections import Counter
from collections.abc import Iterator, Sequence
from itertools import pairwise

from yada.models import BlockType
from yada.providers.parsers.pdf.canonical.build import FURNITURE_LABELS, TITLE_LABELS, name
from yada.providers.parsers.pdf.canonical.models import CanonicalNode, PdfDocumentTree
from yada.providers.parsers.pdf.models import PdfSource
from yada.providers.parsers.pdf.reconciliation import ReconciledLayout
from yada.providers.parsers.pdf.sections import PdfSections

_EXAMPLES = 5


def walk(
    nodes: tuple[CanonicalNode, ...] | list[CanonicalNode],
) -> Iterator[tuple[CanonicalNode, CanonicalNode | None]]:
    """Every node with its parent, in document (pre-)order."""
    pending: list[tuple[CanonicalNode, CanonicalNode | None]] = [(n, None) for n in reversed(nodes)]
    while pending:
        node, parent = pending.pop()
        yield node, parent
        pending.extend((child, node) for child in reversed(node.children))


def tree_failures(
    source: PdfSource, reconciled: ReconciledLayout, sections: PdfSections, tree: PdfDocumentTree
) -> list[str]:
    """Broken guarantees; empty when the tree is sound.

    1. Every non-whitespace source character of a non-furniture final block is in exactly one
       node; furniture characters are in none.
    2. The sections are E+'s, one node each, with E+'s headings, parents and document order;
       only sections have children.
    3. Nodes with text are in reading order, and each content node belongs to the last
       section before it (top level before the first).
    4. Every text-less visual block that is not furniture is in the tree exactly once; nothing
       in the tree is furniture.
    """
    failures: list[str] = []
    nodes = list(walk(tree.blocks))

    expected: set[tuple[int, int]] = set()
    furniture: set[tuple[int, int]] = set()
    for final in reconciled.blocks:
        for part in final.sources:
            text = source.blocks[part.block].text
            start, end = part.source_offsets or (0, len(text))
            chars = {(part.block, i) for i in range(start, end) if not text[i].isspace()}
            (furniture if final.type in FURNITURE_LABELS else expected).update(chars)
    covered: Counter[tuple[int, int]] = Counter()
    for node, _ in nodes:
        for p in node.parts:
            text = source.blocks[p.block].text
            covered.update((p.block, i) for i in range(p.start, p.end) if not text[i].isspace())
    _report(failures, "characters in more than one node", sorted(c for c, n in covered.items() if n > 1))
    _report(failures, "characters in no node", sorted(expected - set(covered)))
    _report(failures, "furniture characters in the tree", sorted(furniture & set(covered)))

    section_nodes = [(node, parent) for node, parent in nodes if node.section is not None]
    if [n.section for n, _ in section_nodes] != list(sections.sections):
        failures.append("sections are not E+'s, once each, in document order")
    for node, parent in section_nodes:
        s = node.section
        assert s is not None
        units = [(u.block, u.start, u.end) for u in s.heading.units]
        if [(p.block, p.start, p.end) for p in node.parts] != units:
            failures.append(f"section {s.structural_id}: parts differ from its heading")
        if (parent.section.structural_id if parent and parent.section else None) != s.parent:
            failures.append(f"section {s.structural_id}: parent differs from E+")
        if node.type is not BlockType.SECTION:
            failures.append(f"section {s.structural_id}: type {node.type}")
    _report(failures, "content nodes with children", [name(n) for n, _ in nodes if n.section is None and n.children])

    keys = [node.key for node, _ in nodes if node.key is not None]
    _report(failures, "nodes out of reading order", [b for a, b in pairwise(keys) if b <= a])
    current: CanonicalNode | None = None
    misplaced = []
    for node, parent in nodes:
        if node.section is not None:
            current = node
        elif parent is not current:
            misplaced.append(name(node))
    _report(failures, "content nodes not in the last section before them", misplaced)

    textless = Counter(n.final_block for n, _ in nodes if not n.parts)
    wanted = Counter(f.id for f in reconciled.blocks if not f.sources and f.type not in FURNITURE_LABELS | TITLE_LABELS)
    if textless != wanted:
        failures.append(f"text-less visual blocks: {dict(wanted - textless)} missing, {dict(textless - wanted)} extra")
    _report(failures, "furniture in the tree", [name(n) for n, _ in nodes if n.label in FURNITURE_LABELS])
    _report(failures, "furniture-typed nodes", [name(n) for n, _ in nodes if n.type is BlockType.FURNITURE])
    return failures


def _report(failures: list[str], what: str, found: Sequence[object]) -> None:
    if found:
        failures.append(f"{what}: {len(found)} (e.g. {', '.join(map(str, found[:_EXAMPLES]))})")
