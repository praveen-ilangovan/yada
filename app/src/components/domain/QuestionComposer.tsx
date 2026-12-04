// Where a person asks a session a question, stops its analysis, or resumes one, as the rules of an investigation allow
// (@yada/core): a text box that grows with the question, then one action. While nothing runs: Ask (Enter; Shift+Enter
// for a new line; never while composing with an input method). While the analysis is queued or running: Stop (the
// draft can still be written). While it stops: that it is stopping. When a turn paused or was interrupted (why is in
// the conversation): that it did not finish, and Resume; no new question until it is resumed and finished, as the API
// requires. When a question never started: Resume asks it again, or a new one can be asked instead. Given the
// session, its turns, the draft, what is pending and what failed; it reports what the person does. It fetches nothing.
import {
  canAsk,
  errorMessage,
  investigationState,
  unfinishedTurn,
  type Session,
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
      <div className="flex flex-col gap-2 rounded-3xl border border-input bg-background px-4 py-3 focus-within:border-ring">
        <Textarea
          aria-label="Question"
          placeholder={`Ask a question about ${session.collection_name}`}
          value={draft}
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={keyed}
          autoFocus={autoFocus}
          rows={1}
          className="max-h-48 overflow-y-auto px-1"
        />
        <div className="flex items-center justify-end gap-2">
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
              <Button size="icon-sm" className="rounded-full" onClick={() => onAsk(question)} disabled={!sendable} aria-label="Ask">
                <ArrowUp aria-hidden />
              </Button>
            )
          )}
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
