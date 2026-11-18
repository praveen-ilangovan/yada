"""The guarantees of reconciliation, checked (the research's own validation, as one function).

- Every source block's text is rebuilt exactly from its parts, in order, with the separators
  recorded on splits: nothing lost, duplicated or changed, in the tagged and in the final blocks.
- Every part's slice of a reconciled block equals its slice of the source block.
- Every tagged block is in the final blocks exactly once, as itself or as a composite member,
  and a composite's text is its members' texts joined.
- Non-whitespace characters: source = tagged = final.
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence

from yada.providers.parsers.pdf.models import PdfSource
from yada.providers.parsers.pdf.reconciliation.models import (
    JOINER,
    CompositeBlock,
    FinalBlock,
    ReconciledLayout,
    SourcePart,
)


def reconciliation_failures(source: PdfSource, result: ReconciledLayout) -> list[str]:
    """Every broken guarantee, described; empty when the reconciliation is sound."""
    failures = _coverage(source, result, result.tagged.blocks, "tagged")
    failures += _coverage(source, result, result.blocks, "final")
    tagged = {t.id: t for t in result.tagged.blocks}
    seen: dict[str, int] = defaultdict(int)
    for block in result.blocks:
        if isinstance(block, CompositeBlock):
            texts = [tagged[m.tagged_block].text for m in block.members]
            if block.text != JOINER.join(text for text in texts if text):
                failures.append(f"{block.id}: text is not its members' texts joined")
            for member, text in zip(block.members, texts, strict=True):
                seen[member.tagged_block] += 1
                if block.text[member.text_offsets[0] : member.text_offsets[1]] != text:
                    failures.append(f"{block.id}: member {member.tagged_block} offsets are wrong")
        else:
            seen[block.id] += 1
            if tagged.get(block.id) != block:
                failures.append(f"{block.id}: changed in passing through")
    failures += [f"{t}: in the final blocks {seen[t]} times" for t in tagged if seen[t] != 1]
    expected = _non_whitespace(b.text for b in source.blocks)
    for name, blocks in (("tagged", result.tagged.blocks), ("final", result.blocks)):
        if (found := _non_whitespace(b.text for b in blocks)) != expected:
            failures.append(f"{name}: {found} non-whitespace characters, source has {expected}")
    return failures


def _coverage(source: PdfSource, result: ReconciledLayout, blocks: Sequence[FinalBlock], name: str) -> list[str]:
    separators = {s.block: [f.separator_after or "" for f in s.fragments] for s in result.tagged.splits}
    parts: dict[int, list[SourcePart]] = defaultdict(list)
    failures = []
    for block in blocks:
        for part in block.sources:
            text = source.blocks[part.block].text
            start, end = part.source_offsets or (0, len(text))
            if block.text[part.offsets[0] : part.offsets[1]] != text[start:end]:
                failures.append(f"{name} {block.id}: source block {part.block} text differs")
            parts[part.block].append(part)
    for original in source.blocks:
        number, text = original.block, original.text
        found = sorted(parts.get(number, []), key=lambda p: p.lines[0] if p.lines else 0)
        if not found:
            failures.append(f"{name}: source block {number} has no output")
            continue
        if len(found) > 1 and number not in separators:
            failures.append(f"{name}: source block {number} is duplicated")
        rebuilt, position = "", 0
        for k, part in enumerate(found):
            start, end = part.source_offsets or (0, len(text))
            if start != position:
                failures.append(f"{name}: source block {number} has a gap or overlap at {position}")
            rebuilt += text[start:end]
            position = end
            if number in separators and k < len(separators[number]):
                rebuilt += separators[number][k]
                position += len(separators[number][k])
        if rebuilt != text:
            failures.append(f"{name}: source block {number} is not reproduced exactly")
    return failures


def _non_whitespace(texts: Iterable[str]) -> int:
    return sum(sum(1 for c in text if not c.isspace()) for text in texts)
