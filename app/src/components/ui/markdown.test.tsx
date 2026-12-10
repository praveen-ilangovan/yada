import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

// The shared fixture (tests/fixtures/markdown-evidence): the backend checks the parser's lines for each block against
// the same expected file, so the renderer and the parser are held to one numbering and one set of block boundaries.
import raw from '../../../../tests/fixtures/markdown-evidence/document.md?raw'
import expected from '../../../../tests/fixtures/markdown-evidence/expected.json'

import { MarkdownContent } from './markdown'

// As the viewer's fetch decodes it: its byte-order mark dropped.
const document_ = raw.replace(/^\uFEFF/, '')

const marked = (container: HTMLElement) => [...container.querySelectorAll('[data-evidence]')]
const flat = (text: string | null) => (text ?? '').replace(/\s+/g, '')

describe('Markdown marked by source lines', () => {
  it.each(expected.blocks.map((block) => [block.type, block.lines.join('–'), block] as const))(
    'marks exactly the %s block on lines %s of the shared fixture, whole',
    (_type, _lines, block) => {
      const { container } = render(<MarkdownContent highlightLines={[block.lines]}>{document_}</MarkdownContent>)

      const found = marked(container)
      expect(found).toHaveLength(1)
      expect(flat(found[0].textContent)).toBe(flat(block.text)) // where the block begins and ends
    },
  )

  it('marks every range given, the outermost element only, and nothing without ranges', () => {
    const lists = expected.blocks.find((block) => block.lines[0] === 12)!
    const code = expected.blocks.find((block) => block.type === 'code')!
    const { container, rerender } = render(
      <MarkdownContent highlightLines={[lists.lines, code.lines]}>{document_}</MarkdownContent>,
    )

    expect(marked(container).map((element) => element.tagName)).toEqual(['UL', 'PRE']) // not the list's items
    rerender(<MarkdownContent>{document_}</MarkdownContent>)
    expect(marked(container)).toHaveLength(0)
  })
})

describe('Markdown kept together', () => {
  const RANGE = /S\d+\s*[-–]\s*S?\d+/

  it('keeps each match on one line, outside code, and leaves the text as written', () => {
    const text = 'Fell [S1–S4] and [S5, S9]; also S3-5.\n\n`S1-S2` and\n\n```\nS6-S7\n```'
    const { container } = render(<MarkdownContent keepTogether={RANGE}>{text}</MarkdownContent>)

    const kept = [...container.querySelectorAll('.whitespace-nowrap')].map((element) => element.textContent)
    expect(kept).toEqual(['S1–S4', 'S3-5']) // not inside inline code or a code block
    expect(container.querySelector('p')?.textContent).toBe('Fell [S1–S4] and [S5, S9]; also S3-5.')
  })

  it('keeps nothing together without a pattern', () => {
    const { container } = render(<MarkdownContent>{'Fell [S1–S4].'}</MarkdownContent>)
    expect(container.querySelector('.whitespace-nowrap')).toBeNull()
  })
})
