// Sessions and their investigations, as the API reports them, and the logic every frontend needs about them: what a
// session's investigation is doing, which of ask, stop and resume apply, a turn's sources grouped by document, and a
// conversation brought up to date with the progress read since (ADR 0013). The API decides; these only read what it
// reports, the same way everywhere.
import type { components } from '../types/api.generated.ts'

type Schemas = components['schemas']

export type Session = Schemas['SessionOut']
export type Investigation = Schemas['InvestigationOut']
export type Conversation = Schemas['ConversationOut']
export type Turn = Schemas['TurnOut']
export type Source = Schemas['SourceOut']
export type Activity = Schemas['ActivityOut']
export type Update = Schemas['UpdateOut']
export type SessionProgress = Schemas['ProgressOut']

/** A session's title, without surrounding whitespace, has 3 to 100 characters: the rule for names, as for
 * collections. */
export const SESSION_TITLE_MIN = 3
export const SESSION_TITLE_MAX = 100

/**
 * What a session's investigation is doing:
 * - `queued`: a question or resume waits for the worker;
 * - `running`: the worker is investigating;
 * - `stopping`: running, and asked to stop (it stops at its next step);
 * - `resumable`: nothing runs, and there is something to resume: an unfinished turn (paused or interrupted), or a
 *   question that never began (it failed or was stopped first);
 * - `idle`: nothing runs, and nothing waits: a question can be asked.
 */
export type InvestigationState = 'idle' | 'queued' | 'running' | 'stopping' | 'resumable'

/** Whether the investigation is queued or running: the API refuses another request until it is not. */
export function isActive(investigation: Investigation | null | undefined): boolean {
  return investigation?.status === 'queued' || investigation?.status === 'running'
}

/** What `session`'s investigation is doing, with `turns` its conversation's turns (for an unfinished last turn). */
export function investigationState(session: Session, turns: readonly Turn[]): InvestigationState {
  const investigation = session.investigation
  if (investigation?.status === 'queued') return 'queued'
  if (investigation?.status === 'running') return investigation.stop_requested_at ? 'stopping' : 'running'
  if (unfinishedTurn(turns) || investigation?.unstarted_question) return 'resumable'
  return 'idle'
}

/** The last turn, when it did not finish (paused or interrupted): what resuming continues. */
export function unfinishedTurn(turns: readonly Turn[]): Turn | undefined {
  const last = turns.at(-1)
  return last !== undefined && last.state !== 'finished' ? last : undefined
}

/** Whether a question can be asked: nothing runs, and no turn is unfinished (a question that never began is replaced
 * by a new one). */
export function canAsk(session: Session, turns: readonly Turn[]): boolean {
  return !isActive(session.investigation) && unfinishedTurn(turns) === undefined
}

/** Whether there is something to resume, and nothing runs. */
export function canResume(session: Session, turns: readonly Turn[]): boolean {
  return investigationState(session, turns) === 'resumable'
}

/** Whether stopping would do something: something is queued or running, and not already stopping. */
export function canStop(session: Session): boolean {
  const state = investigationState(session, [])
  return state === 'queued' || state === 'running'
}

/** Whether `turn` is the one being investigated now (its conversation shows it as unfinished until it ends). */
export function isInvestigating(turn: Turn, investigation: Investigation | null | undefined): boolean {
  return isActive(investigation) && investigation?.turn === turn.number
}

/** A turn's sources from one document, in the order the answer first cites them. */
export interface SourceGroup {
  /** `null` for sources whose document is no longer stored: only their keys are known. */
  documentId: string | null
  documentName: string | null
  sources: Source[]
}

/** `sources` grouped by document, each group where its document is first cited; the sources whose document is no
 * longer stored come last, together. */
export function sourcesByDocument(sources: readonly Source[]): SourceGroup[] {
  const groups = new Map<string, SourceGroup>()
  const unavailable: Source[] = []
  for (const source of sources) {
    if (!source.available || source.document_id === null) {
      unavailable.push(source)
      continue
    }
    const group = groups.get(source.document_id)
    if (group) group.sources.push(source)
    else
      groups.set(source.document_id, {
        documentId: source.document_id,
        documentName: source.document_name,
        sources: [source],
      })
  }
  const result = [...groups.values()]
  if (unavailable.length) result.push({ documentId: null, documentName: null, sources: unavailable })
  return result
}

/**
 * `conversation` brought up to date with `progress`, read from its cursor: each update applied once, by position
 * (any before the conversation's cursor is already in it), and the cursor moved on. A turn the updates start is added
 * (unfinished, without an answer); activity is added to its turn; a pause or finish ends it. A finished turn's answer
 * and sources are not in the updates: read the conversation again once the investigation is no longer active.
 * Nothing is kept apart from the conversation: the result replaces it.
 */
export function withProgress(conversation: Conversation, progress: SessionProgress): Conversation {
  if (progress.cursor <= conversation.cursor) return conversation
  const turns = conversation.turns.map((turn) => ({ ...turn, activity: [...turn.activity] }))
  for (const update of progress.updates) {
    if (update.position < conversation.cursor) continue
    if (update.kind === 'started') {
      turns.push(startedTurn(update))
      continue
    }
    const turn = turns.find((candidate) => candidate.number === update.turn)
    if (turn === undefined) continue // its turn began before what this conversation read: cannot happen from its cursor
    if (update.kind === 'activity' && update.activity) {
      turn.activity.push(update.activity)
    } else if (update.kind === 'paused') {
      Object.assign(turn, { state: 'paused', outcome: update.outcome, reason: update.reason })
    } else if (update.kind === 'finished') {
      Object.assign(turn, { state: 'finished', outcome: update.outcome, reason: null })
    }
  }
  return { ...conversation, turns, cursor: progress.cursor }
}

function startedTurn(update: Update): Turn {
  return {
    number: update.turn,
    question: update.question ?? '',
    state: 'interrupted', // unfinished, as the conversation shows a turn being investigated
    outcome: null,
    reason: null,
    answer: null,
    citations: [],
    sources: [],
    validation: null,
    warnings: [],
    activity: [],
  }
}
