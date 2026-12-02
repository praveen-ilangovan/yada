import type { Collection } from '@yada/core'
import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { answer, json, page, pageFor, requests } from '@/test/api'
import { scrollToEnd } from '@/test/intersection'
import { renderApp } from '@/test/render'

function collection(id: string): Collection {
  return { id, name: `Collection ${id}`, created_at: '2026-12-02T10:00:00Z', document_count: 0 }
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

describe('CollectionsPage', () => {
  it('shows every collection, loading more as their end is reached', async () => {
    library(60)
    await renderApp('/collections')

    await screen.findByText('Collection 0')
    expect(screen.getByRole('heading', { level: 1, name: 'Collections' })).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(50)
    expect(screen.getAllByRole('listitem')[2]).not.toHaveClass('@max-xl:hidden') // not a preview

    act(() => scrollToEnd())

    expect(await screen.findByText('Collection 59')).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(60)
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

  it('says there are no collections yet', async () => {
    library(0)

    await renderApp('/collections')

    expect(await screen.findByText('No collections yet.')).toBeInTheDocument()
  })

  it('leads back to the Library', async () => {
    library(1)
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    await user.click(await screen.findByRole('link', { name: 'Back to the Library' }))

    expect(router.state.location.pathname).toBe('/')
  })
})
