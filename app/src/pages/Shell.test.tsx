import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page } from '@/test/api'
import { renderApp } from '@/test/render'

/** An empty library: the views have nothing to show, the sidebar is all there is. */
function emptyLibrary() {
  answer(() => json(page([])))
}

const sidebar = () => screen.getByRole('navigation', { name: 'Application' })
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
    expect(within(sidebar()).getByText('Recents')).toBeInTheDocument()
    expect(within(screen.getByRole('banner')).getByRole('img', { name: 'γada' })).toBeInTheDocument() // the wordmark
  })

  it('offers New session and Settings, not yet available, and shows no sessions', async () => {
    emptyLibrary()
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')

    const newSession = within(sidebar()).getByRole('button', { name: 'New session' })
    const settings = within(sidebar()).getByRole('button', { name: 'Settings' })
    expect(newSession).toHaveAttribute('aria-disabled', 'true')
    expect(settings).toHaveAttribute('aria-disabled', 'true')
    await user.click(newSession)
    expect(router.state.location.pathname).toBe('/collections') // it does nothing yet
    expect(within(sidebar()).queryAllByRole('listitem').map((item) => item.textContent)).toEqual(['Library', 'Settings'])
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

    await user.click(within(sidebar()).getByRole('button', { name: 'Close sidebar' }))

    expect(sidebarState()).toBe('collapsed')
    expect(within(sidebar()).getByRole('button', { name: 'New session' })).toBeInTheDocument()
    expect(within(sidebar()).getByRole('link', { name: 'Library' })).toBeInTheDocument()
    await user.click(within(sidebar()).getByRole('button', { name: 'Open sidebar' }))
    expect(sidebarState()).toBe('expanded')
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

  it('slides over the view on a narrow screen, from the navbar, and closes once it has led somewhere', async () => {
    restore = narrowScreen()
    emptyLibrary()
    const user = userEvent.setup()
    const { router } = await renderApp('/collections')
    expect(screen.queryByRole('navigation', { name: 'Application' })).not.toBeInTheDocument() // not beside the view

    await user.click(within(screen.getByRole('banner')).getByRole('button', { name: 'Open sidebar' }))
    await user.click(within(sidebar()).getByRole('link', { name: 'Library' }))

    expect(router.state.location.pathname).toBe('/')
    await waitFor(() => expect(screen.queryByRole('navigation', { name: 'Application' })).not.toBeInTheDocument())
  })
})
