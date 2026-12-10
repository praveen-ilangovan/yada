import {
  ApiError,
  type AnalysisRun,
  type ConfiguredModel,
  type PresentedDocument,
  type SourceDetail,
  type StepTarget,
  type StructuredActivity,
  type TurnDetails,
} from '@yada/core'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { TooltipProvider } from '@/components/ui/tooltip'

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
    document_file_type: 'pdf',
    section_path: [{ block_id: 'part-2', heading: 'Part 2' }],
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
  document_file_type: 'pdf',
  blocks: blocks(42, 17, 310, 3),
  sections: [
    { heading: 'Part 1', pages: [1, 3], blocks: blocks(0, 0, 40) },
    { heading: null, pages: [4, 9], blocks: blocks(42, 2, 10, 3) },
    { heading: 'Part 3', pages: [10, 12], blocks: blocks(0, 15, 260) },
  ],
}

function facts(more: Partial<StructuredActivity> = {}): StructuredActivity {
  return { action: 'read_section', tool: 'read_section', query: null, page: null, targets: [], newly_presented: null, ...more }
}

const actTarget: StepTarget = {
  role: 'document',
  key: 'D1',
  resolved: true,
  kind: 'document',
  entity: 'document',
  id: 'act',
  available: true,
  document_id: 'act',
  document_name: 'act.pdf',
  document_file_type: 'pdf',
  section_path: null,
  pages: [],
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
    provider_name: null,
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
  display_name: null,
  provider_name: null,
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
        display_name: null,
        provider_name: null,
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
        display_name: null,
        provider_name: null,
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
        started_at: '2026-12-03T10:00:04Z',
        structured: facts({ action: 'search_passages', tool: 'search_collection', query: 'privacy' }),
        revision: null,
        previous_model: null,
        previous_revision: null,
        outcome: null,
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
        started_at: null,
        structured: facts({ action: 'read_page', tool: 'read_page', page: 40, targets: [actTarget] }),
        revision: null,
        previous_model: null,
        previous_revision: null,
        outcome: null,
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
        started_at: null,
        structured: null,
        revision: null,
        previous_model: null,
        previous_revision: null,
        outcome: null,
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
        started_at: null,
        structured: null,
        revision: null,
        previous_model: 'gpt-oss-120b',
        previous_revision: null,
        outcome: null,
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
        started_at: null,
        structured: null,
        revision: null,
        previous_model: null,
        previous_revision: null,
        outcome: null,
      },
    ],
    presented: [ACT, { document_id: 'gone', document_name: null, document_file_type: null, blocks: null, sections: [] }],
    sources: [
      source('S4', {
        available: false,
        document_id: null,
        document_name: null,
        pages: [],
        section: null,
        document_file_type: null,
        section_path: null,
        presented_in_turn: null,
      }),
      source('S1'),
      source('S3', { presented_in_turn: false, pages: [7, 8], section: null, section_path: [] }),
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
    <TooltipProvider>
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
    </TooltipProvider>,
  )
  return callbacks
}

const section = (name: string) => screen.getByRole('region', { name: new RegExp(`^${name}`) })

/** Opens a section the panel starts with closed. */
async function open(name: string) {
  await userEvent.setup().click(within(section(name)).getByRole('button', { name: new RegExp(`^${name}`) }))
  return section(name)
}

