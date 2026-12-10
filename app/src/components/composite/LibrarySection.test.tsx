import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Plus, Search } from 'lucide-react'
import { describe, expect, it, vi } from 'vitest'

import { LibrarySection, type SectionAction } from './LibrarySection'

/** A section with a creator (which can close itself) and, when asked, a search. */
function setup(extra: Partial<SectionAction> | null = null) {
  const user = userEvent.setup()
  const actions: SectionAction[] = [
    {
      label: 'New collection',
      icon: Plus,
      panel: (close) => (
        <>
          <input type="file" hidden />
          <input aria-label="Collection name" />
          <button type="button" onClick={close}>
            Done
          </button>
        </>
      ),
    },
  ]
  if (extra) actions.push({ label: 'Search', icon: Search, panel: () => <input aria-label="Search" />, ...extra })
  render(
    <LibrarySection title="Collections" actions={actions}>
      <p>No collections yet.</p>
    </LibrarySection>,
  )
  return { user, action: screen.getByRole('button', { name: 'New collection' }) }
}

describe('LibrarySection', () => {
  it('shows its heading, its action and its contents, with the panel closed', () => {
    const { action } = setup()

    expect(screen.getByRole('region', { name: 'Collections' })).toBeInTheDocument()
    expect(screen.getByText('No collections yet.')).toBeInTheDocument()
    expect(action).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('textbox', { name: 'Collection name' })).not.toBeInTheDocument()
  })

  it('reveals the panel in place and moves focus into it, past what is hidden', async () => {
    const { user, action } = setup()

    await user.click(action)

    expect(action).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('textbox', { name: 'Collection name' })).toHaveFocus()
  })

  it('closes with Escape and returns focus to the action', async () => {
    const { user, action } = setup()
    await user.click(action)

    await user.keyboard('{Escape}')

    expect(action).toHaveAttribute('aria-expanded', 'false')
    expect(action).toHaveFocus()
  })

  it('closes when the panel is done, returning focus to the action', async () => {
    const { user, action } = setup()
    await user.click(action)

    await user.click(screen.getByRole('button', { name: 'Done' }))

    expect(action).toHaveAttribute('aria-expanded', 'false')
    expect(action).toHaveFocus()
  })

  it('discards what was entered in the panel when it closes', async () => {
    const { user, action } = setup()
    await user.click(action)
    await user.keyboard('Research')

    await user.click(action)
    await user.click(action)

    expect(screen.getByRole('textbox', { name: 'Collection name' })).toHaveValue('')
  })

  it('closes with the action again', async () => {
    const { user, action } = setup()
    await user.click(action)

    await user.click(action)

    expect(action).toHaveAttribute('aria-expanded', 'false')
  })

  it('shows its actions in order, each opening and closing its own panel, and says when one closes', async () => {
    const onClose = vi.fn()
    const { user, action } = setup({ onClose })
    const search = screen.getByRole('button', { name: 'Search' })
    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual(['New collection', 'Search'])

    await user.click(action)
    await user.click(search)

    expect(screen.getByRole('textbox', { name: 'Search' })).toHaveFocus()
    expect(screen.getByRole('textbox', { name: 'Collection name' })).toBeInTheDocument() // still open
    await user.keyboard('{Escape}')
    expect(search).toHaveAttribute('aria-expanded', 'false')
    expect(search).toHaveFocus()
    expect(onClose).toHaveBeenCalledOnce()
    expect(action).toHaveAttribute('aria-expanded', 'true')
  })

  it('opens a panel from the start when asked, without taking focus', () => {
    setup({ defaultOpen: true })

    expect(screen.getByRole('button', { name: 'Search' })).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('textbox', { name: 'Search' })).not.toHaveFocus()
  })
})
