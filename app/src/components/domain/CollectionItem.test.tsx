import type { Collection, Document } from '@yada/core'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { CollectionItem } from './CollectionItem'

function collection(count: number): Collection {
  return { id: 'c1', name: 'Treaties', created_at: '2026-12-02T10:00:00Z', document_count: count, is_default: false }
}

function documents(names: string[]): Document[] {
  return names.map((name, index) => ({
    id: `d${index}`,
    name,
    file_type: name.split('.').pop() as Document['file_type'],
    created_at: '2026-12-02T10:00:00Z',
    processing: { status: 'ready' },
  }))
}

const items = () => screen.queryAllByRole('listitem')

describe('CollectionItem', () => {
  it('says an empty collection has no documents, in one line', () => {
    render(<CollectionItem collection={collection(0)} />)

    expect(screen.getByText('(0)')).toBeInTheDocument()
    expect(screen.getByText('No documents yet')).toBeInTheDocument()
    expect(items()).toHaveLength(0)
  })

  it('previews its first four documents and says how many more there are', () => {
    const preview = documents(['a.pdf', 'b.docx', 'c.md', 'd.pdf'])
    render(<CollectionItem collection={collection(9)} preview={preview} />)

    expect(items().map((item) => item.textContent)).toEqual(['PDFa.pdf', 'DOCXb.docx', 'MDc.md', 'PDFd.pdf'])
    expect(screen.getByText('and 5 more')).toBeInTheDocument()
  })

  it('previews all of a small collection, with nothing more to say', () => {
    render(<CollectionItem collection={collection(2)} preview={documents(['a.pdf', 'b.pdf'])} />)

    expect(items()).toHaveLength(2)
    expect(screen.queryByText(/more$/)).not.toBeInTheDocument()
  })

  it('keeps the preview’s room until its documents are read', () => {
    const { container } = render(<CollectionItem collection={collection(9)} />)

    // Four empty lines, hidden from assistive technology: nothing is announced until there is something to say.
    const lines = [...container.querySelectorAll('li')]
    expect(lines).toHaveLength(4)
    expect(lines.every((line) => line.textContent === '' && line.getAttribute('aria-hidden') === 'true')).toBe(true)
    expect(items()).toHaveLength(0)
    expect(screen.getByText('and 5 more')).toBeInTheDocument()
  })

  it('opens from its name', async () => {
    const onOpen = vi.fn()
    render(<CollectionItem collection={collection(1)} preview={documents(['a.pdf'])} onOpen={onOpen} />)

    await userEvent.click(screen.getByRole('button', { name: 'Treaties' }))

    expect(onOpen).toHaveBeenCalledWith(collection(1))
  })
})