describe('the analysis panel', () => {
  it('is a dialog named for its turn, evidence first: overview, sources, documents presented, activity, runs', () => {
    show({ details: details({ runs: [STARTED] }) })

    const panel = screen.getByRole('dialog', { name: 'Analysis of question 2' })
    expect(within(panel).getByText('What does the act protect?')).toBeInTheDocument()
    expect(within(panel).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual([
      'Overview',
      'Sources and validation (4), 4 sources',
      'Documents presented (2), 2 documents',
      'Activity (5), 5 steps',
      'Runs (1), 1 run',
    ])
  })

  it('opens the overview and the sources at first, the rest on request, each on its own', async () => {
    show()
    const expanded = () =>
      within(screen.getByRole('dialog'))
        .getAllByRole('heading', { level: 3 })
        .map((h) => within(h).getByRole('button').getAttribute('aria-expanded'))

    expect(expanded()).toEqual(['true', 'true', 'false', 'false', 'false'])
    await open('Activity')
    expect(expanded()).toEqual(['true', 'true', 'false', 'true', 'false'])
    await userEvent.setup().click(within(section('Overview')).getByRole('button', { name: 'Overview' }))
    expect(expanded()).toEqual(['false', 'true', 'false', 'true', 'false'])
  })

  it('sums up how it ended, its time, its model calls and tool calls, then the rest beneath', () => {
    show()
    const overview = section('Overview')
    const figure = (term: string) => within(overview).getByText(term, { selector: 'dt' }).parentElement

    expect(figure('Outcome')).toHaveTextContent('Answered')
    expect(figure('Elapsed')).toHaveTextContent('4 min 12 s')
    // The analyser's calls; a curator's curations, and responses that could not be used, are counted apart.
    expect(figure('Model calls')).toHaveTextContent('12' + '3 curations' + '1 unusable response')
    expect(figure('Tool calls')).toHaveTextContent('9' + '2 failed')
    expect(within(overview).getByText(/including any time it waited/)).toBeInTheDocument()
    expect(within(overview).getByText('None')).toBeInTheDocument() // no pauses
    expect(within(overview).getByText('2 with content presented, 2 cited')).toBeInTheDocument()
  })

  it('names each model as the composer does, by role, with its tokens apart and its revision shortened', async () => {
    const revision = '17ba34c06c801ba22f6047bab21ced9429c6d43e0e42ecf339b0f3e5a61e8d97'
    show({ details: details({ models: details().models.map((m, i) => (i === 0 ? { ...m, revision } : m)) }) })
    const models = within(screen.getByRole('list', { name: 'Models' })).getAllByRole('listitem')

    expect(models[0]).toHaveTextContent('openai · gpt-oss-120b')
    expect(models[0]).toHaveTextContent('Analyser · 12 model calls')
    expect(models[0]).toHaveTextContent('Revision 17ba34c0…')
    const tokens = within(models[0])
    expect(tokens.getByText('Input tokens').nextSibling).toHaveTextContent('48,210')
    expect(tokens.getByText('Output tokens').nextSibling).toHaveTextContent('3,120')
    expect(tokens.getByText('Cached input tokens').nextSibling).toHaveTextContent('Not reported')
    // A curator's curations are never called model calls.
    expect(models[1]).toHaveTextContent('curator-small' + 'Curator · 3 curations')
    expect(models[1]).toHaveTextContent('Tokens not reported')
    expect(screen.getByText(/A curation can make several model calls/)).toBeInTheDocument()
    expect(screen.getByText(/1 response could not be used/)).toBeInTheDocument()

    const user = userEvent.setup() // (with a clipboard of its own)
    await user.click(within(models[0]).getByRole('button', { name: 'Copy revision' }))
    expect(await navigator.clipboard.readText()).toBe(revision)
  })

  it.each([
    [{ state: 'paused' as const, outcome: 'stopped', reason: 'It was stopped on request.' }, 'Stopped', 'Stopped on request'],
    [{ state: 'paused' as const, outcome: 'step_limit', reason: 'It reached its step limit.' }, 'Paused', 'Step limit reached'],
    [{ state: 'interrupted' as const, outcome: null, reason: 'It stopped before it finished.' }, 'Interrupted', 'It stopped before it finished.'],
  ])('says how a turn that did not answer ended, and why, in a few words (%o)', (ended, word, why) => {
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
    expect(within(overview).getByText('Why').nextSibling).toHaveTextContent(why)
    expect(within(section('Sources and validation')).getByText(/no answer, so no citations to check/)).toBeInTheDocument()
  })

  it('says model calls were not recorded, never that there were none, when no model was recorded', () => {
    show({ details: details({ models: [], unusable_responses: 0 }) })
    const figure = within(section('Overview')).getByText('Model calls', { selector: 'dt' }).parentElement

    expect(figure).toHaveTextContent('Model calls' + '—' + 'Not recorded')
  })

  it('shows each run’s essentials at once, and its configuration and what took part on request', async () => {
    show({ details: details({ runs: [STARTED, RESUMED] }) })
    const runs = await open('Runs')
    const items = () => within(runs).getAllByRole('listitem').filter((item) => item.parentElement?.tagName === 'OL')

    expect(items().map((run) => within(run).getByRole('heading', { level: 4 }).textContent?.split(' · ').slice(0, 2).join(' · '))).toEqual([
      'Run 1 · Started',
      'Run 2 · Resumed',
    ])
    expect(items()[0]).toHaveTextContent('AnalyserOllama API · Gemma 4 31B' + 'CuratorOllama API · gemma4-31b' + 'CurationPerformed 2 times')
    expect(items()[1]).toHaveTextContent('AnalyserOpenAI Responses API · Luna')
    expect(items()[0]).not.toHaveTextContent('Took part') // until it is opened
    expect(runs).not.toHaveTextContent(/Investigator/) // "Analyser" throughout

    await userEvent.setup().click(within(items()[0]).getByRole('button'))
    await userEvent.setup().click(within(items()[1]).getByRole('button'))
    // Configured: as recorded when the run began, in full.
    // The protocol, apart from who provides it (none configured here: the label names the protocol).
    expect(items()[0]).toHaveTextContent(
      'Modelgemma4:31b' + 'Protocolollama' + 'Profilegemma4-31b' + 'Context window262,144 tokens' + 'Output limit24,000 tokens',
    )
    expect(items()[1]).toHaveTextContent("ProfileConfigured by the server's settings")
    // Took part: from the run's own events; a curator configured but not needed takes no part.
    expect(items()[0]).toHaveTextContent('Analyser: Ollama API · gemma4:31b (4 model calls)')
    expect(items()[0]).toHaveTextContent('Curator: Ollama API · gemma4:31b (2 curations)')
    expect(items()[0]).toHaveTextContent('14 events recorded')
    expect(items()[1]).toHaveTextContent('Analyser: OpenAI Responses API · luna (3 model calls)')
    expect(items()[1]).not.toHaveTextContent('Curator: Ollama API · gemma4:31b (')
  })

  it.each([
    [{ curations: 2, curation_failures: 0 }, 'Performed 2 times'],
    [{ curations: 0, curation_failures: 1 }, 'Failed 1 time'],
    [{ curations: 1, curation_failures: 2 }, 'Performed 1 time; failed 2 times'],
    [{ curations: 0, curation_failures: 0 }, 'Not needed'],
  ])('says whether curation was performed, failed or not needed (%o)', async (curation, said) => {
    show({ details: details({ runs: [{ ...STARTED, ...curation }] }) })

    expect(within(await open('Runs')).getByText(said)).toBeInTheDocument()
  })

  it('says an attempt that ended before its first step recorded nothing, and claims nothing of its curation', async () => {
    const nothing = { ...STARTED, events: 0, models: [], curations: 0 }
    show({ details: details({ runs: [nothing, { ...RESUMED, attempt: 2 }] }) })
    const runs = await open('Runs')
    await userEvent.setup().click(within(runs).getAllByRole('heading', { level: 4 })[0].querySelector('button') as HTMLElement)

    expect(within(runs).getByText('Nothing recorded: it ended before its first step.')).toBeInTheDocument()
    expect(within(runs).getAllByText('Not needed')).toHaveLength(1) // the second run's only
  })

  it('tells runs from before configurations were recorded as unrecorded, never inferred', async () => {
    const legacy: AnalysisRun = { ...STARTED, attempt: null, started_at: null, investigator: null, curator: null }
    const unrecorded = { ...legacy, models: [took('analysing', 'gemma4:31b', 4)], curations: 0 }
    show({ details: details({ runs: [unrecorded, { ...RESUMED, attempt: 1 }] }) })
    const runs = await open('Runs')
    const first = within(runs).getAllByRole('heading', { level: 4 })[0]

    expect(first).toHaveTextContent('Before configurations were recorded')
    const essentials = first.parentElement as HTMLElement
    expect(essentials).toHaveTextContent('AnalyserNot recorded' + 'CuratorNot recorded' + 'CurationNone recorded')
    await userEvent.setup().click(within(first).getByRole('button'))
    expect(within(runs).getByText(/Not recorded: this run began before configurations were recorded/)).toBeInTheDocument()
    // What took part is still told, from its events; that curation was not needed is not claimed without a curator.
    expect(essentials).toHaveTextContent('Analyser: Ollama API · gemma4:31b (4 model calls)')
  })

  it('lays out the activity as a timeline: action, input, target and result, as recorded', async () => {
    show()
    const activity = await open('Activity')
    const steps = within(activity)
      .getAllByRole('listitem')
      .filter((item) => item.querySelector('time') === null)

    expect(steps).toHaveLength(5)
    expect(steps[0]).toHaveTextContent('Searched passages' + '“privacy”' + '8 new passages from 2 documents')
    expect(steps[1]).toHaveTextContent('Read a page' + 'Page 40' + 'act.pdf' + 'Failed')
    expect(steps[2]).toHaveTextContent('Condensed its earlier analysis')
    expect(steps[2]).toHaveTextContent('Drew on 12 of 30 earlier entries, condensed 2 times')
    expect(steps[2]).toHaveTextContent('Took 4.3 s.')
    expect(steps[3]).toHaveTextContent('Continued with gpt-oss-20b')
    expect(steps[4]).toHaveTextContent('Used search_passages')
    // The identifiers the API gives apart are set apart from the words around them.
    expect(within(steps[3]).getByText('gpt-oss-20b')).toHaveClass('type-identifier')
    expect(within(steps[4]).getByText('search_passages')).toHaveClass('type-identifier')
    expect(within(activity).getAllByRole('time')[0]).toHaveAttribute('datetime', '2026-12-03T10:00:05Z')
  })

  it('shows steps recorded in the same second under one time, still in their recorded order', async () => {
    const same = details().activity.slice(0, 2).map((step) => ({ ...step, at: '2026-12-03T10:00:05Z' }))
    show({ details: details({ activity: same }) })
    const activity = await open('Activity')

    expect(within(activity).getAllByRole('time')).toHaveLength(1)
    const steps = within(activity).getAllByRole('listitem').filter((item) => item.querySelector('time') === null)
    expect(steps.map((step) => step.textContent?.slice(0, 12))).toEqual(['Searched pas', 'Read a pageP'])
  })

  it('says how the citations check out without claiming correctness, with the warnings', () => {
    show()
    const sources = section('Sources and validation')

    expect(within(sources).getByText('Some citations do not refer to a passage that was presented.')).toBeInTheDocument()
    expect(within(sources).getByText('S9 does not refer to a passage that was presented.')).toBeInTheDocument()
    expect(within(sources).getByText(/confirms that referenced evidence was presented to the model, not that the answer is correct/)).toBeInTheDocument()
  })

  it('says simply that all citations resolved, when they did', () => {
    show({ details: details({ validation: 'valid', warnings: [] }) })

    expect(within(section('Sources and validation')).getByText('All citations resolved')).toBeInTheDocument()
  })

  it('groups pauses with the same reason, in a few words, keeping every time', () => {
    const pause = (position: number, outcome: string, at: string) => ({ position, outcome, reason: 'The API’s words.', at })
    show({
      details: details({
        pauses: [
          pause(3, 'step_limit', '2026-12-03T10:01:00Z'),
          pause(5, 'stopped', '2026-12-03T10:02:00Z'),
          pause(7, 'step_limit', '2026-12-03T10:03:00Z'),
        ],
      }),
    })
    const pauses = within(section('Overview')).getByText('Pauses').nextSibling as HTMLElement

    const groups = within(pauses).getAllByRole('listitem')
    expect(groups.map((group) => group.firstChild?.textContent)).toEqual(['Step limit reached · 2 times', 'Stopped on request'])
    expect(within(groups[0]).getAllByRole('time').map((time) => time.getAttribute('datetime'))).toEqual([
      '2026-12-03T10:01:00Z',
      '2026-12-03T10:03:00Z',
    ])
  })

  it('groups the resolved sources by document and section, in citation order, telling apart those presented earlier and those gone', () => {
    show()
    const sources = screen.getByRole('list', { name: 'Sources' })
    const listed = (name: string) =>
      within(within(sources).getByRole('list', { name })).getAllByRole('listitem').map((item) => item.textContent)

    const act = within(within(sources).getByRole('list', { name: 'Sources from act.pdf' }))
    const cited = (name: string) => act.getByRole('list', { name }).textContent
    expect(cited('Citations in Part 2')).toBe('S1 p. 4, Part 2')
    expect(cited('Citations in no section')).toBe('S3 p. 7–8 · from an earlier question')
    expect(listed('Sources from notes.md')).toEqual(['Part 2S2, Part 2', 'S2, Part 2'])
    expect(listed('Sources no longer stored')).toEqual(['S4']) // last, by key only
    expect(within(sources).getByText(/their documents have since been deleted/)).toBeInTheDocument()
    // Citations that did not resolve are never sources: the warnings name them.
    expect(screen.getByText(/Those that did not are not sources/)).toBeInTheDocument()
    expect(within(screen.getByRole('list', { name: 'Warnings' })).getByText(/S9/)).toBeInTheDocument()
    expect(within(sources).queryByText(/S9/)).toBeNull()
  })

  it('shows a section’s most specific heading, and its full path on request', async () => {
    const path = [
      { block_id: 'b1', heading: 'Book I' },
      { block_id: 'b2', heading: 'Chapter 2 > Part 1' }, // a heading may contain the separator: it stays whole
      { block_id: 'b3', heading: 'Of thought' },
    ]
    show({ details: details({ sources: [source('S1', { section_path: path }), source('S5', { section_path: path })] }) })
    const sources = within(screen.getByRole('list', { name: 'Sources' }))

    expect(sources.getByText('Of thought')).toBeInTheDocument()
    expect(sources.queryByText(/Book I/)).toBeNull() // the ancestors only on request, and once for the section
    await userEvent.setup().click(sources.getByRole('button', { name: 'Show the full section path' }))
    expect(sources.getByText(/Book I › Chapter 2 > Part 1 › Of thought/)).toBeInTheDocument()
    expect(sources.getByRole('button', { name: 'Hide the full section path' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('opens a source from its citation, unless its document is no longer stored', async () => {
    const { onOpenSource, onClose } = show()
    const sources = within(screen.getByRole('list', { name: 'Sources' }))

    await userEvent.setup().click(sources.getByRole('button', { name: /^S1\b/ }))

    expect(onOpenSource).toHaveBeenCalledWith(expect.objectContaining({ key: 'S1' }))
    expect(onClose).not.toHaveBeenCalled()
    expect(sources.getAllByRole('button')).toHaveLength(3) // S4's document is gone: no button
  })

  it('shows what was presented of each document as a bar with its four exact counts, and its sections on request', async () => {
    show()
    const user = userEvent.setup()
    const presented = await open('Documents presented')

    const act = within(presented).getByRole('button', { name: /act\.pdf/ })
    expect(act).toHaveAccessibleName(/act\.pdf\s*In full 42\s*In part 17\s*Not presented 310\s*Unavailable 3/)
    expect(act).toHaveAttribute('aria-expanded', 'false')
    expect(within(presented).getByRole('list', { name: 'Key' })).toHaveTextContent('In fullIn partNot presentedUnavailable')
    expect(within(presented).getByText(/Cannot be measured now/)).toBeInTheDocument() // the deleted one
    expect(within(presented).queryByText(/%/)).toBeNull() // never one combined figure
    expect(within(presented).getByText(/does not mean the model read or relied on it/)).toBeInTheDocument()

    await user.click(act)
    const listed = () =>
      within(within(presented).getByRole('list', { name: 'Sections of act.pdf' }))
        .getAllByRole('listitem')
        .map((item) => item.firstChild?.textContent)
    expect(listed()).toEqual(['(heading unavailable) · p. 4–9', 'Part 3 · p. 10–12']) // only those with content presented

    await user.click(within(presented).getByRole('button', { name: 'Show all 3 sections' }))
    expect(listed()).toEqual(['Part 1 · p. 1–3', '(heading unavailable) · p. 4–9', 'Part 3 · p. 10–12'])
    await user.click(within(presented).getByRole('button', { name: 'Show only sections with content presented' }))
    expect(listed()).toHaveLength(2)
  })

  it('shows a model as its profile did, by who provides it, with its identifier apart, and the protocol otherwise', () => {
    const [analysing, curating] = details().models
    show({
      details: details({
        models: [
          { ...analysing, provider: 'openai_compatible', name: 'qwen/qwen3', display_name: 'Qwen 3', provider_name: 'OpenRouter' },
          { ...curating, provider: null }, // a curator's protocol, before curation events recorded it
        ],
      }),
    })
    const models = within(screen.getByRole('list', { name: 'Models' })).getAllByRole('listitem')

    expect(models[0]).toHaveTextContent('OpenRouter · Qwen 3' + 'Model qwen/qwen3')
    expect(within(models[0]).getByText(/OpenRouter/)).toHaveAttribute('data-served-by', 'provider')
    expect(models[1]).toHaveTextContent(/^curator-small/) // no provider claimed
  })

  it('never presents a protocol as who provides a model: without a provider name, it names the API', () => {
    show()
    const [analysing] = within(screen.getByRole('list', { name: 'Models' })).getAllByRole('listitem')

    expect(analysing).toHaveTextContent(/^openai · gpt-oss-120b/) // a protocol this version does not know, as recorded
    expect(within(analysing).getByText(/openai/)).toHaveAttribute('data-served-by', 'protocol')
  })

  it('names what a step acted on from the API’s facts, saying why when it cannot be named', async () => {
    const section = (more: Partial<StepTarget>): StepTarget => ({
      ...actTarget,
      role: 'section',
      kind: 'section',
      section_path: [{ block_id: 's', heading: 'Part 2' }],
      ...more,
    })
    const read = (key: number, ...targets: StepTarget[]) => ({
      ...details().activity[0],
      position: key,
      returned: null,
      structured: facts({ targets }),
    })
    show({
      details: details({
        activity: [
          read(1, section({})),
          read(2, section({ resolved: false, available: null, document_name: null })),
          read(3, section({ available: false, document_name: null })),
          read(4, section({ section_path: [{ block_id: 's', heading: null }] })),
        ],
      }),
    })
    const steps = within(await open('Activity'))
      .getAllByRole('listitem')
      .filter((item) => item.querySelector('time') === null)

    expect(steps[0]).toHaveTextContent('Read a section' + 'Part 2' + 'act.pdf') // the section, then its document
    expect(steps[1]).toHaveTextContent('Not a key of this session')
    expect(steps[2]).toHaveTextContent('No longer stored')
    expect(steps[3]).toHaveTextContent('Heading not known' + 'act.pdf')
  })

  it('badges each document with its recorded type, never its name’s extension', () => {
    show({ details: details({ sources: [source('S1', { document_name: 'scan.pdf', document_file_type: 'md' })] }) })

    expect(within(screen.getByRole('list', { name: 'Sources' })).getByText('MD')).toBeInTheDocument()
  })

  it('says when no document content was presented', async () => {
    show({ details: details({ presented: [] }) })

    expect(within(await open('Documents presented')).getByText('No document content was presented.')).toBeInTheDocument()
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
