// The evidence viewer in a session, as the app runs it: opened from the analysis panel's sources (the answer's
// citations are text), showing the cited source's document with where the source is; closing it returns to where
// it was opened, focus included, and over the panel it closes alone.
import type { Session, Source, Turn, TurnDetails } from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { answer, json, page } from '@/test/api'
import { renderApp } from '@/test/render'

const SESSION: Session = {
  id: 's1',
  title: 'Privacy law',
  collection_id: 'c1',
  collection_name: 'Research',
  created_at: 'then',
  last_active_at: 'now',
  investigation: null,
}

const S1: Source = {
  key: 'S1',
  entity: 'block',
  id: 'b1',
  available: true,
  document_id: 'act',
  document_name: 'act.md',
  block_ids: ['b1'],
  unit_id: null,
  pages: [],
  section: 'Part 2',
}

const TURN: Turn = {
  number: 1,
  question: 'What does it protect?',
  state: 'finished',
  outcome: 'answered',
  reason: null,
  answer: 'It protects privacy [S1].',
  citations: ['S1'],
  sources: [S1],
  validation: 'valid',
  warnings: [],
  activity: [],
}

const DETAILS: TurnDetails = {
  number: 1,
  question: TURN.question,
  state: 'finished',
  outcome: 'answered',
  reason: null,
  started_at: '2026-12-03T10:00:00Z',
  last_activity_at: '2026-12-03T10:00:30Z',
  elapsed_seconds: 30,
  pauses: [],
  models: [],
  unusable_responses: 0,
  tool_calls: 1,
  failed_tool_calls: 0,
  activity: [],
  presented: [],
  sources: [{ ...S1, presented_in_turn: true }],
  validation: 'valid',
  warnings: [],
}

function served() {
  answer((request, url) => {
    if (request.method !== 'GET') return undefined
    switch (url.pathname) {
      case '/api/v1/sessions':
        return json(page([SESSION]))
      case '/api/v1/sessions/s1':
        return json(SESSION)
      case '/api/v1/sessions/s1/conversation':
        return json({ session: SESSION, turns: [TURN], cursor: 5 })
      case '/api/v1/sessions/s1/turns/1/details':
        return json(DETAILS)
      case '/api/v1/documents/act':
        return json({ id: 'act', name: 'act.md', file_type: 'md', created_at: 'then', processing: { status: 'ready' } })
      case '/api/v1/documents/act/file':
        return new Response('# The act\n\nIt protects privacy.\n', { headers: { 'content-type': 'text/markdown' } })
    }
    return undefined
  })
}

describe('the evidence viewer in a session', () => {
  it('leaves the answer as written: its citations are text, and a click on them opens the analysis panel', async () => {
    served()
    await renderApp('/sessions/s1')
    const user = userEvent.setup()

    const answer = await screen.findByText('It protects privacy [S1].')
    expect(within(answer).queryByRole('button')).toBeNull()
    await user.click(answer)

    expect(await screen.findByRole('dialog', { name: 'Analysis of question 1' })).toBeInTheDocument()
  })

  it('opens from the analysis panel over it: Escape closes the viewer alone, then the panel', async () => {
    served()
    await renderApp('/sessions/s1')
    const user = userEvent.setup()
    await user.click(await screen.findByText(/It protects privacy/))
    const panel = await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    const reference = await within(panel).findByRole('button', { name: /\[S1\]/ })

    await user.click(reference)

    expect(await screen.findByRole('dialog', { name: 'act.md' })).toBeInTheDocument()
    // The panel is kept beneath it (hidden from assistive technology while the viewer, a modal, is open).
    expect(screen.getAllByRole('dialog', { hidden: true }).map((dialog) => dialog.textContent?.slice(0, 22))).toEqual([
      'Analysis of question 1',
      'act.mdact.md[S1] · Par',
    ])

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'act.md' })).toBeNull())
    expect(screen.getByRole('dialog', { name: 'Analysis of question 1' })).toBeInTheDocument()
    expect(reference).toHaveFocus()

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })
})
