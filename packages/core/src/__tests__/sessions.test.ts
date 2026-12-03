import { describe, expect, it } from 'vitest'
import {
  canAsk,
  canResume,
  canStop,
  type Conversation,
  type Investigation,
  investigationState,
  isInvestigating,
  type Session,
  type SessionProgress,
  type Source,
  sourcesByDocument,
  type Turn,
  unfinishedTurn,
  withProgress,
} from '../domain/sessions.ts'

function investigation(overrides: Partial<Investigation> = {}): Investigation {
  return {
    operation: 'ask',
    status: 'succeeded',
    turn: 1,
    question: 'What does it protect?',
    started: true,
    unstarted_question: null,
    error: null,
    submitted_at: 'then',
    finished_at: 'now',
    stop_requested_at: null,
    ...overrides,
  }
}

function session(latest: Investigation | null = null): Session {
  return {
    id: 's1',
    title: 'Session 1',
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation: latest,
  }
}

function turn(number: number, overrides: Partial<Turn> = {}): Turn {
  return {
    number,
    question: `Question ${number}?`,
    state: 'finished',
    outcome: 'answered',
    reason: null,
    answer: `Answer ${number}.`,
    citations: [],
    sources: [],
    validation: 'valid',
    warnings: [],
    activity: [],
    ...overrides,
  }
}

const paused = turn(2, { state: 'paused', outcome: 'stopped', reason: 'It was stopped on request.', answer: null })

describe("a session's investigation", () => {
  it('is idle with nothing asked, or its last turn finished: a question can be asked', () => {
    for (const [latest, turns] of [
      [null, []],
      [investigation(), [turn(1)]],
    ] as const) {
      const asked = session(latest)
      expect(investigationState(asked, turns)).toBe('idle')
      expect([canAsk(asked, turns), canResume(asked, turns), canStop(asked)]).toEqual([true, false, false])
    }
  })

  it('is queued, running or stopping while its job is active: only stopping applies, and only once', () => {
    const queued = session(investigation({ status: 'queued', started: false }))
    const running = session(investigation({ status: 'running' }))
    const stopping = session(investigation({ status: 'running', stop_requested_at: 'now' }))

    expect([queued, running, stopping].map((s) => investigationState(s, []))).toEqual(['queued', 'running', 'stopping'])
    expect([queued, running, stopping].map(canStop)).toEqual([true, true, false])
    expect([queued, running, stopping].some((s) => canAsk(s, []) || canResume(s, []))).toBe(false)
  })

  it('is resumable with an unfinished turn (no question can be asked) or a question that never began', () => {
    const stopped = session(investigation({ turn: 2 }))
    const neverBegan = session(
      investigation({ status: 'failed', started: false, unstarted_question: 'Why?', error: 'unreachable' }),
    )

    expect(investigationState(stopped, [turn(1), paused])).toBe('resumable')
    expect([canResume(stopped, [turn(1), paused]), canAsk(stopped, [turn(1), paused])]).toEqual([true, false])
    expect(investigationState(neverBegan, [])).toBe('resumable')
    expect([canResume(neverBegan, []), canAsk(neverBegan, [])]).toEqual([true, true]) // a new question replaces it
    expect(unfinishedTurn([turn(1), paused])).toBe(paused)
    expect(unfinishedTurn([turn(1)])).toBeUndefined()
  })

  it('names the turn being investigated only while its job is active', () => {
    const running = turn(2, { state: 'interrupted', outcome: null, answer: null })

    expect(isInvestigating(running, investigation({ status: 'running', turn: 2 }))).toBe(true)
    expect(isInvestigating(running, investigation({ status: 'failed', turn: 2 }))).toBe(false)
    expect(isInvestigating(turn(1), investigation({ status: 'running', turn: 2 }))).toBe(false)
  })
})

function source(key: string, document: string | null): Source {
  return {
    key,
    entity: 'block',
    id: `block-${key}`,
    available: document !== null,
    document_id: document,
    document_name: document === null ? null : `${document}.pdf`,
    block_ids: [],
    unit_id: null,
    pages: [],
    section: null,
  }
}

describe("a turn's sources", () => {
  it('are grouped by document, in the order first cited, with those no longer stored last', () => {
    const groups = sourcesByDocument([
      source('S1', 'war'),
      source('S2', null),
      source('S3', 'peace'),
      source('S4', 'war'),
      source('S5', null),
    ])

    expect(groups.map((g) => [g.documentName, g.sources.map((s) => s.key)])).toEqual([
      ['war.pdf', ['S1', 'S4']],
      ['peace.pdf', ['S3']],
      [null, ['S2', 'S5']],
    ])
    expect(sourcesByDocument([])).toEqual([])
  })
})

describe('a conversation followed from its cursor', () => {
  const conversation: Conversation = { session: session(), turns: [turn(1)], cursor: 10 }
  const progress = (cursor: number, updates: SessionProgress['updates']): SessionProgress => ({
    cursor,
    investigation: null,
    updates,
  })
  const update = (position: number, kind: SessionProgress['updates'][number]['kind'], more = {}) => ({
    position,
    turn: 2,
    kind,
    question: null,
    activity: null,
    outcome: null,
    reason: null,
    ...more,
  })
  const activity = (position: number, text: string) => ({ position, kind: 'tool' as const, text, failed: false })

  it('gains the turn begun, its activity and its end, each once', () => {
    const first = withProgress(
      conversation,
      progress(13, [
        update(10, 'started', { question: 'Why?' }),
        update(12, 'activity', { activity: activity(12, 'Searched the collection for “why”.') }),
      ]),
    )
    const again = withProgress(first, progress(13, [])) // nothing new
    const ended = withProgress(
      again,
      progress(16, [
        update(14, 'activity', { activity: activity(14, 'Read Results.') }),
        update(15, 'paused', { outcome: 'stopped', reason: 'It was stopped on request.' }),
      ]),
    )

    expect(again).toBe(first)
    expect(ended.cursor).toBe(16)
    const [, followed] = ended.turns
    expect([followed.number, followed.question, followed.state, followed.outcome, followed.reason]).toEqual([
      2,
      'Why?',
      'paused',
      'stopped',
      'It was stopped on request.',
    ])
    expect(followed.activity.map((a) => a.text)).toEqual(['Searched the collection for “why”.', 'Read Results.'])
    expect(conversation.turns).toHaveLength(1) // the conversation given is left as it was
  })

  it('ignores updates already in it, and marks a finished turn answered without inventing its answer', () => {
    const started = withProgress(conversation, progress(11, [update(10, 'started', { question: 'Why?' })]))

    const finished = withProgress(
      started,
      progress(13, [
        update(10, 'started', { question: 'Why?' }), // before its cursor: already in it
        update(12, 'finished', { outcome: 'answered' }),
      ]),
    )

    expect(finished.turns).toHaveLength(2)
    expect([finished.turns[1].state, finished.turns[1].outcome, finished.turns[1].answer]).toEqual([
      'finished',
      'answered',
      null,
    ])
  })
})
