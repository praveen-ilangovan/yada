import type { Collection, Document, Processing } from '@yada/core'
import { focusManager } from '@tanstack/react-query'
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, pageFor, requests } from '@/test/api'
import { scrollToEnd } from '@/test/intersection'
import { renderApp } from '@/test/render'

function document(id: string, processing: Processing = { status: 'ready' }): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

function collection(id: string, documentCount: number): Collection {
  return { id, name: `Collection ${id}`, created_at: '2026-12-02T10:00:00Z', document_count: documentCount, is_default: false }
}

/** A library the fake API serves: its documents and collections, read again on every request. */
function library(state: { documents: Document[]; collections: Collection[] }) {
  answer((request, url) => {
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
  return state
}

afterEach(() => {
  vi.useRealTimers()
})

describe('LibraryPage', () => {
  it('shows neither the welcome nor the library while the library is being read', async () => {
    answer(() => new Promise<Response>(() => {})) // the API never answers

    await renderApp()

    expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'true')
    expect(screen.queryByText("Discover what's in your documents.")).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Documents' })).not.toBeInTheDocument()
  })

  it('welcomes an empty library', async () => {
    library({ documents: [], collections: [] })

    await renderApp()

    expect(await screen.findByRole('heading', { name: "Discover what's in your documents." })).toBeInTheDocument()
  })

  it('shows the library when it has documents', async () => {
    library({ documents: [document('notes')], collections: [] })

    await renderApp()

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(screen.queryByText("Discover what's in your documents.")).not.toBeInTheDocument()
  })

  it('shows the library, not the welcome, when it has collections but no documents', async () => {
    library({ documents: [], collections: [collection('c1', 0)] })

    await renderApp()

    expect(await screen.findByText('Collection c1')).toBeInTheDocument()
    expect(screen.queryByText("Discover what's in your documents.")).not.toBeInTheDocument()
  })

  it('shows the collections above the documents, each with its action beside its heading', async () => {
    library({ documents: [document('notes')], collections: [collection('c1', 1)] })

    await renderApp()

    await screen.findByText('notes.md')
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual([
      'Collections (1)',
      'Documents (1)',
    ])
    const [collections, documents] = screen.getAllByRole('region')
    expect(within(collections).getByRole('button', { name: 'New collection' })).toBeInTheDocument()
    expect(within(collections).getByText('Collection c1')).toBeInTheDocument()
    expect(within(documents).getByRole('button', { name: 'Add document' })).toBeInTheDocument()
    expect(within(documents).getByText('notes.md')).toBeInTheDocument()
  })

  it('creates a collection from the revealed creator, lists it, and closes the creator', async () => {
    const state = library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup()
    await renderApp()
    await screen.findByText('notes.md')
    answerCreations(state)

    await user.click(screen.getByRole('button', { name: 'New collection' }))
    await user.keyboard('Field notes{Enter}')

    expect(await screen.findByText('Field notes')).toBeInTheDocument()
    const action = screen.getByRole('button', { name: 'New collection' })
    expect(action).toHaveAttribute('aria-expanded', 'false')
    expect(action).toHaveFocus()
    expect(screen.queryByText('Collection created successfully.')).not.toBeInTheDocument()
  })

  it('groups the documents by status: Processing and Failed only when they have documents, collapsed, then Ready', async () => {
    library({
      documents: [
        document('new', { status: 'running' }),
        document('broken', { status: 'failed', error: 'no text' }),
        document('notes'),
      ],
      collections: [],
    })
    const user = userEvent.setup()
    await renderApp()

    await screen.findByText('notes.md')
    const documents = screen.getByRole('region', { name: 'Documents' })
    expect(within(documents).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual([
      'Processing (1)',
      'Failed (1)',
      'Ready (1)',
    ])
    expect(screen.queryByText('new.md')).not.toBeInTheDocument() // collapsed
    expect(screen.queryByText('broken.md')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Failed (1)' }))

    const card = (await screen.findByText('broken.md')).closest('li')!
    expect(within(card).getByRole('button', { name: 'Retry' })).toBeInTheDocument()
    expect(screen.queryByText('new.md')).not.toBeInTheDocument()
  })

  it('expands Processing after an upload, and leaves it as the person sets it while processing goes on', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { container } = await renderApp()
    await screen.findByText('notes.md')
    answerUploads(state)

    await user.click(screen.getByRole('button', { name: 'Add document' }))
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    const group = await screen.findByRole('button', { name: 'Processing (1)' })
    expect(group).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('new.md')).toBeInTheDocument()
    await user.click(group)
    await act(() => vi.advanceTimersByTimeAsync(2000)) // the processing refresh reads the lists twice
    expect(screen.getByRole('button', { name: 'Processing (1)' })).toHaveAttribute('aria-expanded', 'false')
  })

  it('keeps Processing collapsed while what is processing changes in the background, and as it comes back', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('a', { status: 'queued' }), document('notes')], collections: [] })
    await renderApp()
    const group = await screen.findByRole('button', { name: 'Processing (1)' })
    expect(group).toHaveAttribute('aria-expanded', 'false') // collapsed on entering the Library

    state.documents = [document('b', { status: 'queued' }), ...state.documents] // started elsewhere (the CLI)
    await act(() => vi.advanceTimersByTimeAsync(1000))
    expect(screen.getByRole('button', { name: 'Processing (2)' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText('b.md')).not.toBeInTheDocument()

    state.documents = state.documents.map((d) => ({ ...d, processing: { status: 'ready' as const } }))
    await act(() => vi.advanceTimersByTimeAsync(1000))
    expect(screen.queryByRole('button', { name: /^Processing/ })).not.toBeInTheDocument() // nothing is processing
  })

  it('collapses Processing again when it comes back by itself after an upload expanded it', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { container } = await renderApp()
    await screen.findByText('notes.md')
    answerUploads(state)
    await user.click(screen.getByRole('button', { name: 'Add document' }))
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))
    expect(await screen.findByRole('button', { name: 'Processing (1)' })).toHaveAttribute('aria-expanded', 'true')

    library({ documents: [document('new'), document('notes')], collections: [] }) // it is ready
    await act(() => vi.advanceTimersByTimeAsync(1000))
    expect(screen.queryByRole('button', { name: /^Processing/ })).not.toBeInTheDocument()
    library({ documents: [document('c', { status: 'queued' }), document('new'), document('notes')], collections: [] })
    // Started elsewhere, and seen when the window regains focus.
    act(() => {
      focusManager.setFocused(false)
      focusManager.setFocused(true)
    })

    expect(await screen.findByRole('button', { name: 'Processing (1)' })).toHaveAttribute('aria-expanded', 'false')
    focusManager.setFocused(undefined)
  })

  it('keeps Failed collapsed for failures already there, and expands it once when a document fails meanwhile', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const failed = { status: 'failed', error: 'no text' } as const
    const state = library({
      documents: [document('a', { status: 'queued' }), document('b', { status: 'queued' }), document('old', failed)],
      collections: [],
    })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    expect(await screen.findByRole('button', { name: 'Failed (1)' })).toHaveAttribute('aria-expanded', 'false')

    state.documents = state.documents.map((d) => (d.id === 'a' ? { ...d, processing: failed } : d)) // a fails
    await act(() => vi.advanceTimersByTimeAsync(1000))

    const group = await screen.findByRole('button', { name: 'Failed (2)' })
    expect(group).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('a.md')).toBeInTheDocument()
    await user.click(group) // collapsed by the person
    await act(() => vi.advanceTimersByTimeAsync(3000)) // b is still processing: the refresh goes on
    expect(screen.getByRole('button', { name: 'Failed (2)' })).toHaveAttribute('aria-expanded', 'false')
  })

  it('expands Failed when an upload fails before it is ever seen processing', async () => {
    const state = library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup()
    const { container } = await renderApp()
    await screen.findByText('notes.md')
    answer((request, url) => {
      if (request.method === 'POST' && url.pathname === '/api/v1/documents') {
        const created = document('new', { status: 'failed', error: 'no text' }) // the worker was quicker
        state.documents = [created, ...state.documents]
        return json({ ...created, processing: { status: 'queued' } }, 201)
      }
      if (url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
      if (url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
      return undefined
    })

    await user.click(screen.getByRole('button', { name: 'Add document' }))
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByRole('button', { name: 'Failed (1)' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('shows the ready documents without groups or a heading of their own when nothing else is there', async () => {
    library({ documents: [document('notes')], collections: [] })

    await renderApp()

    await screen.findByText('notes.md')
    expect(screen.queryByRole('heading', { level: 3 })).not.toBeInTheDocument()
  })

  it('counts every document and collection, not only those loaded, beside the headings', async () => {
    library({
      documents: [
        ...Array.from({ length: 60 }, (_, i) => document(`d${i}`)),
        document('x', { status: 'failed', error: 'no text' }),
      ],
      collections: Array.from({ length: 7 }, (_, i) => collection(`${i}`, 0)),
    })
    await renderApp()
    await screen.findByText('d0.md')

    const headings = screen.getAllByRole('heading').map((h) => h.textContent)
    expect(headings).toEqual(['Library', 'Collections (7)', 'Documents (61)', 'Failed (1)', 'Ready (60)'])
    // The sections are named by their titles alone, without the counts.
    expect(screen.getByRole('region', { name: 'Collections' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Documents' })).toBeInTheDocument()
  })

  it('loads more ready documents as their end is reached', async () => {
    library({ documents: Array.from({ length: 60 }, (_, i) => document(`d${i}`)), collections: [] })
    await renderApp()
    await screen.findByText('d0.md')
    expect(screen.queryByText('d50.md')).not.toBeInTheDocument()

    act(() => scrollToEnd())

    expect(await screen.findByText('d59.md')).toBeInTheDocument()
    const next = requests.map((r) => new URL(r.url)).find((url) => url.searchParams.get('offset') === '50')!
    expect(next.searchParams.getAll('status')).toEqual(['ready'])
    expect(within(screen.getByRole('main')).getAllByRole('listitem')).toHaveLength(60)
  })

  it('previews two collections for each column, however many columns, and leads to all of them when more exist', async () => {
    const ids = Array.from({ length: 14 }, (_, i) => `${i + 1}`)
    library({ documents: [document('notes')], collections: ids.map((id) => collection(id, 0)) })
    const user = userEvent.setup()
    const { router } = await renderApp()
    await screen.findByText('Collection 1')

    const items = within(screen.getByRole('region', { name: 'Collections' })).getAllByRole('listitem')
    expect(items.map((item) => item.querySelector('button')?.textContent)).toEqual(
      ids.slice(0, 12).map((id) => `Collection ${id}`), // two for each of six columns at most
    )
    // Fewer columns hold fewer: the rest are hidden there (container queries).
    expect(items.map((item) => [...item.classList].find((name) => name.endsWith(':hidden')) ?? '')).toEqual([
      '',
      '',
      '@max-wall-2:hidden',
      '@max-wall-2:hidden',
      '@max-wall-3:hidden',
      '@max-wall-3:hidden',
      '@max-wall-4:hidden',
      '@max-wall-4:hidden',
      '@max-wall-5:hidden',
      '@max-wall-5:hidden',
      '@max-wall-6:hidden',
      '@max-wall-6:hidden',
    ])
    const viewAll = screen.getByRole('link', { name: 'View all' })
    expect(viewAll.parentElement?.className).not.toMatch(/:hidden/) // more than twelve: shown at every width

    await user.click(viewAll)

    expect(router.state.location.pathname).toBe('/collections')
    expect(await screen.findByText('Collection 10')).toBeInTheDocument()
  })

  it.each([
    [2, null],
    [3, '@wall-2:hidden'],
    [4, '@wall-2:hidden'],
    [5, '@wall-3:hidden'],
    [6, '@wall-3:hidden'],
    [7, '@wall-4:hidden'],
    [8, '@wall-4:hidden'],
    [9, '@wall-5:hidden'],
    [10, '@wall-5:hidden'],
    [11, '@wall-6:hidden'],
    [12, '@wall-6:hidden'],
  ])('with %i collections, offers View all only where the preview cannot show them all (%s)', async (count, hidden) => {
    const collections = Array.from({ length: count }, (_, i) => collection(`${i + 1}`, 0))
    library({ documents: [document('notes')], collections })

    await renderApp()

    await screen.findByText('Collection 1')
    const viewAll = screen.queryByRole('link', { name: 'View all' })
    if (hidden === null) expect(viewAll).not.toBeInTheDocument()
    else expect(viewAll?.parentElement).toHaveClass(hidden)
  })

  it('says the API cannot be reached, and never mistakes that for an empty library', async () => {
    answer(() => json({ detail: 'down for maintenance' }, 503))

    await renderApp()

    expect(await screen.findByText(/Cannot reach the YADA API: down for maintenance/)).toBeInTheDocument()
    expect(screen.queryByText("Discover what's in your documents.")).not.toBeInTheDocument()
  })

  it('shows a document uploaded from the welcome in the library', async () => {
    const state = library({ documents: [], collections: [] })
    const user = userEvent.setup()
    const { container } = await renderApp()
    await screen.findByText("Discover what's in your documents.")
    const served = answerUploads(state)

    // Chosen (or dropped), it is uploaded at once: there is nothing to confirm.
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))

    expect(await screen.findByText('new.md')).toBeInTheDocument() // Processing is expanded after the upload
    expect(screen.getByRole('button', { name: 'Processing (1)' })).toHaveAttribute('aria-expanded', 'true')
    expect(served).toHaveLength(1)
  })

  it('reports a successful upload as done even when reading the documents again fails', async () => {
    library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup()
    const { container } = await renderApp()
    await screen.findByText('notes.md')
    answer((request, url) => {
      if (request.method === 'POST' && url.pathname === '/api/v1/documents') return json(document('new'), 201)
      return json({ detail: 'the API went away' }, 503) // every read after the upload fails
    })

    await user.click(screen.getByRole('button', { name: 'Add document' })) // the uploader is revealed in place
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    // Done: the uploader closes (a refused upload keeps it open, with the reason), though the list cannot be read again.
    const action = screen.getByRole('button', { name: 'Add document' })
    await waitFor(() => expect(action).toHaveAttribute('aria-expanded', 'false'))
    expect(screen.queryByText('new.md')).not.toBeInTheDocument()
  })

  it('follows a processing document until it is ready', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('notes', { status: 'queued' })], collections: [] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Processing (1)' }))
    expect(await screen.findByText('Waiting to be processed')).toBeInTheDocument()

    state.documents = [document('notes', { status: 'ready' })]
    await act(() => vi.advanceTimersByTimeAsync(1000))

    expect(await screen.findByText(/^Added /)).toBeInTheDocument()
    const polls = requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents').length
    await act(() => vi.advanceTimersByTimeAsync(3000))
    expect(requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents')).toHaveLength(polls) // stopped
  })

  it("reads the collections' counts again after a document is deleted", async () => {
    const state = library({ documents: [document('notes')], collections: [collection('c1', 1)] })
    const user = userEvent.setup()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    await renderApp()
    // The collection's own count, beside its name (not the section's).
    const block = async () => within((await screen.findByRole('button', { name: 'Collection c1' })).closest('li')!)
    await (await block()).findByText('(1)')
    answerDeletes(state)

    const card = screen.getByText('notes.md').closest('li')!
    await user.click(within(card).getByRole('button', { name: 'Delete' }))

    expect(await (await block()).findByText('(0)')).toBeInTheDocument()
  })
})

/** The fake API also accepts uploads: each becomes a queued document. Returns the uploads it served. */
function answerUploads(state: { documents: Document[]; collections: Collection[] }): Request[] {
  const served: Request[] = []
  const reads = library(state)
  answer((request, url) => {
    if (request.method === 'POST' && url.pathname === '/api/v1/documents') {
      served.push(request)
      const created = document('new', { status: 'queued' })
      reads.documents = [created]
      return json(created, 201)
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(reads.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(reads.collections, url))
    return undefined
  })
  return served
}

/** The fake API also deletes documents, taking them out of every collection. */
function answerDeletes(state: { documents: Document[]; collections: Collection[] }): void {
  answer((request, url) => {
    const deleted = url.pathname.match(/^\/api\/v1\/documents\/([^/]+)$/)
    if (request.method === 'DELETE' && deleted) {
      state.documents = state.documents.filter((d) => d.id !== deleted[1])
      state.collections = state.collections.map((c) => ({ ...c, document_count: c.document_count - 1 }))
      return new Response(null, { status: 204 })
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
}

/** The fake API also creates collections. */
function answerCreations(state: { documents: Document[]; collections: Collection[] }): void {
  answer(async (request, url) => {
    if (request.method === 'POST' && url.pathname === '/api/v1/collections') {
      const { name } = (await request.json()) as { name: string }
      const created = { id: 'new', name, created_at: '2026-12-02T11:00:00Z', document_count: 0, is_default: false }
      state.collections = [created, ...state.collections]
      return json(created, 201)
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
}
