import type { Collection, Document, Processing } from '@yada/core'
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { SEARCH_DELAY } from '@/hooks/useDebouncedSearch'
import { answer, json, pageFor, requests } from '@/test/api'
import { scrollToEnd } from '@/test/intersection'
import { renderApp } from '@/test/render'

function document(id: string, processing: Processing = { status: 'ready' }): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

/**
 * A library served by the fake API: its documents, and its collections with their members (by document ID). It
 * renames collections and takes documents out of them as the API does, keeping their counts.
 */
function library(documents: Document[], members: Record<string, string[]>) {
  const state = {
    names: Object.fromEntries(Object.keys(members).map((id) => [id, `Collection ${id}`])),
    members,
    refuseRename: null as string | null,
  }
  const collection = (id: string): Collection => ({
    id,
    name: state.names[id],
    created_at: '2026-12-02T10:00:00Z',
    document_count: state.members[id].length,
  })
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/documents') return json(pageFor(documents, url))
    if (request.method === 'GET' && path === '/api/v1/collections')
      return json(pageFor(Object.keys(state.members).map(collection), url))
    const one = path.match(/^\/api\/v1\/collections\/([^/]+)$/)
    if (one && !(one[1] in state.members)) return json({ detail: 'no such collection' }, 404)
    if (request.method === 'GET' && one) return json(collection(one[1]))
    if (request.method === 'PATCH' && one) {
      if (state.refuseRename) return json({ detail: state.refuseRename }, 409)
      state.names[one[1]] = ((await request.json()) as { name: string }).name
      return json(collection(one[1]))
    }
    const of = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents$/)
    if (request.method === 'GET' && of) {
      return json(pageFor(documents.filter((d) => state.members[of[1]].includes(d.id)), url))
    }
    const out = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents\/([^/]+)$/)
    if (request.method === 'DELETE' && out) {
      state.members[out[1]] = state.members[out[1]].filter((id) => id !== out[2])
      return new Response(null, { status: 204 })
    }
    const memberships = path.match(/^\/api\/v1\/documents\/([^/]+)\/collections$/)
    if (request.method === 'GET' && memberships) {
      const ids = Object.keys(state.members).filter((id) => state.members[id].includes(memberships[1]))
      return json(pageFor(ids.map(collection), url))
    }
    return undefined
  })
  return state
}

/** The documents listed in the collection's Documents section. */
const listed = () =>
  within(screen.getByRole('region', { name: 'Documents' }))
    .queryAllByRole('listitem')
    .map((item) => item.querySelector('button')?.textContent)

afterEach(() => {
  vi.useRealTimers()
})

