// A question someone asked, as a conversation shows it: in a rounded bubble on the right, its text as written (line
// breaks kept). A note below it says what became of a question that has no turn yet (waiting, or why it did not
// start). Given the question and the note; it knows nothing of sessions.
import type { ReactNode } from 'react'

interface Props {
  question: string
  note?: ReactNode
}

export function QuestionBubble({ question, note }: Props) {
  return (
    <div className="flex flex-col items-end gap-2">
      <p className="max-w-17/20 type-body rounded-3xl md:max-w-7/10 bg-user-message text-user-message-foreground px-5 py-2.5 whitespace-pre-wrap wrap-break-word">{question}</p>
      {note && <div className="px-2 type-ui text-muted-foreground">{note}</div>}
    </div>
  )
}
