// A turn's analysis details, as people read them: its steps as actions, from the API's structured facts; its sources'
// section paths; its models' revisions and calls. Only what the API records: nothing is inferred or read back out of
// its words, which are kept for the steps it gives no facts for (a tool this version does not describe).
import type { AnalysisStep, InvestigationPhase, ModelUse, SectionRef, StepTarget, TurnDetails } from './sessions.ts'

/** What a step's action was, for its icon: one of a few kinds. */
export type StepAction =
  | 'search'
  | 'list'
  | 'look'
  | 'read'
  | 'navigate'
  | 'note'
  | 'check'
  | 'tool'
  | 'condense'
  | 'retry'
  | 'pause'
  | 'model'

/** What a step acted on, as shown: a document or section by name, with its document, or why it cannot be named. */
export interface TargetParts {
  /** Its name (a section's most specific heading, a document's name); `null` with `unnamed` saying why. */
  name: string | null
  unnamed: 'unresolved' | 'unavailable' | 'heading unknown' | null
  /** The name is a file's (a document's), set as a filename. */
  file: boolean
  /** For a section or passage, the document it is in, with its recorded type. */
  document: { name: string; fileType: string | null } | null
}

/**
 * A step as parts: its action in a few words (`label`), what it was given (`input`: a search's query, a page), what
 * it acted on (`targets`), and what came of it (`result`), each only as recorded. `fallback` is the API's own words,
 * for a step the API gives no facts for.
 */
export interface StepParts {
  action: StepAction
  label: string
  input: { query: string } | { page: number } | null
  targets: TargetParts[]
  result: string | null
  /** An identifier the step names (a model's, an undescribed tool's), set as one. */
  identifier: string | null
}

const ACTIONS: Record<string, { action: StepAction; label: string }> = {
  search_passages: { action: 'search', label: 'Searched passages' },
  search_section_titles: { action: 'search', label: 'Searched section titles' },
  list_documents: { action: 'list', label: 'Listed documents' },
  look_up_document: { action: 'look', label: 'Looked up a document' },
  list_sections: { action: 'list', label: 'Listed sections' },
  look_through: { action: 'look', label: 'Looked through' },
  navigate: { action: 'navigate', label: 'Moved through' },
  read_section: { action: 'read', label: 'Read a section' },
  read_document: { action: 'read', label: 'Read a document' },
  read_page: { action: 'read', label: 'Read a page' },
  create_note: { action: 'note', label: 'Made a note' },
  update_note: { action: 'note', label: 'Updated a note' },
  delete_note: { action: 'note', label: 'Deleted a note' },
  review_notes: { action: 'note', label: 'Reviewed its notes' },
  check_coverage: { action: 'check', label: 'Checked how much it has read' },
  review_analysis: { action: 'check', label: 'Looked back at its analysis' },
}

/** A step's parts, from the API's structured facts; for a tool call it gives none of, its words. */
export function stepParts(step: AnalysisStep): StepParts {
  const parts = (action: StepAction, label: string, more: Partial<StepParts> = {}): StepParts => ({
    action,
    label,
    input: null,
    targets: [],
    result: result(step),
    identifier: null,
    ...more,
  })
  if (step.kind === 'paused') {
    // Why, from the outcome recorded; one this version does not name, in the API's own words, as they are.
    return parts('pause', 'Paused', { result: (step.outcome !== null ? PAUSE_LABELS[step.outcome] : undefined) ?? step.text })
  }
  if (step.kind === 'model') {
    if (step.previous_model === null) return parts('model', step.text) // not recorded apart: its words, as they are
    const label = step.previous_model === step.model ? 'Continued with another revision of' : 'Continued with'
    return parts('model', label, { identifier: step.model })
  }
  if (step.kind === 'condensed') return parts('condense', 'Condensed its earlier analysis')
  if (step.kind === 'retried') return parts('retry', 'Asked the model again', { result: 'A response could not be used' })
  if (step.kind === 'condensing_failed') {
    return parts('condense', 'Could not condense its earlier analysis', { result: 'Shortened to fit the context instead' })
  }
  const facts = step.structured
  const known = facts ? ACTIONS[facts.action] : undefined
  if (!facts || !known) {
    // Not described by this version: the API's words, with the tool's name as recorded set apart when they name it.
    return parts('tool', step.tool ? 'Used' : step.text, { identifier: step.tool })
  }
  return parts(known.action, known.label, {
    input: facts.query !== null ? { query: facts.query } : facts.page !== null ? { page: facts.page } : null,
    targets: facts.targets.map(targetParts),
  })
}

/** What a step acted on, as shown: a section by its most specific heading and its document; a document by name. */
export function targetParts(target: StepTarget): TargetParts {
  const unnamed = (why: TargetParts['unnamed']): TargetParts => ({ name: null, unnamed: why, file: false, document: null })
  if (!target.resolved) return unnamed('unresolved')
  if (!target.available) return unnamed('unavailable')
  const document = target.document_name ? { name: target.document_name, fileType: target.document_file_type } : null
  if (target.kind === 'document') return { name: target.document_name, unnamed: null, file: true, document: null }
  const heading = target.section_path?.at(-1)
  if (!heading) return { name: target.document_name, unnamed: null, file: true, document: null }
  if (heading.heading === null) return { ...unnamed('heading unknown'), document }
  return { name: heading.heading, unnamed: null, file: false, document }
}

