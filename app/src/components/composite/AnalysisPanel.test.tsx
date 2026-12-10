import { ApiError, type AnalysisRun, type ConfiguredModel, type PresentedDocument, type SourceDetail, type TurnDetails } from '@yada/core'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { AnalysisPanel } from './AnalysisPanel'

function source(key: string, more: Partial<SourceDetail> = {}): SourceDetail {
  return {
    key,
    entity: 'block',
    id: `block-${key}`,
    available: true,
    document_id: 'act',
    document_name: 'act.pdf',
    block_ids: [`block-${key}`],
    unit_id: null,
    pages: [4],
    section: 'Part 2',
    presented_in_turn: true,
    ...more,
  }
}

const blocks = (full: number, part: number, not: number, unavailable = 0) => ({
  presented_in_full: full,
  presented_in_part: part,
  not_presented: not,
  unavailable,
})

const ACT: PresentedDocument = {
  document_id: 'act',
  document_name: 'act.pdf',
  blocks: blocks(42, 17, 310, 3),
  sections: [
    { heading: 'Part 1', pages: [1, 3], blocks: blocks(0, 0, 40) },
    { heading: null, pages: [4, 9], blocks: blocks(42, 2, 10, 3) },
    { heading: 'Part 3', pages: [10, 12], blocks: blocks(0, 15, 260) },
  ],
}

function configured(more: Partial<ConfiguredModel> = {}): ConfiguredModel {
  return {
    profile: 'gemma4-31b',
    display_name: 'gemma4-31b',
    provider: 'ollama',
    name: 'gemma4:31b',
    revision: null,
    context_window: 262_144,
    max_output_tokens: 24_000,
    ...more,
  }
}

const took = (role: 'analysing' | 'curating', name: string, count: number) => ({
  role,
  provider: 'ollama',
  name,
  revision: null,
  count,
  input_tokens: null,
  output_tokens: null,
  cached_input_tokens: null,
})

const STARTED: AnalysisRun = {
  attempt: 1,
  started_at: '2026-12-03T10:00:00Z',
  investigator: configured({ display_name: 'Gemma 4 31B' }),
  curator: configured(),
  events: 14,
  models: [took('analysing', 'gemma4:31b', 4), took('curating', 'gemma4:31b', 2)],
  curations: 2,
  curation_failures: 0,
}

const RESUMED: AnalysisRun = {
  attempt: 2,
  started_at: '2026-12-03T11:00:00Z',
  investigator: configured({ profile: 'luna', display_name: 'Luna', provider: 'openai_responses', name: 'luna' }),
  curator: configured({ profile: null, display_name: 'gemma4:31b', context_window: 32_768 }),
  events: 9,
  models: [{ ...took('analysing', 'luna', 3), provider: 'openai_responses' }],
  curations: 0,
  curation_failures: 0,
}

