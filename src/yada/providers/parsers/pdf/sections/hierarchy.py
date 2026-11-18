"""The section hierarchy: headings nested by font size (frozen architecture, §4.5).

Research: ``extraction/hierarchy.py`` (with ``match.py`` for outline matching, information only).

- **Document order:** (source block, start offset of the heading's first unit). Ties keep
  whole-block headings first, then discovery order.
- **Size stack:** for each heading in order, pop while the top's size is <= its size; the
  parent is the top (or the root); push. Smaller is a child, equal a sibling, larger closes
  sections.
- **Structural ids** (1, 1.2, 2.1.1, ...) number the constructed tree, not the PDF's numbering.

Outline levels, numbering, emphasis and position are not used.
"""

from collections import defaultdict

from yada.providers.parsers.pdf.models import PdfOutlineEntry
from yada.providers.parsers.pdf.sections.discovery import normalise
from yada.providers.parsers.pdf.sections.models import Heading, OutlineMatch, Section


def build_hierarchy(headings: list[Heading], outline: tuple[PdfOutlineEntry, ...] | None) -> list[Section]:
    """Sections for ``headings``, in document order."""
    by_title: dict[str, list[OutlineMatch]] = defaultdict(list)
    for index, entry in enumerate(outline or ()):
        by_title[normalise(entry.title)].append(OutlineMatch(f"bm{index}", entry.title, entry.level, entry.page))
    ordered = sorted(headings, key=lambda h: (h.block, h.start, not h.whole_block))  # stable: discovery order

    parents: list[int | None] = []
    stack: list[int] = []
    for i, heading in enumerate(ordered):
        while stack and ordered[stack[-1]].size <= heading.size:
            stack.pop()
        parents.append(stack[-1] if stack else None)
        stack.append(i)
    children: dict[int | None, list[int]] = defaultdict(list)
    for i, parent in enumerate(parents):
        children[parent].append(i)
    ids: dict[int, str] = {}
    depths: dict[int, int] = {}
    pending: list[tuple[int | None, str, int]] = [(None, "", 1)]
    while pending:
        node, prefix, depth = pending.pop()
        for k, child in enumerate(children[node], start=1):
            ids[child] = f"{prefix}{k}"
            depths[child] = depth
            pending.append((child, f"{ids[child]}.", depth + 1))
    return [
        Section(
            heading=heading,
            order=i,
            structural_id=ids[i],
            parent=None if parents[i] is None else ids[parents[i]],  # type: ignore[index]
            depth=depths[i],
            children=tuple(ids[c] for c in children[i]),
            outline=tuple(by_title.get(heading.normalised_text, ())),
        )
        for i, heading in enumerate(ordered)
    ]


def hierarchy_failures(sections: list[Section] | tuple[Section, ...]) -> list[str]:
    """The hierarchy's guarantees, checked as the research checked them; empty when sound."""
    failures = []
    section_ids = [s.heading.section_id for s in sections]
    if len(set(section_ids)) != len(section_ids):
        failures.append("sections not each present exactly once")
    keys = [(s.heading.block, s.heading.start) for s in sections]
    if [s.order for s in sections] != list(range(len(sections))) or keys != sorted(keys):
        failures.append("document order not preserved")
    by_id = {s.structural_id: s for s in sections}
    if len(by_id) != len(sections):
        failures.append("structural ids not unique")
    for s in sections:
        parent = by_id.get(s.parent) if s.parent else None
        if s.parent and parent is None:
            failures.append(f"{s.structural_id}: parent missing")
            continue
        if parent and not parent.heading.size > s.heading.size:
            failures.append(f"{s.structural_id}: child not smaller than parent")
        if (parent is None and s.depth != 1) or (parent and s.depth != parent.depth + 1):
            failures.append(f"{s.structural_id}: depth inconsistent")
        if (parent is None and "." in s.structural_id) or (
            parent and s.structural_id.rsplit(".", 1)[0] != parent.structural_id
        ):
            failures.append(f"{s.structural_id}: identifier inconsistent with parent")
        if parent and parent.order >= s.order:
            failures.append(f"{s.structural_id}: parent does not precede child")
        seen: set[str] = set()
        ancestor = parent
        while ancestor is not None:
            if ancestor.structural_id in seen:
                failures.append(f"{s.structural_id}: cycle")
                break
            seen.add(ancestor.structural_id)
            if ancestor.heading.size == s.heading.size:
                failures.append(f"{s.structural_id}: equal-size ancestor {ancestor.structural_id}")
            ancestor = by_id.get(ancestor.parent) if ancestor.parent else None
    return failures
