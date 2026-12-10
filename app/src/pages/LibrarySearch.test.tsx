import type { Document, Processing } from '@yada/core'
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { SEARCH_DELAY } from '@/hooks/useDebouncedSearch'
import { answer, json, page, pageFor, requests } from '@/test/api'
import { scrollToEnd } from '@/test/intersection'
import { renderApp } from '@/test/render'

function document(id: string, processing: Processing = { status: 'ready' }): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

/** A library of `documents` (and no collections), served by the fake API, which matches names as the API does. */
function library(documents: Document[]) {
  answer((_request, url) => {
    if (url.pathname === '/api/v1/documents') return json(pageFor(documents, url))
    if (url.pathname === '/api/v1/collections') return json(page([]))
    return undefined
  })
}

/** Processing, failed and ready documents, some named "Report". */
const MIXED = [
  document('Report-draft', { status: 'running' }),
  document('Report-scan', { status: 'failed', error: 'no text' }),
  document('broken', { status: 'failed', error: 'no text' }),
  document('Annual-report'),
  document('notes'),
]

/** The documents' lists read since `from`, as [status, name, offset] (the processing refresh's question left out). */
function listReads(from = 0) {
  return requests
    .slice(from)
    .map((request) => new URL(request.url))
    .filter((url) => url.pathname === '/api/v1/documents' && url.searchParams.get('limit') !== '1')
    .map((url) => [url.searchParams.getAll('status').join('+'), url.searchParams.get('name'), url.searchParams.get('offset')])
}

const group = (name: RegExp) => screen.getByRole('button', { name })

/** Wait until the search typed has been applied and read: nothing is marked busy any more. */
const settled = () => waitFor(() => expect(window.document.querySelector('[aria-busy="true"]')).toBeNull())

afterEach(() => {
  vi.useRealTimers()
})

/** The names searched for by the documents' lists read since `from`. */
const searchedNames = (from = 0) => [...new Set(listReads(from).map(([, name]) => name).filter((name) => name !== null))]

/** The documents' contents, marked busy while a new search is under way. */
const documentsShown = () =>
  within(screen.getByRole('region', { name: 'Documents' })).getByText('notes.md', { exact: false }).closest('[aria-busy]')!