function details(more: Partial<TurnDetails> = {}): TurnDetails {
  return {
    number: 2,
    question: 'What does the act protect?',
    state: 'finished',
    outcome: 'answered',
    reason: null,
    started_at: '2026-12-03T10:00:00Z',
    last_activity_at: '2026-12-03T10:04:12Z',
    elapsed_seconds: 252,
    pauses: [],
    models: [
      {
        role: 'analysing',
        provider: 'openai',
        name: 'gpt-oss-120b',
        revision: null,
        count: 12,
        input_tokens: 48210,
        output_tokens: 3120,
        cached_input_tokens: null,
      },
      {
        role: 'curating',
        provider: null,
        name: 'curator-small',
        revision: null,
        count: 3,
        input_tokens: null,
        output_tokens: null,
        cached_input_tokens: null,
      },
    ],
    unusable_responses: 1,
    tool_calls: 9,
    failed_tool_calls: 2,
    activity: [
      {
        position: 3,
        at: '2026-12-03T10:00:05Z',
        kind: 'tool',
        text: 'Searched the collection for “privacy”.',
        failed: false,
        returned: { passages: 8, documents: 2 },
        curation: null,
        model: null,
        tool: null,
      },
      {
        position: 5,
        at: '2026-12-03T10:00:09Z',
        kind: 'tool',
        text: 'Read page 40 of act.pdf.',
        failed: true,
        returned: null,
        curation: null,
        model: null,
        tool: null,
      },
      {
        position: 7,
        at: '2026-12-03T10:01:00Z',
        kind: 'condensed',
        text: 'Condensed its earlier analysis to fit the context.',
        failed: false,
        returned: null,
        curation: {
          drawn_from: 12,
          available: 30,
          condensed: 2,
          history_tokens: 3200,
          context_tokens: 9800,
          budget_tokens: 8000,
          seconds: 4.25,
        },
        model: null,
        tool: null,
      },
      {
        position: 9,
        at: '2026-12-03T10:02:00Z',
        kind: 'model',
        text: 'Continued with gpt-oss-20b.',
        failed: false,
        returned: null,
        curation: null,
        model: 'gpt-oss-20b',
        tool: null,
      },
      {
        position: 11,
        at: '2026-12-03T10:02:30Z',
        kind: 'tool',
        text: 'Used search_passages.',
        failed: false,
        returned: null,
        curation: null,
        model: null,
        tool: 'search_passages',
      },
    ],
    presented: [ACT, { document_id: 'gone', document_name: null, blocks: null, sections: [] }],
    sources: [
      source('S4', { available: false, document_id: null, document_name: null, pages: [], section: null, presented_in_turn: null }),
      source('S1'),
      source('S3', { presented_in_turn: false, pages: [7, 8], section: null }),
      source('S2', { document_id: 'notes', document_name: 'notes.md', pages: [] }),
    ],
    validation: 'partially_valid',
    warnings: ['S9 does not refer to a passage that was presented.'],
    runs: [],
    ...more,
  }
}

function show(props: Partial<Parameters<typeof AnalysisPanel>[0]> = {}) {
  const callbacks = { onClose: vi.fn(), onReturnFocus: vi.fn(), onOpenSource: vi.fn() }
  render(
    <>
      <p>The conversation</p>
      <button type="button" data-details-opener="">
        Another answer
      </button>
      <AnalysisPanel
        turn={{ number: 2, question: 'What does the act protect?' }}
        details={details()}
        error={null}
        {...callbacks}
        {...props}
      />
    </>,
  )
  return callbacks
}

const section = (name: string) => screen.getByRole('region', { name })

