// The evidence viewer in a session, as the app runs it: opened from the analysis panel's sources (the answer's
// citations are text), showing the cited source's document with where the source is; closing it returns to where
// it was opened, focus included, and over the panel it closes alone.
import type { BlockLocations, Session, Source, Turn, TurnDetails } from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { answer, FAKE_API, fakeFetch, json, page, requests } from '@/test/api'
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
  document_file_type: 'pdf',
  section_path: [],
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
  runs: [],
}

/** The viewer reads a document's file with the browser's fetch, at the API's own path: in these tests, from the fake
 * API too, so the document is rendered. */
const browserFetch = globalThis.fetch
beforeEach(() => {
  globalThis.fetch = (input, init) => fakeFetch(new URL(String(input instanceof Request ? input.url : input), FAKE_API), init)
})
afterEach(() => {
  globalThis.fetch = browserFetch
})

const LOCATED: BlockLocations = { blocks: [{ block_id: 'b1', type: 'body', lines: [3, 3], paragraphs: null, regions: null }], missing: [] }

/** Session s1, its turn and its details, and document act.md, whose block b1 is its paragraph on line 3. `blockIds`
 * are the blocks S1 names; `located` is where the API says they are. */
function served(blockIds: string[] = ['b1'], located: BlockLocations = LOCATED, format: 'md' | 'docx' | 'pdf' = 'md') {
  const details = { ...DETAILS, sources: [{ ...S1, block_ids: blockIds, presented_in_turn: true }] }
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
        return json(details)
      case '/api/v1/documents/act/locations':
        return json(located)
      case '/api/v1/documents/act':
        return json({ id: 'act', name: 'act.md', file_type: format, created_at: 'then', processing: { status: 'ready' } })
      case '/api/v1/documents/act/file':
        // A DOCX or a PDF is not rendered here (their renderers need a browser): its file is said to be missing.
        if (format !== 'md') return json({ detail: 'no file' }, 404)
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
    const reference = await within(panel).findByRole('button', { name: /^S1\b/ })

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

describe('the evidence viewer on a Markdown source', () => {
  async function openS1() {
    await renderApp('/sessions/s1')
    const user = userEvent.setup()
    await user.click(await screen.findByText(/It protects privacy/))
    const panel = await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    await user.click(await within(panel).findByRole('button', { name: /^S1\b/ }))
    return screen.findByRole('dialog', { name: 'act.md' })
  }
  const highlighted = (viewer: HTMLElement) => [...viewer.querySelectorAll('[data-evidence]')].map((e) => e.textContent)

  it('asks where the source’s blocks are, in one request, and highlights them', async () => {
    served()
    const viewer = await openS1()

    await waitFor(() => expect(highlighted(viewer)).toEqual(['It protects privacy.']))
    const asked = requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents/act/locations')
    expect(asked.map((r) => new URL(r.url).searchParams.getAll('block'))).toEqual([['b1']])
    expect(within(viewer).queryByText(/cannot be found/)).toBeNull()
  })

  it('highlights the blocks found, and says when some were not', async () => {
    served(['b1', 'b9'], { ...LOCATED, missing: ['b9'] })
    const viewer = await openS1()

    await waitFor(() => expect(highlighted(viewer)).toEqual(['It protects privacy.']))
    expect(within(viewer).getByText(/Some of its blocks cannot be found/)).toBeInTheDocument()
  })

  it('says when none of its blocks can be found, and highlights nothing', async () => {
    served(['b9'], { blocks: [], missing: ['b9'] })
    const viewer = await openS1()

    expect(await within(viewer).findByText(/Its place in the document as stored now cannot be found/)).toBeInTheDocument()
    expect(await within(viewer).findByText('It protects privacy.')).toBeInTheDocument() // the document, unmarked
    expect(highlighted(viewer)).toEqual([])
  })
})

describe('the evidence viewer on a DOCX source', () => {
  it('asks for the marked copy, and says which blocks cannot be highlighted in this view', async () => {
    const located: BlockLocations = {
      blocks: [
        { block_id: 'b1', type: 'body', lines: null, paragraphs: [3, 4], regions: null },
        { block_id: 'f1', type: 'furniture', lines: null, paragraphs: null, regions: null }, // a footnote
      ],
      missing: [],
    }
    served(['b1', 'f1'], located, 'docx')
    await renderApp('/sessions/s1')
    const user = userEvent.setup()
    await user.click(await screen.findByText(/It protects privacy/))
    const panel = await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    await user.click(await within(panel).findByRole('button', { name: /^S1\b/ }))

    const viewer = await screen.findByRole('dialog', { name: 'act.md' })
    expect(await within(viewer).findByText(/Some of its blocks cannot be highlighted in this view/)).toBeInTheDocument()
    const files = () => requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents/act/file')
    await waitFor(() => expect(files().map((r) => new URL(r.url).searchParams.get('view'))).toEqual(['marked']))
  })
})

describe('the evidence viewer on a PDF source', () => {
  async function openS1() {
    await renderApp('/sessions/s1')
    const user = userEvent.setup()
    await user.click(await screen.findByText(/It protects privacy/))
    const panel = await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    await user.click(await within(panel).findByRole('button', { name: /^S1\b/ }))
    return screen.findByRole('dialog', { name: 'act.md' })
  }

  it('says when the document records no block locations, and shows the cited page instead', async () => {
    served(['b1'], { blocks: [{ block_id: 'b1', type: 'body', lines: null, paragraphs: null, regions: null }], missing: [] }, 'pdf')
    const viewer = await openS1()

    expect(
      await within(viewer).findByText('Block locations are not recorded for this document. Showing the cited page instead.'),
    ).toBeInTheDocument()
  })

  it('says nothing more when the blocks have their regions', async () => {
    const regions = [[0, 72, 99.25, 116.47, 112.99]]
    served(['b1'], { blocks: [{ block_id: 'b1', type: 'body', lines: null, paragraphs: null, regions }], missing: [] }, 'pdf')
    const viewer = await openS1()

    await waitFor(() => expect(requests.some((r) => new URL(r.url).pathname.endsWith('/locations'))).toBe(true))
    expect(within(viewer).queryByText(/not recorded|cannot be found|cannot be highlighted/)).toBeNull()
  })
})
