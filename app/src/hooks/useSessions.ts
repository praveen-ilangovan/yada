// The sessions (Recents), most recently active first, as an infinite list read through the query cache; and one
// session on its own. Changed through useSessionMutations, whose invalidation policies (data/invalidation.ts) read
// them again. While a listed session is being investigated, the loaded pages are read again every few seconds, so its
// end shows; an investigation started elsewhere while every listed session is idle is not noticed until the list is
// read again (accepted for now).
import { DEFAULT_PAGE_SIZE, getSession, isActive, listSessions, type Session } from '@yada/core'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { listState, nextOffset, type ListState } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

/** How often, in milliseconds, Recents is read again while one of its sessions is being investigated. */
export const RECENTS_REFRESH_INTERVAL = 2000

export function useSessions(limit: number = DEFAULT_PAGE_SIZE): ListState<Session> {
  return listState(
    useInfiniteQuery({
      queryKey: queryKeys.sessions.lists,
      queryFn: ({ pageParam }) => listSessions(client, { offset: pageParam, limit }),
      initialPageParam: 0,
      getNextPageParam: nextOffset,
      refetchInterval: (query) => {
        const listed = query.state.data?.pages.flatMap((page) => page.items) ?? []
        return listed.some((session) => isActive(session.investigation)) ? RECENTS_REFRESH_INTERVAL : false
      },
    }),
  )
}

/** Session `id` on its own: for a view that cannot read its conversation (one recorded by an earlier version). */
export function useSession(id: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.sessions.one(id),
    queryFn: () => getSession(client, id),
    enabled,
  })
}
