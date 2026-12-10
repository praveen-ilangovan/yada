// A session's conversation: its turns in order, as wide as the page allows, with no dividers, a turn's answer apart from
// the next question by more than a question is from its answer (2rem between turns, beyond the answer's actions); and,
// after them, a question asked that has no turn yet (waiting, starting, or one that did not start, saying why). Given
// the conversation and which turn's details are showing; it reports which turn's details are asked for, never for the
// turn being analysed now. It fetches nothing.
import { isInvestigating, type Conversation as ConversationData, type Investigation } from '@yada/core'

import { QuestionBubble } from '@/components/domain/QuestionBubble'
import { TurnView } from '@/components/domain/TurnView'
import { ProgressRing } from '@/components/ui/progress-ring'

interface Props {
  conversation: ConversationData
  /** The turn whose details are showing, if any. */
  selectedTurn: number | null
  onOpenDetails: (turn: number) => void
}

export function Conversation({ conversation, selectedTurn, onOpenDetails }: Props) {
  const investigation = conversation.session.investigation
  return (
    <div className="flex w-full flex-col gap-8">
      {conversation.turns.map((turn) => (
        <TurnView
          key={turn.number}
          turn={turn}
          investigating={isInvestigating(turn, investigation)}
          runStartedAt={isInvestigating(turn, investigation) ? (investigation?.started_at ?? null) : null}
          phase={isInvestigating(turn, investigation) ? (investigation?.phase ?? null) : null}
          selected={turn.number === selectedTurn}
          detailsShowing={selectedTurn !== null}
          onOpenDetails={() => onOpenDetails(turn.number)}
        />
      ))}
      {investigation?.unstarted_question && (
        <QuestionBubble question={investigation.unstarted_question} note={<Unstarted investigation={investigation} />} />
      )}
    </div>
  )
}

/** What became of a question that has no turn yet. */
function Unstarted({ investigation }: { investigation: Investigation }) {
  switch (investigation.status) {
    case 'queued':
      return <Waiting label="Waiting to start…" />
    case 'running':
      return <Waiting label="Starting…" />
    case 'cancelled':
      return <p className="type-ui">Stopped before it started.</p>
    default:
      return <p className="type-ui">It did not start{investigation.error ? `: ${investigation.error}` : '.'}</p>
  }
}

function Waiting({ label }: { label: string }) {
  return (
    <p className="flex items-center gap-2 type-ui">
      <ProgressRing value={null} label={label} className="size-4" />
      {label}
    </p>
  )
}
