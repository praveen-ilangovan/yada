import { describe, expect, it } from 'vitest'
import {
  analysisOutcome,
  modelCalls,
  pathHeadings,
  pauseLabel,
  phaseLabel,
  pausesByReason,
  shortRevision,
  stepParts,
} from '../domain/analysis.ts'
import type { AnalysisStep, ModelUse, StepTarget, StructuredActivity } from '../domain/sessions.ts'

function step(overrides: Partial<AnalysisStep> = {}): AnalysisStep {
  return {
    position: 1,
    at: '2026-12-03T10:00:00Z',
    kind: 'tool',
    text: 'Words.',
    failed: false,
    returned: null,
    curation: null,
    model: null,
    tool: null,
    started_at: null,
    structured: null,
    revision: null,
    previous_model: null,
    previous_revision: null,
    outcome: null,
    ...overrides,
  }
}

function facts(overrides: Partial<StructuredActivity> = {}): StructuredActivity {
  return { action: 'read_section', tool: 'read_section', query: null, page: null, targets: [], newly_presented: null, ...overrides }
}

function target(overrides: Partial<StepTarget> = {}): StepTarget {
  return {
    role: 'section',
    key: 'H3',
    resolved: true,
    kind: 'section',
    entity: 'block',
    id: 'b3',
    available: true,
    document_id: 'd1',
    document_name: 'mill-on-liberty.pdf',
    document_file_type: 'pdf',
    section_path: [
      { block_id: 'b1', heading: 'Book I' },
      { block_id: 'b3', heading: 'Of Thought > Discussion' },
    ],
    pages: [18],
    ...overrides,
  }
}

const parts = (overrides: Partial<AnalysisStep>) => {
  const { action, label, input, targets, result, identifier } = stepParts(step(overrides))
  return { action, label, input, targets, result, identifier }
}

describe('a step, as people read it', () => {
  it('is told from the API’s structured facts: action, input, what it acted on, and what came of it', () => {
    expect(
      parts({
        structured: facts({ action: 'search_passages', query: 'freedom of thought', targets: [target({ kind: 'document', role: 'scope', section_path: null })] }),
        returned: { passages: 5, documents: 1 },
      }),
    ).toEqual({
      action: 'search',
      label: 'Searched passages',
      input: { query: 'freedom of thought' },
      targets: [{ name: 'mill-on-liberty.pdf', unnamed: null, file: true, document: null }],
      result: '5 new passages from 1 document',
      identifier: null,
    })
  })

  it('names a section by its most specific heading, whole, with its document', () => {
    const { targets } = parts({ structured: facts({ targets: [target()] }) })

    expect(targets).toEqual([
      { name: 'Of Thought > Discussion', unnamed: null, file: false, document: { name: 'mill-on-liberty.pdf', fileType: 'pdf' } },
    ])
  })

  it('says why a target cannot be named, never wording it as a name', () => {
    const named = (t: Partial<StepTarget>) => parts({ structured: facts({ targets: [target(t)] }) }).targets[0]

    expect(named({ resolved: false }).unnamed).toBe('unresolved')
    expect(named({ available: false, document_name: null }).unnamed).toBe('unavailable')
    expect(named({ section_path: [{ block_id: 'b3', heading: null }] })).toMatchObject({ name: null, unnamed: 'heading unknown' })
  })

  it('gives what a read newly presented as recorded, and nothing when nothing was recorded', () => {
    const presented = (full: number, part: number) =>
      parts({ structured: facts({ newly_presented: [{ document_id: 'd1', blocks_in_full: full, blocks_in_part: part }] }) }).result

    expect(presented(12, 1)).toBe('13 blocks newly presented: 12 in full, 1 in part')
    expect(presented(1, 0)).toBe('1 block newly presented in full')
    expect(parts({ structured: facts() }).result).toBeNull() // a re-read: not recorded, not "nothing returned"
    expect(parts({ structured: facts({ action: 'read_page', page: 75 }) }).input).toEqual({ page: 75 })
  })

  it('keeps the API’s words for a tool it gives no facts for, the tool’s name set apart', () => {
    expect(parts({ text: 'Used search_passages.', tool: 'search_passages' })).toMatchObject({ label: 'Used', identifier: 'search_passages' })
    expect(parts({ text: 'Tried a tool it does not have.', failed: true })).toMatchObject({ label: 'Tried a tool it does not have.', result: 'Failed' })
  })

  it('tells pauses, model changes, curations and retries by their kind', () => {
    expect(parts({ kind: 'paused', text: 'It reached the most steps.', outcome: 'step_limit' }).result).toBe('Step limit reached')
    expect(parts({ kind: 'paused', text: 'Something new.', outcome: 'new_reason' }).result).toBe('Something new.') // as it is
    expect(parts({ kind: 'model', text: 'Continued with gpt-oss:20b.', model: 'gpt-oss:20b', previous_model: 'gemma4:31b' })).toMatchObject({
      label: 'Continued with',
      identifier: 'gpt-oss:20b',
    })
    expect(parts({ kind: 'model', text: 'w', model: 'gemma4:31b', previous_model: 'gemma4:31b' }).label).toBe(
      'Continued with another revision of',
    )
    expect(parts({ kind: 'model', text: 'Continued with x.', model: 'x' })).toMatchObject({ label: 'Continued with x.', identifier: null })
    expect(parts({ kind: 'condensing_failed' }).result).toBe('Shortened to fit the context instead')
  })
})

