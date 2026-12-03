// The collections a session can investigate (those with documents), or those with a given name, as an infinite list
// read through the query cache. It is a list of collections, so every change to collections or their documents reads
// it again (data/invalidation.ts).
import { DEFAULT_PAGE_SIZE, listCollections, type Collection, type NameFilter } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { listState, nextOffset, type ListState } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

export function useEligibleCollections(
  filters: NameFilter = {},
  limit: number = DEFAULT_PAGE_SIZE,
): ListState<Collection> {
  return listState(
    useInfiniteQuery({
      queryKey: queryKeys.collections.list({ ...filters, eligible: true }),
      queryFn: ({ pageParam }) => listCollections(client, { ...filters, eligible: true, offset: pageParam, limit }),
      initialPageParam: 0,
      getNextPageParam: nextOffset,
      placeholderData: keepPreviousData,
    }),
  )
}
