import type { Collection } from '@yada/core'
import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page, pageFor, requests } from '@/test/api'
import { scrollToEnd } from '@/test/intersection'
import { renderApp } from '@/test/render'

function collection(id: string): Collection {
  return { id, name: `Collection ${id}`, created_at: '2026-12-02T10:00:00Z', document_count: 0, is_default: false }
}

/** A library of `count` collections and no documents, served by the fake API. */
function library(count: number) {
  const collections = Array.from({ length: count }, (_, i) => collection(`${i}`))
  answer((_request, url) => {
    if (url.pathname === '/api/v1/collections') return json(pageFor(collections, url))
    if (url.pathname === '/api/v1/documents') return json(page([]))
    return undefined
  })
}

afterEach(() => {
  vi.useRealTimers()
})

/** The collections listed (the view's own section, not its breadcrumb). */
const wall = () => within(screen.getByRole('region', { name: 'Collections' }))

/** Reveal the search, from the icon beside the heading. */
const openSearch = (user: ReturnType<typeof userEvent.setup>) => user.click(screen.getByRole('button', { name: 'Search' }))

describe('CollectionsPage', () => {
  it('drops a search still waiting when the view is left', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    library(3)
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { router } = await renderApp('/collections')
    await screen.findByText('Collection 0')

    await openSearch(user)
    await user.type(screen.getByRole('searchbox', { name: 'Search collections' }), 'Coll')
    await act(() => router.navigate({ to: '/' })) // before the pause is over
    await act(() => vi.advanceTimersByTimeAsync(1000))

    expect(router.state.location.pathname).toBe('/')
    expect(router.state.location.search).toEqual({})
    expect(requests.some((r) => new URL(r.url).searchParams.has('name'))).toBe(false)
  })

  it('shows every collection, loading more as their end is reached', async () => {
    library(60)
    await renderApp('/collections')

    await screen.findByText('Collection 0')
    expect(screen.getByRole('heading', { level: 1, name: 'Collections' })).toBeInTheDocument() // in the navbar
    expect(screen.getByText('60 collections')).toBeInTheDocument() // all of them
    expect(wall().getAllByRole('listitem')).toHaveLength(50)
    expect(wall().getAllByRole('listitem')[2]).not.toHaveClass('@max-wall-2:hidden') // not a preview

    act(() => scrollToEnd())

    expect(await screen.findByText('Collection 59')).toBeInTheDocument()
    expect(wall().getAllByRole('listitem')).toHaveLength(60)
    expect(requests.some((r) => new URL(r.url).searchParams.get('offset') === '50')).toBe(true)
  })

  it('still loads more when its end was reached while the list was being read again', async () => {
    const collections = Array.from({ length: 60 }, (_, i) => collection(`${i}`))
    library(60)
    const { router } = await renderApp('/')
    await screen.findByText('Collection 0') // the Library's preview has read the first page
    let release = () => {}
    const held = new Promise<void>((resolve) => (release = resolve))
    answer(async (_request, url) => {
      if (url.pathname === '/api/v1/collections') {
        if (url.searchParams.get('offset') === '0') await held // reading the first page again is slow
        return json(pageFor(collections, url))
      }
      if (url.pathname === '/api/v1/documents') return json(page([]))
      return undefined
    })

    await act(() => router.navigate({ to: '/collections' })) // shown from the cache, and read again
    act(() => scrollToEnd()) // the end is reached while it is read
    release()

    expect(await screen.findByText('Collection 59')).toBeInTheDocument()
  })

  it('searches the collections by name, and says when none match', async () => {
    library(60) // Collection 0 … Collection 59
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')
    await screen.findByText('Collection 0')

    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument() // until it is asked for
    await openSearch(user)
    expect(screen.getByRole('searchbox', { name: 'Search collections' })).toHaveFocus()
    await user.type(screen.getByRole('searchbox', { name: 'Search collections' }), 'TION 5')

    expect(await screen.findByText('Collection 59')).toBeInTheDocument()
    expect(screen.queryByText('Collection 0')).not.toBeInTheDocument()
    expect(wall().getAllByRole('listitem')).toHaveLength(11) // 5, and 50 … 59
    expect(screen.getByText('11 matching “TION 5”')).toBeInTheDocument() // the matches
    expect(router.state.location.search).toEqual({ q: 'TION 5' })
    await user.type(screen.getByRole('searchbox', { name: 'Search collections' }), 'x')
    expect(await screen.findByText('No collections match “TION 5x”.')).toBeInTheDocument()
    expect(screen.queryByText('No collections yet.')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Clear the search' }))

    expect(await screen.findByText('Collection 0')).toBeInTheDocument()
    expect(router.state.location.search).toEqual({})
  })

  it('opens with the search in the URL, and loads more matches from the first page on', async () => {
    library(120) // every name matches: three pages, the end staying in view
    await renderApp('/collections?q=Collection')

    await screen.findByText('Collection 0')
    expect(screen.getByRole('searchbox', { name: 'Search collections' })).toHaveValue('Collection')
    act(() => scrollToEnd())

    expect(await screen.findByText('Collection 119')).toBeInTheDocument()
    const offsets = requests
      .map((r) => new URL(r.url))
      .filter((url) => url.pathname === '/api/v1/collections' && url.searchParams.get('name') === 'Collection')
      .map((url) => url.searchParams.get('offset'))
    expect(offsets).toEqual(['0', '50', '100'])
  })

  it('says there are no collections yet', async () => {
    library(0)

    await renderApp('/collections')

    expect(await screen.findByText('No collections yet.')).toBeInTheDocument()
  })

  it('leads back to the Library by its breadcrumb', async () => {
    library(1)
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    const trail = within(await screen.findByRole('navigation', { name: 'Breadcrumb' }))
    expect(trail.getByRole('heading', { level: 1, name: 'Collections' }).closest('li')).toHaveAttribute('aria-current', 'page')
    await user.click(trail.getByRole('link', { name: 'Library' }))

    expect(router.state.location.pathname).toBe('/')
  })
})