describe('the rest of an analysis, as people read it', () => {
  it('gives a section path’s headings whole, saying when one is not known', () => {
    expect(pathHeadings([{ block_id: 'a', heading: 'Input > Output' }, { block_id: 'b', heading: null }])).toEqual([
      'Input > Output',
      'Heading not known',
    ])
  })

  it('abbreviates a revision hash, never a provider’s own name for it', () => {
    expect(shortRevision('17ba34c06c801ba22f6047bab21ced9429c6d43e0e42ecf339b0f3e5a61e8d97')).toBe('17ba34c0…')
    expect(shortRevision('sha256:17ba34c06c801ba22f60')).toBe('17ba34c0…')
    expect(shortRevision('gpt-6-luna')).toBe('gpt-6-luna')
  })

  it('counts the analysing models’ calls only, and says how it ended', () => {
    const use = (role: ModelUse['role'], count: number): ModelUse => ({
      role,
      provider: null,
      name: 'm',
      revision: null,
      count,
      input_tokens: null,
      output_tokens: null,
      cached_input_tokens: null,
      display_name: null,
      provider_name: null,
    })
    expect(modelCalls([use('analysing', 8), use('curating', 2), use('analysing', 17)])).toBe(25)
    expect(analysisOutcome({ state: 'paused', outcome: 'stopped' })).toBe('Stopped')
    expect(analysisOutcome({ state: 'paused', outcome: 'step_limit' })).toBe('Paused')
  })
})

describe('why an analysis paused', () => {
  it('says it in a few words from the recorded outcome, else in the API’s words', () => {
    expect(pauseLabel('step_limit', 'It reached the most steps an analysis may take.')).toBe('Step limit reached')
    expect(pauseLabel('something_new', 'Something new happened.')).toBe('Something new happened.')
    expect(pauseLabel(null, 'It stopped before it finished.')).toBe('It stopped before it finished.')
  })

  it('groups identical reasons, keeping every time in order', () => {
    const pause = (outcome: string, at: string) => ({ position: 1, outcome, reason: 'r', at })
    expect(
      pausesByReason([pause('step_limit', 't1'), pause('stopped', 't2'), pause('step_limit', 't3')]).map((group) => [
        group.label,
        group.pauses.map((p) => p.at),
      ]),
    ).toEqual([
      ['Step limit reached', ['t1', 't3']],
      ['Stopped on request', ['t2']],
    ])
  })
})

describe('what a running analysis is doing now', () => {
  const phase = (kind: 'model' | 'curating' | 'tool', more: object = {}) => ({ kind, since: 'now', action: null, query: null, page: null, ...more })

  it('is worded from the phase its run recorded, and nothing when none is', () => {
    expect(phaseLabel(phase('model'))).toBe('Waiting for the analyser…')
    expect(phaseLabel(phase('curating'))).toBe('Curating the context…')
    expect(phaseLabel(phase('tool', { action: 'search_passages', query: 'Construct' }))).toBe('Searching passages “Construct”…')
    expect(phaseLabel(phase('tool', { action: 'read_page', page: 4 }))).toBe('Reading page 4…')
    expect(phaseLabel(phase('tool', { action: 'read_section' }))).toBe('Reading a section…')
    expect(phaseLabel(phase('tool'))).toBe('Running a tool…') // a tool this version does not describe
    expect(phaseLabel(null)).toBeNull()
  })
})