describe('Library search', () => {
  it('applies a search once typing pauses, not on every keystroke, dimming what is shown meanwhile', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library(MIXED)
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { router } = await renderApp()
    await screen.findByText('notes.md')
    const read = requests.length
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await user.keyboard('report')

    expect(screen.getByRole('searchbox', { name: 'Search documents' })).toHaveValue('report') // shown at once
    expect(router.state.location.search).toEqual({}) // not yet applied
    expect(documentsShown()).toHaveAttribute('aria-busy', 'true') // what is shown is not presented as matches
    expect(SEARCH_DELAY).toBe(300) // the agreed pause
    await act(() => vi.advanceTimersByTimeAsync(SEARCH_DELAY))
    await settled()
    expect(router.state.location.search).toEqual({ q: 'report' })
    expect(screen.queryByText('notes.md')).not.toBeInTheDocument()
    expect(searchedNames(read)).toEqual(['report']) // one search for the word, none for its letters
  })

  it('clears the search at once, without waiting for a pause', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library(MIXED)
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { router } = await renderApp('/?q=report')
    await screen.findByText('Annual-report.md')

    await user.click(screen.getByRole('button', { name: 'Clear the search' }))

    expect(router.state.location.search).toEqual({})
    expect(await screen.findByText('notes.md')).toBeInTheDocument()
  })

  it('drops a search still waiting when its panel is closed', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library(MIXED)
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { router } = await renderApp()
    await screen.findByText('notes.md')
    const read = requests.length
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await user.keyboard('rep{Escape}')
    await act(() => vi.advanceTimersByTimeAsync(1000))

    expect(router.state.location.search).toEqual({})
    expect(searchedNames(read)).toEqual([])
    expect(screen.getByText('notes.md')).toBeInTheDocument()
  })


  it('searches every status by name, keeping the groups and expanding those with matches', async () => {
    library(MIXED)
    const user = userEvent.setup()
    const { router } = await renderApp()
    await screen.findByText('notes.md')
    const read = requests.length

    await user.click(screen.getByRole('button', { name: 'Search' }))
    await user.keyboard('REPORT')
    await settled()

    expect(await screen.findByText('Annual-report.md')).toBeInTheDocument()
    await screen.findByText('Report-draft.md')
    expect(screen.queryByText('notes.md')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Documents (3)' })).toBeInTheDocument() // the matches
    expect(group(/^Processing/)).toHaveTextContent('Processing (1)')
    expect(group(/^Processing/)).toHaveAttribute('aria-expanded', 'true')
    expect(group(/^Failed/)).toHaveTextContent('Failed (1)')
    expect(group(/^Failed/)).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText('Report-scan.md')).toBeInTheDocument()
    expect(screen.queryByText('broken.md')).not.toBeInTheDocument()
    expect(router.state.location.search).toEqual({ q: 'REPORT' })
    expect(listReads(read)).toContainEqual(['queued+running', 'REPORT', '0'])
    expect(listReads(read)).toContainEqual(['failed', 'REPORT', '0'])
    expect(listReads(read)).toContainEqual(['ready', 'REPORT', '0'])
  })

  it('restores how the groups were when the search is cleared', async () => {
    library(MIXED)
    const user = userEvent.setup()
    const { router } = await renderApp()
    await screen.findByText('notes.md')
    await user.click(group(/^Failed/)) // expanded before searching; Processing stays collapsed

    await user.click(screen.getByRole('button', { name: 'Search' }))
    await user.keyboard('report')
    await settled()
    await screen.findByText('Annual-report.md')
    await user.click(group(/^Failed/)) // collapsed during the search
    await user.click(screen.getByRole('button', { name: 'Clear the search' }))

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(group(/^Processing/)).toHaveAttribute('aria-expanded', 'false')
    expect(group(/^Failed/)).toHaveAttribute('aria-expanded', 'true')
    expect(router.state.location.search).toEqual({})
    expect(screen.getByRole('searchbox', { name: 'Search documents' })).toHaveFocus() // still there, to search again
  })

  it('clears the search when its panel is closed', async () => {
    library(MIXED)
    const user = userEvent.setup()
    const { router } = await renderApp('/?q=notes')
    await screen.findByText('notes.md')

    await user.click(screen.getByRole('button', { name: 'Search' }))

    expect(await screen.findByText('Annual-report.md')).toBeInTheDocument()
    expect(router.state.location.search).toEqual({})
  })

  it('opens with the search in the URL, already searched', async () => {
    library(MIXED)

    await renderApp('/?q=notes')

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(screen.getByRole('searchbox', { name: 'Search documents' })).toHaveValue('notes')
    expect(screen.queryByText('Annual-report.md')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 3 })).not.toBeInTheDocument() // only ready documents match
  })

  it('says when nothing matches, rather than that there are no documents', async () => {
    library(MIXED)

    await renderApp('/?q=zebra')

    expect(await screen.findByText('No documents match “zebra”.')).toBeInTheDocument()
    expect(screen.queryByText('No documents yet.')).not.toBeInTheDocument()
  })

  it('never welcomes a library as empty because nothing matches', async () => {
    library([])

    await renderApp('/?q=zebra')

    expect(await screen.findByText('No documents match “zebra”.')).toBeInTheDocument()
    expect(screen.queryByText("Discover what's in your documents.")).not.toBeInTheDocument()
  })

  it('starts each search from the first page, and loads more matches as their end is reached', async () => {
    library([...Array.from({ length: 60 }, (_, i) => document(`field-${i}`)), document('notes')])
    const user = userEvent.setup()
    await renderApp()
    await screen.findByText('field-0.md')
    act(() => scrollToEnd()) // the whole library is loaded: two pages
    await screen.findByText('notes.md')
    const read = requests.length

    await user.click(screen.getByRole('button', { name: 'Search' }))
    await user.paste('field')
    await settled()

    expect(await screen.findByText('field-59.md')).toBeInTheDocument() // the end is in view: the next page loads
    expect(screen.queryByText('notes.md')).not.toBeInTheDocument()
    const readyReads = listReads(read).filter(([status, name]) => status === 'ready' && name === 'field')
    expect(readyReads.map(([, , offset]) => offset)).toEqual(['0', '50'])
    expect(within(screen.getByRole('region', { name: 'Documents' })).getAllByRole('listitem')).toHaveLength(60)
  })
})
