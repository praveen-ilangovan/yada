// Sessions and their investigations, as the API reports them, and the logic every frontend needs about them: what a
// session's investigation is doing, which of ask, stop and resume apply, a turn's sources grouped by document, and a
// conversation brought up to date with the progress read since (ADR 0013). The API decides; these only read what it
// reports, the same way everywhere.
import type { components } from '../types/api.generated.ts'
import { collectionNameState, type CollectionNameState } from './collections.ts'

type Schemas = components['schemas']

export type Session = Schemas['SessionOut']
export type Investigation = Schemas['InvestigationOut']
export type Conversation = Schemas['ConversationOut']
export type Turn = Schemas['TurnOut']
export type Source = Schemas['SourceOut']
export type Activity = Schemas['ActivityOut']
export type Update = Schemas['UpdateOut']
export type SessionProgress = Schemas['ProgressOut']
/** One turn's analysis in detail (`GET …/turns/{number}/details`), derived on request: what its log substantiates. */
export type TurnDetails = Schemas['TurnDetailsOut']
export type AnalysisStep = Schemas['StepOut']
export type ModelUse = Schemas['ModelUseOut']
export type AnalysisRun = Schemas['RunOut']
export type ConfiguredModel = Schemas['ConfiguredModelOut']
export type ResumeModels = Schemas['ResumeModelsOut']
export type PresentedDocument = Schemas['DocumentPresentedOut']
export type PresentedBlocks = Schemas['BlocksOut']
export type SourceDetail = Schemas['SourceDetailOut']
export type SectionRef = Schemas['SectionRefOut']
export type StepTarget = Schemas['ActionTargetOut']
export type StructuredActivity = Schemas['StructuredActivityOut']
export type InvestigationPhase = Schemas['PhaseOut']

/** A session's title, without surrounding whitespace, has 3 to 100 characters: the rule for names, as for
 * collections. */
export const SESSION_TITLE_MIN = 3
export const SESSION_TITLE_MAX = 100

/** Where a session title stands against the rule: the rule for names, counted as the API counts (as for a collection
 * name). */
export function sessionTitleState(title: string): CollectionNameState {
  return collectionNameState(title)
}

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

/** A turn's sources from one document, in the order the answer first cites them (the conversation's sources, or the
 * details', which say more of each). */
export interface SourceGroup<S extends Source = Source> {
  /** `null` for sources whose document is no longer stored: only their keys are known. */
  documentId: string | null
  documentName: string | null
  sources: S[]
}

/** `sources` grouped by document, each group where its document is first cited; the sources whose document is no
 * longer stored come last, together. */
export function sourcesByDocument<S extends Source>(sources: readonly S[]): SourceGroup<S>[] {
  const groups = new Map<string, SourceGroup<S>>()
  const unavailable: S[] = []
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

/** How far a job has gone: queued, then running, then ended (however it ended). */
const STAGE: Record<Investigation['status'], number> = { queued: 0, running: 1, succeeded: 2, failed: 2, cancelled: 2 }

/**
 * The more recent of two reads of a session's latest investigation. Of one job (the same `id`): the one further on
 * (queued, running, ended), or asked to stop since; on a tie, `incoming`. Of two jobs: the one submitted later (a
 * session's next job is only accepted once its last has ended, so they never share a time, unless the system clock
 * went back between them: accepted). A read that arrives late (begun before another that has already arrived)
 * therefore never takes the investigation back.
 */
export function newerInvestigation(
  current: Investigation | null | undefined,
  incoming: Investigation | null | undefined,
): Investigation | null {
  if (!current) return incoming ?? null
  if (!incoming) return current
  if (current.id !== incoming.id) {
    return current.submitted_at > incoming.submitted_at ? current : incoming // ISO 8601 times, all in UTC
  }
  if (STAGE[current.status] !== STAGE[incoming.status]) {
    return STAGE[current.status] > STAGE[incoming.status] ? current : incoming
  }
  return current.stop_requested_at && !incoming.stop_requested_at ? current : incoming
}

/** `conversation` with `session` (as an action returned it: renamed, asked, resumed, stopped), keeping the more recent
 * investigation of the two. */
export function withSession(conversation: Conversation, session: Session): Conversation {
  const investigation = newerInvestigation(conversation.session.investigation, session.investigation)
  return { ...conversation, session: { ...session, investigation } }
}

/**
 * The conversation to keep when it is read again (`fetched`) while `current` is shown: its turns from whichever has
 * read further in the log (on a tie, `fetched`: the log's own account, with the answers and sources progress does not
 * carry), the session as `fetched` reads it, and the more recent investigation of the two. A read that arrives late
 * never takes the conversation back.
 */
export function latestConversation(current: Conversation | undefined, fetched: Conversation): Conversation {
  if (current === undefined) return fetched
  const further = fetched.cursor >= current.cursor ? fetched : current
  const investigation = newerInvestigation(current.session.investigation, fetched.session.investigation)
  return { ...further, session: { ...fetched.session, investigation } }
}

/**
 * `conversation` brought up to date with `progress`, read from its cursor: each update applied once, by position
 * (any before the conversation's cursor is already in it), the cursor moved on, and the more recent investigation
 * kept (a job can end with nothing more recorded). A turn the updates start is added (unfinished, without an answer);
 * activity is added to its turn; a pause or finish ends it. A finished turn's answer and sources are not in the
 * updates: read the conversation again once the investigation is no longer active. Nothing is kept apart from the
 * conversation: the result replaces it; with nothing new, it is the conversation given.
 */
export function withProgress(conversation: Conversation, progress: SessionProgress): Conversation {
  const investigation = newerInvestigation(conversation.session.investigation, progress.investigation)
  const session =
    investigation === conversation.session.investigation
      ? conversation.session
      : { ...conversation.session, investigation }
  if (progress.cursor <= conversation.cursor) {
    return session === conversation.session ? conversation : { ...conversation, session }
  }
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
  return { ...conversation, session, turns, cursor: progress.cursor }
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
