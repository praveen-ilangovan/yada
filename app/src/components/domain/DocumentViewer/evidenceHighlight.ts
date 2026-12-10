// How the evidence viewer marks a source's blocks, the same in every renderer: the marked elements carry
// `data-evidence`, which a renderer's container styles with EVIDENCE_HIGHLIGHT (provisional: the highlight's look is
// for the visual design round). And, for a DOCX rendered from its marked copy, which elements a block's paragraphs are.

/** The container's classes that show marked elements: a muted background and an outline (tokens only). */
export const EVIDENCE_HIGHLIGHT =
  '[&_[data-evidence]]:rounded-sm [&_[data-evidence]]:bg-muted [&_[data-evidence]]:outline-2 [&_[data-evidence]]:outline-offset-4 [&_[data-evidence]]:outline-foreground'

/** The same marks on a document's own page (a PDF, printed dark on light): a pale yellow wash multiplied onto the page,
 * so the text under it keeps its own darkness and stays legible, and a thin amber outline; functional colours
 * (`evidence`), not the palette's. The marks are the recorded regions, unchanged. */
export const PAGE_EVIDENCE_HIGHLIGHT =
  '[&_[data-evidence]]:rounded-xs [&_[data-evidence]]:bg-evidence [&_[data-evidence]]:mix-blend-multiply [&_[data-evidence]]:outline-1 [&_[data-evidence]]:outline-offset-1 [&_[data-evidence]]:outline-evidence-outline'

/** A block's paragraphs in a DOCX's marked copy (as the evidence viewer is given them). */
export interface MarkedRange {
  type: string
  first: number
  last: number
}

/**
 * Marks, in a DOCX rendered from its marked copy (paragraph k holding the element `<marker>k`), the elements that show
 * each range, and returns them in document order; any earlier marks are cleared. A range runs from the first of its
 * paragraphs that is rendered to the next rendered paragraph after its last (or the end of the document). A table
 * block is its table, the one holding its first paragraph; any other block is every paragraph wholly within its range
 * (the outermost: a paragraph the renderer split across pages is two, both marked). A range none of whose paragraphs
 * is rendered marks nothing.
 */
export function markParagraphs(root: HTMLElement, marker: string, ranges: readonly MarkedRange[]): Element[] {
  for (const marked of root.querySelectorAll('[data-evidence]')) marked.removeAttribute('data-evidence')
  if (!/^\w+$/.test(marker)) return []
  // The rendered markers, in document order, with the paragraphs they mark.
  const markers = [...root.querySelectorAll(`[id^="${marker}"]`)]
    .map((element) => ({ element, index: Number(element.id.slice(marker.length)) }))
    .filter(({ index }) => Number.isInteger(index))
  const paragraphs = [...root.querySelectorAll('p')]
  for (const range of ranges) {
    const start = markers.find(({ index }) => index >= range.first && index <= range.last)
    if (!start) continue
    const startAt = markers.indexOf(start)
    const end = markers.slice(startAt + 1).find(({ index }) => index > range.last)
    if (range.type === 'table') {
      start.element.closest('table')?.setAttribute('data-evidence', '')
      continue
    }
    for (const paragraph of paragraphs) {
      const from = paragraph.contains(start.element) || follows(start.element, paragraph)
      const to = !end || (follows(paragraph, end.element) && !paragraph.contains(end.element))
      if (from && to && !paragraph.parentElement?.closest('[data-evidence]')) {
        paragraph.setAttribute('data-evidence', '')
      }
    }
  }
  return [...root.querySelectorAll('[data-evidence]')]
}

/** Whether `later` comes after `earlier` in the document, and is not inside it. */
function follows(earlier: Node, later: Node): boolean {
  return Boolean(earlier.compareDocumentPosition(later) & Node.DOCUMENT_POSITION_FOLLOWING) && !earlier.contains(later)
}