describe('the analysis panel', () => {
  it('is a dialog named for its turn, with an overview, its runs, the activity, and the sources and validation', () => {
    show()

    const panel = screen.getByRole('dialog', { name: 'Analysis of question 2' })
    expect(within(panel).getByText('What does the act protect?')).toBeInTheDocument()
    expect(within(panel).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual([
      'Overview',
      'Runs',
      'Activity',
      'Sources and validation',
    ])
  })

  it('gives the overview: how it ended, its time (waiting included), models by role, tool calls and documents', () => {
    show()
    const overview = section('Overview')

    expect(within(overview).getByText('Answered')).toBeInTheDocument()
    expect(within(overview).getByText('4 min 12 s')).toBeInTheDocument()
    expect(within(overview).getByText(/including any time it waited/)).toBeInTheDocument()
    expect(within(overview).getByText('None')).toBeInTheDocument() // no pauses
    expect(within(overview).getByText('Analysing: 12 model calls')).toBeInTheDocument()
    expect(within(overview).getByText('Tokens: 48,210 in, 3,120 out, not reported cached in')).toBeInTheDocument()
    // A curator's curations are never called model calls.
    expect(within(overview).getByText('Curating the context: 3 curations')).toBeInTheDocument()
    expect(within(overview).getByText(/A curation can make several model calls/)).toBeInTheDocument()
    expect(within(overview).getByText('Tokens not reported')).toBeInTheDocument()
    expect(within(overview).getByText(/1 response could not be used/)).toBeInTheDocument()
    expect(within(overview).getByText('9, 2 failed')).toBeInTheDocument()
    expect(within(overview).getByText('2 with content presented, 2 cited')).toBeInTheDocument()
  })

  it.each([
    [{ state: 'paused' as const, outcome: 'stopped', reason: 'It was stopped on request.' }, 'Stopped'],
    [{ state: 'paused' as const, outcome: 'step_limit', reason: 'It reached its step limit.' }, 'Paused'],
    [{ state: 'interrupted' as const, outcome: null, reason: 'It stopped before it finished.' }, 'Interrupted'],
  ])('says how a turn that did not answer ended, and why (%o)', (ended, word) => {
    show({
      details: details({
        ...ended,
        validation: null,
        warnings: [],
        sources: [],
        pauses: [{ position: 9, at: '2026-12-03T10:03:00Z', outcome: 'stopped', reason: 'It was stopped on request.' }],
      }),
    })
    const overview = section('Overview')

    expect(within(overview).getByText(word)).toBeInTheDocument()
    expect(within(overview).getAllByText(ended.reason).length).toBeGreaterThan(0)
    expect(within(section('Sources and validation')).getByText(/no answer, so no citations to check/)).toBeInTheDocument()
  })

  it('lists the runs in the order they began, each one configured apart from what took part', () => {
    show({ details: details({ runs: [STARTED, RESUMED] }) })
    const runs = within(section('Runs')).getAllByRole('listitem').filter((item) => item.parentElement?.tagName === 'OL')

    expect(runs.map((run) => within(run).getByRole('heading', { level: 4 }).textContent?.split(' · ')[0])).toEqual([
      'Started',
      'Resumed',
    ])
    // Configured: as recorded when the run began.
    expect(runs[0]).toHaveTextContent('Investigator: Gemma 4 31B')
    expect(runs[0]).toHaveTextContent('ollama · gemma4:31b · 262,144-token window')
    expect(runs[0]).toHaveTextContent('Curator: gemma4-31b')
    expect(runs[1]).toHaveTextContent('Investigator: Luna')
    expect(runs[1]).toHaveTextContent(/Curator: gemma4:31b.*configured by the server's settings/)
    // Took part: from the run's own events; a curator configured but not needed takes no part.
    expect(runs[0]).toHaveTextContent('Analysing: gemma4:31b (4 model calls)')
    expect(runs[0]).toHaveTextContent('Curating: gemma4:31b (2 curations)')
    expect(runs[1]).toHaveTextContent('Analysing: luna (3 model calls)')
    expect(runs[1]).not.toHaveTextContent('Curating:')
  })

  it.each([
    [{ curations: 2, curation_failures: 0 }, 'Performed 2 times'],
    [{ curations: 0, curation_failures: 1 }, 'Failed 1 time'],
    [{ curations: 1, curation_failures: 2 }, 'Performed 1 time; failed 2 times'],
    [{ curations: 0, curation_failures: 0 }, 'Not needed'],
  ])('says whether curation was performed, failed or not needed (%o)', (curation, said) => {
    show({ details: details({ runs: [{ ...STARTED, ...curation }] }) })

    expect(within(section('Runs')).getByText(said)).toBeInTheDocument()
  })

  it('says an attempt that ended before its first step recorded nothing, and claims nothing of its curation', () => {
    const nothing = { ...STARTED, events: 0, models: [], curations: 0 }
    show({ details: details({ runs: [nothing, { ...RESUMED, attempt: 2 }] }) })
    const runs = section('Runs')

    expect(within(runs).getByText('Nothing recorded: it ended before its first step.')).toBeInTheDocument()
    expect(within(runs).getAllByText('Not needed')).toHaveLength(1) // the second run's only
  })

  it('tells runs from before configurations were recorded as unrecorded, never inferred', () => {
    const legacy: AnalysisRun = {
      ...STARTED,
      attempt: null,
      started_at: null,
      investigator: null,
      curator: null,
    }
    const unrecorded = { ...legacy, models: [took('analysing', 'gemma4:31b', 4)], curations: 0 }
    show({ details: details({ runs: [unrecorded, { ...RESUMED, attempt: 1 }] }) })
    const runs = section('Runs')

    expect(within(runs).getAllByRole('heading', { level: 4 }).map((h) => h.textContent?.split(' · ')[0])).toEqual([
      'Before configurations were recorded',
      'Resumed',
    ])
    expect(within(runs).getByText(/Not recorded: this run began before configurations were recorded/)).toBeInTheDocument()
    // What took part is still told, from its events; that curation was not needed is not claimed without a curator.
    // The model's name is set apart (in the Technical typeface), within its line.
    expect(
      within(runs).getByText((_, element) => element?.tagName === 'P' && /^Analysing: gemma4:31b\b/.test(element.textContent ?? '')),
    ).toBeInTheDocument()
    expect(within(runs).getByText('None recorded')).toBeInTheDocument()
  })

  it('lists the activity in order, with what failed, what searches returned, curation sizes and model changes', () => {
    show()
    const steps = within(section('Activity')).getAllByRole('listitem')

    expect(steps).toHaveLength(5)
    expect(steps[0]).toHaveTextContent('Searched the collection for “privacy”.')
    expect(steps[0]).toHaveTextContent('Returned 8 new passages from 2 documents.')
    expect(steps[1]).toHaveTextContent('Read page 40 of act.pdf. Failed.')
    expect(steps[2]).toHaveTextContent('Drew on 12 of 30 earlier entries, condensed 2 times')
    expect(steps[2]).toHaveTextContent('Took 4.3 s.')
    expect(steps[3]).toHaveTextContent('Continued with gpt-oss-20b.')
    expect(steps[4]).toHaveTextContent('Used search_passages.')
    // The identifiers the words contain (the API gives them apart) are set apart from the words around them.
    expect(within(steps[3]).getByText('gpt-oss-20b')).toHaveClass('type-identifier')
    expect(within(steps[4]).getByText('search_passages')).toHaveClass('type-identifier')
    expect(within(steps[0]).getByRole('time')).toHaveAttribute('datetime', '2026-12-03T10:00:05Z')
  })

  it('says how the citations check out without claiming correctness, with the warnings', () => {
    show()
    const sources = section('Sources and validation')

    expect(within(sources).getByText('Some citations do not refer to a passage that was presented.')).toBeInTheDocument()
    expect(within(sources).getByText('S9 does not refer to a passage that was presented.')).toBeInTheDocument()
    expect(within(sources).getByText(/does not establish whether the answer is correct/)).toBeInTheDocument()
  })

  it('groups the resolved sources by document, in citation order, telling apart those presented earlier and those gone', () => {
    show()
    const sources = screen.getByRole('list', { name: 'Sources' })
    const listed = (name: string) =>
      within(within(sources).getByRole('list', { name })).getAllByRole('listitem').map((item) => item.textContent)

    expect(listed('Sources from act.pdf')).toEqual([
      '[S1] · p. 4 · Part 2',
      '[S3] · p. 7–8 · presented for an earlier question',
    ])
    expect(listed('Sources from notes.md')).toEqual(['[S2] · Part 2'])
    expect(listed('Sources from No longer stored')).toEqual(['[S4]']) // last, by key only
    expect(within(sources).getByText(/their documents have since been deleted/)).toBeInTheDocument()
    // Citations that did not resolve are never sources: the warnings name them.
    expect(screen.getByText(/Citations that did not resolve are not sources/)).toBeInTheDocument()
    expect(within(screen.getByRole('list', { name: 'Warnings' })).getByText(/S9/)).toBeInTheDocument()
    expect(within(sources).queryByText(/S9/)).toBeNull()
  })

  it('opens a source from its reference, unless its document is no longer stored', async () => {
    const { onOpenSource, onClose } = show()
    const sources = within(screen.getByRole('list', { name: 'Sources' }))

    await userEvent.setup().click(sources.getByRole('button', { name: /\[S1\]/ }))

    expect(onOpenSource).toHaveBeenCalledWith(expect.objectContaining({ key: 'S1' }))
    expect(onClose).not.toHaveBeenCalled()
    expect(sources.getAllByRole('button')).toHaveLength(3) // S4's document is gone: no button
  })

  it('counts what was presented of each document, four counts kept apart, and its sections on request', async () => {
    show()
    const user = userEvent.setup()
    const sources = section('Sources and validation')

    const act = within(sources).getByRole('button', { name: /act\.pdf.*In full/ })
    expect(act).toHaveTextContent('In full 42 · In part 17 · Not presented 310 · Unavailable 3')
    expect(act).toHaveAttribute('aria-expanded', 'false')
    expect(within(sources).getByText(/Cannot be measured now/)).toBeInTheDocument() // the deleted one
    expect(within(sources).queryByText(/%/)).toBeNull() // never one combined figure

    await user.click(act)
    const listed = () =>
      within(within(sources).getByRole('list', { name: 'Sections of act.pdf' }))
        .getAllByRole('listitem')
        .map((item) => item.firstChild?.textContent)
    expect(listed()).toEqual(['(heading unavailable) · p. 4–9', 'Part 3 · p. 10–12']) // only those with content presented

    await user.click(within(sources).getByRole('button', { name: 'Show all 3 sections' }))
    expect(listed()).toEqual(['Part 1 · p. 1–3', '(heading unavailable) · p. 4–9', 'Part 3 · p. 10–12'])
    await user.click(within(sources).getByRole('button', { name: 'Show only sections with content presented' }))
    expect(listed()).toHaveLength(2)
  })

  it('says when no document content was presented', () => {
    show({ details: details({ presented: [] }) })

    expect(within(section('Sources and validation')).getByText('No document content was presented.')).toBeInTheDocument()
  })

  it('says it is reading the details', () => {
    show({ details: undefined })
    expect(screen.getByRole('progressbar', { name: 'Reading the analysis' })).toBeInTheDocument()
  })

  it('says why the details cannot be read', () => {
    show({ details: undefined, error: new ApiError(500, 'internal error') })
    expect(screen.getByRole('alert')).toHaveTextContent('Cannot read this analysis')
  })

  it.each([
    ['Escape', async (user: ReturnType<typeof userEvent.setup>) => user.keyboard('{Escape}')],
    ['its close button', async (user: ReturnType<typeof userEvent.setup>) => user.click(screen.getByRole('button', { name: 'Close' }))],
  ])('closes with %s', async (_, dismiss) => {
    const { onClose } = show()
    await dismiss(userEvent.setup())
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('stays open beside the conversation on a click in it (the conversation stays in use)', async () => {
    const { onClose } = show()
    await userEvent.setup().click(screen.getByText('The conversation'))
    expect(onClose).not.toHaveBeenCalled()
  })

  it('closes with a click outside it where it slides over the conversation (a narrower screen)', async () => {
    const wide = window.matchMedia
    vi.stubGlobal('matchMedia', (query: string) => ({ ...wide(query), matches: true }))
    try {
      const { onClose } = show()
      await userEvent.setup().click(screen.getByText('The conversation'))
      expect(onClose).toHaveBeenCalledOnce()
    } finally {
      vi.stubGlobal('matchMedia', wide)
    }
  })

  it('stays open on a click on what opens a turn’s details (which switches it instead)', async () => {
    const wide = window.matchMedia
    vi.stubGlobal('matchMedia', (query: string) => ({ ...wide(query), matches: true })) // over the conversation
    const { onClose } = show()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Another answer' }))
    expect(onClose).not.toHaveBeenCalled()
    vi.stubGlobal('matchMedia', wide)
  })

  it('moves focus into itself as it opens', () => {
    show()
    expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement)
  })
})
