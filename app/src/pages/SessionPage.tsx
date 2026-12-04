// A session (`/sessions/$sessionId`): its title, with the collection it investigates on the same row, then its
// conversation, followed while it is being analysed, and the analysis panel: one turn's analysis in detail, opened
// from that turn, for any turn but the one being analysed now. The panel and the analysis are independent: opening,
// closing or switching it leaves the analysis running and its activity updating inline, and the analysis ending
// leaves the panel as it is. Asking, stopping and resuming come next (T5). It reads the session (useSession), its
// conversation (useConversation) and the turn's details (useTurnDetails); renaming and deleting are in Recents. A
// conversation recorded by an earlier version of YADA cannot be shown (409): the session is, and says so.
import { ApiError, errorMessage, isInvestigating } from '@yada/core'
import { useParams } from '@tanstack/react-router'
import { useRef, useState } from 'react'

import { AnalysisPanel } from '@/components/composite/AnalysisPanel'
import { Conversation } from '@/components/composite/Conversation'
import { detailsButtonId } from '@/components/domain/turnDetailsOpener'
import { FileStackIcon } from '@/components/ui/file-stack-icon'
import { Page, PageLoading } from '@/components/ui/page'
import { useConversation } from '@/hooks/useConversation'
import { useSession } from '@/hooks/useSessions'
import { useTurnDetails } from '@/hooks/useTurnDetails'

export function SessionPage() {
  const { sessionId } = useParams({ from: '/sessions/$sessionId' })
  const { data: session, error } = useSession(sessionId)

  if (error instanceof ApiError && error.status === 404) {
    return (
      <Page className="gap-2">
        <h1 className="text-2xl font-bold">Session not found</h1>
        <p>It may have been deleted.</p>
      </Page>
    )
  }
  if (session === undefined) {
    return error ? (
      <Page>
        <p role="alert">Cannot read the session: {errorMessage(error)}</p>
      </Page>
    ) : (
      <PageLoading />
    )
  }
  return (
    <Page className="gap-12">
      {/* The title on the left; the collection it investigates on the right of the same row, secondary to it. */}
      <div className="flex items-center justify-between gap-6">
        <h1 className="min-w-0 text-2xl font-bold wrap-anywhere">{session.title}</h1>
        <p className="flex min-w-0 shrink-0 items-center gap-2 text-sm text-muted-foreground">
          <FileStackIcon className="size-5 shrink-0" />
          <span className="sr-only">Collection: </span>
          <span className="max-w-60 truncate">{session.collection_name}</span>
        </p>
      </div>
      <SessionConversation key={sessionId} sessionId={sessionId} />
    </Page>
  )
}

function SessionConversation({ sessionId }: { sessionId: string }) {
  const { data: conversation, error } = useConversation(sessionId)
  const [selected, setSelected] = useState<number | null>(null)
  // Where focus returns as the panel closes (asked once it has closed, when no turn is selected any more): what had
  // focus when it was last opened (a turn's details button or warning), or else that turn's details button.
  const opener = useRef<{ turn: number; focused: HTMLElement | null } | null>(null)

  // The turn whose details show: never the one being analysed now (it has none yet).
  const investigation = conversation?.session.investigation
  const shown = conversation?.turns.find((turn) => turn.number === selected && !isInvestigating(turn, investigation))
  // A turn that is being analysed again (resumed) closes its details, rather than reopening them when it ends.
  if (selected !== null && conversation && shown === undefined) setSelected(null)
  const details = useTurnDetails(sessionId, shown)

  if (conversation) {
    return (
      <>
        <Conversation
          conversation={conversation}
          selectedTurn={shown?.number ?? null}
          onOpenDetails={(turn) => {
            const focused = globalThis.document.activeElement
            opener.current = { turn, focused: focused instanceof HTMLButtonElement ? focused : null }
            setSelected(turn)
          }}
        />
        <AnalysisPanel
          turn={shown ?? null}
          details={details.data}
          error={details.error}
          onClose={() => setSelected(null)}
          onReturnFocus={() => {
            if (opener.current === null) return
            const { turn, focused } = opener.current
            const target = focused?.isConnected ? focused : globalThis.document.getElementById(detailsButtonId(turn))
            target?.focus()
          }}
        />
      </>
    )
  }
  if (error instanceof ApiError && error.status === 409) {
    return (
      <p className="text-muted-foreground">
        This session was recorded by an earlier version of YADA, and its conversation cannot be shown. It is kept as it
        was.
      </p>
    )
  }
  if (error) {
    return <p role="alert">Cannot read the conversation: {errorMessage(error)}</p>
  }
  return null
}