describe('CollectionPage', () => {
  it('opens from the Library, shows the collection and its documents, and goes back', async () => {
    library([document('notes'), document('report'), document('other')], { research: ['notes', 'report'] })
    const user = userEvent.setup()
    const { router } = await renderApp()
    await screen.findByText('other.md')

    await user.click(screen.getByRole('button', { name: 'Collection research' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Collection research' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/collections/research')
    expect(await screen.findByRole('heading', { level: 2, name: 'Documents (2)' })).toBeInTheDocument()
    await waitFor(() => expect(listed()).toEqual(['notes.md', 'report.md']))
    await user.click(screen.getByRole('button', { name: 'Back' }))
    expect(router.state.location.pathname).toBe('/')
  })

  it('opens from All Collections', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    await user.click(await screen.findByRole('button', { name: 'Collection research' }))

    expect(router.state.location.pathname).toBe('/collections/research')
    expect(await screen.findByText('No documents in this collection yet.')).toBeInTheDocument()
  })

  it('says when there is no such collection, and leads to all of them', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    const { router } = await renderApp('/collections/gone')

    expect(await screen.findByRole('heading', { level: 1, name: 'Collection not found' })).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'All collections' }))
    expect(router.state.location.pathname).toBe('/collections')
  })

  it('takes a document out of this collection only: it stays in the library and in its other collections', async () => {
    const state = library([document('notes'), document('report')], {
      research: ['notes', 'report'],
      legal: ['notes'],
    })
    const user = userEvent.setup()
    await renderApp('/collections/research')
    await waitFor(() => expect(listed()).toEqual(['notes.md', 'report.md']))

    const card = screen.getByText('notes.md').closest('li')!
    await user.click(within(card).getByRole('button', { name: 'Remove from collection' }))

    await waitFor(() => expect(listed()).toEqual(['report.md']))
    expect(screen.getByRole('heading', { level: 2, name: 'Documents (1)' })).toBeInTheDocument() // read again
    expect(state.members).toEqual({ research: ['report'], legal: ['notes'] })
    const changes = requests.filter((r) => r.method !== 'GET').map((r) => [r.method, new URL(r.url).pathname])
    expect(changes).toEqual([['DELETE', '/api/v1/collections/research/documents/notes']]) // not a deletion
  })

  it('offers Remove from collection only in a collection, not in the Library', async () => {
    library([document('notes')], { research: ['notes'] })
    await renderApp()

    const card = (await screen.findByText('notes.md')).closest('li')!
    expect(within(card).queryByRole('button', { name: 'Remove from collection' })).not.toBeInTheDocument()
    expect(within(card).getByRole('button', { name: 'Delete' })).toBeInTheDocument()
  })

  it('offers Remove from collection as its documents\' only action, and opens any of them in the preview', async () => {
    library([document('notes'), document('draft', { status: 'queued' })], { research: ['notes', 'draft'] })
    const user = userEvent.setup()
    await renderApp('/collections/research')
    await waitFor(() => expect(listed()).toHaveLength(2))

    for (const name of ['notes.md', 'draft.md']) {
      const card = screen.getByText(name).closest('li')!
      const actions = within(card).getAllByRole('button').map((b) => b.textContent)
      expect(actions).toEqual([name, 'Remove from collection']) // no Manage collections, Retry or Delete here
    }

    await user.click(screen.getByRole('button', { name: 'draft.md' }))
    expect(await screen.findByRole('dialog', { name: 'draft.md' })).toBeInTheDocument()
  })

  it('renames the collection in place of its heading, and every view shows the new name', async () => {
    library([document('notes')], { research: ['notes'] })
    const user = userEvent.setup()
    const { router } = await renderApp('/collections/research')
    await screen.findByText('Collection research', { selector: 'h1' })

    await user.click(screen.getByRole('button', { name: 'Rename' }))

    const field = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Collection name' })
    expect(field).toHaveValue('Collection research')
    expect(field).toHaveFocus()
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, 'Collection research'.length]) // typing replaces it
    expect(screen.queryByText('Collection research', { selector: 'h1:not(.sr-only)' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Rename$/ })).toBeDisabled() // unchanged: nothing to rename
    expect(screen.getAllByRole('button', { name: 'Rename' })).toHaveLength(1) // the form's, not the heading's
    await user.keyboard('Field notes{Enter}')

    expect(await screen.findByText('Field notes', { selector: 'h1' })).toBeInTheDocument()
    expect(screen.queryByRole('textbox', { name: 'Collection name' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Rename' })).toHaveFocus()
    await act(() => router.navigate({ to: '/collections' }))
    expect(await screen.findByRole('button', { name: 'Field notes' })).toBeInTheDocument()
    await act(() => router.navigate({ to: '/' }))
    expect(await screen.findByRole('button', { name: 'Field notes' })).toBeInTheDocument()
  })

  it('gives up renaming with Escape: the heading returns as it was', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    await renderApp('/collections/research')
    await screen.findByText('Collection research', { selector: 'h1' })

    await user.click(screen.getByRole('button', { name: 'Rename' }))
    await user.keyboard('Something else{Escape}')

    expect(screen.getByText('Collection research', { selector: 'h1' })).toBeInTheDocument()
    expect(screen.queryByRole('textbox', { name: 'Collection name' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Rename' })).toHaveFocus()
    expect(requests.filter((r) => r.method === 'PATCH')).toHaveLength(0)
  })

  it('gives up renaming with ✕, which is always there, even once the field is emptied', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    await renderApp('/collections/research')
    await screen.findByText('Collection research', { selector: 'h1' })

    await user.click(screen.getByRole('button', { name: 'Rename' }))
    await user.clear(screen.getByRole('textbox', { name: 'Collection name' }))
    expect(screen.getByRole('button', { name: /^Rename$/ })).toBeDisabled() // nothing to rename to
    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(screen.getByText('Collection research', { selector: 'h1' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Rename' })).toHaveFocus()
    expect(requests.filter((r) => r.method === 'PATCH')).toHaveLength(0)
  })

  it('keeps the field when a rename is refused, and says why', async () => {
    const state = library([], { research: [] })
    state.refuseRename = 'a collection named “Legal” already exists'
    const user = userEvent.setup()
    await renderApp('/collections/research')
    await screen.findByText('Collection research', { selector: 'h1' })

    await user.click(screen.getByRole('button', { name: 'Rename' }))
    await user.keyboard('Legal{Enter}')

    expect(await screen.findByRole('alert')).toHaveTextContent('a collection named “Legal” already exists')
    expect(screen.getByRole('textbox', { name: 'Collection name' })).toHaveValue('Legal')
    expect(screen.queryByText('Legal', { selector: 'h1:not(.sr-only)' })).not.toBeInTheDocument()
  })

  it('searches its documents once typing pauses, from the URL too, and loads more matches', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const documents = [...Array.from({ length: 60 }, (_, i) => document(`field-${i}`)), document('notes')]
    library(documents, { research: documents.map((d) => d.id) })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { router } = await renderApp('/collections/research?q=notes')

    await waitFor(() => expect(listed()).toEqual(['notes.md']))
    expect(screen.getByRole('searchbox', { name: "Search the collection's documents" })).toHaveValue('notes')
    const search = screen.getByRole('searchbox', { name: "Search the collection's documents" })
    await user.clear(search)
    await user.type(search, 'field')
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))

    await waitFor(() => expect(router.state.location.search).toEqual({ q: 'field' }))
    await waitFor(() => expect(listed()).toHaveLength(50))
    expect(screen.getByRole('heading', { level: 2, name: 'Documents (60)' })).toBeInTheDocument() // all, not loaded
    act(() => scrollToEnd())
    await waitFor(() => expect(listed()).toHaveLength(60))
    await user.type(search, 'zz')
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))
    expect(await screen.findByText('No documents match “fieldzz”.')).toBeInTheDocument()
  })
})
