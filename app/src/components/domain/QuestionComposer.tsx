// Where a person asks a session a question, stops its analysis, or resumes one, as the rules of an investigation allow
// (@yada/core): a text box that starts at two lines and grows with the question up to 12rem, then scrolls (the
// composer grows upwards, its controls staying at its foot); below it, the models on the left and one action on the
// right, wrapping onto more lines where the view is narrow. While nothing runs: Ask (Enter; Shift+Enter
// for a new line; never while composing with an input method). While the analysis is queued or running: Stop (the
// draft can still be written). While it stops: that it is stopping. When a turn paused or was interrupted (why is in
// the conversation): that it did not finish, and Resume; no new question until it is resumed and finished, as the API
// requires. When a question never started: Resume asks it again, or a new one can be asked instead.
//
// The models (product decision of 2026-12-05): the investigator (shown as the Analyser) and the curator, side by side,
// each listing every model with its availability as last checked. A model shown as unavailable can still be
// chosen, and never disables Ask or Resume: the attempt is made, and a failure is said below. A resume keeps the
// models its turn last ran with unless one is chosen instead; a kept model that is not one to choose (say, a curator
// the server's settings configured) is shown as kept. Given the session, its turns, the draft, the models, what is
// shown and kept, what is pending and what failed; it reports what the person does. It fetches nothing.
import {
  canAsk,
  curators,
  errorMessage,
  investigationState,
  unfinishedTurn,
  type KeptModels,
  type Model,
  type ModelAvailability,
  type ModelRole,
  type Session,
  type ShownModels,
  type Turn,
} from '@yada/core'
import { ArrowUp, Play, Square } from 'lucide-react'
import type { KeyboardEvent } from 'react'

import { Button } from '@/components/ui/button'
import { ProgressRing } from '@/components/ui/progress-ring'
import { Textarea } from '@/components/ui/textarea'

interface Props {
  session: Session
  turns: Turn[]
  draft: string
  onDraftChange: (draft: string) => void
  /** The action under way, if any. */
  pending: 'ask' | 'stop' | 'resume' | null
  /** Why the last action failed, if it did. */
  error: unknown
  /** Whether the text box takes focus as it appears (a session with nothing asked yet). */
  autoFocus: boolean
  onAsk: (question: string) => void
  onStop: () => void
  onResume: () => void
  /** The models to choose from (`undefined` while they are read). */
  models: Model[] | undefined
  /** The model shown for each role: a profile, or `null` for a kept one that is not a profile. */
  shown: ShownModels
  /** What a resume keeps, if anything. */
  kept: KeptModels | null
  onChooseModel: (role: ModelRole, id: string) => void
  /** A model list is about to be used: its availability is checked again. */
  onCheckModels: () => void
}

export function QuestionComposer({
  session,
  turns,
  draft,
  onDraftChange,
  pending,
  error,
  autoFocus,
  onAsk,
  onStop,
  onResume,
  models,
  shown,
  kept,
  onChooseModel,
  onCheckModels,
}: Props) {
  const state = investigationState(session, turns)
  const unfinished = unfinishedTurn(turns)
  const question = draft.trim()
  const sendable = canAsk(session, turns) && question !== '' && pending === null

  function keyed(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
    event.preventDefault()
    if (sendable) onAsk(question)
  }

  return (
    <div className="flex flex-col gap-2">
      {state === 'resumable' && (
        <p className="px-4 text-sm text-muted-foreground">
          {unfinished
            ? 'The last analysis did not finish. Resume it to continue; another question can be asked once it has.'
            : 'The last question did not start. Resume to ask it again, or ask another.'}
        </p>
      )}
      <div className="flex flex-col gap-4 rounded-3xl border border-input bg-background px-5 pt-4 pb-3 focus-within:border-ring">
        <Textarea
          aria-label="Question"
          placeholder={`Ask a question about ${session.collection_name}`}
          value={draft}
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={keyed}
          autoFocus={autoFocus}
          rows={1}
          className="max-h-48 min-h-[2lh] overflow-y-auto px-1 font-reading"
        />
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <div className="flex min-w-0 flex-wrap items-center gap-x-6 gap-y-3">
            <ModelSelect
              role="investigator"
              models={models}
              value={shown.investigator}
              kept={kept?.investigator.label}
              onChoose={onChooseModel}
              onCheck={onCheckModels}
            />
            <ModelSelect
              role="curator"
              models={models ? curators(models) : undefined}
              value={shown.curator}
              kept={kept?.curator.label}
              onChoose={onChooseModel}
              onCheck={onCheckModels}
            />
          </div>
          <div className="ms-auto flex items-center gap-2">
            {state === 'resumable' && (
              <Button size="sm" variant="secondary" onClick={onResume} disabled={pending !== null}>
                <Play aria-hidden />
                Resume analysis
              </Button>
            )}
            {state === 'queued' || state === 'running' ? (
              <Button size="sm" variant="secondary" onClick={onStop} disabled={pending !== null}>
                <Square aria-hidden />
                Stop analysis
              </Button>
            ) : state === 'stopping' ? (
              <Button size="sm" variant="secondary" disabled>
                <ProgressRing value={null} label="Stopping" className="size-4" />
                Stopping…
              </Button>
            ) : (
              (state === 'idle' || (state === 'resumable' && !unfinished)) && (
                <Button
                  size="icon-sm"
                  className="rounded-full"
                  onClick={() => onAsk(question)}
                  disabled={!sendable}
                  aria-label="Ask"
                >
                  <ArrowUp aria-hidden />
                </Button>
              )
            )}
          </div>
        </div>
      </div>
      {error ? (
        <p role="alert" className="px-4 text-sm">
          {errorMessage(error)}
        </p>
      ) : null}
    </div>
  )
}

// What each role is called where people see it: the investigator is the Analyser (the API and code keep their names).
const ROLE_NAMES: Record<ModelRole, string> = { investigator: 'Analyser', curator: 'Curator' }

/** A role's model, chosen from `models`: each named with its availability; the shown one kept when it is not among
 * them. */
function ModelSelect({
  role,
  models,
  value,
  kept,
  onChoose,
  onCheck,
}: {
  role: ModelRole
  models: Model[] | undefined
  value: string | null
  kept: string | undefined
  onChoose: (role: ModelRole, id: string) => void
  onCheck: () => void
}) {
  const listed = models ?? []
  const missing = value === null || !listed.some((model) => model.id === value)
  return (
    <label className="flex items-center gap-1.5 text-sm text-muted-foreground">
      {ROLE_NAMES[role]}
      <select
        value={value ?? ''}
        onFocus={onCheck}
        onChange={(event) => event.target.value && onChoose(role, event.target.value)}
        className="max-w-56 rounded-md border border-input bg-background px-1.5 py-1 font-mono text-sm text-foreground"
      >
        {missing && (
          <option value={value ?? ''}>
            {models === undefined ? 'Loading models…' : `${kept ?? value ?? 'None'} (as last run)`}
          </option>
        )}
        {listed.map((model) => (
          <option key={model.id} value={model.id}>
            {model.display_name}
            {availability(role === 'curator' ? model.curator : model.investigator)}
          </option>
        ))}
      </select>
    </label>
  )
}

function availability(of: ModelAvailability | null): string {
  return of && !of.available ? ` (unavailable: ${of.reason ?? 'unknown'})` : ''
}
