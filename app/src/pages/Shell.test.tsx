import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page } from '@/test/api'
import { renderApp } from '@/test/render'

/** An empty library: the views have nothing to show, the sidebar is all there is. */
function emptyLibrary() {
  answer(() => json(page([])))
}

const sidebar = () => screen.getByRole('navigation', { name: 'Application' })
const navbar = () => screen.getByRole('banner')
/** The sidebar's state, as shadcn/ui's Sidebar marks it: expanded or collapsed. */
const sidebarState = () => document.querySelector('[data-slot="sidebar"]')?.getAttribute('data-state')

/** Answer every media query as a narrow (phone-width) screen would, for one test. */
function narrowScreen() {
  const desktop = window.matchMedia
  vi.stubGlobal('matchMedia', (query: string) => ({ ...desktop(query), matches: true }))
  return () => vi.stubGlobal('matchMedia', desktop)
}

let restore = () => {}
afterEach(() => restore())

describe('the application shell', () => {
  it.each([
    ['/', true],
    ['/collections', true],
    ['/nowhere', false],
  ])('shows the sidebar beside the view at %s, the Library marked current in the Library (%s)', async (path, current) => {
    emptyLibrary()

    await renderApp(path)

    const library = within(sidebar()).getByRole('link', { name: 'Library' })
    expect(library.getAttribute('aria-current')).toBe(current ? 'page' : null)
    expect(within(sidebar()).queryByText('Recents')).not.toBeInTheDocument() // no sessions yet: no Recents at all
    expect(within(screen.getByRole('banner')).getByRole('img', { name: 'γada' })).toBeInTheDocument() // the wordmark
  })

  it('shows where the view is in the navbar, beside its own controls', async () => {
    emptyLibrary()
    const { router } = await renderApp('/')

    const trail = () => within(within(navbar()).getByRole('navigation', { name: 'Breadcrumb' }))
    expect(trail().getByText('Library')).toBeInTheDocument()
    await act(() => router.navigate({ to: '/sessions/new' }))
    expect(await within(navbar()).findByRole('heading', { level: 1, name: 'New session' })).toBeInTheDocument()
    await act(() => router.navigate({ to: '/collections' }))
    expect(await trail().findByRole('heading', { level: 1, name: 'Collections' })).toBeInTheDocument()
    expect(trail().getByRole('link', { name: 'Library' })).toBeInTheDocument()
  })

  it('leads to New session, offers no Settings, and shows no sessions when there are none', async () => {
    emptyLibrary()
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    expect(within(sidebar()).queryByRole('button', { name: 'Settings' })).toBeNull()
    await user.click(within(navbar()).getByRole('button', { name: 'New session' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/new'))
    expect(within(sidebar()).queryAllByRole('listitem').map((item) => item.textContent)).toEqual(['Library'])
  })

  it('leads to the Library from any view', async () => {
    emptyLibrary()
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    await user.click(within(sidebar()).getByRole('link', { name: 'Library' }))

    expect(router.state.location.pathname).toBe('/')
  })

  it('collapses to its icons and expands again, keeping its actions at hand', async () => {
    emptyLibrary()
    const user = userEvent.setup()
    await renderApp()
    expect(sidebarState()).toBe('expanded')
    // Expanded, its actions are in the navbar, beside the wordmark.
    expect(within(sidebar()).queryByRole('button', { name: 'New session' })).toBeNull()

    await user.click(within(navbar()).getByRole('button', { name: 'Close sidebar' }))

    // Collapsed, they are on its rail, and the navbar shows the γ alone.
    expect(sidebarState()).toBe('collapsed')
    expect(within(navbar()).getByRole('img', { name: 'γ' })).toBeInTheDocument()
    expect(within(navbar()).queryByRole('button')).toBeNull()
    expect(within(sidebar()).getByRole('button', { name: 'New session' })).toBeInTheDocument()
    expect(within(sidebar()).getByRole('link', { name: 'Library' })).toBeInTheDocument()
    await user.click(within(sidebar()).getByRole('button', { name: 'Open sidebar' }))
    expect(sidebarState()).toBe('expanded')
    expect(within(navbar()).getByRole('img', { name: 'γada' })).toBeInTheDocument()
  })

  it('collapses and expands with ⌘B or Ctrl+B', async () => {
    emptyLibrary()
    const user = userEvent.setup()
    await renderApp()

    await user.keyboard('{Control>}b{/Control}')
    expect(sidebarState()).toBe('collapsed')
    await user.keyboard('{Meta>}b{/Meta}')
    expect(sidebarState()).toBe('expanded')
  })

  it('slides over the view on a narrow screen, below the navbar, which opens and closes it, and closes once it has led somewhere', async () => {
    restore = narrowScreen()
    emptyLibrary()
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')
    expect(screen.queryByRole('navigation', { name: 'Application' })).not.toBeInTheDocument() // not beside the view

    await user.click(within(navbar()).getByRole('button', { name: 'Open sidebar' }))
    // The navbar stays usable above it, its actions only there.
    expect(within(sidebar()).queryByRole('button', { name: /sidebar|New session/ })).toBeNull()
    await user.click(within(navbar()).getByRole('button', { name: 'Close sidebar' }))
    await waitFor(() => expect(screen.queryByRole('navigation', { name: 'Application' })).not.toBeInTheDocument())
    await user.click(within(navbar()).getByRole('button', { name: 'Open sidebar' }))
    await user.click(within(sidebar()).getByRole('link', { name: 'Library' }))

    expect(router.state.location.pathname).toBe('/')
    await waitFor(() => expect(screen.queryByRole('navigation', { name: 'Application' })).not.toBeInTheDocument())
  })
})
