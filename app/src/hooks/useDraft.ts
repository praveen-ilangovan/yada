// A question being written in a session, kept in memory while the app runs: leaving the session and coming back
// finds it as it was; reloading the app loses it. Never saved anywhere.
import { useState } from 'react'

const drafts = new Map<string, string>()

/** Session `sessionId`'s draft, and a setter that keeps it for the session. */
export function useDraft(sessionId: string): [string, (draft: string) => void] {
  const [draft, setDraft] = useState(() => drafts.get(sessionId) ?? '')
  return [
    draft,
    (next: string) => {
      if (next === '') drafts.delete(sessionId)
      else drafts.set(sessionId, next)
      setDraft(next)
    },
  ]
}

/** Forget every draft (between tests: the drafts outlive a rendered app, as they outlive a session's view). */
export function resetDrafts(): void {
  drafts.clear()
}
