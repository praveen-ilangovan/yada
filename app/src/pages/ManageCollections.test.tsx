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
 * A library served by the fake API: its documents, `count` collections (Collection 0 …), and which collections each
 * document is in. It adds to and removes from collections as the API does, keeping their counts; `refuse` makes it
 * refuse every change, `holdMemberships` holds the reading of memberships (beyond their first page) and
 * `holdChanges` every change, until released.
 */
function library(documents: Document[], count: number, members: Record<string, string[]> = {}) {
  const state = {
    members: Object.fromEntries(documents.map((d) => [d.id, new Set(members[d.id] ?? [])])),
    refuse: null as string | null,
    holdMemberships: null as Promise<void> | null,
    holdChanges: null as Promise<void> | null,
  }
  const collections = (): Collection[] =>
    Array.from({ length: count }, (_, i) => ({
      id: `c${i}`,
      name: `Collection ${i}`,
      created_at: '2026-12-02T10:00:00Z',
      document_count: Object.values(state.members).filter((ids) => ids.has(`c${i}`)).length,
      is_default: false,
    }))
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/documents') return json(pageFor(documents, url))
    if (request.method === 'GET' && path === '/api/v1/collections') return json(pageFor(collections(), url))
    const of = path.match(/^\/api\/v1\/documents\/([^/]+)\/collections$/)
    if (request.method === 'GET' && of) {
      if (state.holdMemberships && url.searchParams.get('offset') !== '0') await state.holdMemberships
      return json(pageFor(collections().filter((c) => state.members[of[1]].has(c.id)), url))
    }
    const into = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents$/)
    if (request.method === 'POST' && into) {
      if (state.holdChanges) await state.holdChanges
      if (state.refuse) return json({ detail: state.refuse }, 409)
      const { document_ids } = (await request.json()) as { document_ids: string[] }
      for (const id of document_ids) state.members[id].add(into[1])
      return json({ added: document_ids })
    }
    const outOf = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents\/([^/]+)$/)
    if (request.method === 'DELETE' && outOf) {
      if (state.refuse) return json({ detail: state.refuse }, 409)
      state.members[outOf[2]].delete(outOf[1])
      return new Response(null, { status: 204 })
    }
    return undefined
  })
  return state
}

/** Open the Manage collections popover of the document named `name`, and wait until it can be used. */
async function manage(user: ReturnType<typeof userEvent.setup>, name: string) {
  const card = (await screen.findByText(name)).closest('li')!
  await user.click(within(card).getByRole('button', { name: 'Manage collections' }))
  const popover = await screen.findByRole('dialog', { name: `Collections of ${name}` })
  await waitFor(() => expect(within(popover).queryByText('Loading collections…')).not.toBeInTheDocument())
  return popover
}

/** A collection's choice in the popover, by its name. */
const choice = (popover: HTMLElement, name: string) =>
  within(popover).getByRole('button', { name: new RegExp(`^${name}\\b`) })

afterEach(() => {
  vi.useRealTimers()
})

