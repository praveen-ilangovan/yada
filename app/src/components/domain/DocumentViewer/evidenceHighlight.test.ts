import { describe, expect, it } from 'vitest'

import { markParagraphs } from './evidenceHighlight'

/** A rendered DOCX as docx-preview lays one out: pages (sections), each paragraph holding its bookmark element. */
function rendered(html: string): HTMLElement {
  const root = document.createElement('div')
  root.innerHTML = html
  return root
}
const p = (k: number | null, text: string) => `<p>${k === null ? '' : `<span id="_yada_p_${k}"></span>`}${text}</p>`
const texts = (elements: Element[]) => elements.map((element) => `${element.tagName}:${element.textContent}`)

const DOCUMENT = rendered(
  '<section>' +
    p(0, 'Heading') +
    p(1, 'Intro') +
    p(2, 'Item one') +
    p(3, 'Item two') +
    '<table><tr><td>' + p(4, 'Cell A') + '</td><td>' + p(5, 'Cell B') + '</td></tr></table>' +
    p(6, 'Split, first page') +
  '</section><section>' +
    p(null, 'split, second page') + // the renderer's continuation of paragraph 6: no bookmark of its own
    p(8, 'After') + // paragraph 7 sits in a skipped branch: not rendered
    p(9, 'Last') +
  '</section>',
)

describe('marking a DOCX block by its paragraphs', () => {
  it.each([
    ['one paragraph', { type: 'body', first: 1, last: 1 }, ['P:Intro']],
    ['a list of paragraphs', { type: 'body', first: 2, last: 3 }, ['P:Item one', 'P:Item two']],
    ['a table, as its table', { type: 'table', first: 4, last: 5 }, ['TABLE:Cell ACell B']],
    ['a paragraph split across pages, both parts', { type: 'body', first: 6, last: 6 }, ['P:Split, first page', 'P:split, second page']],
    ['a range whose first paragraph is not rendered, from the next', { type: 'body', first: 7, last: 8 }, ['P:After']],
    ['the last block, to the end of the document', { type: 'body', first: 9, last: 9 }, ['P:Last']],
    ['a range none of whose paragraphs is rendered: nothing', { type: 'body', first: 7, last: 7 }, []],
  ])('marks %s', (_what, range, expected) => {
    expect(texts(markParagraphs(DOCUMENT, '_yada_p_', [range]))).toEqual(expected)
  })

  it('marks several blocks, in document order, clearing earlier marks', () => {
    markParagraphs(DOCUMENT, '_yada_p_', [{ type: 'body', first: 9, last: 9 }])

    const marked = markParagraphs(DOCUMENT, '_yada_p_', [
      { type: 'body', first: 1, last: 1 },
      { type: 'section', first: 0, last: 0 },
    ])

    expect(texts(marked)).toEqual(['P:Heading', 'P:Intro'])
  })

  it('finds paragraphs only by the marker it is given', () => {
    expect(markParagraphs(DOCUMENT, '_yada1_p_', [{ type: 'body', first: 1, last: 1 }])).toEqual([])
    expect(markParagraphs(DOCUMENT, 'x"]', [{ type: 'body', first: 1, last: 1 }])).toEqual([])
  })
})
