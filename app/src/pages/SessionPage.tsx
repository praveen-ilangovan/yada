// A session (`/sessions/$sessionId`): for now its title, with the collection it investigates on the same row. Its conversation, and
// asking, stopping and resuming, come next (T4, T5). It reads the session (useSession); renaming and deleting are in
// Recents.
import { ApiError, errorMessage } from '@yada/core'
import { useParams } from '@tanstack/react-router'

import { FileStackIcon } from '@/components/ui/file-stack-icon'
import { Page, PageLoading } from '@/components/ui/page'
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
    <Page>
      {/* The title on the left; the collection it investigates on the right of the same row, secondary to it. */}
      <div className="flex items-center justify-between gap-6">
        <h1 className="min-w-0 text-2xl font-bold wrap-anywhere">{session.title}</h1>
        <p className="flex min-w-0 shrink-0 items-center gap-2 text-sm text-muted-foreground">
          <FileStackIcon className="size-5 shrink-0" />
          <span className="sr-only">Collection: </span>
          <span className="max-w-60 truncate">{session.collection_name}</span>
        </p>
      </div>
    </Page>
  )
}