describe('Manage collections', () => {
  it('is offered for ready documents only', async () => {
    library([document('ready'), document('failed', { status: 'failed', error: 'x' })], 1)
    const user = userEvent.setup()
    await renderApp()
    await screen.findByText('ready.md')
    await user.click(screen.getByRole('button', { name: 'Failed (1)' }))

    const failed = (await screen.findByText('failed.md')).closest('li')!
    expect(within(failed).queryByRole('button', { name: 'Manage collections' })).not.toBeInTheDocument()
    const ready = screen.getByText('ready.md').closest('li')!
    expect(within(ready).getByRole('button', { name: 'Manage collections' })).toBeInTheDocument()
  })

  it('ticks only once every page of the memberships has been read, and then exactly the right ones', async () => {
    // In 60 of 70 collections: the memberships take two pages; c65 is on the second, and in the catalogue's second.
    const members = Array.from({ length: 60 }, (_, i) => `c${i + 10}`)
    const state = library([document('notes')], 70, { notes: members })
    let release = () => {}
    state.holdMemberships = new Promise((resolve) => (release = resolve))
    const user = userEvent.setup()
    await renderApp()

    const card = (await screen.findByText('notes.md')).closest('li')!
    await user.click(within(card).getByRole('button', { name: 'Manage collections' }))
    const popover = await screen.findByRole('dialog', { name: 'Collections of notes.md' })
    expect(within(popover).getByText('Loading collections…')).toBeInTheDocument() // the first page alone is not enough
    expect(within(popover).queryByRole('button', { pressed: true })).not.toBeInTheDocument()
    release()

    await waitFor(() => expect(within(popover).queryByText('Loading collections…')).not.toBeInTheDocument())
    expect(choice(popover, 'Collection 0')).toHaveAttribute('aria-pressed', 'false')
    expect(choice(popover, 'Collection 10')).toHaveAttribute('aria-pressed', 'true')
    act(() => scrollToEnd())
    expect(await within(popover).findByRole('button', { name: /^Collection 65\b/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    const membershipPages = requests
      .map((r) => new URL(r.url))
      .filter((url) => url.pathname.endsWith('/notes/collections'))
      .map((url) => url.searchParams.get('offset'))
    expect(membershipPages).toEqual(['0', '50'])
  })

  it('shows the collections the document is in first, wherever they are in the catalogue, each once', async () => {
    library([document('notes')], 70, { notes: ['c3', 'c65'] }) // c65 is beyond the catalogue's first page
    const user = userEvent.setup()
    await renderApp()

    const popover = await manage(user, 'notes.md')

    const rows = () =>
      within(popover)
        .getAllByRole('listitem')
        .map((item) => item.querySelector('button'))
        .filter((button) => button !== null)
    expect(rows().slice(0, 4).map((b) => [b.textContent, b.getAttribute('aria-pressed')])).toEqual([
      ['Collection 3 (1), 1 document', 'true'],
      ['Collection 65 (1), 1 document', 'true'],
      ['Collection 0 (0), 0 documents', 'false'], // then the others, in their order
      ['Collection 1 (0), 0 documents', 'false'],
    ])
    act(() => scrollToEnd())
    await within(popover).findByRole('button', { name: /^Collection 69\b/ })
    expect(rows()).toHaveLength(70) // every collection once: c3 and c65 are not repeated among the others
    expect(rows().filter((b) => b.textContent?.startsWith('Collection 65 '))).toHaveLength(1)
  })

  it('separates the collections it is in from the others, only when both are shown', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library([document('notes'), document('other')], 3, { notes: ['c2'] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    const popover = await manage(user, 'notes.md')
    // What the list shows, in order: each collection's name, and the separator as "—".
    const shown = () =>
      [...within(popover).getByRole('list').children].map((item) =>
        item.querySelector('hr') ? '—' : item.querySelector('button')?.textContent?.split(' ').slice(0, 2).join(' '),
      )

    expect(within(popover).getAllByRole('separator')).toHaveLength(1)
    expect(shown()).toEqual(['Collection 2', '—', 'Collection 0', 'Collection 1'])

    const search = within(popover).getByRole('searchbox', { name: 'Search collections' })
    await user.type(search, 'Collection 2') // only the one it is in
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))
    await waitFor(() => expect(shown()).toEqual(['Collection 2']))
    await user.clear(search)
    await user.type(search, 'Collection 1') // only others
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))
    await waitFor(() => expect(shown()).toEqual(['Collection 1']))
    expect(within(popover).queryByRole('separator')).not.toBeInTheDocument()

    await user.keyboard('{Escape}')
    const other = await manage(user, 'other.md') // in no collection: no separator
    expect(within(other).queryByRole('separator')).not.toBeInTheDocument()
  })

  it('searches the collections it is in as the API searches the others', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library([document('notes')], 70, { notes: ['c12', 'c65'] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    const popover = await manage(user, 'notes.md')

    await user.type(within(popover).getByRole('searchbox', { name: 'Search collections' }), '  COLLECTION 6')
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))

    await waitFor(() => expect(within(popover).queryByRole('button', { name: /^Collection 12\b/ })).not.toBeInTheDocument())
    const rows = within(popover)
      .getAllByRole('listitem')
      .map((item) => item.querySelector('button')?.textContent?.replace(/ \(\d+\), \d+ documents?$/, ''))
    expect(rows).toEqual(['Collection 65', 'Collection 6', ...[0, 1, 2, 3, 4, 6, 7, 8, 9].map((i) => `Collection 6${i}`)])
  })

  it('keeps a collection focusable while its membership changes, and ignores another click meanwhile', async () => {
    const state = library([document('notes')], 2)
    let release = () => {}
    const held = new Promise<void>((resolve) => (release = resolve))
    const user = userEvent.setup()
    await renderApp()
    const popover = await manage(user, 'notes.md')
    state.holdChanges = held

    await user.click(choice(popover, 'Collection 1'))
    await waitFor(() => expect(choice(popover, 'Collection 1')).toHaveAttribute('aria-disabled', 'true'))
    // A disabled button would lose focus in a browser (not in jsdom): it is marked busy instead, and stays usable.
    expect(choice(popover, 'Collection 1')).not.toBeDisabled()
    expect(choice(popover, 'Collection 1')).toHaveFocus()
    const changes = requests.filter((r) => r.method !== 'GET').length
    await user.click(choice(popover, 'Collection 1'))
    expect(requests.filter((r) => r.method !== 'GET').length).toBe(changes) // ignored while busy
    release()

    await waitFor(() => expect(choice(popover, 'Collection 1')).toHaveAttribute('aria-pressed', 'true'))
  })

  it('moves a collection to the top once it is added, and back once it is taken out, keeping focus on it', async () => {
    library([document('notes')], 4)
    const user = userEvent.setup()
    await renderApp()
    const popover = await manage(user, 'notes.md')
    const order = () =>
      within(popover)
        .getAllByRole('listitem')
        .map((item) => item.querySelector('button')?.textContent?.split(' ').slice(0, 2).join(' '))

    await user.click(choice(popover, 'Collection 2'))
    await waitFor(() => expect(choice(popover, 'Collection 2')).toHaveAttribute('aria-pressed', 'true'))
    expect(order()).toEqual(['Collection 2', 'Collection 0', 'Collection 1', 'Collection 3'])
    expect(choice(popover, 'Collection 2')).toHaveFocus()

    await user.click(choice(popover, 'Collection 2'))
    await waitFor(() => expect(choice(popover, 'Collection 2')).toHaveAttribute('aria-pressed', 'false'))
    expect(order()).toEqual(['Collection 0', 'Collection 1', 'Collection 2', 'Collection 3'])
    expect(choice(popover, 'Collection 2')).toHaveFocus()
  })

  it('adds the document to a collection, stays open, and updates the counts without a reload', async () => {
    library([document('notes')], 2)
    const user = userEvent.setup()
    await renderApp()
    const popover = await manage(user, 'notes.md')

    await user.click(choice(popover, 'Collection 1'))

    await waitFor(() => expect(choice(popover, 'Collection 1')).toHaveAttribute('aria-pressed', 'true'))
    expect(screen.getByRole('dialog', { name: 'Collections of notes.md' })).toBeInTheDocument() // still open
    expect(choice(popover, 'Collection 1')).toHaveTextContent('Collection 1 (1)')
    const preview = screen.getByRole('region', { name: 'Collections' })
    expect(within(preview).getByText('Collection 1').closest('li')).toHaveTextContent('Collection 1 (1)') // the Library's too
  })

  it('takes the document out of a collection it is in', async () => {
    library([document('notes')], 2, { notes: ['c0'] })
    const user = userEvent.setup()
    await renderApp()
    const popover = await manage(user, 'notes.md')
    expect(choice(popover, 'Collection 0')).toHaveAttribute('aria-pressed', 'true')

    await user.click(choice(popover, 'Collection 0'))

    await waitFor(() => expect(choice(popover, 'Collection 0')).toHaveAttribute('aria-pressed', 'false'))
    expect(choice(popover, 'Collection 0')).toHaveTextContent('Collection 0 (0)')
    const preview = screen.getByRole('region', { name: 'Collections' })
    expect(within(preview).getByText('Collection 0').closest('li')).toHaveTextContent('Collection 0 (0)')
  })

  it('says why a change was refused, and leaves the membership as it was', async () => {
    const state = library([document('notes')], 2)
    const user = userEvent.setup()
    await renderApp()
    const popover = await manage(user, 'notes.md')
    state.refuse = 'notes: not ready: its ingestion has not finished, or it failed and can be retried'

    await user.click(choice(popover, 'Collection 1'))

    expect(await within(popover).findByRole('alert')).toHaveTextContent(
      'Could not add it to “Collection 1”: notes: not ready',
    )
    expect(choice(popover, 'Collection 1')).toHaveAttribute('aria-pressed', 'false')
    expect(choice(popover, 'Collection 1')).not.toHaveAttribute('aria-disabled', 'true') // it can be tried again
  })

  it('says when the memberships cannot be read, and offers no choices', async () => {
    library([document('notes')], 2)
    const user = userEvent.setup()
    await renderApp()
    const card = (await screen.findByText('notes.md')).closest('li')!
    answer((_request, url) => {
      if (url.pathname.endsWith('/notes/collections')) return json({ detail: 'the database is locked' }, 500)
      return json(pageFor([], url))
    })

    await user.click(within(card).getByRole('button', { name: 'Manage collections' }))

    const popover = await screen.findByRole('dialog', { name: 'Collections of notes.md' })
    expect(await within(popover).findByRole('alert')).toHaveTextContent('Cannot read the collections')
    expect(within(popover).queryByRole('button', { pressed: false })).not.toBeInTheDocument()
  })

  it('searches the collections once typing pauses, and loads more matches as their end is reached', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library([document('notes')], 120, { notes: ['c105'] })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    const popover = await manage(user, 'notes.md')
    const read = requests.length

    await user.type(within(popover).getByRole('searchbox', { name: 'Search collections' }), 'Collection 1')
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))

    // Collection 1, 10 … 19 and 100 … 119: 31 matches, one page.
    await waitFor(() => expect(within(popover).queryByRole('button', { name: /^Collection 2\b/ })).not.toBeInTheDocument())
    expect(choice(popover, 'Collection 105')).toHaveAttribute('aria-pressed', 'true')
    const names = requests
      .slice(read)
      .map((r) => new URL(r.url))
      .filter((url) => url.pathname === '/api/v1/collections')
      .map((url) => url.searchParams.get('name'))
    expect([...new Set(names)]).toEqual(['Collection 1']) // one search for the whole text

    await user.clear(within(popover).getByRole('searchbox', { name: 'Search collections' }))
    expect(await within(popover).findByRole('button', { name: /^Collection 2\b/ })).toBeInTheDocument()
    act(() => scrollToEnd())
    expect(await within(popover).findByRole('button', { name: /^Collection 119\b/ })).toBeInTheDocument()
  })
})
