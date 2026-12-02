import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { LibrarySection } from './LibrarySection'

function setup() {
  const user = userEvent.setup()
  render(
    <LibrarySection
      title="Collections"
      action="New collection"
      panel={(close) => (
        <>
          <input type="file" hidden />
          <input aria-label="Collection name" />
          <button type="button" onClick={close}>
            Done
          </button>
        </>
      )}
    >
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
})
