"""Composite image, table and chart blocks (research ``composite_blocks.py``, rules C1-C8).

Post-processing of tagged blocks: nothing is re-extracted or re-tagged, and every tagged block
that is not part of a composite is passed through unchanged. Grouping sees every layout region,
including the regions without text (``TaggedLayout.unmatched_regions``), which add no members.

- **C1, roles.** A region labelled image, table or chart is a PRIMARY of that type. A
  ``figure_title`` whose text starts "Figure N" / "Fig. N" or "Table N" is a numbered CAPTION of
  kind figure or table; any other ``figure_title`` (including one without text) is a LABEL.
  Every other region is an obstacle. A region's text is its tagged blocks' text.
- **C2, adjacency.** Boxes on the same page are adjacent when vertically stacked with horizontal
  overlap >= 0.5 x the narrower width, a vertical gap <= 40 pt (overlap counts as <= 0), and no
  obstacle intersecting the strip between them. Side-by-side boxes are never adjacent.
- **C3, body grouping.** Primaries and labels are linked by adjacency, smallest gap first, with
  union-find; numbered captions are obstacles here. A link that would put two primary types in
  one group is refused and recorded. A group with a primary is a BODY.
- **C4, caption candidates.** A figure caption may attach to an image or chart body, a table
  caption to a table body, when adjacent to one of its regions (obstacles: every region outside
  that body and the caption). Each candidate is above or below the caption.
- **C5, caption side.** A caption with candidates on one side only is unambiguous. Per caption
  kind, if every unambiguous caption is on the same side of its body, that side is the document
  convention. A caption with candidates on both sides takes the convention; without one it stays
  unresolved.
- **C6.** Several candidates on the chosen side attach together only when they share one type
  and lie side by side; otherwise the caption stays unresolved. A body claimed by two captions
  keeps neither.
- **C7.** A body with its caption becomes one composite of the body's type when it holds at least
  two tagged blocks; a single-block body without a caption stays the original tagged block.
- **C8.** Composite text: member texts in position order (text-less members contribute nothing),
  joined with ``JOINER``. Box: the union of member regions and sources. Position: the first
  member's.

Region ids (``p<page>r<index>``) are compared as strings where the research did (tie-breaks
among links of equal gap), so decisions match it exactly.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

from yada.providers.parsers.pdf.layout.models import LayoutRegion
from yada.providers.parsers.pdf.models import Box
from yada.providers.parsers.pdf.reconciliation.association import rounded
from yada.providers.parsers.pdf.reconciliation.models import (
    JOINER,
    CompositeBlock,
    CompositeMember,
    CompositeRegion,
    FinalBlock,
    Flag,
    ReconciledLayout,
    SourcePart,
    TaggedBlock,
    TaggedLayout,
    region_id,
)

MAX_GAP = 40.0  # pt
MIN_HORIZONTAL_OVERLAP = 0.5  # of the narrower width
PRIMARY = ("image", "table", "chart")
CAPTION_PATTERNS = {"figure": re.compile(r"^\s*(Figure|Fig\.)\s*\d+"), "table": re.compile(r"^\s*Table\s*\d+")}
COMPATIBLE = {"figure": ("image", "chart"), "table": ("table",)}
PREFIX = {"image": "ia", "table": "ta", "chart": "ca"}

Record = dict[str, Any]


def _index(rid: str) -> int:
    return int(rid.split("r")[1])


def _intersects(r: list[float] | Box, box: Box) -> bool:
    return r[0] < box[2] and box[0] < r[2] and r[1] < box[3] and box[1] < r[3]


def adjacency(a: Box, b: Box, obstacles: list[tuple[str, Box]]) -> tuple[bool, Record, list[str]]:
    """C2: ``(adjacent, measurements, reasons when not)``."""
    narrow = min(a[2] - a[0], b[2] - b[0])
    overlap = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) / narrow if narrow > 0 else 0.0
    gap = max(a[1], b[1]) - min(a[3], b[3])
    strip = [max(a[0], b[0]), min(a[3], b[3]), min(a[2], b[2]), max(a[1], b[1])]
    between = [name for name, box in obstacles if gap > 0 and overlap > 0 and _intersects(strip, box)]
    why = []
    if overlap < MIN_HORIZONTAL_OVERLAP:
        why.append(f"horizontal overlap {overlap:.2f} < {MIN_HORIZONTAL_OVERLAP}")
    if gap > MAX_GAP:
        why.append(f"gap {gap:.1f} pt > {MAX_GAP}")
    if between:
        why.append("obstacle between: " + ", ".join(between))
    return not why, {"gap_pt": round(gap, 1), "h_overlap": round(overlap, 3)}, why


def group_composites(tagged: TaggedLayout) -> ReconciledLayout:
    """Group tagged blocks into composite image, table and chart blocks."""
    blocks = tagged.blocks
    by_id = {t.id: t for t in blocks}
    regions: dict[str, LayoutRegion] = {}
    region_blocks: dict[str, list[str]] = defaultdict(list)
    for t in blocks:
        if t.region is not None:  # unclassified blocks are never grouped
            regions[region_id(t.region)] = t.region
            region_blocks[region_id(t.region)].append(t.id)
    for region in tagged.unmatched_regions:
        regions[region_id(region)] = region
    text = {r: JOINER.join(by_id[i].text for i in region_blocks[r] if by_id[i].text) for r in regions}
    box: Callable[[str], Box] = lambda r: rounded(regions[r].bbox)  # noqa: E731
    page: Callable[[str], int] = lambda r: regions[r].page  # noqa: E731

    # C1 roles
    roles: dict[str, str | None] = {}
    caption_kind: dict[str, str] = {}
    for r, region in regions.items():
        if region.label in PRIMARY:
            roles[r] = region.label
        elif region.label == "figure_title":
            kind = next((k for k, rx in CAPTION_PATTERNS.items() if rx.match(text[r])), None)
            roles[r] = "caption" if kind else "label"
            if kind:
                caption_kind[r] = kind
        else:
            roles[r] = None
    by_page: dict[int, list[str]] = defaultdict(list)
    for r in sorted(regions, key=lambda r: (page(r), _index(r))):
        by_page[page(r)].append(r)

    def obstacles(on: int, exclude: set[str]) -> list[tuple[str, Box]]:
        return [(f"{o} ({regions[o].label})", box(o)) for o in by_page[on] if o not in exclude]

    # C3 body grouping
    nodes = [r for p in sorted(by_page) for r in by_page[p] if roles[r] in PRIMARY or roles[r] == "label"]
    node_set = set(nodes)
    links: list[Record] = []
    near: list[Record] = []
    side: list[Record] = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1 :]:
            if page(a) != page(b):
                continue
            ok, measured, why = adjacency(box(a), box(b), obstacles(page(a), node_set))
            record = {"a": a, "b": b, **measured}
            if ok:
                links.append(record)
            elif measured["h_overlap"] > 0 and measured["gap_pt"] <= 2 * MAX_GAP:
                near.append({**record, "not_linked_because": why})
            elif measured["h_overlap"] == 0 and roles[a] in PRIMARY and roles[b] in PRIMARY:
                A, B = box(a), box(b)
                vertical = max(0.0, min(A[3], B[3]) - max(A[1], B[1]))
                h_gap = max(A[0], B[0]) - min(A[2], B[2])
                if vertical >= 0.5 * min(A[3] - A[1], B[3] - B[1]) and h_gap <= MAX_GAP:
                    side.append({"a": a, "b": b, "h_gap_pt": round(h_gap, 1)})
    parent = {n: n for n in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    primary_types: dict[str, set[str]] = {n: {str(roles[n])} if roles[n] in PRIMARY else set() for n in nodes}
    applied: list[Record] = []
    refused: list[Record] = []
    for link in sorted(links, key=lambda k: (page(k["a"]), k["gap_pt"], k["a"], k["b"])):
        ra, rb = find(link["a"]), find(link["b"])
        if ra == rb:
            applied.append({**link, "redundant": True})
            continue
        if len(primary_types[ra] | primary_types[rb]) > 1:
            refused.append(
                {**link, "reason": f"would mix primary types {sorted(primary_types[ra] | primary_types[rb])}"}
            )
            continue
        parent[rb] = ra
        primary_types[ra] |= primary_types.pop(rb)
        applied.append(link)
    groups: dict[str, list[str]] = defaultdict(list)
    for n in nodes:
        groups[find(n)].append(n)
    bodies: dict[str, Record] = {}
    for members in groups.values():
        members = sorted(members, key=_index)
        types = {roles[r] for r in members if roles[r] in PRIMARY}
        if types:
            bodies[members[0]] = {"regions": members, "type": types.pop(), "page": page(members[0])}
    loose_labels = [r for g in groups.values() if not any(roles[x] in PRIMARY for x in g) for r in g]

    # C4 caption candidates
    captions = [r for p in sorted(by_page) for r in by_page[p] if roles[r] == "caption"]
    candidates: dict[str, dict[str, list[Record]]] = {}
    for c in captions:
        above: list[Record] = []
        below: list[Record] = []
        for key, body in bodies.items():
            if body["page"] != page(c) or body["type"] not in COMPATIBLE[caption_kind[c]]:
                continue
            best: tuple[str, Record] | None = None
            for m in body["regions"]:
                ok, measured, why = adjacency(box(c), box(m), obstacles(body["page"], set(body["regions"]) | {c}))
                if ok and (best is None or measured["gap_pt"] < best[1]["gap_pt"]):
                    best = (m, measured)
                elif not ok and measured["h_overlap"] > 0 and measured["gap_pt"] <= 2 * MAX_GAP:
                    near.append({"a": c, "b": m, **measured, "not_linked_because": why, "step": "caption"})
            if best:
                entry = {"body": key, "via": best[0], **best[1]}
                (above if box(best[0])[1] < box(c)[1] else below).append(entry)
        candidates[c] = {"above": above, "below": below}

    # C5 convention
    sides: dict[str, Counter[str]] = defaultdict(Counter)
    for c, found in candidates.items():
        if bool(found["above"]) != bool(found["below"]):
            sides[caption_kind[c]]["caption_below_body" if found["above"] else "caption_above_body"] += 1
    convention = {k: (next(iter(v)) if len(v) == 1 else None) for k, v in sides.items()}

    # C5/C6 decisions
    decisions: dict[str, Record] = {}
    claims: dict[str, list[str]] = defaultdict(list)
    for c in captions:
        found, kind = candidates[c], caption_kind[c]
        decision: Record = {"caption": c, "kind": kind, "text": text[c][:80], "candidates": found}
        decisions[c] = decision
        if found["above"] and found["below"]:
            side_rule = convention.get(kind)
            if not side_rule:
                decision["unresolved"] = "candidates on both sides and no document convention"
                continue
            chosen = found["above"] if side_rule == "caption_below_body" else found["below"]
            decision["side"] = side_rule
            decision["resolved_by"] = (
                f"document convention for {kind} captions ({side_rule}, {sides[kind][side_rule]} unambiguous captions)"
            )
        elif found["above"] or found["below"]:
            chosen = found["above"] or found["below"]
            decision["side"] = "caption_below_body" if found["above"] else "caption_above_body"
            decision["resolved_by"] = "only one side has a candidate"
        else:
            decision["unresolved"] = "no adjacent compatible body"
            continue
        if len(chosen) > 1:
            chosen_bodies = [bodies[e["body"]] for e in chosen]
            ranges = [
                (min(box(r)[1] for r in b["regions"]), max(box(r)[3] for r in b["regions"])) for b in chosen_bodies
            ]
            row = all(min(x[1], y[1]) > max(x[0], y[0]) for i, x in enumerate(ranges) for y in ranges[i + 1 :])
            if len({b["type"] for b in chosen_bodies}) == 1 and row:
                decision["note"] = f"caption spans {len(chosen)} side-by-side bodies; attached to all of them (C6)"
            else:
                decision["unresolved"] = "several candidate bodies on the chosen side, not one side-by-side row"
                continue
        decision["bodies"] = [e["body"] for e in chosen]
        for e in chosen:
            claims[e["body"]].append(c)
    for key, claimants in claims.items():
        if len(claimants) > 1:
            for c in claimants:
                decisions[c]["unresolved"] = f"body {key} claimed by captions {claimants}"
                decisions[c].pop("bodies", None)

    # areas: bodies joined through a shared caption
    area_of = {k: k for k in bodies}
    area_caption: dict[str, str] = {}
    for c, decision in decisions.items():
        if "bodies" in decision:
            head = decision["bodies"][0]
            for k in decision["bodies"]:
                area_of[k] = head
            area_caption[head] = c
    areas: dict[str, list[str]] = defaultdict(list)
    for k in bodies:
        areas[area_of[k]].extend(bodies[k]["regions"])
    final: list[Record] = []
    for head, area_regions in areas.items():
        caption = area_caption.get(head)
        area_regions = sorted(area_regions + ([caption] if caption else []), key=_index)
        single = sum(len(region_blocks[r]) for r in area_regions) < 2
        final.append(
            {
                "regions": area_regions,
                "type": bodies[head]["type"],
                "page": bodies[head]["page"],
                "caption": None if single else caption,
                "single": single,
            }
        )
    final.sort(key=lambda a: (a["page"], _index(a["regions"][0])))
    singles = [a for a in final if a["single"]]

    # C7/C8 composites
    member_of: dict[str, str] = {}
    composites: list[CompositeBlock] = []
    sequence: Counter[str] = Counter()
    for area in final:
        if area["single"]:
            continue
        sequence[area["type"]] += 1
        composite_id = f"{PREFIX[area['type']]}{sequence[area['type']]:04d}"
        member_ids = sorted((m for r in area["regions"] for m in region_blocks[r]), key=lambda m: by_id[m].position)
        for member in member_ids:
            member_of[member] = composite_id
        composites.append(
            _composite(
                composite_id, area, member_ids, by_id, blocks, roles, regions, region_blocks, text, decisions, applied
            )
        )

    region_composite = {region_id(x.region): c.id for c in composites for x in c.regions}

    def same(a: str, b: str) -> bool:
        return region_composite.get(a) is not None and region_composite.get(a) == region_composite.get(b)

    final_blocks: list[FinalBlock] = [*composites, *(t for t in blocks if t.id not in member_of)]
    final_blocks.sort(key=lambda b: (b.position, b.id))
    unresolved = {
        "refused_links": refused,
        "near_misses": [{**n, "same_composite": same(n["a"], n["b"])} for n in near],
        "side_by_side_primaries_not_linked": [{**s, "same_composite": same(s["a"], s["b"])} for s in side],
        "unresolved_captions": [d for d in decisions.values() if "unresolved" in d],
        "labels_without_primary": [{"region": r, "text": text[r][:80]} for r in loose_labels],
        "single_block_bodies_without_caption": [{"regions": a["regions"], "type": a["type"]} for a in singles],
    }
    conventions = {k: {"sides": dict(v), "convention": convention[k]} for k, v in sides.items()}
    return ReconciledLayout(tagged, tuple(final_blocks), conventions, tuple(decisions[c] for c in captions), unresolved)


def _composite(
    composite_id: str,
    area: Record,
    member_ids: list[str],
    by_id: dict[str, TaggedBlock],
    blocks: tuple[TaggedBlock, ...],
    roles: dict[str, str | None],
    regions: dict[str, LayoutRegion],
    region_blocks: dict[str, list[str]],
    text: dict[str, str],
    decisions: dict[str, Record],
    applied: list[Record],
) -> CompositeBlock:
    area_regions: list[str] = area["regions"]
    joined, members, sources = "", [], []
    for i in member_ids:
        t = by_id[i]
        start = len(joined) + (len(JOINER) if joined and t.text else 0)
        if t.text:
            joined = joined + JOINER + t.text if joined else t.text
        rid = region_id(t.region) if t.region else ""
        members.append(
            CompositeMember(i, t.type, rid, str(roles[rid]), t.reading_order, (start, start + len(t.text)), t.flags)
        )
        for part in t.sources:
            sources.append(
                SourcePart(
                    part.block, part.page, part.page_block, part.lines, part.source_offsets, part.reading_order,
                    part.bbox, (start + part.offsets[0], start + part.offsets[1]), i, part.offsets,
                )
            )  # fmt: skip
    orders = [m.reading_order for m in members if m.reading_order]
    reading_order = (min(r[0] for r in orders), max(r[1] for r in orders)) if orders else None
    position = min(by_id[m.tagged_block].position for m in members if m.reading_order or not orders)
    page = area["page"]
    boxes = [rounded(regions[r].bbox) for r in area_regions] + [s.bbox for s in sources]
    bbox = rounded(
        (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    )
    caption: str | None = area["caption"]
    flags: list[Flag] = []
    if not caption:
        flags.append(Flag("no_numbered_caption"))
    elif "document convention" in decisions[caption].get("resolved_by", ""):
        decision = decisions[caption]
        others = [e["body"] for s in ("above", "below") for e in decision["candidates"][s]]
        flags.append(
            Flag(
                "caption_side_resolved_by_document_convention",
                {"caption": caption, "other_candidates": [b for b in others if b not in decision["bodies"]]},
            )
        )
    if reading_order:
        between = [
            t.id
            for t in blocks
            if t.page == page
            and t.id not in member_ids
            and t.reading_order
            and reading_order[0] < t.reading_order[0] < reading_order[1]
        ]
        if between:
            flags.append(Flag("members_not_consecutive", {"interleaved_tagged_blocks": between}))
    own = {s.block for s in sources}
    shared = sorted(own & {s.block for t in blocks if t.id not in member_ids for s in t.sources})
    if shared:
        flags.append(Flag("source_block_shared_with_other_content", {"blocks": shared}))
    empty = [r for r in area_regions if not text[r]]
    if empty:
        flags.append(Flag("regions_without_text", {"regions": empty}))
    return CompositeBlock(
        id=composite_id,
        position=position,
        type=area["type"],
        text=joined,
        page=page,
        bbox=bbox,
        reading_order=reading_order,
        sources=tuple(sources),
        flags=tuple(flags),
        members=tuple(members),
        regions=tuple(
            CompositeRegion(regions[r], str(roles[r]), tuple(region_blocks.get(r, ()))) for r in area_regions
        ),
        caption_region=caption,
        caption=text[caption] if caption else None,
        caption_tagged_blocks=tuple(region_blocks.get(caption, ())) if caption else (),
        caption_decision=decisions[caption] if caption else None,
        links=tuple(link for link in applied if link["a"] in area_regions),
    )
