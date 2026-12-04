// A session (`/sessions/$sessionId`): its title, with the collection it investigates on the same row, then its
// conversation, followed while it is being analysed. A turn's analysis in detail comes next, and asking, stopping
// and resuming after (T5). It reads the session (useSession) and its conversation (useConversation); renaming and
// deleting are in Recents. A conversation recorded by an earlier version of YADA cannot be shown (409): the session
// is, and says so.
import { ApiError, errorMessage } from '@yada/core'
import { useParams } from '@tanstack/react-router'

import { Conversation } from '@/components/composite/Conversation'
import { FileStackIcon } from '@/components/ui/file-stack-icon'
import { Page, PageLoading } from '@/components/ui/page'
import { useConversation } from '@/hooks/useConversation'
import { useSession } from '@/hooks/useSessions'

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
  if (conversation) {
    // Opening a turn's analysis comes with the analysis panel (the next change).
    return <Conversation conversation={conversation} selectedTurn={null} onOpenDetails={() => {}} />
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
