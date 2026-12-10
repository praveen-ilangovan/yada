// Where a person asks a session a question, stops its analysis, or resumes one, as the rules of an investigation allow
// (@yada/core): a text box that starts at two lines and grows with the question up to 12rem, then scrolls (the
// composer grows upwards, its controls staying at its foot); below it, the models on the left and one action on the
// right, on one row at every width. Its layout follows its own width, not the viewport's (a container, `composer`):
// narrower than 42rem (a phone, or beside an open panel) the selectors share what the action leaves, each on two lines
// (its role and provider, then its model), and the action is its icon, 44px, its name kept for assistive technology;
// wider, the selectors are labelled beside them and shrink (their models cut short) before anything overflows. While nothing runs: Ask (Enter; Shift+Enter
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
  servedBy,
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
import { useId, type KeyboardEvent } from 'react'

import { ModelLabel } from '@/components/domain/ModelLabel'
import { Button } from '@/components/ui/button'
import { ProgressRing } from '@/components/ui/progress-ring'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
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
    <div className="@container/composer flex flex-col gap-2">
      {state === 'resumable' && (
        <p className="px-4 type-ui text-muted-foreground">
          {unfinished
            ? 'The last analysis did not finish. Resume it to continue; another question can be asked once it has.'
            : 'The last question did not start. Resume to ask it again, or ask another.'}
        </p>
      )}
      <div className="flex flex-col gap-4 rounded-3xl border border-input bg-card px-5 pt-4 pb-3 focus-within:border-ring @max-2xl/composer:px-4">
        <Textarea
          aria-label="Question"
          placeholder="Ask a question…"
          value={draft}
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={keyed}
          autoFocus={autoFocus}
          rows={1}
          className="max-h-48 min-h-[2lh] overflow-y-auto px-1"
        />
        <div className="flex items-center gap-3 @2xl/composer:gap-6">
          <div className="flex min-w-0 flex-1 items-center gap-2 @2xl/composer:flex-initial @2xl/composer:gap-6">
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
          <div className="ms-auto flex shrink-0 items-center gap-2">
            {state === 'resumable' && (
              <Button size="sm" variant="secondary" onClick={onResume} disabled={pending !== null} className={COMPACT}>
                <Play aria-hidden />
                <span className="@max-2xl/composer:sr-only">Resume analysis</span>
              </Button>
            )}
            {state === 'queued' || state === 'running' ? (
              <Button size="sm" variant="secondary" onClick={onStop} disabled={pending !== null} className={COMPACT}>
                <Square aria-hidden />
                <span className="@max-2xl/composer:sr-only">Stop analysis</span>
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
                  className="rounded-full @max-2xl/composer:size-11"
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
        <p role="alert" className="px-4 type-ui">
          {errorMessage(error)}
        </p>
      ) : null}
    </div>
  )
}

// On a phone, an action with a label shows its icon alone, round like Ask (its label stays its accessible name).
const COMPACT = '@max-2xl/composer:size-11 @max-2xl/composer:rounded-full @max-2xl/composer:px-0'

// What each role is called where people see it: the investigator is the Analyser (the API and code keep their names).
const ROLE_NAMES: Record<ModelRole, string> = { investigator: 'Analyser', curator: 'Curator' }

/** A role's model, chosen from `models`: each named by its provider and model, with its availability; the shown one
 * kept when it is not among them. On a phone the control has two lines, its role and the model's provider ("Analyser ·
 * Ollama"), then the model, each giving way (truncating) on a narrow screen; its list names each in full. */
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
  const id = useId()
  const listed = models ?? []
  const missing = value === null || !listed.some((model) => model.id === value)
  const chosen = listed.find((model) => model.id === value)
  const placeholder = models === undefined ? 'Loading models…' : `${kept ?? value ?? 'None'} (as last run)`
  return (
    <div className="flex min-w-0 flex-1 items-center gap-2 @2xl/composer:flex-initial">
      <label id={id} className="type-ui text-muted-foreground @max-2xl/composer:sr-only">
        {ROLE_NAMES[role]}
      </label>
      <Select value={missing ? '' : value} onValueChange={(chosen) => onChoose(role, chosen)}>
        <SelectTrigger
          aria-labelledby={id}
          onFocus={onCheck}
          className="w-full @2xl/composer:w-auto @2xl/composer:max-w-72 @max-2xl/composer:relative @max-2xl/composer:h-11 @max-2xl/composer:ps-2 @max-2xl/composer:pe-2 @max-2xl/composer:[&_[data-provider]]:hidden @max-2xl/composer:[&>svg]:absolute @max-2xl/composer:[&>svg]:end-1.5 @max-2xl/composer:[&>svg]:bottom-1.5"
        >
          <span aria-hidden className="block truncate type-meta text-muted-foreground @2xl/composer:hidden">
            {ROLE_NAMES[role]}
            {chosen && ` · ${servedBy(chosen.provider, chosen.provider_name)?.name ?? ''}`}
          </span>
          {/* On a phone the indicator sits beside the model's line, so the line above has the control's whole width. */}
          <span className="block truncate @max-2xl/composer:pe-4">
            <SelectValue placeholder={<span className="type-technical">{placeholder}</span>} />
          </span>
        </SelectTrigger>
        <SelectContent align="start">
          {listed.map((model) => {
            const unavailable = availability(role === 'curator' ? model.curator : model.investigator)
            return (
              <SelectItem
                key={model.id}
                value={model.id}
                className="max-md:py-3"
                detail={unavailable && <span className="type-meta text-muted-foreground">{unavailable}</span>}
              >
                <ModelName model={model} />
              </SelectItem>
            )
          })}
        </SelectContent>
      </Select>
    </div>
  )
}

/** A model as people see it: its provider (Interface), then the model itself (an identifier, Technical). */
function ModelName({ model }: { model: Model }) {
  return <ModelLabel provider={model.provider} providerName={model.provider_name} name={model.display_name} nowrap />
}

function availability(of: ModelAvailability | null): string {
  return of && !of.available ? `Unavailable: ${of.reason ?? 'unknown'}` : ''
}
