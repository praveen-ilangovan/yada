// What a renderer shows while it loads its document, or instead of it when it cannot: one message for every format,
// naming the document. Why it cannot is told only as far as it is known: a file the server cannot find is told apart
// as a missing original file or a deleted document only by asking whether the document still exists (`whyNotFound`,
// the caller's: the viewer reads nothing itself); otherwise it is said only not to be found. Any other failure is
// given as it is, never as a missing file.
import { useContext, useEffect, useState } from 'react'

import { ViewerDocument, type ViewerFailure } from './viewerFailure'

export function ViewerLoading() {
  return <p className="p-4 type-ui text-muted-foreground">Loading…</p>
}

export function ViewerError({ failure }: { failure: ViewerFailure }) {
  const { name, whyNotFound } = useContext(ViewerDocument)
  const [why, setWhy] = useState<'file-missing' | 'document-deleted' | null>(null)
  useEffect(() => {
    if (failure.kind !== 'file-not-found' || !whyNotFound) return
    let current = true
    whyNotFound().then(
      (found) => current && setWhy(found),
      () => current && setWhy(null),
    )
    return () => {
      current = false
    }
  }, [failure.kind, whyNotFound])

  const reason =
    failure.kind === 'failed'
      ? failure.message
      : failure.kind === 'document-deleted' || why === 'document-deleted'
        ? 'the document no longer exists'
        : why === 'file-missing'
          ? 'its original file is missing'
          : 'its file cannot be found'
  return (
    <p role="alert" className="p-4 type-ui">
      {name ? (
        <>
          <span className="type-identifier">{name}</span> cannot be shown: {reason}.
        </>
      ) : (
        <>The document cannot be shown: {reason}.</>
      )}
    </p>
  )
}