/** What came of a step, as recorded: that it failed, the passages a search or listing returned for the first time,
 * or the content it presented more fully than before. */
function result(step: AnalysisStep): string | null {
  if (step.failed) return 'Failed'
  if (step.returned) {
    const { passages, documents } = step.returned
    if (passages === 0) return 'No new passages'
    return `${passages} new ${passages === 1 ? 'passage' : 'passages'} from ${documents} ${documents === 1 ? 'document' : 'documents'}`
  }
  const presented = step.structured?.newly_presented
  if (!presented) return null
  const full = presented.reduce((sum, p) => sum + p.blocks_in_full, 0)
  const part = presented.reduce((sum, p) => sum + p.blocks_in_part, 0)
  const total = full + part
  const blocks = `${total} ${total === 1 ? 'block' : 'blocks'} newly presented`
  if (part === 0) return `${blocks} in full`
  if (full === 0) return `${blocks} in part`
  return `${blocks}: ${full} in full, ${part} in part`
}

/** A section path's headings as shown, outermost first: a heading not known says so. */
export function pathHeadings(path: readonly SectionRef[]): string[] {
  return path.map((section) => section.heading ?? 'Heading not known')
}

/** A model's revision as shown: a long hash (12 hexadecimal digits or more, with its algorithm's prefix if any) by
 * its first eight digits and an ellipsis; any other revision (a provider's own name for it) in full. */
export function shortRevision(revision: string): string {
  const match = revision.match(/^(?:[a-z0-9]+:)?([0-9a-f]{12,})$/i)
  return match ? `${match[1].slice(0, 8)}…` : revision
}

/** The analysing models' calls, in all: each a model call that gave a usable response (curations are counted apart,
 * since one may make several calls; responses that could not be used are counted apart too). */
export function modelCalls(models: readonly ModelUse[]): number {
  return models.filter((model) => model.role === 'analysing').reduce((sum, model) => sum + model.count, 0)
}

/** How a turn's analysis ended, in a word. */
export function analysisOutcome(details: Pick<TurnDetails, 'state' | 'outcome'>): string {
  if (details.state === 'finished') return 'Answered'
  if (details.state === 'interrupted') return 'Interrupted'
  return details.outcome === 'stopped' ? 'Stopped' : 'Paused'
}

/** Why an analysis paused, in a few words, from the outcome recorded (the API's `outcome`); an outcome this version
 * does not know, by the API's own words for it (`reason`). */
const PAUSE_LABELS: Record<string, string> = {
  step_limit: 'Step limit reached',
  context_limit: 'Context limit reached',
  truncated: 'Output limit reached',
  model_failed: 'Model responses unusable',
  unsubmitted: 'Answer not submitted',
  stopped: 'Stopped on request',
}

export function pauseLabel(outcome: string | null, reason: string | null): string | null {
  return (outcome !== null ? PAUSE_LABELS[outcome] : undefined) ?? reason
}

/** A turn's pauses grouped by why, each group where its first pause is, keeping every pause's time in order. */
export function pausesByReason<P extends { outcome: string; reason: string; at: string }>(
  pauses: readonly P[],
): { label: string; pauses: P[] }[] {
  const groups = new Map<string, { label: string; pauses: P[] }>()
  for (const pause of pauses) {
    const label = pauseLabel(pause.outcome, pause.reason) ?? pause.outcome
    const group = groups.get(label)
    if (group) group.pauses.push(pause)
    else groups.set(label, { label, pauses: [pause] })
  }
  return [...groups.values()]
}

/** What a running analysis is doing now, in words, from the phase its run recorded: never inferred (no phase, no
 * words). A tool by its action, with a search's query or a read's page; one this version does not describe, as a tool. */
const DOING: Record<string, string> = {
  search_passages: 'Searching passages',
  search_section_titles: 'Searching section titles',
  list_documents: 'Listing documents',
  look_up_document: 'Looking up a document',
  list_sections: 'Listing sections',
  look_through: 'Looking through a document',
  navigate: 'Moving through a document',
  read_section: 'Reading a section',
  read_document: 'Reading a document',
  read_page: 'Reading a page',
  create_note: 'Making a note',
  update_note: 'Updating a note',
  delete_note: 'Deleting a note',
  review_notes: 'Reviewing its notes',
  check_coverage: 'Checking how much it has read',
  review_analysis: 'Looking back at its analysis',
}

export function phaseLabel(phase: InvestigationPhase | null | undefined): string | null {
  if (!phase) return null
  if (phase.kind === 'model') return 'Waiting for the analyser…'
  if (phase.kind === 'curating') return 'Curating the context…'
  const doing = (phase.action !== null ? DOING[phase.action] : undefined) ?? 'Running a tool'
  if (phase.query !== null) return `${doing} “${phase.query}”…`
  if (phase.page !== null && phase.action === 'read_page') return `Reading page ${phase.page}…`
  return `${doing}…`
}
