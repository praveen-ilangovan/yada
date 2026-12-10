// A session's conversation, read through the query cache, and followed while its investigation is queued or running
// (ADR 0013). The cached conversation is the only representation of it: following reads the progress from its cursor
// about once a second and applies it to the cached conversation in place (`withProgress`), so there is no second
// state to keep in step.
//
// - Nothing goes back. Two reads can overlap (a progress read, and the conversation read again: on returning to the
//   view, on focus, after an action), and either can arrive late. Each is merged with what is cached when it arrives,
//   not what was cached when it was asked: the turns come from whichever read further in the log, and the more recent
//   investigation is kept (`latestConversation`, `withProgress`).
// - Leaving the view stops following (nothing observes it any more); returning reads the conversation again, and
//   following resumes from whatever cursor is cached, if the investigation is still active. One that ended meanwhile
//   shows as it ended, from the conversation read again.
// - Once a progress read says the investigation is no longer queued or running, following stops (it is no longer
//   active in the cache) and the conversation is read once more: the answer and sources progress does not carry.
// - A failed read: one that may succeed again (the API unreachable, or failing: 5xx) is tried again, waiting longer
//   each time up to a limit, and the connection is `reconnecting` until a read succeeds; then following goes back to
//   its interval. A session gone (404) or that cannot be read (409) stops following. A cursor outside the log (422:
//   the library was restored from an earlier copy, say) is not the conversation's: it is read again, and replaces
//   what is cached outright, cursor included (not merged: the higher cursor cached is the wrong one).
import {
  ApiError,
  getConversation,
  getProgress,
  isActive,
  isTransientError,
  latestConversation,
  withProgress,
  type Conversation,
} from '@yada/core'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef } from 'react'

import { client } from '@/client'
import { invalidate } from '@/data/invalidation'
import { queryKeys } from '@/data/queryKeys'

/** How often, in milliseconds, an active investigation's progress is read. */
export const FOLLOW_INTERVAL = 1000

/** The longest wait, in milliseconds, before trying a failed read again. */
export const MAX_RETRY_INTERVAL = 10_000

/** The wait before the next try after `failures` failed reads in a row: doubling from the interval, up to the limit. */
export function retryInterval(failures: number): number {
  return Math.min(FOLLOW_INTERVAL * 2 ** failures, MAX_RETRY_INTERVAL)
}

/** Whether the conversation's reads are reaching the API: `reconnecting` while one that failed (and may succeed
 * again) is being tried again. */
export type Connection = 'connected' | 'reconnecting'

export function useConversation(id: string) {
  const queryClient = useQueryClient()
  const key = queryKeys.sessions.conversation(id)
  const observed = () =>
    (queryClient.getQueryCache().find({ queryKey: key, exact: true })?.getObserversCount() ?? 0) > 0

  const conversation = useQuery({
    queryKey: key,
    queryFn: async () => {
      const fetched = await getConversation(client, id)
      return latestConversation(queryClient.getQueryData<Conversation>(key), fetched) // merged as it arrives
    },
    // Tried again while it may succeed and a view still shows it (also the last read, once an investigation ends).
    retry: (_failures, error) => isTransientError(error) && observed(),
    retryDelay: (failures) => retryInterval(failures),
  })

  const failures = useRef(0) // failed progress reads in a row
  const active = isActive(conversation.data?.session.investigation)
  const progress = useQuery({
    queryKey: queryKeys.sessions.progress(id),
    enabled: active,
    queryFn: async () => {
      const from = queryClient.getQueryData<Conversation>(key)?.cursor ?? 0
      try {
        const read = await getProgress(client, id, from)
        failures.current = 0
        queryClient.setQueryData<Conversation>(key, (shown) => shown && withProgress(shown, read))
        if (!isActive(read.investigation)) await invalidate.investigationEnded(queryClient, id)
        return read.cursor // what was read up to: the progress itself lives in the conversation
      } catch (error) {
        if (error instanceof ApiError && error.status === 422) return reset()
        if (isTransientError(error)) failures.current += 1
        else await invalidate.investigationEnded(queryClient, id) // gone or unreadable: the view shows which
        throw error
      }
    },
    refetchInterval: (query) => {
      if (query.state.status !== 'error') return FOLLOW_INTERVAL
      return isTransientError(query.state.error) ? retryInterval(failures.current) : false
    },
  })

  /** Replace the cached conversation, cursor included, with the API's: the cursor cached is not in the log. */
  async function reset(): Promise<number> {
    let fresh: Conversation
    try {
      fresh = await getConversation(client, id)
    } catch (error) {
      if (isTransientError(error)) failures.current += 1
      throw error
    }
    failures.current = 0
    queryClient.setQueryData<Conversation>(key, fresh)
    return fresh.cursor
  }

  const reconnecting =
    (progress.status === 'error' && isTransientError(progress.error)) ||
    (conversation.failureReason !== null && isTransientError(conversation.failureReason))
  const connection: Connection = reconnecting ? 'reconnecting' : 'connected'
  return { ...conversation, connection }
}
